"""Disposable native read-only proof after fixture setup; no production socket."""
import sys


def main():
    if sys.stdin.buffer.readline(32)!=b'P02_GO\n': raise RuntimeError('CONTAINMENT_REQUIRED')
    import hashlib
    import json
    import os
    from pathlib import Path
    import threading
    from ..core import encoded
    from ..maya_adapter import MayaBridge
    from .engine import Engine
    from .audit import AuditStore
    from .workloads import program
    request=json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
    out,scene=Path(request['out']),Path(request['scene'])
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    cmds.file(str(scene),open=True,force=True,executeScriptNodes=False,loadReferenceDepth='none',prompt=False)
    base=MayaBridge(request['asset_root'])

    def geometry(op,args):
        if op!='mesh.geometry' or args: raise RuntimeError('CAPABILITY_DENIED')
        if threading.current_thread() is not threading.main_thread():raise RuntimeError('MAIN_THREAD_REQUIRED')
        metrics=base('uv.metrics',{})
        result=[];total_points=0
        for path in sorted(cmds.ls(type='mesh',long=True,noIntermediate=True,allPaths=True) or []):
            select=om.MSelectionList();select.add(path);fn=om.MFnMesh(select.getDagPath(0))
            total_points+=fn.numVertices
            if fn.numPolygons>200000 or total_points>200000:raise RuntimeError('GEOMETRY_LIMIT')
            uv=[r for r in metrics if r['path']==path]
            result.append(dict(path=path,polygons=fn.numPolygons,
                points=[[p.x,p.y,p.z] for p in fn.getPoints()],
                errors=sorted({e for r in uv for e in r['errors']}),
                unmapped_faces=sum(r['unmapped_faces'] for r in uv),
                nonfinite_uvs=sum(r['nonfinite_uvs'] for r in uv),overlap='NOT_CHECKED'))
        return result

    def proof():
        mesh_tables=[]
        for path in sorted(cmds.ls(type='mesh',long=True,noIntermediate=True,allPaths=True) or []):
            selection=om.MSelectionList();selection.add(path);dag=selection.getDagPath(0);fn=om.MFnMesh(dag)
            mesh_tables.append(dict(path=path,uuid=cmds.ls(path,uuid=True),matrix=list(dag.inclusiveMatrix()),
                topology=[list(v) for v in fn.getVertices()],
                normals=[[n.x,n.y,n.z] for n in fn.getNormals()],
                uv={name:[list(v) for v in fn.getUVs(name)]+[list(v) for v in fn.getAssignedUVs(name)]
                    for name in fn.getUVSetNames()}))
        state=dict(nodes=sorted(cmds.ls(long=True) or []),
            geometry=geometry('mesh.geometry',{}),uv=base('uv.metrics',{}),
            mesh_tables=mesh_tables,
            assignments=base('material.assignments',{}),textures=base('texture.status',{}),
            selection=cmds.ls(selection=True,long=True) or [],time=cmds.currentTime(query=True),
            modified=cmds.file(query=True,modified=True))
        return hashlib.sha256(encoded(state)).hexdigest()

    audit=AuditStore(out/'audit')
    receipts=[]
    try:
        for label in ('real-copy','stress-fixture'):
            if label=='stress-fixture':
                cmds.file(new=True,force=True)
                for i in range(24):
                    name,_=cmds.polyPlane(name='P02_Geometry_'+str(i),subdivisionsX=10+i,subdivisionsY=10+i)
                    shape=cmds.listRelatives(name,shapes=True,fullPath=True)[0]
                    if i==0:cmds.polyUVSet(shape,create=True,uvSet='unmapped')
            before=proof()
            rows=geometry('mesh.geometry',{})
            if label=='stress-fixture':
                expected=sorted((10+i)**2 for i in range(24))
                assert sorted(r['polygons'] for r in rows)==expected
                assert sum(r['unmapped_faces'] for r in rows)==100
            (out/(label+'-operations.json')).write_bytes(encoded({'mesh.geometry':rows}))
            engine=Engine(geometry,audit,identity=lambda:(str(os.getpid()),before),allowed=['mesh.geometry'])
            outputs={}
            for count in (20,50):
                output=engine.execute(program(count));outputs[str(count)]=output
                selected=[r['polygons'] for r in rows if r['polygons']>=(count-3)*20]
                assert output['results']['summary']['sum']==sum(selected)
                assert output['results']['summary']['count']==len(selected)
                if label=='stress-fixture':assert output['coverage']['findings']['UNMAPPED_FACES']==100
                ref=output['details']['source']['ref']
                assert engine.fetch(ref,limit=1)['rows']==rows[:1]
            comparison=engine.execute(dict(version=2,steps=[
                dict(id='left',op='read',tool='mesh.geometry'),dict(id='right',op='read',tool='mesh.geometry'),
                dict(id='comparison',op='compare',inputs=['left','right'],spec={'key':'path'})],returns=['comparison']))
            assert comparison['results']['comparison']['equal'] is True
            if label=='stress-fixture':assert comparison['coverage']['findings']['UNMAPPED_FACES']==100
            outputs['compare']=comparison
            engine.close()
            after=proof();assert before==after
            receipts.append(dict(dataset=label,before=before,after=after,same=True,
                mesh_instances=len(rows),polygons=sum(r['polygons'] for r in rows),
                points=sum(len(r['points']) for r in rows),summaries=outputs,
                main_thread=threading.current_thread() is threading.main_thread(),
                scope='mesh points/topology/normals/UV tables/world matrices/UUID, material/file-node observations, node names, time, selection, modified; not every plug-in attribute'))
        (out/'native-receipt.json').write_bytes(encoded(dict(status='PASS',datasets=receipts,
            original_copy_sha256=hashlib.sha256(scene.read_bytes()).hexdigest(),production='HOLD',
            installed_bridge='NOT_CONTACTED',runtime=cmds.about(version=True))))
    finally:
        audit.close();maya.standalone.uninitialize()


if __name__=='__main__':main()
