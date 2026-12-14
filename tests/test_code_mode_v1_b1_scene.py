"""A small Maya imitation for the offline B1 tests, with a few tests of the imitation itself.

Only the commands the real V1 modules call are imitated. Creation side effects (two nodes per primitive, one
`dagSetMembers` slot and one set member on initialShadingGroup) copy the native snapshots archived by P01.1.
Anything else Maya might do is NOT covered here and stays a native acceptance question.
"""
import copy
import itertools
import sys
import types
import unittest
import uuid
from unittest.mock import patch

CUBE_POINTS = [[-.5,-.5,.5],[.5,-.5,.5],[-.5,.5,.5],[.5,.5,.5],[-.5,.5,-.5],[.5,.5,-.5],[-.5,-.5,-.5],[.5,-.5,-.5]]
CUBE_FACES = [[0,1,3,2],[2,3,5,4],[4,5,7,6],[6,7,1,0],[1,7,5,3],[6,0,2,4]]
CUBE_UV_FACES = [[0,1,3,2],[2,3,5,4],[4,5,7,6],[6,7,9,8],[1,10,11,3],[12,0,2,13]]
PLANE_POINTS = [[-.5,0.,.5],[.5,0.,.5],[-.5,0.,-.5],[.5,0.,-.5]]


class Node:
    def __init__(self, name, kind, parents=(), *, referenced=False, mesh=None, uid=None):
        self.name, self.kind, self.parents = name, kind, list(parents)
        self.referenced, self.mesh = referenced, mesh
        self.uuid = uid or str(uuid.uuid4()).upper()
        self.attrs = {}
        if kind == 'transform':
            self.attrs = {g+a:(1. if g == 'scale' else 0.) for g in ('translate','rotate','scale') for a in 'XYZ'}
            self.attrs['visibility'] = True


def mesh_data(points, faces, uv_faces=None):
    uv_faces = uv_faces or faces
    return dict(points=[list(p)+[1.] for p in points], faces=copy.deepcopy(faces), uv_faces=copy.deepcopy(uv_faces),
                uvs=max(v for f in uv_faces for v in f)+1)


class Scene:
    """Mutable state plus an undo queue of whole-state copies."""
    def __init__(self, root):
        self.root = root
        self.nodes, self.members, self.selection = {}, {}, []
        self.modified, self.units, self.namespace, self.undo_enabled = False, 'cm', ':', True
        self.undos, self.chunk = [], None
        self.references = {}
        self.faults = {}
        self.calls = []

    # State

    def state(self):
        return copy.deepcopy((self.nodes, self.members, self.selection))

    def touch(self, command):
        if self.chunk is None:
            if self.undo_enabled:
                self.undos.append((command,self.state()))
        else:
            self.chunk[2] = True
        self.modified = True

    def add(self, name, kind, parent=None, **kw):
        node = Node(name, kind, [parent.uuid] if parent else [], **kw)
        self.nodes[node.uuid] = node
        return node

    def primitive(self, name, shape, parent=None, *, referenced=False, group='initialShadingGroup'):
        mesh = mesh_data(CUBE_POINTS,CUBE_FACES,CUBE_UV_FACES) if shape == 'cube' else mesh_data(PLANE_POINTS,[[0,1,3,2]])
        top = self.add(name,'transform',parent,referenced=referenced)
        stem = name.rstrip('0123456789')
        child = self.add(stem+'Shape'+name[len(stem):],'mesh',top,referenced=referenced,mesh=mesh)
        self.assign(child, group)
        return top, child

    def assign(self, shape, group):
        for slots in self.members.values():
            for slot in [k for k,v in slots.items() if v == shape.uuid]:
                del slots[slot]
        slots = self.members[group]
        slots[next(i for i in itertools.count(1) if i not in slots)] = shape.uuid

    def paths(self, node):
        if node.kind not in ('transform','mesh'):
            return [node.name]
        if not node.parents:
            return ['|'+node.name]
        return [p+'|'+node.name for uid in node.parents for p in self.paths(self.nodes[uid])]

    def find(self, text):
        if text.upper() in self.nodes:
            return [self.nodes[text.upper()]]
        return [n for n in self.nodes.values() if (text in self.paths(n) if text.startswith('|') else
                n.name == text or any(p.endswith('|'+text) for p in self.paths(n)))]

    def one(self, text):
        found = self.find(text)
        if len(found) != 1:
            raise RuntimeError('No unique object matches name: '+text)
        return found[0]

    def groups_of(self, node):
        return [(g,i) for g,slots in self.members.items() for i,uid in sorted(slots.items()) if uid == node.uuid]


