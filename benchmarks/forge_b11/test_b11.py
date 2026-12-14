"""Offline B1.1 checks. The real contract, queue, journal, admission, client, native code, plug-in file and acceptance
scenario run on the B1 Maya imitation, extended with a Redo queue, plug-in commands and the API classes used here.

The imitation encodes the rule the parent SDK control observed in Maya 2026.3 for transforms: a command that returns
with a false isUndoable leaves both queues alone. Meshes, shading groups, MDagModifier.deleteNode and the GUI host are
NOT proven here. Only native_check.py can show that.
"""
import copy
import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

os.environ.setdefault('LOCALAPPDATA', str(Path(__file__).resolve().parent))
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(HERE.parent/'forge_b1'), str(ROOT/'tools'), str(ROOT/'scripts'), str(ROOT/'tests')]

import test_code_mode_v1_b1 as b1
import test_code_mode_v1_b1_scene as imitation
import oracle as O
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.maya_adapter import MayaBridge
from maya_toolkit.code_mode.p031.reconciliation import digest
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.v1.b1.client import SessionB1
from maya_toolkit.code_mode.v1.b1.contract import CAPABILITIES
from maya_toolkit.code_mode.v1.b1.host import AuthorityB1
from maya_toolkit.code_mode.v1.b1.native import NativeB1
from maya_toolkit.code_mode.v1.contract import OPERATIONS
from forge_b11 import EDITION, native_check, scenario, transaction
from forge_b11.client import SessionB11
from forge_b11.host import ControlB11, ExecutorB11, RegistryB11
from forge_b11.native import NativeB11, history
from forge_b11.native_hook import Controls


def primitive(full, name, faces):
    """The imitation stores no shear, the real B1 oracle requires it."""
    attrs = dict(full['attributes']['|'+name], **{k:[0.,False] for k in ('shearXY','shearXZ','shearYZ')})
    return O.primitive(dict(full, attributes=dict(full['attributes'], **{'|'+name:attrs})), name, faces)


class Entry:
    """A stock command or chunk: whole-state copies on both sides."""
    def __init__(self, name, before):
        self.name, self.before, self.after = name, before, None

    def __getitem__(self, index):  # the B1 imitation stores (name, state)
        return (self.name, self.before)[index]

    def undo(self, scene):
        self.after = scene.state()
        scene.nodes, scene.members, scene.selection = copy.deepcopy(self.before)

    def redo(self, scene):
        scene.nodes, scene.members, scene.selection = copy.deepcopy(self.after)


class PluginEntry:
    def __init__(self, name, command):
        self.name, self.command = name, command

    def undo(self, scene):
        self.command.undoIt()

    def redo(self, scene):
        self.command.redoIt()


class Queue(list):
    """Adding an entry ends Redo. This is the single way into the history for stock commands, chunks and plug-ins."""
    def __init__(self, scene):
        super().__init__()
        self.scene = scene

    def append(self, entry):
        if type(entry) is tuple:
            entry = Entry(*entry)
        super().append(entry)
        self.scene.redos.clear()


