"""One mesh creation as a self-reversing edit inside one MPxCommand.

Only direct Maya API calls change the scene here. They never enter the Undo queue by themselves, so the plug-in
command is the single possible history entry, and Maya keeps it only if `isUndoable` is true after `doIt`. This is
the B1.1 pattern (benchmarks/forge_b11/transaction.py), applied to one arbitrary mesh instead of unit primitives.
"""
from pathlib import Path

from .geometry import UV_SET, MeshError, digest

COMMAND = 'forgeModelerMesh'
PLUGIN = Path(__file__).resolve().with_name('modeler_mesh_plugin.py')
PLUGIN_NAME = PLUGIN.stem
SHADING_GROUP = 'initialShadingGroup'

POINT_TOL = 1e-4   # cm. Maya stores mesh points as float32.
UV_TOL = 1e-6
NORMAL_TOL = 1e-4

_pending = None


def api():
    import maya.api.OpenMaya as om
    return om


def fail(code, detail=None):
    raise MeshError(code, detail)


def uuid(om, obj):
    return om.MFnDependencyNode(obj).uuid().asString().lower()


def shading_group(om):
    found = om.MSelectionList()
    found.add(SHADING_GROUP)
    return om.MFnSet(found.getDependNode(0))


def read(om, top, shape):
    """Everything the receipt and the checks rely on, read back from Maya as plain Python values."""
    path = om.MDagPath.getAPathTo(shape)
    fn = om.MFnMesh(path)
    counts, connects = fn.getVertices()
    counts, connects = [int(n) for n in counts], [int(k) for k in connects]
    uv_counts, uv_ids = fn.getAssignedUVs(UV_SET)
    u, v = fn.getUVs(UV_SET)
    normals, at = [], 0
    for face, n in enumerate(counts):
        for vertex in connects[at:at+n]:
            q = fn.getFaceVertexNormal(face, vertex, om.MSpace.kObject)
            normals.append([float(q.x), float(q.y), float(q.z)])
        at += n
    _, normal_ids = fn.getNormalIds()
    edges = [[int(k) for k in fn.getEdgeVertices(e)] for e in range(fn.numEdges)]
    top_dag, shape_dag = om.MFnDagNode(top), om.MFnDagNode(shape)
    geometry = dict(
        points=[[float(p.x), float(p.y), float(p.z)] for p in fn.getPoints(om.MSpace.kObject)],
        counts=counts, connects=connects, uv_sets=list(fn.getUVSetNames()), current_uv_set=fn.currentUVSetName(),
        u=[float(x) for x in u], v=[float(x) for x in v],
        uv_counts=[int(n) for n in uv_counts], uv_ids=[int(k) for k in uv_ids], normals=normals,
        normals_locked=all(fn.isNormalLocked(int(i)) for i in set(normal_ids)),
        edges=edges, smooth=[bool(fn.isEdgeSmooth(e)) for e in range(len(edges))])
    rounded = dict(geometry, points=[[round(x, 6) for x in p] for p in geometry['points']],
                   u=[round(x, 7) for x in geometry['u']], v=[round(x, 7) for x in geometry['v']],
                   normals=[[round(x, 6) for x in n] for n in normals])
    return dict(
        geometry=geometry, mesh_sha256=digest(rounded),
        transform=dict(name=om.MFnDependencyNode(top).name(), uuid=uuid(om, top),
                       parents=top_dag.parentCount(), world=top_dag.parent(0).hasFn(om.MFn.kWorld),
                       identity=om.MFnTransform(top).transformation().asMatrix().isEquivalent(om.MMatrix())),
        shape=dict(name=om.MFnDependencyNode(shape).name(), uuid=uuid(om, shape), parents=shape_dag.parentCount(),
                   parent=uuid(om, shape_dag.parent(0))))


def compare(plan, back):
    """The mesh in Maya is the validated payload, within float32 storage. Returns the largest deviations."""
    g, t, s = back['geometry'], back['transform'], back['shape']
    if t['name'] != plan['name'] or s['name'] != plan['shape_name']:
        fail('READBACK_NAME', f"{t['name']}|{s['name']}")
    if not (t['parents'] == 1 and t['world'] and t['identity'] and s['parents'] == 1 and s['parent'] == t['uuid']):
        fail('READBACK_HIERARCHY')
    if g['counts'] != plan['counts'] or g['connects'] != plan['connects']:
        fail('READBACK_TOPOLOGY')
    if len(g['points']) != len(plan['points']):
        fail('READBACK_TOPOLOGY')
    if g['uv_sets'] != [UV_SET] or g['current_uv_set'] != UV_SET:
        fail('READBACK_UV_SET', ','.join(g['uv_sets']))
    if g['uv_counts'] != plan['counts'] or g['uv_ids'] != plan['uv_ids'] or len(g['u']) != len(plan['u']):
        fail('READBACK_UV_ASSIGNMENT')
    point = max(abs(a - b) for p, q in zip(g['points'], plan['points']) for a, b in zip(p, q))
    uv = max(abs(a - b) for a, b in zip(g['u'] + g['v'], plan['u'] + plan['v']))
    normal = max(abs(a - b) for p, q in zip(g['normals'], plan['normals']) for a, b in zip(p, q))
    if len(g['normals']) != len(plan['normals']):
        fail('READBACK_NORMALS')
    if point > POINT_TOL:
        fail('READBACK_POINTS', f'{point:.3g} cm')
    if uv > UV_TOL:
        fail('READBACK_UVS', f'{uv:.3g}')
    if normal > NORMAL_TOL or not g['normals_locked']:
        fail('READBACK_NORMALS', f'{normal:.3g}')
    want = {frozenset((a, b)): soft for a, b, soft in plan['edges']}
    have = {frozenset(e): soft for e, soft in zip(g['edges'], g['smooth'])}
    if len(g['edges']) != len(want) or have != want:
        fail('READBACK_EDGE_SMOOTHING')
    return dict(max_point_error_cm=point, max_uv_error=uv, max_normal_error=normal)


