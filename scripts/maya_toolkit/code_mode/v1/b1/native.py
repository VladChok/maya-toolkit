"""B1 native reads and the assembly write. All other edits run the unchanged B0 implementation."""
from collections import Counter
import itertools
import re

from ...p031.reconciliation import digest
from ...p031.registry import Denied
from ..contract import require
from ..native import NativeFixture
from . import EDITION
from .contract import ASSEMBLY, is_assembly, normalized, plan_digest, reserved_names

OBJECT_LIMIT = 16
SOURCE = 'maya.referenceQuery'
MAX_REFERENCE_NAMES = 16
# The only snapshot sections an assembly may touch. Everything else must compare equal.
DELTA_KEYS = {'nodes','meshes','attributes','connections','set_members','modified'}
H = .5
CUBE = set(itertools.product((-H,H), repeat=3))
PLANE = {(x,0.,z) for x in (-H,H) for z in (-H,H)}
SHAPES = {
    'cube': dict(points=CUBE, edges=12, faces={frozenset(p for p in CUBE if p[axis]==side)
                                              for axis in range(3) for side in (-H,H)}),
    'plane': dict(points=PLANE, edges=4, faces={frozenset(PLANE)}),
}


def leaf(path):
    return path.rsplit('|',1)[-1]


def query_flag(query, *args, **flags):
    """Return (bool, None) or (None, reason). Only Maya's own answer counts, never a name or a namespace."""
    try:
        value = query(*args, **flags)
    except Exception:
        return None, 'REFERENCE_QUERY_FAILED'
    if type(value) not in (bool,int) or value not in (0,1):
        return None, 'REFERENCE_QUERY_UNEXPECTED'
    return bool(value), None


def check_geometry(shape, mesh):
    expected = SHAPES[shape]
    points = []
    for raw in mesh['points']:
        point = tuple(round(v*2)/2+0.0 for v in raw[:3])
        require(all(abs(a-b) <= 1e-6 for a,b in zip(raw,point)), 'ASSEMBLY_GEOMETRY')
        points.append(point)
    counts, indices = mesh['topology']
    require(len(points) == len(expected['points']) and set(points) == expected['points']
            and len(counts) == len(expected['faces']) and all(n == 4 for n in counts)
            and len(indices) == 4*len(counts), 'ASSEMBLY_GEOMETRY')
    faces = {frozenset(points[v] for v in indices[i:i+4]) for i in range(0,len(indices),4)}
    require(faces == expected['faces'], 'ASSEMBLY_GEOMETRY')


def check_delta(before, after, items, default_group):
    """Prove the whole snapshot delta. `items` holds shape, xyz, uid and the observed transform and Shape paths."""
    require(set(before) == set(after), 'SNAPSHOT_SCHEMA')
    for key in set(before)-DELTA_KEYS:
        require(before[key] == after[key], 'PROTECTED_SCENE_DELTA')
    require(after['modified'] is True, 'DIRTY_STATE')

    old = {row[0]:row for row in before['nodes']}
    new = {row[0]:row for row in after['nodes']}
    require(len(old) == len(before['nodes']) and len(new) == len(after['nodes'])
            and all(new.get(path) == row for path,row in old.items()), 'EXISTING_NODE_DELTA')
    transforms = {i['path'] for i in items}
    shapes = {i['shape_path'] for i in items}
    created = transforms | shapes
    require(len(transforms) == len(shapes) == len(items) and set(new)-set(old) == created, 'UNEXPECTED_DG_DELTA')
    # Two references to one file may legitimately share old UUIDs. The created ones must be fresh and distinct.
    fresh = [u.lower() for path in created for u in new[path][2]]
    require(len(fresh) == len(set(fresh)) == 2*len(items)
            and not set(fresh) & {u.lower() for row in old.values() for u in row[2]}, 'NODE_UUID_DELTA')
    for i in items:
        require(new[i['path']][1] == 'transform' and [u.lower() for u in new[i['path']][2]] == [i['uid']]
                and new[i['shape_path']][1] == 'mesh', 'UNEXPECTED_DG_DELTA')

    for key, paths in (('meshes',shapes), ('attributes',created)):
        require(set(after[key])-set(before[key]) == paths
                and all(n in after[key] and after[key][n] == v for n,v in before[key].items()),
                'EXISTING_'+key.upper()+'_DELTA')
    for i in items:
        check_geometry(i['shape'], after['meshes'][i['shape_path']])
        attrs = after['attributes'][i['path']]
        expected = dict(zip(('translateX','translateY','translateZ'), i['xyz']), visibility=True)
        expected.update({'rotate'+a:0 for a in 'XYZ'})
        expected.update({'scale'+a:1 for a in 'XYZ'})
        require(all(attrs.get(k) == [v,False] for k,v in expected.items()), 'ASSEMBLY_TRANSFORM')

    # Each Shape may hold exactly one link, to a fresh membership slot of the default shading group.
    links, slots = Counter(), set()
    require(set(before['connections']) <= set(after['connections'])
            and set(after['connections'])-set(before['connections']) == created, 'CONNECTION_DELTA')
    for i in items:
        ends = after['connections'][i['shape_path']]
        plug = leaf(i['shape_path'])+'.instObjGroups'
        slot = [e for e in ends if re.fullmatch(re.escape(default_group)+r'\.dagSetMembers\[\d+\]', e)]
        require(after['connections'][i['path']] == [] and len(ends) == 2 and plug in ends
                and len(slot) == 1 and slot[0] not in slots, 'CONNECTION_DELTA')
        slots.add(slot[0])
        links.update(ends)
    for node, ends in before['connections'].items():
        if node == default_group:
            require(not slots & set(ends) and Counter(after['connections'][node]) == Counter(ends)+links,
                    'CONNECTION_DELTA')
        else:
            require(after['connections'][node] == ends, 'CONNECTION_DELTA')
    require(set(before['set_members']) == set(after['set_members']), 'SET_MEMBER_DELTA')
    for group, members in before['set_members'].items():
        extra = Counter(leaf(p) for p in shapes) if group == default_group else Counter()
        require(Counter(after['set_members'][group]) == Counter(members)+extra, 'SET_MEMBER_DELTA')


