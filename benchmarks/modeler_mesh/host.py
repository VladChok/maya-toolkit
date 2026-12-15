"""`create` and `verify`, run on Maya's main thread inside an already admitted disposable host.

Nothing here loads plug-ins, changes plug-in permissions, touches Undo settings or flushes history. Any doubt before the command is
REFUSED with nothing done. A failure inside the command is ROLLED_BACK only when the scene's node set, the shading
group, the modified flag and both history queues are proven unchanged. Anything else is UNKNOWN: the process latches
HOLD and refuses every later `create`, because the outcome may already be in the scene.
"""
import hashlib
import threading

from . import transaction
from .geometry import NAME, SCHEMA, SHAPE, UNITS, UV_SET, MeshError, check

_lock = threading.Lock()
_hold = None  # receipt of an UNKNOWN outcome; there is no reset, use a new host


def sources():
    here = transaction.PLUGIN.parent
    return {name: hashlib.sha256((here / name).read_bytes()).hexdigest()
            for name in ('__init__.py', 'geometry.py', 'host.py', 'transaction.py', 'modeler_mesh_plugin.py')}


def history(c):
    """Everything Maya reports about both queues without changing them. It has no Redo depth."""
    return dict(undo_depth=c.undoInfo(q=True), undo_empty=bool(c.undoInfo(q=True, undoQueueEmpty=True)),
                undo_name=c.undoInfo(q=True, undoName=True),
                redo_empty=bool(c.undoInfo(q=True, redoQueueEmpty=True)), redo_name=c.undoInfo(q=True, redoName=True))


def probe(c):
    # Maya 2026 returns node names for an unqualified ls(uuid=True).
    # Explicit paths are necessary to obtain a real UUID for each dependency node.
    import uuid
    paths=c.ls(long=True) or []
    values=c.ls(*paths,uuid=True) or []
    if not paths or len(values)!=len(paths):
        raise MeshError('NODE_INVENTORY')
    return dict(uuids=sorted(str(uuid.UUID(u)) for u in values),
                members=sorted(c.sets(transaction.SHADING_GROUP, q=True) or []),
                dirty=bool(c.file(q=True, modified=True)), history=history(c))


def hold():
    return _hold


def receipt(status, code, sha, **extra):
    return dict(schema=SCHEMA, status=status, code=code, payload_sha256=sha, command=transaction.COMMAND, **extra)


def refused(code, sha, detail=None):
    return MeshError(code, detail, receipt('REFUSED', code, sha, detail=detail))


def preconditions(c, sha):
    if threading.current_thread() is not threading.main_thread():
        raise refused('NOT_MAIN_THREAD', sha)
    if not transaction.ready(c):
        raise refused('PLUGIN_NOT_READY', sha)
    if not c.undoInfo(q=True, state=True):
        raise refused('UNDO_DISABLED', sha)
    # In a full bounded queue the depth cannot grow, so a registration could not be proven afterwards.
    if not (c.undoInfo(q=True, infinity=True) or c.undoInfo(q=True) < c.undoInfo(q=True, length=True)):
        raise refused('UNDO_QUEUE_FULL', sha)
    if c.currentUnit(q=True, linear=True) != UNITS:
        raise refused('UNITS_NOT_CM', sha, c.currentUnit(q=True, linear=True))
    if c.upAxis(q=True, axis=True) != 'y':
        raise refused('UP_AXIS_NOT_Y', sha)
    if c.ls(NAME, SHAPE, recursive=True):
        raise refused('NAME_TAKEN', sha)
    if not c.objExists(transaction.SHADING_GROUP) or c.nodeType(transaction.SHADING_GROUP) != 'shadingEngine':
        raise refused('SHADING_GROUP_MISSING', sha)


def create(payload, *, expected_sha256=None):
    """Create Forge_FlameCrest as one Undo entry. Returns an APPLIED receipt or raises MeshError with `.receipt`.

    `expected_sha256`, if given, binds the call to a payload digest the caller previewed (validate()['payload_sha256'])."""
    global _hold
    if not _lock.acquire(blocking=False):
        raise MeshError('BUSY', None, receipt('REFUSED', 'BUSY', None))
    try:
        if _hold is not None:
            raise MeshError('HOLD_UNKNOWN_OUTCOME', None, receipt('REFUSED', 'HOLD_UNKNOWN_OUTCOME', None,
                                                                   hold=_hold))
        try:
            report, plan = check(payload)
        except MeshError as error:
            error.receipt = receipt('REFUSED', error.code, None, detail=error.detail)
            raise
        sha = report['payload_sha256']
        if expected_sha256 is not None and expected_sha256 != sha:
            raise refused('PAYLOAD_MISMATCH', sha)
        import maya.cmds as c
        preconditions(c, sha)
        before = probe(c)
        result = apply(c, plan, report, before)
        return result
    finally:
        _lock.release()


