"""The B1.1 acceptance scenario. The same code drives the disposable Maya and the offline imitation."""
from uuid import uuid4

from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p032b.changes import first_changes

PLAN = dict(kind='assembly.create', items=[dict(shape='cube', name='Forge_BenchCube', xyz=[2,0,0]),
                                           dict(shape='plane', name='Forge_BenchPlane', xyz=[-2,0,1])])
EXPECTED = {'Forge_BenchCube':6, 'Forge_BenchPlane':1}
ROLLED_BACK = ('FAILED','EDIT_REJECTED_ROLLED_BACK','PASS')


class Hold(RuntimeError):
    pass


def scene(observed):
    return {k:v for k,v in observed['full'].items() if k != 'modified'}


def run(qa, client, primitive, checks, notes):
    """Fill `checks` in order and stop at the first failure. `qa(name, value)` returns an observation."""
    def check(name, passed, **detail):
        checks[name] = bool(passed)
        if not passed:
            notes[name] = detail
            raise Hold(name)

    def same(name, left, right, *, dirty=True):
        a, b = (left['full'], right['full']) if dirty else (scene(left), scene(right))
        check(name+'_scene', a == b, changes=first_changes(a, b))
        check(name+'_history', left['history'] == right['history'], before=left['history'], after=right['history'])

    def preview(edit=PLAN):
        return client.action('model.preview', edit, str(uuid4()))

    def apply(preview_id, rid=None):
        rid = rid or str(uuid4())
        return rid, client.action('model.apply', dict(preview=preview_id), rid)

    user = qa('seed')
    notes['history_user'] = user['history']
    check('user_queues_not_empty', not user['history']['undo_empty'] and not user['history']['redo_empty'])
    sphere = user['full']['attributes']['|P032_sphere']
    check('user_edits_are_separate_entries', [sphere['translate'+a][0] for a in 'XYZ'] == [1,0,0])

    # Failures: after the first object, then after all objects when verification rejects the result.
    for number, fault in enumerate(('second','verify'), 1):
        ready = preview()
        check(fault+'_preview', ready['state'] == 'COMPLETED', reason=ready['reason'])
        qa('fault', fault)
        rid, row = apply(ready['request_id'])
        after = qa('fault')
        check(fault+'_fault_fired', after['fired'] == number, fired=after['fired'])
        check(fault+'_rolled_back', (row['state'],row['reason'],row['preservation']) == ROLLED_BACK,
              state=row['state'], reason=row['reason'], changes=first_changes(user['full'], after['full']),
              history=after['history'])
        same(fault+'_failed', user, after)
        check(fault+'_replay_receipt', apply(ready['request_id'], rid)[1] == row)
        again = qa('observe')
        check(fault+'_replay_not_run', again['fired'] == number)
        same(fault+'_replay', user, again)

    same('no_op_command', user, qa('bare'))

    # The user's own two Redo steps still work after all of the above.
    for axis, value in (('Y',2), ('Z',3)):
        step = qa('redo')
        got = step['full']['attributes']['|P032_sphere']['translate'+axis][0]
        check('user_redo_'+axis, got == value, got=got)
    qa('undo')
    same('user_redo_round_trip', user, qa('undo'))

    # Success is one ordinary history entry. Like any new Maya edit it ends the user's Redo.
    ready = preview()
    check('success_preview', ready['state'] == 'COMPLETED', reason=ready['reason'])
    rid, row = apply(ready['request_id'])
    done = qa('observe')
    notes['history_done'] = done['history']
    check('success_completed', row['state'] == 'COMPLETED' and row['result']['verified'] is True
          and row['preservation'] == 'SCOPED_DELTA', state=row['state'], reason=row['reason'],
          changes=first_changes(user['full'], done['full']), history=done['history'])
    check('success_one_undo', done['history']['undo_depth'] == user['history']['undo_depth']+1
          and done['history']['undo_name'] == row['result']['undo_chunk'] and done['history']['redo_empty'],
          history=done['history'])
    added = sorted(n[0] for n in done['full']['nodes'] if n not in user['full']['nodes'])
    check('success_nodes', added == sorted(p for n in EXPECTED for p in ('|'+n, f'|{n}|{n}Shape')), added=added)
    for name, faces in EXPECTED.items():
        mesh = done['full']['meshes'][f'|{name}|{name}Shape']
        check('success_native_shape_'+name, primitive(done['full'], name, faces))
        check('success_hard_normals_'+name, len(mesh['normals']) == 4*faces)

    # No second mutation: same ID, used preview under a new ID, occupied names.
    check('success_replay_receipt', apply(ready['request_id'], rid)[1] == row)
    try:
        refused = apply(ready['request_id'])[1]['state'] == 'FAILED'
    except (Fault, Denied) as error:
        refused = True
        notes['used_preview'] = str(error)
    check('used_preview_refused', refused)
    taken = preview()
    check('occupied_names_refused', (taken['state'],taken['reason']) == ('FAILED','NAME_IN_USE'), reason=taken['reason'])
    same('no_second_mutation', done, qa('observe'))

    for cycle in ('first','second'):
        undone = qa('undo')
        same_queue = all(undone['history'][k] == user['history'][k] for k in ('undo_depth','undo_empty','undo_name'))
        check(cycle+'_undo_scene', scene(undone) == scene(user), changes=first_changes(scene(user), scene(undone)))
        check(cycle+'_undo_history', same_queue and undone['history']['redo_name'] == done['history']['undo_name'],
              history=undone['history'])
        redone = qa('redo')
        # Full equality includes the UUIDs, so receipts still point at the same objects.
        same(cycle+'_redo', done, redone, dirty=False)

    valid = client.action('object.validate', dict(object=row['result']['objects'][0]['object']), str(uuid4()))
    check('receipt_object_valid_after_redo', valid['state'] == 'COMPLETED', reason=valid['reason'])
    qa('release')