class Commands:
    """`maya.cmds`. `scene.faults[command]` is called with the call number and may raise or return a replacement."""
    def __init__(self, scene):
        self.s = scene

    def __getattribute__(self, name):
        value = object.__getattribute__(self, name)
        if name.startswith('_') or name == 's':
            return value
        scene = object.__getattribute__(self, 's')

        def run(*args, **kw):
            scene.calls.append(name)
            fault = scene.faults.get(name)
            if fault:
                answer = fault(scene.calls.count(name), value, args, kw)
                if answer is not NotImplemented:
                    return answer
            return value(*args, **kw)
        return run

    def about(self, apiVersion=False, batch=False):
        return 20260300 if apiVersion else False

    def internalVar(self, userAppDir):
        return str(self.s.root/'profile')

    def file(self, query=False, q=False, sceneName=False, modified=None):
        if sceneName:
            return str(self.s.root/'fixture-main.ma')
        if query or q:
            return self.s.modified
        self.s.modified = modified

    def ls(self, *names, long=False, uuid=False, type=None, dag=False, allPaths=False, selection=False, sl=False,
           noIntermediate=False):
        s = self.s
        if selection or sl:
            return [p for uid in s.selection for p in s.paths(s.nodes[uid])[:1]]
        nodes = [n for name in names for n in s.find(name)] if names else list(s.nodes.values())
        if uuid:
            return [n.uuid for n in nodes]
        if type:
            nodes = [n for n in nodes if n.kind.startswith(type)]
        if dag:
            nodes = [n for n in nodes if n.kind in ('transform','mesh')]
        return [p for n in nodes for p in (s.paths(n) if allPaths else s.paths(n)[:1])]

    def nodeType(self, name):
        return self.s.one(name).kind

    def objExists(self, name):
        return bool(self.s.find(name))

    def listRelatives(self, name, shapes=False, allParents=False, parent=False, fullPath=False):
        s, node = self.s, self.s.one(name)
        if shapes:
            return [p for n in s.nodes.values() if n.kind == 'mesh' and node.uuid in n.parents for p in s.paths(n)
                    if p.rsplit('|',1)[0] in s.paths(node)]
        return [p for uid in node.parents for p in s.paths(s.nodes[uid])]

    def referenceQuery(self, name, isNodeReferenced=False, isLoaded=False, filename=False, withoutCopyNumber=False,
                       editStrings=False):
        if isNodeReferenced:
            return self.s.one(name).referenced
        data = self.s.references[name]
        return data['loaded'] if isLoaded else data['path'] if filename else []

    def listAttr(self, name, scalar, read):
        return list(self.s.one(name).attrs)

    def getAttr(self, plug, lock=False):
        name, attr = plug.rsplit('.',1)
        return False if lock else self.s.one(name).attrs[attr]

    def setAttr(self, plug, *values, type=None):
        name, attr = plug.rsplit('.',1)
        node = self.s.one(name)
        self.s.touch('setAttr')
        for axis,v in zip('XYZ',values):
            node.attrs[attr+axis] = float(v)

    def xform(self, name, q, objectSpace=False, translation=False, rotation=False, scale=False, relative=False):
        kind = 'translate' if translation else 'rotate' if rotation else 'scale'
        return [self.s.one(name).attrs[kind+a] for a in 'XYZ']

    def listConnections(self, name, connections, plugs):
        s, node = self.s, self.s.one(name)
        if node.kind == 'mesh':
            return [v for g,i in s.groups_of(node) for v in (node.name+'.instObjGroups',f'{g}.dagSetMembers[{i}]')]
        if node.name in s.members:
            return [node.name+'.partition','renderPartition.sets[0]']+[
                v for i,uid in s.members[node.name].items()
                for v in (f'{node.name}.dagSetMembers[{i}]',s.nodes[uid].name+'.instObjGroups')]
        return []

    def sets(self, name, query=False, edit=False, forceElement=None):
        s = self.s
        if query:
            return [s.nodes[uid].name for uid in s.members[name].values()]
        s.touch('sets')
        s.assign(s.one(name),forceElement)

    def currentTime(self, query):
        return 5.

    def currentUnit(self, query=False, q=False, linear=False, angle=False, time=False):
        return self.s.units if linear else 'deg' if angle else 'film'

    def namespaceInfo(self, currentNamespace):
        return self.s.namespace

    def undoInfo(self, q=False, state=False, undoName=False, openChunk=False, closeChunk=False, chunkName=None):
        s = self.s
        if q:
            return s.undo_enabled if state else s.undos[-1][0] if s.undos else ''
        if openChunk:
            s.chunk = [chunkName,s.state(),False]
        elif closeChunk:
            name, state, changed = s.chunk
            s.chunk = None
            if changed:
                s.undos.append((name,state))

    def undo(self):
        s = self.s
        _, state = s.undos.pop()
        # Maya leaves the modified flag set after an undo.
        s.nodes, s.members, s.selection = copy.deepcopy(state)

    def _poly(self, shape, name, constructionHistory, flags):
        if constructionHistory or any(v != 1 for v in flags.values()):
            raise RuntimeError('UNEXPECTED_FLAGS')
        self.s.touch('poly'+shape.title())
        top, child = self.s.primitive(name,shape)
        self.s.selection = [top.uuid]
        return [top.name]

    def polyCube(self, name, constructionHistory, **flags):
        return self._poly('cube',name,constructionHistory,flags)

    def polyPlane(self, name, constructionHistory, **flags):
        return self._poly('plane',name,constructionHistory,flags)

    def select(self, names=(), replace=False, clear=False, noExpand=False):
        self.s.touch('select')
        self.s.selection = [self.s.one(n).uuid for n in names]

    def rename(self, old, new):
        node = self.s.one(old)
        self.s.touch('rename')
        for child in self.s.nodes.values():
            if child.kind == 'mesh' and node.uuid in child.parents:
                child.name = new+'Shape'
        node.name = new