class MeshWork:
    """NEW -> RUNNING -> APPLIED <-> UNDONE. A failed first run ends REVERSED, any unproven step ends BROKEN."""
    def __init__(self, plan, accept):
        self.plan, self.accept = plan, accept
        self.top = self.shape = None
        self.uids = {}
        self.member = self.live = False
        self.removal = None
        self.state, self.retained, self.error, self.result, self.back = 'NEW', False, None, None, None
        self.deviation = None

    def join(self, om):
        shading_group(om).addMember((om.MDagPath.getAPathTo(self.shape), om.MObject.kNullObj))
        self.member = True

    def build(self):
        om, p = api(), self.plan
        self.top = om.MFnTransform().create()
        self.live = True  # from here on a failure must remove the node
        self.uids['transform'] = uuid(om, self.top)
        om.MFnDependencyNode(self.top).setName(p['name'])
        fn = om.MFnMesh()
        self.shape = fn.create([om.MPoint(*q) for q in p['points']], p['counts'], p['connects'],
                               p['u'], p['v'], parent=self.top)
        self.uids['shape'] = uuid(om, self.shape)
        fn.setName(p['shape_name'])
        fn.assignUVs(p['counts'], p['uv_ids'])
        ids = {frozenset(int(k) for k in fn.getEdgeVertices(e)): e for e in range(fn.numEdges)}
        if len(ids) != len(p['edges']) or any(frozenset((a, b)) not in ids for a, b, _ in p['edges']):
            fail('MAYA_EDGES')
        fn.setFaceVertexNormals([om.MVector(*n) for n in p['normals']], p['normal_faces'], p['normal_vertices'],
                                om.MSpace.kObject)
        # Maya splits edges when face-vertex normals are set. Restore only coincident normals.
        fn.setEdgeSmoothings([ids[frozenset((a, b))] for a, b, _ in p['edges']], [s for _, _, s in p['edges']])
        fn.cleanupEdgeSmoothing()
        self.join(om)
        self.back = read(om, self.top, self.shape)
        self.deviation = compare(p, self.back)

    def remove(self):
        """Take the object out. Keep going after an error, then report it."""
        om, errors = api(), []
        if not self.live:
            return
        if self.member:
            try:
                shading_group(om).removeMember((om.MDagPath.getAPathTo(self.shape), om.MObject.kNullObj))
                self.member = False
            except Exception as error:
                errors.append(error)
        try:
            # The modifier owns the deleted nodes, so Redo returns the same nodes with the same UUIDs.
            removal = om.MDagModifier()
            removal.deleteNode(self.top, False)
            removal.doIt()
            self.removal, self.live = removal, False
        except Exception as error:
            errors.append(error)
        if errors:
            raise MeshError('REVERSE_FAILED', repr(errors[0])) from errors[0]

    def restore(self):
        om = api()
        self.removal.undoIt()
        self.live = True
        self.join(om)
        back = read(om, self.top, self.shape)
        if (back['transform']['uuid'], back['shape']['uuid']) != (self.uids['transform'], self.uids['shape']) \
                or back['mesh_sha256'] != self.back['mesh_sha256'] \
                or (back['transform']['name'], back['shape']['name']) != (self.plan['name'], self.plan['shape_name']):
            fail('REDO_IDENTITY')

    # Called by the plug-in command

    def do(self):
        """Never raises: the outcome travels on this object. A rejected result never reaches the history."""
        if self.state != 'NEW':
            return
        self.state = 'RUNNING'
        try:
            self.build()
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
        if self.state != 'APPLIED':
            fail('TRANSACTION_STATE', self.state)
        self.state = 'BROKEN'
        self.remove()
        self.state = 'UNDONE'
        touch()

    def redo(self):
        if self.state != 'UNDONE':
            fail('TRANSACTION_STATE', self.state)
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


def ready(c):
    """The command is registered by this exact plug-in file, loaded by hand before any write."""
    try:
        return bool(c.pluginInfo(PLUGIN_NAME, q=True, loaded=True)
                    and Path(c.pluginInfo(PLUGIN_NAME, q=True, path=True)).resolve() == PLUGIN
                    and callable(getattr(c, COMMAND, None)))
    except RuntimeError:
        return False


def run(c, work):
    """Hand the Python object to the next command instance. A command without one is a no-op outside the history."""
    global _pending
    if _pending is not None:
        fail('BUSY')
    _pending = work
    try:
        getattr(c, COMMAND)()
    finally:
        _pending = None


def take():
    global _pending
    work, _pending = _pending, None
    return work