class NativeB1(NativeFixture):
    # Reference provenance

    def inspect(self, args):
        page = super().inspect(args)
        if args['section'] != 'hierarchy':
            return page
        c = self.commands()
        rows = []
        for row in page['rows']:
            # Transform and Shape rows are asked separately. Neither inherits an answer from its parent.
            value, reason = query_flag(c.referenceQuery, row['path'], isNodeReferenced=True)
            # `status` feeds the Plan coverage ledger, so an unknown survives filters and projections.
            rows.append(dict(row, isReferenced=value, source=SOURCE, status='UNKNOWN' if reason else 'OK',
                             reason=reason))
        return dict(page, rows=rows, provenance=dict(version=EDITION, source=SOURCE,
                                                    references=self.reference_scope(c)))

    @staticmethod
    def reference_scope(c):
        """Nodes of an unloaded reference are absent from the DAG. Report that gap without any file path."""
        found = [n for n in sorted(c.ls(type='reference') or []) if n.rsplit(':',1)[-1] != 'sharedReferenceNode']
        states = {n:query_flag(c.referenceQuery, n, isLoaded=True)[0] for n in found}
        unloaded = [n for n,v in states.items() if v is False]
        unknown = [n for n,v in states.items() if v is None]
        return dict(total=len(found), unloaded_count=len(unloaded), unloaded=unloaded[:MAX_REFERENCE_NAMES],
                    unknown_count=len(unknown), unknown=unknown[:MAX_REFERENCE_NAMES],
                    complete=not unloaded and not unknown)

    # Assembly

    def before_write(self, rid, fingerprint):
        """Replaced by the executor. An unbound native fixture cannot write an assembly."""
        raise Denied('WRITE_GUARD_REQUIRED')

    def read(self, operation, args, owner):
        if operation == 'model.preview' and is_assembly(args):
            self.check_assembly(args)
            return dict(edit=args, previous=None, dry_run=True, edition=EDITION, plan=normalized(args),
                        plan_sha256=plan_digest(args), creates=len(args['items']),
                        remaining_after=OBJECT_LIMIT-len(self.owned)-len(args['items']))
        return super().read(operation, args, owner)

    def check_assembly(self, args):
        """Every precondition of the whole plan. Reads only."""
        c = self.commands()
        require(c.undoInfo(q=True,state=True), 'UNDO_REQUIRED')
        require(c.currentUnit(q=True,linear=True) == 'cm', 'LINEAR_UNIT_UNSUPPORTED')
        require(c.namespaceInfo(currentNamespace=True) == ':', 'ROOT_NAMESPACE_REQUIRED')
        require(c.objExists(self.groups['default']), 'MATERIAL_MISSING')
        require(len(self.owned)+len(args['items']) <= OBJECT_LIMIT, 'CREATED_OBJECT_LIMIT')
        for item in args['items']:
            require(not any(c.objExists(n) for n in sorted(reserved_names(item['name']))), 'NAME_IN_USE')

    def create_item(self, c, item, owner, created):
        size = dict(width=1,height=1,subdivisionsX=1,subdivisionsY=1,constructionHistory=False)
        if item['shape'] == 'cube':
            node = c.polyCube(name=item['name'],depth=1,subdivisionsZ=1,**size)[0]
        else:
            node = c.polyPlane(name=item['name'],**size)[0]
        uid, = c.ls(node, uuid=True)
        uid = uid.lower()
        created.append(uid)
        self.owned[uid] = owner
        path, _ = self.target(uid, owner)
        c.setAttr(path+'.translate',*item['xyz'],type='double3')

    def verify_item(self, item, uid, owner):
        value = self.validate(uid, owner)
        path, shape = self.target(uid, owner)
        expected = SHAPES[item['shape']]
        require(leaf(path) == value['name'] == item['name']
                and leaf(shape) in reserved_names(item['name'])-{item['name']}, 'ASSEMBLY_NAME')
        require(value['xyz'] == item['xyz'], 'ASSEMBLY_TRANSFORM')
        require((value['faces'],value['vertices'],value['edges']) ==
                (len(expected['faces']),len(expected['points']),expected['edges'])
                and value['uv_sets'] == ['map1'] and not {'INVALID_UV','INVALID_TOPOLOGY'} & set(value['findings']),
                'ASSEMBLY_GEOMETRY')
        require(value['groups'] == [self.groups['default']] and value['assigned_faces'] == value['faces'],
                'ASSEMBLY_MATERIAL')
        return dict(shape=item['shape'], xyz=item['xyz'], uid=uid, path=path, shape_path=shape, observed=value)

    def apply(self, args, rid, owner):
        if not is_assembly(args):
            return super().apply(args, rid, owner)
        c = self.commands()
        self.check_assembly(args)
        plan = normalized(args)
        before = self.snapshot()
        start = digest(before)
        # Last gate: the live grant, the request state and the exact scene this plan was previewed on.
        self.before_write(rid, start)
        selected = c.ls(sl=True, long=True) or []
        dirty = bool(c.file(q=True,modified=True))
        chunk = 'ForgeB1_'+rid
        require(c.undoInfo(q=True,undoName=True) != chunk, 'UNDO_CHUNK_IN_USE')
        created = []
        try:
            c.undoInfo(openChunk=True, chunkName=chunk)
            try:
                for item in plan['items']:
                    self.create_item(c, item, owner, created)
                if selected:
                    c.select(selected, replace=True, noExpand=True)
                else:
                    c.select(clear=True)
            finally:
                c.undoInfo(closeChunk=True)
            items = [self.verify_item(item,uid,owner) for item,uid in zip(plan['items'],created,strict=True)]
            after = self.snapshot()
            check_delta(before, after, items, self.groups['default'])
            require(c.undoInfo(q=True,undoName=True) == chunk, 'UNDO_TOP_CHANGED')
            result = dict(verified=True, edition=EDITION, kind=ASSEMBLY, plan_sha256=plan_digest(args),
                          created=len(items), undo_chunk=chunk,
                          objects=[dict(object=i['uid'],shape=i['shape'],observed=i['observed']) for i in items],
                          before=start, after=digest(after))
        except Exception as error:
            restored = self.rollback(c, chunk, start, dirty, created)
            raise Denied('EDIT_REJECTED_ROLLED_BACK' if restored else 'ROLLBACK_UNCONFIRMED') from error
        self.undo_names.append(chunk)
        return result

    def rollback(self, c, chunk, start, dirty, created):
        """Undo only a chunk proven to be ours, then prove the full original state. Any doubt returns False."""
        try:
            if c.undoInfo(q=True,undoName=True) == chunk:
                c.undo()
                if bool(c.file(q=True,modified=True)) != dirty:
                    c.file(modified=dirty)
            return (c.undoInfo(q=True,undoName=True) != chunk and not any(c.ls(uid.upper()) for uid in created)
                    and digest(self.snapshot()) == start)
        except Exception:
            return False
        finally:
            for uid in created:
                self.owned.pop(uid, None)
