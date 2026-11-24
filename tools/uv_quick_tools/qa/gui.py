import os, sys, traceback
from pathlib import Path
from maya import cmds, mel, utils, OpenMaya as om
from PySide6 import QtCore, QtWidgets
work=Path(os.environ['UV_P02_WORK'])
scale=os.environ['UV_P02_SCALE']
qa = Path(os.environ["UV_P02_QA"])
sys.path.insert(0,str(qa))
from extra import extra
from cases import stack_cases
log=work / ('gui-'+scale+'.log')
log.write_text('',encoding='utf-8')
def report(value):
    with log.open('a', encoding='utf-8') as f:
        print(value,file=f)
def near(a,b):
    return len(a)==len(b) and all(abs(x-y)<1e-6 for x,y in zip(a,b))
def run():
    try:
        report((cmds.about(version=True), cmds.about(installedVersion=True)))
        report(('Maya interface scale', mel.eval('mayaDpiSetting -q -realScaleValue;')))


        sys.path.insert(0,str(qa.parent))
        import uv_quick_tools as uv

        class IsolatedQtCore:
            def __getattr__(self, name):
                return getattr(QtCore, name)

            def QSettings(self, organization, application):
                path = work / ("uv-quick-tools-" + scale + ".ini")
                return QtCore.QSettings(str(path), QtCore.QSettings.Format.IniFormat)

        uv.QtCore = IsolatedQtCore()
        mel.eval('TextureViewWindow;')
        cmds.commandEcho(state=False)
        def echo(message, kind, data):
            if kind == om.MCommandMessage.kHistory and any(x in message for x in ('Stack','Align','Orient','texStack','polyLayoutUV','texLinear','texOrient')):
                report('ECHO '+ message.strip())
        callback=om.MCommandMessage.addCommandOutputCallback(echo)
        try:
            buttons={}
            for names in ('linearAlignBtn','OrientShellBtn','StackOrientBtn'):
                for ctl in cmds.lsUI(controls=True,long=True) or []:
                    if ctl.endswith('|'+names) and cmds.iconTextButton(ctl,exists=True):
                        buttons[names]=ctl
                        report((names,cmds.iconTextButton(ctl,q=True,command=True)))
            window=uv.show()
            QtWidgets.QApplication.processEvents()
            report(('window',window.size().toTuple(),window.devicePixelRatioF(),window.screen().availableGeometry().size().toTuple()))
            cmds.commandEcho(state=True)
            for sequence in (('linear_align_btn',),('orient_shells_btn',),('stack_orient_btn',)):
                a=cmds.polyPlane(sx=2,sy=1,ch=False)[0]
                b=cmds.duplicate(a)[0]
                cmds.polyEditUV(b+'.map[*]',u=2,v=1)
                cmds.polyEditUV(a+'.map[*]',angle=27,pivotU=.5,pivotV=.5)
                cmds.selectMode(component=True)
                cmds.selectType(polymeshUV=True)
                attr=sequence[0]
                cmds.select([a+'.map[0:2]'] if attr=='linear_align_btn' else [a+'.map[*]',b+'.map[*]'])
                before=cmds.polyEditUV([a+'.map[*]',b+'.map[*]'],q=True)
                btn=getattr(window,attr)
                native = dict(linear_align_btn='linearAlignBtn', orient_shells_btn='OrientShellBtn',
                              stack_orient_btn='StackOrientBtn')[attr]
                from maya import OpenMayaUI
                from shiboken6 import wrapInstance
                native_widget = wrapInstance(int(OpenMayaUI.MQtUtil.findControl(buttons[native])), QtWidgets.QWidget)
                if isinstance(native_widget, QtWidgets.QAbstractButton):
                    native_widget.click()
                else:
                    mel.eval(cmds.iconTextButton(buttons[native], q=True, command=True))
                native_after = cmds.polyEditUV([a+'.map[*]',b+'.map[*]'],q=True)
                for _ in range(12):
                    if near(cmds.polyEditUV([a+'.map[*]',b+'.map[*]'],q=True), before):
                        break
                    cmds.undo()
                else:
                    raise RuntimeError('Could not undo native fixture to baseline')
                cmds.select([a+'.map[0:2]'] if attr=='linear_align_btn' else [a+'.map[*]',b+'.map[*]'])
                btn.click()
                report(('native parity', attr, near(native_after,cmds.polyEditUV([a+'.map[*]',b+'.map[*]'],q=True))))
                after=cmds.polyEditUV([a+'.map[*]',b+'.map[*]'],q=True)
                report((attr,before!=after,cmds.undoInfo(q=True,undoName=True)))
                if before!=after:
                    cmds.undo()
                    undo=cmds.polyEditUV([a+'.map[*]',b+'.map[*]'],q=True)
                    cmds.redo()
                    redo=cmds.polyEditUV([a+'.map[*]',b+'.map[*]'],q=True)
                    report(('undo/redo',near(undo,before),near(redo,after)))
            cmds.commandEcho(state=False)
            stack_cases(window,report,near)
            window=extra(uv,window,work,scale,report)
            report(('icons',[(b.accessibleName(),b.icon().isNull()) for b in window.findChildren(QtWidgets.QPushButton) if b.accessibleName()]))
            window.grab().save(str(work/('uv-panel-'+scale+'.png')))
            scroll = window.findChild(QtWidgets.QScrollArea)
            if scroll.verticalScrollBar().maximum():
                scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
                window.grab().save(str(work/('uv-panel-bottom-'+scale+'.png')))
            report(('content width fits', scroll.widget().width() <= scroll.viewport().width()))
            window=uv.show()
            QtWidgets.QApplication.processEvents()
            report(('visible instances',sum(w.isVisible() and w.objectName()==uv.WINDOW_OBJECT_NAME for w in QtWidgets.QApplication.topLevelWidgets())))
        finally:
            om.MCommandMessage.removeCallback(callback)
            cmds.commandEcho(state=False)
        window.close()
        QtWidgets.QApplication.processEvents()
        clear_root = os.environ.get("UV_P02_CLEAR")
        if clear_root:
            sys.path.insert(0,str(clear_root))
            from clear import clear_uv_quick_tools as wrapper
            candidate = Path(uv.__file__)
            if os.environ.get("UV_P02_VERIFY_INSTALLED"):
                if wrapper.SOURCE.read_bytes() != candidate.read_bytes():
                    raise RuntimeError("CLEAR production source differs from the QA candidate")
                report(("CLEAR installed bytes match candidate", True))
            else:
                wrapper.SOURCE = candidate
            wrapper.place("floating", work / ("clear-" + scale + ".ini"))
            QtWidgets.QApplication.processEvents()
            host = wrapper.native_widget(wrapper.HOST)
            report(("CLEAR floating", host is not None and host.isVisible(),
                    len(host.findChildren(QtWidgets.QDialog, wrapper.HOST + "_content"))))
            host.window().grab().save(str(work / ("clear-panel-" + scale + ".png")))
            wrapper.place("floating", work / ("clear-" + scale + ".ini"))
            report(("CLEAR reopen", len(host.findChildren(QtWidgets.QDialog, wrapper.HOST + "_content"))))
            wrapper.remove()
        evidence = log.read_text(encoding='utf-8')
        if "'FAIL'" in evidence or "False" in '\n'.join(
            line for line in evidence.splitlines()
            if line.startswith(("('native parity'", "('undo/redo'", "('stack fixture'", "('content width fits'"))
        ):
            report('FAILED')
        else:
            report('DONE')
    except Exception:
        report(traceback.format_exc())
utils.executeDeferred(run)