def apply(c, plan, report, before):
    global _hold
    sha = plan['payload_sha256']

    def accept(work):
        """Runs inside doIt after the read-back check. Any exception reverses the edit before Maya records it."""
        transaction.touch()
        after = probe(c)
        new = {work.uids['transform'], work.uids['shape']}
        if set(after['uuids']) != set(before['uuids']) | new or len(after['uuids']) != len(before['uuids']) + 2:
            raise MeshError('SCENE_DELTA')
        if after['members'] != sorted(before['members'] + [plan['shape_name']]):
            raise MeshError('SHADING_DELTA')
        if after['history'] != before['history']:
            raise MeshError('HISTORY_CHANGED')
        return after

    work = transaction.MeshWork(plan, accept)
    try:
        transaction.run(c, work)
        if work.error:
            raise work.error
        now = history(c)
        # A scene change Maya cannot undo is not a success, and it is not safe to reverse behind its back.
        if not (work.state == 'APPLIED' and work.retained and now['undo_depth'] == before['history']['undo_depth'] + 1
                and now['redo_empty']):
            raise MeshError('UNDO_NOT_REGISTERED')
    except BaseException as error:  # an interrupt inside doIt is reported the same way
        code = getattr(error, 'code', type(error).__name__)
        proof = rolled_back(c, work, before)
        if proof is True:
            raise MeshError('EDIT_REJECTED_ROLLED_BACK', code,
                            receipt('ROLLED_BACK', 'EDIT_REJECTED_ROLLED_BACK', sha, cause=code,
                                    history=history(c))) from error
        _hold = receipt('UNKNOWN', 'ROLLBACK_UNCONFIRMED', sha, cause=code, state=work.state, uuids=work.uids,
                        doubt=proof)
        raise MeshError('ROLLBACK_UNCONFIRMED', code, _hold) from error
    back = work.back
    return receipt(
        'APPLIED', 'OK', sha, sources_sha256=sources(),
        object=dict(transform=back['transform']['name'], shape=back['shape']['name'],
                    transform_uuid=work.uids['transform'], shape_uuid=work.uids['shape'], parent='world',
                    shading_group=transaction.SHADING_GROUP, uv_set=UV_SET, units=UNITS, up_axis='y',
                    normals_locked=True),
        mesh=dict(report['counts'], mesh_sha256=back['mesh_sha256'], bbox=report['bbox'],
                  volume_cm3=report['volume_cm3'], area_cm2=report['area_cm2'], uv_coverage=report['uv_coverage'],
                  soft_edges=report['soft_edges'], hard_edges=report['hard_edges'], **work.deviation),
        history=dict(undo_depth_before=before['history']['undo_depth'], undo_depth_after=now['undo_depth'],
                     undo_name=now['undo_name'], redo_was_empty=before['history']['redo_empty']),
        scene=dict(nodes_before=len(before['uuids']), nodes_after=len(work.result['uuids']),
                   modified_before=before['dirty']))


def rolled_back(c, work, before):
    """True only with proof of the original node set, shading group, modified flag and both queues."""
    try:
        if work.state not in ('NEW', 'REVERSED'):
            return f'state {work.state}'
        if bool(c.file(q=True, modified=True)) != before['dirty']:
            c.file(modified=before['dirty'])
        now = probe(c)
        for key in ('uuids', 'members', 'dirty', 'history'):
            if now[key] != before[key]:
                return f'{key} changed'
        return True
    except Exception as error:
        return f'probe failed: {error!r}'


def verify(receipt_):
    """Re-read the object named by an APPLIED receipt, e.g. after the user's Undo and Redo. Read-only."""
    import maya.cmds as c
    om = transaction.api()
    if threading.current_thread() is not threading.main_thread():
        raise MeshError('NOT_MAIN_THREAD')
    o = receipt_['object']
    names = [c.ls(o[key], long=True) or [] for key in ('transform_uuid', 'shape_uuid')]
    if not all(len(n) == 1 for n in names):
        return dict(live=False, matches=False, found=[len(n) for n in names])
    nodes = []
    for (name,) in names:
        found = om.MSelectionList()
        found.add(name)
        nodes.append(found.getDependNode(0))
    back = transaction.read(om, *nodes)
    same = dict(
        uuids=(back['transform']['uuid'], back['shape']['uuid']) == (o['transform_uuid'], o['shape_uuid']),
        names=(back['transform']['name'], back['shape']['name']) == (o['transform'], o['shape']),
        mesh=back['mesh_sha256'] == receipt_['mesh']['mesh_sha256'],
        member=back['shape']['name'] in (c.sets(transaction.SHADING_GROUP, q=True) or []))
    return dict(live=True, matches=all(same.values()), checks=same, mesh_sha256=back['mesh_sha256'])
