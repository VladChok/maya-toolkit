"""One assembly as a self-reversing edit.

Only direct Maya API calls change the scene here. They never enter the Undo queue by themselves, so the plug-in
command is the single possible history entry, and Maya keeps it only if `isUndoable` is true after `doIt`.
"""
from pathlib import Path

from maya_toolkit.code_mode.v1.contract import require

COMMAND = 'forgeB11Assembly'
PLUGIN = Path(__file__).resolve().with_name('forge_b11_plugin.py')

# Vertices, winding and UVs of the native Maya 2026.3 unit primitives, from the archived B1 observations.
_U, _V = .33000001311302185, .6633333563804626
MESHES = {
    'cube': dict(
        points=[(-.5,-.5,.5),(.5,-.5,.5),(-.5,.5,.5),(.5,.5,.5),(-.5,.5,-.5),(.5,.5,-.5),(-.5,-.5,-.5),(.5,-.5,-.5)],
        counts=[4]*6, vertices=[0,1,3,2, 2,3,5,4, 4,5,7,6, 6,7,1,0, 1,7,5,3, 6,0,2,4],
        u=[_U,_V]*5+[1.,1.,0.,0.], v=[0.,0.,.25,.25,.5,.5,.75,.75,1.,1.,0.,.25,0.,.25],
        uv_ids=[0,1,3,2, 2,3,5,4, 4,5,7,6, 6,7,9,8, 1,10,11,3, 12,0,2,13]),
    'plane': dict(
        points=[(-.5,0.,.5),(.5,0.,.5),(-.5,0.,-.5),(.5,0.,-.5)],
        counts=[4], vertices=[0,1,3,2], u=[0.,1.,0.,1.], v=[0.,0.,1.,1.], uv_ids=[0,1,3,2]),
}

_pending = None
_plugin = None


def api():
    import maya.api.OpenMaya as om
    return om


def shape_name(name):
    """Maya's own spelling of an automatic Shape: Box1 -> BoxShape1."""
    stem = name.rstrip('0123456789')
    return stem+'Shape'+name[len(stem):]


class Assembly:
    """NEW -> RUNNING -> APPLIED <-> UNDONE. A failed first run ends REVERSED, any unproven step ends BROKEN."""
    def __init__(self, items, group, accept):
        self.items, self.group, self.accept = items, group, accept
        self.rows = []
        self.state, self.retained, self.error, self.result = 'NEW', False, None, None

    @property
    def uids(self):
        return [row['uid'] for row in self.rows if row['uid']]

    def set_function(self, om):
        found = om.MSelectionList()
        found.add(self.group)
        return om.MFnSet(found.getDependNode(0))

    def join(self, om, row):
        self.set_function(om).addMember((om.MDagPath.getAPathTo(row['shape']), om.MObject.kNullObj))
        row['member'] = True

    def place(self, item):
        om, mesh = api(), MESHES[item['shape']]
        top = om.MFnTransform().create()
        row = dict(top=top, shape=None, uid=None, member=False, live=True, removal=None)
        self.rows.append(row)  # from here on a failure can remove the node
        node = om.MFnDependencyNode(top)
        row['uid'] = node.uuid().asString().lower()
        node.setName(item['name'])
        om.MFnTransform(top).setTranslation(om.MVector(*item['xyz']), om.MSpace.kTransform)
        fn = om.MFnMesh()
        row['shape'] = fn.create([om.MPoint(*p) for p in mesh['points']], mesh['counts'], mesh['vertices'],
                                 mesh['u'], mesh['v'], parent=top)
        fn.setName(shape_name(item['name']))
        fn.assignUVs(mesh['counts'], mesh['uv_ids'])
        edges = list(range(fn.numEdges))
        fn.setEdgeSmoothings(edges, [False]*len(edges))
        fn.cleanupEdgeSmoothing()
        self.join(om, row)

    def remove(self):
        """Take every live object out, newest first. Keep going after an error, then report it."""
        om, errors = api(), []
        for row in reversed(self.rows):
            if not row['live']:
                continue
            try:
                if row['member']:
                    self.set_function(om).removeMember((om.MDagPath.getAPathTo(row['shape']), om.MObject.kNullObj))
                    row['member'] = False
                # The modifier owns the deleted nodes, so Redo returns the same nodes with the same UUIDs.
                row['removal'] = om.MDagModifier()
                row['removal'].deleteNode(row['top'], False)
                row['removal'].doIt()
                row['live'] = False
            except Exception as error:
                errors.append(error)
        if errors:
            raise RuntimeError('FORGE_B11_REVERSE_FAILED') from errors[0]

    def restore(self):
        om = api()
        for row in self.rows:
            row['removal'].undoIt()
            row['live'] = True
            self.join(om, row)
            if om.MFnDependencyNode(row['top']).uuid().asString().lower() != row['uid']:
                raise RuntimeError('FORGE_B11_REDO_IDENTITY')

    # Called by the plug-in command

    def do(self):
        """Never raises. The parent SDK control proved that Redo survives a command that returns normally with a false
        `isUndoable`. Nothing comparable is known about a command that fails, so the outcome travels on this object."""
        if self.state != 'NEW':
            return
        self.state = 'RUNNING'
        try:
            for item in self.items:
                self.place(item)
            # Full verification happens inside doIt: a rejected result must never reach the history.
            self.result = self.accept(self)
            self.state = 'APPLIED'
        except BaseException as error:
            self.error, self.state = error, 'BROKEN'
            try:
                self.remove()
                self.state = 'REVERSED'
            except Exception:
                pass  # BROKEN is the report

    def retain(self):
        self.retained = self.state == 'APPLIED'
        return self.retained

    def undo(self):
        require(self.state == 'APPLIED', 'TRANSACTION_STATE')
        self.state = 'BROKEN'
        self.remove()
        self.state = 'UNDONE'
        touch()

    def redo(self):
        require(self.state == 'UNDONE', 'TRANSACTION_STATE')
        self.state = 'BROKEN'
        try:
            self.restore()
        except BaseException:
            self.remove()
            self.state = 'UNDONE'
            raise
        self.state = 'APPLIED'
        touch()


def touch():
    """Direct API edits are real changes. Make sure Maya offers to save them."""
    import maya.cmds as c
    if not c.file(q=True, modified=True):
        c.file(modified=True)


def load(c):
    """Once, while the host is being set up. Never from a write: loading must not happen next to user history."""
    global _plugin
    names = c.loadPlugin(str(PLUGIN), quiet=True)
    require(type(names) is list and len(names) == 1, 'TRANSACTION_PLUGIN')
    _plugin = names[0]
    require(ready(c), 'TRANSACTION_PLUGIN')


def ready(c):
    try:
        return bool(_plugin and c.pluginInfo(_plugin, q=True, loaded=True)
                    and Path(c.pluginInfo(_plugin, q=True, path=True)).resolve() == PLUGIN)
    except RuntimeError:
        return False


def run(c, work):
    """Hand the Python object to the next command instance. A command without one is a no-op outside the history."""
    global _pending
    require(_pending is None, 'TRANSACTION_BUSY')
    _pending = work
    try:
        getattr(c, COMMAND)()
    finally:
        _pending = None


def take():
    global _pending
    work, _pending = _pending, None
    return work
