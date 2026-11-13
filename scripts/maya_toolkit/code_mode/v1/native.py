"""Fixed Maya commands for one operator-selected fixture. Only self-created mesh UUIDs can be edited."""
import math
from pathlib import Path
import threading

from ..p031.reconciliation import digest
from ..p031.registry import Denied
from .contract import SECTIONS, require


class NativeFixture:
    def __init__(self, scene, root, reader, snapshot):
        self.scene, self.root = Path(scene).resolve(), Path(root).resolve()
        require(self.scene == self.root / 'fixture-main.ma' and self.scene.is_file(), 'FIXTURE_REQUIRED')
        self.reader, self.snapshot = reader, snapshot
        self.owned = {}
        self.groups = {'default':'initialShadingGroup', 'fixture':'P032_SG'}
        self.undo_names = []

    def commands(self):
        require(threading.current_thread() is threading.main_thread(), 'MAIN_THREAD_REQUIRED')
        import maya.cmds as c
        require(c.about(apiVersion=True) == 20260300 and not c.about(batch=True)
                and Path(c.internalVar(userAppDir=True)).resolve() == self.root / 'profile'
                and Path(c.file(query=True, sceneName=True)).resolve() == self.scene, 'WRONG_FIXTURE')
        return c

    def target(self, uid, owner):
        c = self.commands()
        require(self.owned.get(uid) == owner, 'OBJECT_OUTSIDE_GRANT')
        matches = c.ls(uid.upper(), long=True) or []
        require(len(matches) == 1 and c.nodeType(matches[0]) == 'transform'
                and len(matches[0].split('|')) == 2 and not c.referenceQuery(matches[0], isNodeReferenced=True),
                'TARGET_CHANGED')
        shapes = c.listRelatives(matches[0], shapes=True, fullPath=True) or []
        require(len(shapes) == 1 and c.nodeType(shapes[0]) == 'mesh'
                and len(c.listRelatives(shapes[0],allParents=True,fullPath=True) or []) == 1, 'TARGET_CHANGED')
        return matches[0], shapes[0]

    def mesh(self, shape):
        import maya.api.OpenMaya as om
        sel = om.MSelectionList()
        sel.add(shape)
        dag = sel.getDagPath(0)
        return dag, om.MFnMesh(dag)

    def validate(self, uid, owner):
        c = self.commands()
        obj, shape = self.target(uid, owner)
        dag, fn = self.mesh(shape)
        require(fn.numPolygons <= 32 and fn.numVertices <= 64 and fn.numUVs('map1') <= 128, 'OWNED_MESH_LIMIT')
        groups, ids = fn.getConnectedShaders(dag.instanceNumber())
        import maya.api.OpenMaya as om
        names = [om.MFnDependencyNode(g).name() for g in groups]
        assigned = [names[i] if 0 <= i < len(names) else None for i in ids]
        coords = [list(values) for values in fn.getUVs('map1')]
        counts, indices = fn.getAssignedUVs('map1')
        topology, connectivity = fn.getVertices()
        invalid_uv = sum(a != b for a,b in zip(counts, topology))
        findings = []
        if invalid_uv or not all(math.isfinite(x) for axis in coords for x in axis):
            findings.append('INVALID_UV')
        if len(assigned) != fn.numPolygons or any(group != self.groups['fixture'] for group in assigned):
            findings.append('FIXTURE_MATERIAL_REQUIRED')
        if fn.numPolygons < 1 or fn.numVertices < 3 or any(n < 3 for n in topology):
            findings.append('INVALID_TOPOLOGY')
        return dict(object=uid, name=obj.rsplit('|',1)[-1], xyz=list(c.xform(obj,q=True,objectSpace=True,translation=True)),
                    faces=fn.numPolygons, vertices=fn.numVertices, edges=fn.numEdges,
                    connectivity=digest([list(topology),list(connectivity)]),
                    uv_sets=list(fn.getUVSetNames()), uv_count=len(coords[0]), shells=int(fn.getUvShellsIds('map1')[0]),
                    uv_bounds=[[min(axis),max(axis)] for axis in coords] if all(coords) else [],
                    uv_assignment=digest([list(counts),list(indices)]), groups=sorted({g for g in assigned if g}),
                    assigned_faces=sum(g is not None for g in assigned),
                    findings=findings, unchecked=['uv_overlap','self_intersection'])

    def section(self, section):
        c = self.commands()
        if section == 'hierarchy':
            return self.reader('scene.nodes', {})
        if section == 'transforms':
            objects = sorted(c.ls(type='transform', long=True) or [])
            require(len(objects) <= 256, 'OBJECT_LIMIT')
            return [dict(path=p, xyz=c.xform(p,q=True,objectSpace=True,translation=True),
                         rotate=c.xform(p,q=True,objectSpace=True,rotation=True),
                         scale=c.xform(p,q=True,relative=True,scale=True)) for p in objects]
        if section == 'selection':
            return c.ls(selection=True, long=True) or []
        if section in ('geometry','topology'):
            rows = []
            for row in self.reader('scene.topology', {}):
                dag, fn = self.mesh(row['path'])
                counts, _ = fn.getVertices()
                hist = {}
                for n in counts:
                    hist[n] = hist.get(n, 0) + 1
                rows.append(dict(path=row['path'], faces=fn.numPolygons, vertices=fn.numVertices, edges=fn.numEdges,
                                 **({'face_sides':hist, 'normals':fn.numNormals} if section == 'topology' else {})))
            return rows
        if section == 'uv':
            return self.reader('uv.metrics', {})
        if section == 'materials':
            rows = self.reader('material.assignments', {})
            for row in rows:
                coverage = {}
                for lo,hi,group in row.pop('face_ranges'):
                    name = row['groups'][group]['group'] if group >= 0 else 'UNASSIGNED'
                    coverage[name] = coverage.get(name,0) + hi-lo+1
                row['faces_per_group'] = coverage
            return rows
        if section == 'textures':
            return self.reader('texture.status', {})
        return [dict(api=c.about(apiVersion=True), units=c.currentUnit(q=True,linear=True),
                     undo_enabled=bool(c.undoInfo(q=True,state=True)), scope='DISPOSABLE_SCENE')]

    def inspect(self, args):
        key = args['section']
        if key == 'summary':
            sections = {k:self.section(k) for k in SECTIONS}
            return dict(counts={k:len(v) for k,v in sections.items()},
                        polygons=sum(r['faces'] for r in sections['geometry']),
                        vertices=sum(r['vertices'] for r in sections['geometry']),
                        unmapped_faces=sum(r['unmapped_faces'] for r in sections['uv']),
                        nonfinite_uvs=sum(r['nonfinite_uvs'] for r in sections['uv']),
                        unassigned_faces=sum(r['unassigned_faces'] for r in sections['materials']),
                        texture_status={s:sum(r['status']==s for r in sections['textures'])
                                        for s in ('PRESENT','MISSING','UNRESOLVED')},
                        unchecked=['uv_overlap','self_intersection'], details=list(SECTIONS))
        values = self.section(key)
        require(len(values) <= 4096, 'RESULT_LIMIT')
        offset, limit = args['offset'], args['limit']
        return dict(section=key, total=len(values), offset=offset, rows=values[offset:offset+limit],
                    next_offset=offset+limit if offset+limit < len(values) else None)

    def read(self, operation, args, owner):
        c = self.commands()
        if operation == 'scene.inspect':
            return self.inspect(args)
        if operation == 'object.validate':
            return self.validate(args['object'], owner)
        require(operation == 'model.preview' and c.undoInfo(q=True,state=True), 'UNDO_REQUIRED')
        kind = args['kind']
        previous = None
        if kind == 'primitive.create':
            require(len(self.owned) < 16, 'CREATED_OBJECT_LIMIT')
        else:
            previous = self.validate(args['object'], owner)
        if 'name' in args:
            require(not c.objExists(args['name']) and not c.objExists(args['name']+'Shape'), 'NAME_IN_USE')
        if kind in ('repair.material','material.assign'):
            require(c.objExists(self.groups[args.get('group','fixture')]), 'MATERIAL_MISSING')
        if kind == 'repair.material':
            require('FIXTURE_MATERIAL_REQUIRED' in previous['findings'], 'REPAIR_INAPPLICABLE')
        if kind == 'uv.translate':
            require(previous['uv_count'] > 0, 'UV_MISSING')
        return dict(edit=args, previous=previous, dry_run=True)

    def apply(self, args, rid, owner):
        c = self.commands()
        preview = self.read('model.preview',args,owner)
        previous = preview['previous']
        before = self.snapshot()
        selected = c.ls(sl=True, long=True) or []
        dirty = bool(c.file(q=True,modified=True))
        # Never undo a previous user's chunk if a command fails before it writes.
        chunk = 'ForgeV1_' + rid
        uid, kind = args.get('object'), args['kind']
        c.undoInfo(openChunk=True, chunkName=chunk)
        try:
            try:
                if kind == 'primitive.create':
                    factory = c.polyCube if args['shape'] == 'cube' else c.polyPlane
                    flags = {} if args['shape'] == 'cube' else dict(subdivisionsX=1,subdivisionsY=1)
                    created = factory(name=args['name'],constructionHistory=False,**flags)[0]
                    uid = c.ls(created, uuid=True)[0].lower()
                    self.owned[uid] = owner
                    if selected:
                        c.select(selected,replace=True)
                    else:
                        c.select(clear=True)
                else:
                    obj, shape = self.target(uid, owner)
                    if kind == 'transform.set':
                        c.setAttr(obj+'.translate',*args['xyz'],type='double3')
                    elif kind == 'object.rename':
                        c.rename(obj, args['name'])
                    elif kind in ('repair.material','material.assign'):
                        c.sets(shape,edit=True,forceElement=self.groups[args.get('group','fixture')])
                    elif kind == 'uv.translate':
                        c.polyEditUV(shape+'.map[*]', relative=True, uValue=args['duv'][0], vValue=args['duv'][1],
                                     uvSetName='map1')
            finally:
                c.undoInfo(closeChunk=True)
            value = self.validate(uid, owner)
            self.verify_edit(args, previous, value)
            after = self.snapshot()
            self.verify_surroundings(before, after, kind, uid, previous, value)
            if c.undoInfo(q=True,undoName=True) == chunk:
                self.undo_names.append(chunk)
            return dict(verified=True, object=uid, observed=value, before=digest(before), after=digest(after))
        except Exception as error:
            if c.undoInfo(q=True,undoName=True) == chunk:
                c.undo()
                if bool(c.file(q=True,modified=True)) != dirty:
                    c.file(modified=dirty)
            failure = error
        if kind == 'primitive.create' and uid:
            self.owned.pop(uid,None)
        if digest(self.snapshot()) != digest(before):
            raise Denied('ROLLBACK_UNCONFIRMED') from failure
        raise Denied('EDIT_REJECTED_ROLLED_BACK') from failure

    @staticmethod
    def verify_surroundings(before, after, kind, uid, previous, value):
        # Non-target mesh payload, external assets, selection and evaluation context.
        # Full independent before/after snapshots also cover the final undo sequence.
        for key in ('references','animation','textures','fixture_plugin','selection','time','units','scene'):
            require(before[key] == after[key], 'PROTECTED_SCENE_DELTA')
        names = {v['name'] for v in (previous,value) if v}
        def others(snapshot):
            return {p:data for p,data in snapshot['meshes'].items() if p.split('|')[1] not in names}
        require(others(before) == others(after), 'UNRELATED_MESH_CHANGED')
        if previous:
            def payload(snap, name):
                matches = [data for path,data in snap['meshes'].items() if path.split('|')[1] == name]
                require(len(matches)==1, 'TARGET_MESH_COUNT')
                return matches[0]
            old, new = payload(before,previous['name']), payload(after,value['name'])
            if kind == 'uv.translate':
                for prop in old:
                    if prop != 'uv':
                        require(old[prop]==new[prop], 'TARGET_MESH_DELTA')
                require(set(old['uv'])==set(new['uv']), 'UV_SET_DELTA')
                for uv_set, data in old['uv'].items():
                    if uv_set != 'map1':
                        require(data==new['uv'][uv_set], 'UV_SET_DELTA')
                    else:
                        changed = new['uv'][uv_set]
                        require(all(changed[k] == v for k,v in data.items() if k != 'coordinates'), 'UV_BINDING_DELTA')
                        for axis,(left,right) in enumerate(zip(data['coordinates'],changed['coordinates'])):
                            delta = value['uv_bounds'][axis][0]-previous['uv_bounds'][axis][0]
                            require(len(left)==len(right) and all(abs(b-a-delta)<1e-5 for a,b in zip(left,right)),
                                    'UV_COORDINATE_DELTA')
            else:
                require(old == new, 'TARGET_MESH_DELTA')
        past = {i[2][0].lower() for i in before['nodes']}
        current = {i[2][0].lower() for i in after['nodes']}
        require((past <= current and len(current-past) == 2 and uid in current-past)
                if kind == 'primitive.create' else past == current, 'UNEXPECTED_DG_DELTA')

    def verify_edit(self, args, previous, value):
        kind = args['kind']
        if kind == 'primitive.create':
            expected = (6,8) if args['shape'] == 'cube' else (1,4)
            require(value['name'] == args['name'] and (value['faces'],value['vertices']) == expected, 'CREATE_VERIFY')
            return
        for key in ('object','faces','vertices','edges','connectivity','uv_assignment','uv_count','shells','uv_sets'):
            require(value[key] == previous[key], 'TOPOLOGY_DELTA')
        require(value['name'] == args.get('name',previous['name'])
                and value['xyz'] == args.get('xyz',previous['xyz']), 'TRANSFORM_VERIFY')
        if kind in ('material.assign','repair.material'):
            require(value['groups'] == [self.groups[args.get('group','fixture')]]
                    and value['assigned_faces']==value['faces'], 'MATERIAL_VERIFY')
        else:
            require(value['groups'] == previous['groups'], 'MATERIAL_DELTA')
        if kind == 'uv.translate':
            require(all(abs(b - a - d) < 1e-5 for old,new,d in zip(previous['uv_bounds'],value['uv_bounds'],args['duv'])
                        for a,b in zip(old,new)), 'UV_VERIFY')
        else:
            require(previous['uv_bounds'] == value['uv_bounds'], 'UV_DELTA')
