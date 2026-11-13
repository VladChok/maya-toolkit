"""Read-only capability adapter. Inject into an EXISTING trusted main-thread dispatcher.

No server/startup/commandPort. Agent inputs contain neither Maya code nor paths.
Texture root is fixed by the trusted host, never by an MCP request.
"""
import math
import threading
from pathlib import Path

from ..asset_paths import local_file_path
from .core import Fault, OPS


def ranges(values):
    result = []
    for face, group in enumerate(values):
        group = int(group)
        if result and result[-1][2] == group:
            result[-1][1] = face
        else:
            result.append([face, face, group])
    return result


class MayaBridge:
    def __init__(self, asset_root, *, max_objects=256, max_faces=200000,
                 max_uvs=1000000, max_sets=8):
        self.asset_root = Path(asset_root).resolve()
        self.max_objects, self.max_faces = max_objects, max_faces
        self.max_uvs, self.max_sets = max_uvs, max_sets

    def __call__(self, op, arguments):
        if op not in OPS or arguments:
            raise Fault('CAPABILITY_DENIED')
        if threading.current_thread() is not threading.main_thread():
            raise Fault('MAIN_THREAD_REQUIRED')
        import maya.api.OpenMaya as om
        import maya.cmds as cmds

        if op == 'texture.status':
            nodes = sorted(cmds.ls(type='file') or [])
            self._count(nodes)
            result = []
            for node in nodes:
                raw = cmds.getAttr(node+'.fileTextureName') or ''
                path = local_file_path(raw, self.asset_root)
                status = 'UNRESOLVED' if path is None else 'PRESENT' if path.is_file() else 'MISSING'
                result.append(dict(node=node, filename=raw.replace('\\', '/').rsplit('/', 1)[-1], status=status))
            return result
        nodes = sorted(cmds.ls(dag=True, long=True, allPaths=True) or [])
        self._count(nodes)
        if op == 'scene.nodes':
            return [dict(path=n, type=cmds.nodeType(n)) for n in nodes]
        shapes = sorted(cmds.ls(type='mesh', long=True, noIntermediate=True, allPaths=True) or [])
        self._count(shapes)
        result = []
        for shape in shapes:
            selection = om.MSelectionList()
            selection.add(shape)
            dag = selection.getDagPath(0)
            fn = om.MFnMesh(dag)
            if fn.numPolygons > self.max_faces:
                raise Fault('FACE_LIMIT')
            if op == 'scene.topology':
                result.append(dict(path=shape, polygons=fn.numPolygons))
            elif op.startswith('uv.'):
                sets = list(fn.getUVSetNames())
                if len(sets) > self.max_sets:
                    raise Fault('UV_SET_LIMIT')
                if op == 'uv.sets':
                    result.append(dict(path=shape, sets=sets))
                    continue
                if not sets:
                    result.append(dict(path=shape, set=None, shells=0, uv_count=0,
                                       unmapped_faces=fn.numPolygons, nonfinite_uvs=0,
                                       errors=['NO_UV_SETS'], overlap='NOT_CHECKED'))
                for uv_set in sets:
                    if fn.numUVs(uv_set) > self.max_uvs:
                        raise Fault('UV_LIMIT')
                    u, v = fn.getUVs(uv_set)
                    shells, _ = fn.getUvShellsIds(uv_set)
                    counts, ids = fn.getAssignedUVs(uv_set)
                    # Compare each polygon's corner count to assigned UV count.
                    polygon_counts, _ = fn.getVertices()
                    unmapped = sum(int(a) != int(b) for a, b in zip(counts, polygon_counts))
                    bad = sum(not (math.isfinite(a) and math.isfinite(b)) for a, b in zip(u, v))
                    errors = (['EMPTY_UV_SET'] if not len(u) else []) + (['UNMAPPED_FACES'] if unmapped else [])
                    if bad:
                        errors.append('NONFINITE_UV')
                    result.append(dict(path=shape, set=uv_set, shells=int(shells), uv_count=len(u),
                                       unmapped_faces=unmapped, nonfinite_uvs=bad, errors=errors,
                                       overlap='NOT_CHECKED'))
            elif op == 'material.assignments':
                groups, assignments = fn.getConnectedShaders(dag.instanceNumber())
                bindings = []
                for group in groups:
                    name = om.MFnDependencyNode(group).name()
                    materials = sorted(cmds.listConnections(name+'.surfaceShader', source=True, destination=False) or [])
                    bindings.append(dict(group=name, materials=materials))
                result.append(dict(path=shape, instance=dag.instanceNumber(), groups=bindings,
                                   face_ranges=ranges(assignments),
                                   unassigned_faces=sum(int(a) < 0 for a in assignments)))
            self._count(result)
        return result

    def _count(self, values):
        if len(values) > self.max_objects:
            raise Fault('OBJECT_LIMIT')
