import json, os, sys, traceback
from pathlib import Path
from maya import cmds, utils
from maya.api import OpenMaya as om
from PySide6 import QtCore, QtGui, QtTest, __version__

root = Path(os.environ["SMART_QA_ROOT"]).resolve()
sys.path.insert(0, str(Path(os.environ["SMART_QA_TESTS"]).resolve()))
from fixtures import ring_mesh
out = root / 'outputs'
out.mkdir(exist_ok=True)
release = Path(os.environ['SMART_P02_RELEASE'])
sys.path.insert(0,str(release))
report = {"cases": {}, "pid": os.getpid()}


def checkpoint(stage):
    report['stage'] = stage
    (out/'p021-p02-gui-qa.json').write_text(json.dumps(report,indent=2),encoding='utf8')

def run():
    checkpoint("entered Maya QA")
    try:
        from SmartMirror import engine,seam,ui
        from clear import clear_core,clear_layout
        from clear.clear_group_ui import ActionButton
        from clear.clear_panels import main_window
        report.update(maya=cmds.about(installedVersion=True),pyside=__version__,
                      renderer=cmds.modelEditor('modelPanel4',q=True,rendererName=True))
        plane=engine.plane_for(None)
        tolerance=.05
        def mesh_fn(mesh): return om.MFnMesh(engine.mesh_path(mesh))
        def points_of(mesh): return [om.MPoint(p) for p in mesh_fn(mesh).getPoints(om.MSpace.kWorld)]
        def stats(mesh): return seam.inspect(engine.mesh_path(mesh))
        def clean(stat, boundary=0):
            assert stat['boundary'] == boundary, stat
            assert not any(stat[k] for k in ('duplicate_faces','degenerate_faces','laminaFaces',
                       'nonManifoldEdges','nonManifoldVertices')), stat
        def check(name, mesh, p=plane, state='found', picked=None):
            path=engine.mesh_path(mesh)
            before=stats(mesh)
            points=points_of(mesh)
            candidate=seam.resolve(path,p,tolerance,picked)
            assert candidate.state==state, candidate
            result=engine.apply(mesh,p,True,candidate.vertices or None)
            after=stats(result)
            clean(after)
            assert points_of(mesh)==points
            output=points_of(result)
            assert len([point for point in output if abs(p.distance(point)) < 1e-6])==4
            def key(point): return tuple(round(v,5) for v in (point.x,point.y,point.z))
            assert len(set(map(key,output)))==len(output)
            assert {key(point) for i,point in enumerate(points)
                    if i not in candidate.vertices and p.distance(point)>1e-6} <= set(map(key,output))
            report['cases'][name] = dict(before=before,after=after,selected=list(candidate.vertices))
            return result
        check('A',ring_mesh('A',[-2,0,2]))
        b=ring_mesh('B',[-2,.02,2])
        legacy=engine.apply(b,plane)
        report['ordinary_cut_B']=stats(legacy)
        cmds.undo()
        result=check('B',b)
        assert report['ordinary_cut_B']['faces']>stats(result)['faces']
        cmds.undo()
        assert not cmds.objExists(result) and cmds.getAttr(b+'.visibility')
        cmds.redo()
        assert cmds.objExists(result) and not cmds.getAttr(b+'.visibility')
        repeated=check('repeat',result)
        assert stats(repeated)==stats(result)
        check('C',ring_mesh('C',[-2,[.02,-.018,.012,-.006],2]))
        d=ring_mesh('D',[-2,-.025,.025,2])
        assert seam.resolve(engine.mesh_path(d),plane,tolerance).state=='ambiguous'
        check('D_manual',d,picked={8,9,10,11})
        check('E',ring_mesh('E',[-3,.02,2]),engine.plane_for(None,flip=True))
        check('F',ring_mesh('F',[.02,2],opened=True))
        g=ring_mesh('G',[-2,.02,2])
        cmds.xform(g,t=(3,4,5),ro=(29,40,13),s=(1.2,.9,1.1))
        cmds.xform(g,objectSpace=True,pivots=(0,.2,.1))
        transform=cmds.xform(g,q=True,worldSpace=True,matrix=True)
        pivot=cmds.xform(g,q=True,worldSpace=True,rotatePivot=True)
        g_out=check('G',g,engine.plane_for(g,space='Object'))
        assert all(abs(a-b)<1e-6 for a,b in zip(transform,cmds.xform(g_out,q=True,worldSpace=True,matrix=True)))
        assert all(abs(a-b)<1e-6 for a,b in zip(pivot,cmds.xform(g_out,q=True,worldSpace=True,rotatePivot=True)))
        custom=cmds.createNode('transform',name='customPlane')
        cmds.xform(custom,t=cmds.xform(g,q=True,worldSpace=True,translation=True),ro=(29,40,13))
        cmds.xform(custom,worldSpace=True,pivots=pivot)
        check('Custom',g,engine.plane_for(g,space='Custom',custom=custom))
        for axis, i in [('Y',1),('Z',2)]:
            check(axis,ring_mesh('axis'+axis,[-2,.02,2],i),engine.plane_for(None,axis=axis))
        h=ring_mesh('H',[-2,.02,2])
        hfn=mesh_fn(h)
        for uvset in ['map1','extraUV']:
            if uvset not in hfn.getUVSetNames():hfn.createUVSet(uvset)
            hfn.setUVs([i%4*.25 for i in range(40)],[i//4*.1 for i in range(40)],uvset)
            hfn.assignUVs([4]*10,list(range(40)),uvset)
        shader=cmds.shadingNode('lambert',asShader=True,name='P02Material')
        sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name='P02MaterialSG')
        cmds.connectAttr(shader+'.outColor',sg+'.surfaceShader')
        cmds.sets(h+'.f[5:8]',e=True,forceElement=sg)
        cmds.polyColorSet(h,create=True,colorSet='p02Colors')
        cmds.polyColorPerVertex(h+'.vtx[*]',rgb=(.2,.5,.8),colorDisplayOption=True)
        hfn=mesh_fn(h)
        hard_edge=next(i for i in range(hfn.numEdges) if set(hfn.getEdgeVertices(i))=={8,9})
        hfn.setEdgeSmoothing(hard_edge,False)
        hfn.cleanupEdgeSmoothing()
        h_out=check('H',h)
        hnew=mesh_fn(h_out)
        assert sum(not hnew.isEdgeSmooth(i) for i in range(hnew.numEdges)) >= 2
        assert set(hnew.getUVSetNames())=={'map1','extraUV'}
        assert all(hnew.numUVs(s)==40 for s in hnew.getUVSetNames())
        assert 'p02Colors' in hnew.getColorSetNames() and hnew.numColors('p02Colors')>0
        assert sg in (cmds.listConnections(hnew.fullPathName(),type='shadingEngine') or [])
        i1=ring_mesh('I1',[-2,.02,2])
        i2=ring_mesh('I2',[-2,.02,2])
        cmds.move(0,4,0,i2)
        mixed=cmds.polyUnite(i1,i2,ch=False,name='I')[0]
        assert seam.resolve(engine.mesh_path(mixed),plane,tolerance).state=='ambiguous'
        check('J_fallback',ring_mesh('J',[-2,2]),state='none')
        report['cases']['I'] = dict(detection='ambiguous')
        report['cases']['D_manual']['auto_detection'] = 'ambiguous'
        unwelded = ring_mesh('Unwelded',[-2,.02,2])
        selected = seam.resolve(engine.mesh_path(unwelded),plane,tolerance)
        clean(stats(engine.apply(unwelded,plane,False,selected.vertices)), boundary=8)
        report['weld_off_preserved'] = True

        checkpoint("geometry cases complete")
        controller=clear_core.show()
        checkpoint("CLEAR initialized")
        doc=clear_layout.read(root/'p02-layout.json')
        next(x for x in doc['groups'] if x['id']=='vlad_group_modeling')['expanded']=True
        controller.replace(doc)
        if not controller.minimal:controller.toggle()
        win=main_window()
        win.showMaximized()
        checkpoint("CLEAR layout loaded")
        test=ring_mesh('SmartSeamP02QA',[-2,.035,2])
        for node in cmds.ls(assemblies=True):
            if node not in {test,'persp','front','side','top'} and not cmds.nodeType(node)=='camera':
                cmds.setAttr(node+'.visibility',False)
        cmds.setFocus('modelPanel4')
        cmds.select(test)
        cmds.modelEditor('modelPanel4',edit=True,displayAppearance='wireframe')
        cmds.viewFit(animate=False)
        QtTest.QTest.qWait(450)
        button=next(x for x in controller.shell.host.widgets['groups'].findChildren(ActionButton)
                    if x.cid=='clear_smart_mirror_p08')
        checkpoint("viewport prepared")
        button.click()
        dialog=ui.WINDOW
        assert dialog and dialog.isVisible() and dialog.visible.isChecked()
        dialog.move(win.mapToGlobal(QtCore.QPoint(65,220)))
        dialog.seam_preview.setChecked(True)
        preview=dialog.preview
        original=points_of(test)
        assert preview.parameters[4].state=='found'
        assert points_of(test)==original
        def capture(name):
            checkpoint(name)
            cmds.refresh(force=True)
            QtTest.QTest.qWait(350)
            overlay=preview.widget
            assert overlay and overlay.isVisible()
            canvas=win.grab()
            painter=QtGui.QPainter(canvas)
            top=win.mapToGlobal(QtCore.QPoint())
            buffer=root/'p021-viewport.png'
            viewport=overlay.parentWidget()
            cmds.playblast(frame=cmds.currentTime(q=True), viewer=False, format='image',
                           completeFilename=buffer.as_posix(), compression='png',
                           offScreen=True, showOrnaments=False, forceOverwrite=True,
                           widthHeight=(viewport.width(),viewport.height()), percent=100,
                           editorPanelName='modelPanel4')
            point=viewport.mapToGlobal(QtCore.QPoint())-top
            painter.drawPixmap(QtCore.QRect(point,viewport.size()),QtGui.QPixmap(str(buffer)))
            painter.drawPixmap(overlay.mapToGlobal(QtCore.QPoint())-top,overlay.grab())
            painter.drawPixmap(dialog.mapToGlobal(QtCore.QPoint())-top,dialog.grab())
            painter.end()
            assert canvas.save(str(out/name))
        capture('p021-before-wireframe.png')
        dialog.apply_button.click()
        ordinary = ui.selection()
        assert stats(ordinary)['faces'] == 18, dialog.status.text()
        dialog.update_preview()
        capture('p021-ordinary-cut-wireframe.png')
        cmds.setAttr(ordinary+'.visibility',False)
        cmds.setAttr(test+'.visibility',True)
        cmds.select(test)
        dialog.update_preview()
        dialog.align_button.click()
        assert all(abs(plane.distance(mesh_fn(test).getPoint(v,om.MSpace.kWorld)))<1e-6 for v in range(4,8))
        cmds.undo()
        assert points_of(test)==original
        dialog.align_mirror_button.click()
        mirrored=ui.selection()
        assert mirrored not in {test, ordinary} and 'with the aligned seam' in dialog.status.text(), dialog.status.text()
        capture('p021-after-wireframe.png')
        dialog.validate_button.click()
        assert 'Boundary edges 0' in dialog.status.text() and 'duplicate faces 0' in dialog.status.text()
        assert stats(mirrored)['faces'] == 10
        job_ids=dialog.preview_jobs
        dialog.close()
        QtTest.QTest.qWait(200)
        assert not preview.callbacks and preview.widget is None
        assert not any(cmds.scriptJob(exists=job) for job in job_ids)
        button.click()
        assert ui.WINDOW is not dialog and ui.WINDOW.isVisible()
        ui.WINDOW.close()
        cmds.setAttr(d+'.visibility',True)
        cmds.select(d)
        button.click()
        dialog = ui.WINDOW
        dialog.seam_preview.setChecked(True)
        assert dialog.preview.parameters[4].state == 'ambiguous'
        preview=dialog.preview
        cmds.setFocus('modelPanel4')
        cmds.viewFit(animate=False)
        capture('p021-ambiguous-wireframe.png')
        old_dag = set(cmds.ls(dag=True,long=True))
        dialog.align_mirror_button.click()
        assert 'Use Selected Seam' in dialog.status.text()
        assert set(cmds.ls(dag=True,long=True)) == old_dag and cmds.getAttr(d+'.visibility')
        capture('p021-ambiguous-wireframe.png') if False else None
        cmds.select(d+'.vtx[8:11]')
        dialog.seam_mode.setCurrentIndex(1)
        assert dialog.preview.parameters[4].state == 'found', dialog.status.text()
        dialog.align_mirror_button.click()
        assert ui.selection() != d and 'with the aligned seam' in dialog.status.text(), dialog.status.text()
        clean(stats(ui.selection()))
        dialog.close()
        report['ui'] = 'PASS'
        report['status'] = 'PASS'
    except Exception:
        report.update(status='FAIL',traceback=traceback.format_exc())
    checkpoint("finished")
    utils.executeDeferred(lambda: cmds.quit(force=True))

utils.executeDeferred(lambda: QtCore.QTimer.singleShot(1500, run))
