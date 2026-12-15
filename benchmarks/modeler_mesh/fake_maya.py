"""Test-only imitation of the Maya surface used by modeler_mesh. Never imported by the package itself.

It encodes what the parent B1.1 SDK control and native-03 run observed in Maya 2026.3: direct API edits never enter
the Undo queue, a plug-in command enters it only when isUndoable() is true after doIt(), a new entry clears Redo,
a command with a false isUndoable leaves both queues alone, and MDagModifier.undoIt returns the same nodes and UUIDs.
Mesh storage is float32 like Maya's. Maya's own triangulation, normal locking, edge smoothing and `ls -uuid` are NOT
proven by this file; only a native run can show them.
"""
import importlib.util
import itertools
import math
from pathlib import Path
import struct
import sys
import types

WORLD = 'world'


def f32(x):
    return struct.unpack('f', struct.pack('f', float(x)))[0]


class Node:
    def __init__(self, uuid, name, kind, parent=None, mesh=None):
        self.uuid, self.name, self.kind, self.parent, self.mesh = uuid, name, kind, parent, mesh
        self.attrs = {}


class Scene:
    def __init__(self):
        self.ids = itertools.count(1)
        self.nodes = {}
        self.members = []  # shape uuids in initialShadingGroup, in order
        self.undos, self.redos = [], []
        self.dirty = False
        self.units, self.up = 'cm', 'y'
        self.undo_state, self.undo_limit = True, None
        self.plugins, self.commands = {}, {}
        self.faults = {}    # API step -> number of calls that still succeed
        self.corrupt = set()
        self.calls = []
        for name, kind in (('persp', 'transform'), ('perspShape', 'camera'), ('lambert1', 'lambert'),
                           ('initialShadingGroup', 'shadingEngine'), ('throne', 'transform')):
            self.add(name, kind)
        cube = self.add('throneShape', 'mesh', parent=self.by_name('throne').uuid)
        self.members.append(cube.uuid)
        self.by_name('throne').attrs.update(tx=0.0, ty=0.0, tz=0.0)

    def add(self, name, kind, parent=None, mesh=None):
        uuid = f'{next(self.ids):08X}-0000-4000-8000-{next(self.ids):012X}'
        while any(n.name == name for n in self.nodes.values()):
            stem = name.rstrip('0123456789')
            name = stem + str(int(name[len(stem):] or 0) + 1)
        node = Node(uuid, name, kind, parent, mesh)
        self.nodes[uuid] = node
        return node

    def by_name(self, name):
        found = [n for n in self.nodes.values() if n.name == name.split('|')[-1]]
        return found[0] if len(found) == 1 else None

    def step(self, name):
        self.calls.append(name)
        if name in self.faults:
            self.faults[name] -= 1
            if self.faults[name] < 0:
                raise RuntimeError('(kFailure): ' + name)


class UserEntry:
    def __init__(self, name, node, attr, before, after):
        self.name, self.node, self.attr, self.before, self.after = name, node, attr, before, after

    def undo(self, scene):
        scene.nodes[self.node].attrs[self.attr] = self.before

    def redo(self, scene):
        scene.nodes[self.node].attrs[self.attr] = self.after


class PluginEntry:
    def __init__(self, name, command):
        self.name, self.command = name, command

    def undo(self, scene):
        self.command.undoIt()

    def redo(self, scene):
        self.command.redoIt()