def open_maya(scene):
    class MSelectionList:
        def add(self, path):
            self.path = path

        def getDagPath(self, index):
            return types.SimpleNamespace(path=self.path,node=scene.one(self.path),instanceNumber=lambda:0)

    class MFnMesh:
        def __init__(self, dag):
            self.node, self.m = dag.node, dag.node.mesh
            self.numPolygons, self.numVertices = len(self.m['faces']), len(self.m['points'])
            self.numEdges = len({frozenset((f[i],f[i-1])) for f in self.m['faces'] for i in range(len(f))})
            self.numNormals = sum(map(len,self.m['faces']))

        def getVertices(self):
            return [len(f) for f in self.m['faces']],[v for f in self.m['faces'] for v in f]

        def getPoints(self, space):
            return self.m['points']

        def getNormals(self, space):
            return [[0.,1.,0.]]*self.numNormals

        def getNormalIds(self):
            return [len(f) for f in self.m['faces']],list(range(self.numNormals))

        def getUVSetNames(self):
            return ['map1']

        def numUVs(self, name):
            return self.m['uvs']

        def getUVs(self, name):
            return [i/16 for i in range(self.m['uvs'])],[i/32 for i in range(self.m['uvs'])]

        def getAssignedUVs(self, name):
            return [len(f) for f in self.m['uv_faces']],[v for f in self.m['uv_faces'] for v in f]

        def getUvShellsIds(self, name):
            return 1,[0]*self.m['uvs']

        def getColorSetNames(self):
            return []

        def getConnectedShaders(self, instance):
            groups = [g for g,_ in scene.groups_of(self.node)]
            return groups,[0 if groups else -1]*self.numPolygons

    return types.SimpleNamespace(MSelectionList=MSelectionList, MFnMesh=MFnMesh, MSpace=types.SimpleNamespace(kObject=1),
                                 MFnDependencyNode=lambda group:types.SimpleNamespace(name=lambda:group))


def install(test, scene):
    """Put the imitation behind `import maya.cmds` and `import maya.api.OpenMaya` for one test."""
    maya, api = types.ModuleType('maya'), types.ModuleType('maya.api')
    maya.cmds, maya.api, api.OpenMaya = Commands(scene), api, open_maya(scene)
    modules = {'maya':maya,'maya.cmds':maya.cmds,'maya.api':api,'maya.api.OpenMaya':api.OpenMaya}
    patcher = patch.dict(sys.modules,modules)
    patcher.start()
    test.addCleanup(patcher.stop)
    return maya.cmds


def fixture(root):
    """The meshes of the P032 fixture: a local cube and sphere stand-in plus one referenced mesh."""
    scene = Scene(root)
    for name in ('initialShadingGroup','P032_SG'):
        scene.add(name,'shadingEngine')
        scene.members[name] = {}
    cube, _ = scene.primitive('P032_cube','cube',group='P032_SG')
    scene.primitive('P032_sphere','plane')
    scene.primitive('qaRef:referenceMesh','cube',referenced=True)
    scene.add('qaRefRN','reference')
    path = root/'fixture-reference.ma'
    path.write_bytes(b'reference')
    scene.references['qaRefRN'] = dict(path=str(path),loaded=True)
    scene.selection = [cube.uuid]
    return scene


class Imitation(unittest.TestCase):
    def setUp(self):
        self.s = Scene(None)
        self.s.add('initialShadingGroup','shadingEngine')
        self.s.members['initialShadingGroup'] = {}
        self.c = Commands(self.s)

    def test_chunk_is_one_undo_and_empty_chunk_is_none(self):
        self.c.undoInfo(openChunk=True,chunkName='mine')
        self.c.polyCube(name='A',constructionHistory=False)
        self.c.polyPlane(name='B',constructionHistory=False)
        self.c.undoInfo(closeChunk=True)
        self.assertEqual([u[0] for u in self.s.undos],['mine'])
        self.c.undo()
        self.assertFalse(self.c.objExists('A') or self.c.objExists('B'))
        self.assertTrue(self.s.modified)
        self.c.undoInfo(openChunk=True,chunkName='empty')
        self.c.undoInfo(closeChunk=True)
        self.assertEqual(self.c.undoInfo(q=True,undoName=True),'')

    def test_numbered_transform_gets_numbered_shape(self):
        self.c.polyCube(name='Box12',constructionHistory=False)
        self.assertTrue(self.c.objExists('BoxShape12'))


if __name__ == '__main__':
    unittest.main()