class Commands(imitation.Commands):
    def undoInfo(self, q=False, undoQueueEmpty=False, redoQueueEmpty=False, redoName=False, infinity=False,
                 length=False, **kw):
        s = self.s
        if q and infinity:
            return s.undo_limit is None
        if q and length:
            return s.undo_limit
        if q and undoQueueEmpty:
            return not s.undos
        if q and redoQueueEmpty:
            return not s.redos
        if q and redoName:
            return s.redos[-1].name if s.redos else ''
        if q and not kw:
            return len(s.undos)
        if q and kw.get('undoName'):
            return s.undos[-1].name if s.undos else ''
        return super().undoInfo(q=q, **kw)

    def undo(self):
        entry = self.s.undos[-1]
        entry.undo(self.s)
        self.s.undos.pop()
        self.s.redos.append(entry)

    def redo(self):
        entry = self.s.redos[-1]
        entry.redo(self.s)
        self.s.redos.pop()
        list.append(self.s.undos, entry)

    def setAttr(self, plug, *values, type=None):
        if type:
            return super().setAttr(plug, *values, type=type)
        name, attr = plug.rsplit('.',1)
        self.s.touch('setAttr')
        self.s.one(name).attrs[attr] = float(values[0])

    def loadPlugin(self, path, quiet=False):
        spec = importlib.util.spec_from_file_location('maya_loaded_plugin', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.initializePlugin(self.s)
        self.s.plugins[Path(path).stem] = path
        return [Path(path).stem]

    def pluginInfo(self, name, q, loaded=False, path=False):
        if name not in self.s.plugins:
            raise RuntimeError('Plug-in is not registered')
        return True if loaded else self.s.plugins[name]

    def forgeB11Assembly(self):
        command = self.s.commands['forgeB11Assembly']()
        command.doIt(None)
        if command.isUndoable() or self.s.failure_registers:
            self.s.undos.append(PluginEntry(self.s.plugin_entry_name, command))
        elif self.s.failure_clears_redo:
            self.s.redos.clear()


def extend_api(om, scene):
    """Direct API edits change the scene and never touch `undos`, as in Maya."""
    fail = scene.api_faults

    def node(obj):
        return scene.nodes[obj.uuid]

    def step(name):
        if name in fail:
            fail[name] -= 1
            if fail[name] < 0:
                raise RuntimeError('(kFailure): '+name)

    class MObject(types.SimpleNamespace):
        pass
    MObject.kNullObj = MObject(uuid=None)

    class Uuid(str):
        def asString(self):
            return str(self)

    class MFnDependencyNode:
        def __init__(self, obj):
            self.obj = obj

        def name(self):
            return self.obj if type(self.obj) is str else node(self.obj).name

        def setName(self, name):
            step('setName')
            node(self.obj).name = name

        def uuid(self):
            return Uuid(node(self.obj).uuid)

    class MFnTransform(MFnDependencyNode):
        def __init__(self, obj=None):
            self.obj = obj

        def create(self):
            step('createTransform')
            self.obj = MObject(uuid=scene.add('transform1','transform').uuid)
            return self.obj

        def setTranslation(self, vector, space):
            step('setTranslation')
            for axis, value in zip('XYZ', vector):
                node(self.obj).attrs['translate'+axis] = float(value)

    stock = om.MFnMesh

    class MFnMesh(stock):
        def __init__(self, dag=None):
            if dag is not None:
                super().__init__(dag)

        def create(self, points, counts, vertices, u, v, parent):
            step('createMesh')
            at, faces = 0, []
            for n in counts:
                faces.append(list(vertices[at:at+n]))
                at += n
            mesh = imitation.mesh_data(points, faces)
            mesh.update(uvs=len(u), uv=[list(u),list(v)])
            self.obj = MObject(uuid=scene.add('polySurfaceShape1','mesh',node(parent),mesh=mesh).uuid)
            super().__init__(types.SimpleNamespace(node=node(self.obj)))
            return self.obj

        def setName(self, name):
            node(self.obj).name = name

        def assignUVs(self, counts, ids):
            step('assignUVs')
            at, faces = 0, []
            for n in counts:
                faces.append(list(ids[at:at+n]))
                at += n
            self.m['uv_faces'] = faces

        def setEdgeSmoothings(self, edges, smooth):
            if len(edges) != len(smooth) or any(smooth):
                raise RuntimeError('SMOOTH')

        def cleanupEdgeSmoothing(self):
            pass

        def getUVs(self, name):
            return self.m['uv'] if 'uv' in self.m else super().getUVs(name)

    class MFnSet:
        def __init__(self, obj):
            self.group = obj

        def addMember(self, member):
            step('addMember')
            scene.assign(scene.nodes[member[0].uuid], self.group)

        def removeMember(self, member):
            step('removeMember')
            slots = scene.members[self.group]
            slot, = [k for k,v in slots.items() if v == member[0].uuid]
            del slots[slot]

    class MDagModifier:
        def deleteNode(self, obj, include_parents):
            self.top = obj.uuid

        def doIt(self):
            step('deleteDoIt')
            self.held = {k:n for k,n in scene.nodes.items() if k == self.top or self.top in n.parents}
            for key in self.held:
                del scene.nodes[key]

        def undoIt(self):
            step('deleteUndoIt')
            scene.nodes.update(self.held)

    class MSelectionList(om.MSelectionList):
        def getDependNode(self, index):
            return self.path

    class MPxCommand:
        pass

    class MFnPlugin:
        def __init__(self, *args):
            pass

        def registerCommand(self, name, creator):
            scene.commands[name] = creator

    om.MDagPath = types.SimpleNamespace(getAPathTo=lambda obj: obj)
    om.MPoint = om.MVector = lambda *v: list(v)
    om.MSpace.kTransform = 0
    for cls in (MObject, MFnDependencyNode, MFnTransform, MFnMesh, MFnSet, MDagModifier, MSelectionList, MPxCommand,
                MFnPlugin):
        setattr(om, cls.__name__, cls)


class Rig(b1.Rig):
    native_class = NativeB11

    def setUp(self):
        super().setUp()
        s = self.scene
        s.redos, s.plugins, s.commands, s.api_faults = [], {}, {}, {}
        s.failure_registers = s.failure_clears_redo = False
        s.plugin_entry_name, s.undo_limit = 'forgeB11Assembly', None
        s.undos = Queue(s)
        maya = sys.modules['maya']
        self.cmds = maya.cmds = sys.modules['maya.cmds'] = Commands(s)
        extend_api(sys.modules['maya.api.OpenMaya'], s)
        self.addCleanup(setattr, transaction, '_plugin', None)
        transaction.load(self.cmds)
        self.native = self.native_class(self.root/'fixture-main.ma', self.root, MayaBridge(self.root), self.oracle)
        self.start_b11()

    def start_b11(self):
        self.engine = ExecutorB11(self.journal, self.baseline, self.native)
        self.authority = AuthorityB1(self.engine, lambda:self.cached, CAPABILITIES, directory=self.directory)
        self.engine.authorize_dispatch = self.authority.dispatch_allowed
        self.api = ControlB11(self.authority)

    def client(self, capabilities=CAPABILITIES, cls=SessionB11):
        return super().client(capabilities, cls)

    def controls(self):
        controls = Controls(self.cmds, self.native, self.oracle, self.baseline)
        self.addCleanup(controls.close)
        return controls

    def queues(self):
        return history(self.cmds), [e.name for e in self.scene.redos]

    def user_history(self):
        for value in (1,2,3):
            self.cmds.setAttr('P032_sphere.translateX', value)
        self.cmds.undo()
        self.cmds.undo()
        self.baseline()

    def scene_only(self):
        return {k:v for k,v in self.oracle().items() if k != 'modified'}


class Acceptance(Rig):
    def run_scenario(self):
        checks, notes = {}, {}
        controls = self.controls()
        start = self.oracle()
        error = None
        try:
            scenario.run(lambda name, value=None: json.loads(json.dumps(controls.call(name, value))), self.client(),
                         primitive, checks, notes)
        except scenario.Hold as hold:
            error = str(hold)
        return start, checks, notes, error

    def test_parent_scenario_passes_and_returns_to_the_start(self):
        start, checks, notes, error = self.run_scenario()
        self.assertIsNone(error, notes)
        self.assertTrue(all(checks.values()))
        self.assertGreater(len(checks), 35)
        self.assertEqual(self.oracle(), start)
        self.assertEqual(self.scene.calls.count('forgeB11Assembly'), 4)  # two failures, one bare call, one success

    def test_parent_scenario_passes_with_empty_operation_names(self):
        # Observed by the SDK control in standalone Maya.
        self.scene.plugin_entry_name = ''
        self.test_parent_scenario_passes_and_returns_to_the_start()

    def test_scenario_detects_a_maya_that_records_failed_commands(self):
        self.scene.failure_registers = True
        _, checks, notes, error = self.run_scenario()
        self.assertEqual(error, 'second_rolled_back')
        self.assertEqual(notes[error]['state'], 'UNKNOWN')


class StockB1(Acceptance):
    """Negative control: the unchanged B1 write fails the same scenario in the way the pilot recorded natively."""
    native_class = NativeB1

    def run_scenario(self):
        create = NativeB1.create_item

        def faulty(native, c, item, owner, created):
            if len(created) == 1:
                self.hits = getattr(self, 'hits', 0)+1
                raise RuntimeError('QA_INJECT_SECOND')
            return create(native, c, item, owner, created)
        with patch.object(NativeB1, 'create_item', faulty), \
                patch.object(Controls, 'fired', property(lambda c: getattr(self,'hits',0), lambda c,v: None), create=True):
            return super().run_scenario()

    def test_parent_scenario_passes_and_returns_to_the_start(self):
        _, _, notes, error = self.run_scenario()
        self.assertEqual(error, 'second_failed_history')
        self.assertTrue(notes[error]['after']['redo_name'].startswith('ForgeB1_'))

    test_parent_scenario_passes_with_empty_operation_names = None
    test_scenario_detects_a_maya_that_records_failed_commands = None


class Write(Rig):
    def fails(self, client, edit=b1.S03):
        preview = self.preview(client, edit)
        before, queues = self.oracle(), self.queues()
        row = self.tool(client, 'apply', preview=preview)
        return before, queues, row

    def rolled_back(self, before, queues, row):
        self.assertEqual((row['state'],row['reason'],row['preservation']), scenario.ROLLED_BACK)
        self.assertEqual((self.oracle(), self.queues()), (before, queues))
        self.assertEqual((self.native.owned, self.native.undo_names, self.engine.held), ({}, [], False))

    def unknown(self, client, row):
        self.assertEqual((row['state'],row['reason'],row['preservation']),
                         ('UNKNOWN','WRITE_OUTCOME_UNCONFIRMED','UNCONFIRMED'))
        self.assertTrue(self.engine.held)
        self.assertEqual((self.native.owned, self.native.undo_names), ({}, []))
        with self.assertRaisesRegex(Fault, 'HOLD_EXECUTOR_HELD'):
            self.tool(client, 'inspect', section='summary', offset=0, limit=1)

    def test_every_api_step_of_every_item_rolls_back(self):
        self.user_history()
        client = self.client()
        for name in ('createTransform','setName','setTranslation','createMesh','assignUVs','addMember'):
            for index in range(4):
                with self.subTest(step=name, item=index):
                    self.scene.api_faults.clear()
                    self.scene.api_faults[name] = index
                    result = self.fails(client, b1.FOUR)
                    self.scene.api_faults.clear()
                    self.rolled_back(*result)
        self.assertEqual(self.tool(client, 'apply', preview=self.preview(client, b1.FOUR))['state'], 'COMPLETED')

    def test_clean_scene_flag_is_restored(self):
        self.assertFalse(self.scene.modified)
        self.scene.api_faults['createMesh'] = 1
        self.rolled_back(*self.fails(self.client()))
        self.assertFalse(self.scene.modified)

    def test_foreign_delta_is_unknown(self):
        client = self.client()
        real = self.native.verify_item

        def moved(item, uid, owner):
            self.scene.one('P032_sphere').attrs['translateY'] = 5.
            return real(item, uid, owner)
        with patch.object(self.native, 'verify_item', moved):
            self.unknown(client, self.fails(client)[2])

    def test_foreign_history_entry_during_the_write_is_unknown(self):
        client = self.client()
        real = self.native.verify_item

        def foreign(item, uid, owner):
            self.cmds.setAttr('P032_sphere.translateX', 0)  # no scene change, one new entry
            return real(item, uid, owner)
        with patch.object(self.native, 'verify_item', foreign):
            self.unknown(client, self.fails(client)[2])
        self.assertEqual(self.scene.undos[-1].name, 'setAttr')
        self.assertNotIn('undo', self.scene.calls)

    def test_redo_lost_by_a_failed_command_is_unknown(self):
        self.user_history()
        self.scene.failure_clears_redo = True
        client = self.client()
        self.scene.api_faults['createMesh'] = 1
        before, _, row = self.fails(client)
        self.assertEqual(self.oracle(), before)
        self.unknown(client, row)

    def test_failed_leave_of_the_shading_group_is_unknown(self):
        client = self.client()
        self.scene.api_faults.update(createMesh=1, removeMember=0)
        self.unknown(client, self.fails(client)[2])

    def test_failed_delete_is_unknown(self):
        client = self.client()
        self.scene.api_faults.update(createMesh=1, deleteDoIt=0)
        self.unknown(client, self.fails(client)[2])

    def test_applied_edit_outside_the_history_is_unknown_and_left_in_place(self):
        client = self.client()
        with patch.object(transaction.Assembly, 'retain', lambda work: False):
            self.unknown(client, self.fails(client)[2])
        self.assertTrue(self.cmds.objExists('Forge_BenchCube'))

    def test_failed_redo_leaves_nothing_behind(self):
        client = self.client()
        self.assertEqual(self.tool(client, 'apply', preview=self.preview(client, b1.FOUR))['state'], 'COMPLETED')
        self.cmds.undo()
        before = self.oracle()
        self.scene.api_faults['addMember'] = 2
        with self.assertRaises(RuntimeError):
            self.cmds.redo()
        self.assertEqual(self.oracle(), before)
        self.scene.api_faults.clear()
        self.cmds.redo()
        self.assertTrue(self.cmds.objExists('Forge_D'))

    def test_refusals_before_the_write_never_reach_the_command(self):
        self.user_history()
        client = self.client()
        queues = self.queues()
        preview = self.preview(client)
        real = self.native.check_assembly

        def revoke(args):
            real(args)
            self.authority.revoke_client(client.principal.client_id)
        self.paused = True
        req = dict(client.context().wire(), client_id=client.principal.client_id, request_id=b1.uid(),
                   registry_version=EDITION, operation='model.apply', arguments=dict(preview=preview), timeout_seconds=20)
        client.wire('submit', req)
        with patch.object(self.native, 'check_assembly', revoke):
            row = self.engine.run_next()
        self.assertEqual((row['state'],row['reason']), ('FAILED','GRANT_NO_LONGER_VALID'))
        self.assertNotIn('forgeB11Assembly', self.scene.calls)
        self.assertEqual(self.queues(), queues)

    def test_full_bounded_undo_queue_is_refused_before_the_write(self):
        self.user_history()
        self.scene.undo_limit = 1
        row = self.tool(self.client(), 'preview', edit=b1.S03)
        self.assertEqual((row['state'],row['reason']), ('FAILED','UNDO_QUEUE_FULL'))

    def test_missing_plugin_is_refused_at_preview(self):
        transaction._plugin = None
        row = self.tool(self.client(), 'preview', edit=b1.S03)
        self.assertEqual((row['state'],row['reason']), ('FAILED','TRANSACTION_PLUGIN'))

    def test_lost_reply_resolves_without_a_second_write(self):
        client = self.client()
        preview, rid = self.preview(client), b1.uid()
        self.lose = ['submit','status']
        self.assertEqual(self.tool(client, 'apply', preview=preview, request_id=rid)['state'], 'UNKNOWN')
        found = self.tool(client, 'status', request_id=rid)
        self.assertEqual(found['state'], 'COMPLETED')
        self.assertEqual(self.tool(client, 'apply', preview=preview, request_id=rid), found)
        self.assertEqual((len(self.scene.undos), self.scene.calls.count('forgeB11Assembly')), (1,1))

    def test_restart_keeps_the_receipt_and_never_replays(self):
        client, rid = self.client(), b1.uid()
        done = self.tool(client, 'apply', preview=self.preview(client), request_id=rid)
        self.journal.close()
        self.journal = self.open_journal()
        self.start_b11()
        self.assertEqual(self.engine.status(rid, client.principal)['result'], done['result'])
        self.assertFalse(self.engine.queue or self.engine.held)
        self.assertEqual(self.scene.calls.count('forgeB11Assembly'), 1)

    def test_grants_and_editions_do_not_mix(self):
        with self.assertRaisesRegex(Fault, 'HOLD_CAPABILITY'):
            self.tool(self.client(OPERATIONS), 'preview', edit=b1.S03)
        with self.assertRaisesRegex(Denied, 'RPC_CONTEXT'):
            self.client(cls=SessionB1).health()
        with self.assertRaises(Denied):
            RegistryB11().validate('model.preview', b1.S03, 'forge-b1/1')

    def test_old_kinds_still_use_the_inherited_write(self):
        client = self.client()
        first = self.tool(client, 'apply', preview=self.preview(client))['result']['objects'][0]['object']
        row = self.tool(client, 'apply', preview=self.preview(client, dict(kind='repair.material', object=first)))
        self.assertEqual((row['state'], row['result']['observed']['groups']), ('COMPLETED',['P032_SG']))

    def test_receipt_digests_and_selection(self):
        client = self.client()
        before = self.oracle()
        row = self.tool(client, 'apply', preview=self.preview(client))
        after = self.oracle()
        self.assertEqual((row['result']['before'],row['result']['after']), (digest(before),digest(after)))
        self.assertEqual(after['selection'], before['selection'])
        self.assertEqual(row['result']['edition'], EDITION)


class Launch(unittest.TestCase):
    STOCK = ("import sys; sys.dont_write_bytecode=True; sys.path.insert(0,'R'); "
             "from maya_toolkit.code_mode.v1.ui import start; start('Q')")

    def test_bootstrap_is_valid_and_trust_is_explicit(self):
        host = Path('D:/x/maya')
        plain, trusted = [native_check.bootstrap(self.STOCK, host, t) for t in (False, True)]
        for code in (plain, trusted):
            compile(code, 'bootstrap', 'exec')
            self.assertTrue(code.endswith("from forge_b11.ui import start; start('Q')"))
            self.assertNotIn('v1.ui', code)
        self.assertNotIn('SafeMode', plain)
        self.assertEqual(trusted.count('SafeModeAllowedlistPaths'), 1)
        with self.assertRaises(ValueError):
            native_check.bootstrap(plain, host, False)

    def test_opt_in_host_imports_and_runtime_stays_b1(self):
        from forge_owner import runtime_digest
        from forge_b11.ui import HostB11
        self.assertEqual(HostB11.__mro__[1].__name__, 'HostB1')
        self.assertEqual(runtime_digest(ROOT), native_check.PIN)

    def test_no_global_undo_switch_in_the_sources(self):
        for name in native_check.SOURCES:
            text = (HERE/name).read_text(encoding='utf8')
            for word in ('flushUndo','stateWithoutFlush','openChunk','state=False'):
                self.assertNotIn(word, text, name)

    def test_geometry_table_matches_the_archived_native_primitives(self):
        for shape, points in (('cube',O.CUBE),('plane',O.PLANE)):
            mesh = transaction.MESHES[shape]
            self.assertEqual([list(p)+[1] for p in mesh['points']], points)
            self.assertEqual(mesh['vertices'], O.WINDING[:len(mesh['vertices'])])


def load_tests(loader, tests, pattern):
    # `b1.Rig` subclasses live in their own module. Run only the classes defined here.
    suite = unittest.TestSuite()
    for case in (Acceptance, StockB1, Write, Launch):
        suite.addTests(loader.loadTestsFromTestCase(case))
    return suite


if __name__ == '__main__':
    unittest.main()