class Commands:
    def __init__(self, s):
        self.s = s

    def __getattr__(self, name):
        if name in self.s.commands:
            return lambda: self.run_plugin(name)
        raise AttributeError(name)

    # history

    def undoInfo(self, q=False, state=None, undoName=False, redoName=False, undoQueueEmpty=False,
                 redoQueueEmpty=False, infinity=False, length=False, **kw):
        s = self.s
        if not q or kw:
            raise AssertionError('modeler_mesh must never change Undo settings')
        if state:
            return s.undo_state
        if infinity:
            return s.undo_limit is None
        if length:
            return s.undo_limit or 0
        if undoQueueEmpty:
            return not s.undos
        if redoQueueEmpty:
            return not s.redos
        if undoName:
            return s.undos[-1].name if s.undos else ''
        if redoName:
            return s.redos[-1].name if s.redos else ''
        return len(s.undos)

    def flushUndo(self):
        raise AssertionError('modeler_mesh must never flush Undo')

    def undo(self):
        entry = self.s.undos[-1]
        entry.undo(self.s)
        self.s.undos.pop()
        self.s.redos.append(entry)
        self.s.dirty = True

    def redo(self):
        entry = self.s.redos[-1]
        entry.redo(self.s)
        self.s.redos.pop()
        self.s.undos.append(entry)
        self.s.dirty = True

    def setAttr(self, plug, value):
        """A user's stock command: one Undo entry, Redo cleared."""
        name, attr = plug.split('.')
        node = self.s.by_name(name)
        entry = UserEntry('setAttr ' + plug, node.uuid, attr, node.attrs[attr], float(value))
        node.attrs[attr] = float(value)
        self.s.undos.append(entry)
        self.s.redos.clear()
        self.s.dirty = True

    def getAttr(self, plug):
        name, attr = plug.split('.')
        return self.s.by_name(name).attrs[attr]

    # queries

    def currentUnit(self, q, linear):
        return self.s.units

    def upAxis(self, q, axis):
        return self.s.up

    def ls(self, *names, uuid=False, recursive=False, long=False):
        nodes = self.s.nodes
        if not names:
            return [n.uuid for n in nodes.values()] if uuid else [n.name for n in nodes.values()]
        out = []
        for name in names:
            if name.upper() in nodes:
                out.append(nodes[name.upper()].name if not uuid else name.upper())
                continue
            for n in nodes.values():
                if n.name == name or (recursive and n.name.split(':')[-1] == name):
                    out.append(n.uuid if uuid else n.name)
        return out

    def objExists(self, name):
        return self.s.by_name(name) is not None

    def nodeType(self, name):
        return self.s.by_name(name).kind

    def sets(self, name, q):
        assert name == 'initialShadingGroup'
        return [self.s.nodes[u].name for u in self.s.members]

    def file(self, q=False, modified=None):
        if q:
            return self.s.dirty
        self.s.dirty = bool(modified)

    def exists(self, name):
        return name in self.s.commands

    # plug-ins

    def loadPlugin(self, path, quiet=False):
        spec = importlib.util.spec_from_file_location('fake_loaded_' + Path(path).stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.initializePlugin(self.s)
        self.s.plugins[Path(path).stem] = str(path)
        return [Path(path).stem]

    def pluginInfo(self, name, q, loaded=False, path=False):
        if name not in self.s.plugins:
            raise RuntimeError('Plug-in is not registered')
        return True if loaded else self.s.plugins[name]

    def run_plugin(self, name):
        s = self.s
        command = s.commands[name]()
        command.doIt(None)
        keep = command.isUndoable()
        if 'no_register' in s.corrupt:
            keep = False
        if 'register_failed' in s.corrupt:
            keep = True
        if keep:
            s.undos.append(PluginEntry('', command))  # Maya leaves the name of a plug-in command empty
            s.redos.clear()


def api_module(s):
    om = types.ModuleType('maya.api.OpenMaya')

    def node(obj):
        return s.nodes[obj.uuid]

    class MObject:
        def __init__(self, uuid):
            self.uuid = uuid

        def hasFn(self, kind):
            return kind == 'kWorld' and self.uuid == WORLD
    MObject.kNullObj = MObject(None)

    class MFn:
        kWorld = 'kWorld'

    class MSpace:
        kObject = 'kObject'

    class MUuid(str):
        def asString(self):
            return str(self)

    class Vec:
        def __init__(self, x=0.0, y=0.0, z=0.0):
            self.x, self.y, self.z = x, y, z

    class MMatrix:
        def __init__(self, identity=True):
            self.identity = identity

        def isEquivalent(self, other):
            return self.identity and other.identity

    class MFnDependencyNode:
        def __init__(self, obj=None):
            self.obj = obj

        def name(self):
            return node(self.obj).name

        def setName(self, name):
            s.step('setName')
            if 'rename' in s.corrupt:
                name += '1'
            for n in s.nodes.values():
                if n.name == name and n is not node(self.obj):
                    stem = name.rstrip('0123456789')
                    name = stem + str(int(name[len(stem):] or 0) + 1)
            node(self.obj).name = name
            return name

        def uuid(self):
            return MUuid(node(self.obj).uuid)

    class MFnDagNode(MFnDependencyNode):
        def parentCount(self):
            return 1

        def parent(self, index):
            return MObject(node(self.obj).parent or WORLD)

    class MFnTransform(MFnDagNode):
        def create(self):
            s.step('createTransform')
            self.obj = MObject(s.add('transform1', 'transform').uuid)
            return self.obj

        def transformation(self):
            return types.SimpleNamespace(asMatrix=lambda: MMatrix('nonidentity' not in s.corrupt))

    class MFnMesh(MFnDagNode):
        @property
        def m(self):
            return node(self.obj).mesh

        def create(self, points, counts, connects, u, v, parent):
            s.step('createMesh')
            points = [[f32(p.x), f32(p.y), f32(p.z)] for p in points]
            if 'point' in s.corrupt:
                points[0][1] += 0.01
            faces, at = [], 0
            for n in counts:
                faces.append(list(connects[at:at+n]))
                at += n
            edges = sorted({tuple(sorted((f[k], f[(k+1) % len(f)]))) for f in faces for k in range(len(f))},
                           reverse=True)  # Maya's own edge order differs from the payload's
            mesh = dict(points=points, faces=faces, edges=edges, smooth=[True]*len(edges),
                        uv_sets={'map1': dict(u=[f32(x) for x in u], v=[f32(x) for x in v], ids=None)},
                        current='map1', normals=None)
            self.obj = MObject(s.add('polySurfaceShape1', 'mesh', parent=parent.uuid, mesh=mesh).uuid)
            if 'extra_node' in s.corrupt:
                s.add('groupId1', 'groupId')
            return self.obj

        def setName(self, name):
            s.step('setShapeName')
            node(self.obj).name = name
            return name

        def assignUVs(self, counts, ids):
            s.step('assignUVs')
            self.m['uv_sets'][self.m['current']]['ids'] = list(ids)
            if 'uvset' in s.corrupt:
                self.m['uv_sets']['uvSet1'] = dict(self.m['uv_sets']['map1'])

        @property
        def numEdges(self):
            return len(self.m['edges'])

        def getEdgeVertices(self, e):
            return self.m['edges'][e]

        def setEdgeSmoothings(self, ids, flags):
            s.step('setEdgeSmoothings')
            for e, flag in zip(ids, flags, strict=True):
                self.m['smooth'][e] = bool(flag)

        def cleanupEdgeSmoothing(self):
            s.step('cleanupEdgeSmoothing')
            if 'smoothing' in s.corrupt:
                self.m['smooth'][0] = not self.m['smooth'][0]
            if 'history_in_doit' in s.corrupt:
                s.undos.append(UserEntry('stray', next(iter(s.nodes)), 'tx', 0.0, 0.0))

        def setFaceVertexNormals(self, normals, faces, vertices, space):
            s.step('setFaceVertexNormals')
            store = {}
            for n, f, v in zip(normals, faces, vertices, strict=True):
                size = math.sqrt(n.x*n.x + n.y*n.y + n.z*n.z)
                store[(f, v)] = [f32(n.x/size), f32(n.y/size), f32(n.z/size)]
            self.m['normals'] = store

        def getPoints(self, space):
            s.step('getPoints')
            return [Vec(*p) for p in self.m['points']]

        def getVertices(self):
            return [len(f) for f in self.m['faces']], [k for f in self.m['faces'] for k in f]

        def getUVSetNames(self):
            return list(self.m['uv_sets'])

        def currentUVSetName(self):
            return self.m['current']

        def getUVs(self, name):
            return self.m['uv_sets'][name]['u'], self.m['uv_sets'][name]['v']

        def getAssignedUVs(self, name):
            return [len(f) for f in self.m['faces']], self.m['uv_sets'][name]['ids'] or []

        def getFaceVertexNormal(self, face, vertex, space):
            return Vec(*self.m['normals'][(face, vertex)])

        def getNormalIds(self):
            return [len(f) for f in self.m['faces']], list(range(sum(len(f) for f in self.m['faces'])))

        def isNormalLocked(self, i):
            return self.m['normals'] is not None

        def isEdgeSmooth(self, e):
            return self.m['smooth'][e]

    class MSelectionList:
        def add(self, name):
            n = s.by_name(name)
            if n is None:
                raise RuntimeError('No object matches name')
            self.found = n

        def getDependNode(self, index):
            return MObject(self.found.uuid)

    class MFnSet:
        def __init__(self, obj):
            assert node(obj).kind == 'shadingEngine'

        def addMember(self, member):
            s.step('addMember')
            s.members.append(member[0].uuid)

        def removeMember(self, member):
            s.step('removeMember')
            s.members.remove(member[0].uuid)

    class MDagModifier:
        def deleteNode(self, obj, include_parents=True):
            self.top = obj.uuid

        def doIt(self):
            s.step('deleteDoIt')
            self.held = {k: n for k, n in s.nodes.items() if k == self.top or n.parent == self.top}
            for key in self.held:
                del s.nodes[key]
            s.members[:] = [u for u in s.members if u not in self.held]

        def undoIt(self):
            s.step('deleteUndoIt')
            if 'redo_uuid' in s.corrupt:  # same nodes, new identity
                for n in self.held.values():
                    n.uuid = n.uuid.replace('-0000-', '-9999-')
            s.nodes.update(self.held)

    class MPxCommand:
        def __init__(self):
            pass

    class MFnPlugin:
        def __init__(self, *args):
            pass

        def registerCommand(self, name, creator):
            s.commands[name] = creator

        def deregisterCommand(self, name):
            s.commands.pop(name)

    om.MDagPath = types.SimpleNamespace(getAPathTo=lambda obj: obj)
    om.MPoint = om.MVector = Vec
    for value in (MObject, MFn, MSpace, MMatrix, MFnDependencyNode, MFnDagNode, MFnTransform, MFnMesh,
                  MSelectionList, MFnSet, MDagModifier, MPxCommand, MFnPlugin):
        setattr(om, value.__name__, value)
    return om


def install(scene):
    """Put the imitation into sys.modules as `maya`, `maya.cmds` and `maya.api.OpenMaya`. Returns cmds."""
    maya = types.ModuleType('maya')
    maya.__path__ = []
    api = types.ModuleType('maya.api')
    api.__path__ = []
    cmds = Commands(scene)
    om = api_module(scene)
    maya.cmds, maya.api, api.OpenMaya = cmds, api, om
    sys.modules.update({'maya': maya, 'maya.cmds': cmds, 'maya.api': api, 'maya.api.OpenMaya': om})
    return cmds
