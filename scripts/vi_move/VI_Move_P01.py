# -*- coding: utf-8 -*-
"""VI Move P01 | Maya 2026, PySide6. Drop this file onto a Maya viewport.
Choose a polygon object, click VI Move. LMB grab, Shift relax, Ctrl midpoint
loop near an edge. Escape cancels a stroke, Q exits. Intended for modeling
cages, not rigs. Test on a duplicate. No autostart or hotkey changes.
"""
import math
import os
import shutil
import sys


def influence(distance, radius, pinch):
    t = max(0., 1. - distance / radius)
    return (t*t*(3.-2.*t)) ** pinch


def region(points, seeds, neighbors, center, radius, pinch):
    # Flood only through in-radius vertices. No search across separate shells.
    todo = list(seeds)
    seen, weights = set(), {}
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        w = influence((points[i]-center).length(), radius, pinch)
        if w > 0:
            weights[i] = w
            todo.extend(neighbors(i))
    return weights


def relax(points, weights, neighbors, strength):
    edits = {}
    for i, weight in weights.items():
        ids = neighbors(i)
        if ids:
            p = points[i]
            delta = points[ids[0]]-p
            for j in ids[1:]:
                delta += points[j]-p
            edits[i] = p + delta*(strength*weight/len(ids))
    return edits


def segment_distance(p, a, b):
    d = b-a
    t = max(0., min(1., ((p-a)*d)/max(d*d, 1e-20)))
    return (p-(a+d*t)).length()


import maya.cmds as cmds
import maya.mel as mel
import maya.api.OpenMaya as om
import maya.api.OpenMayaUI as ui
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from shiboken6 import wrapInstance, isValid

Qt = C.Qt
E = C.QEvent.Type
WORLD = om.MSpace.kWorld
CTX = 'viMoveBrushP01Ctx'
WIN = 'viMoveBrushP01Window'
active = None


def onMayaDroppedPythonFile(*args):
    folder = cmds.internalVar(userScriptDir=True)
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, 'vi_move_brush_p01.py')
    if os.path.normcase(os.path.realpath(__file__)) != os.path.normcase(os.path.realpath(dst)):
        if os.path.exists(dst):
            shutil.copy2(dst, dst+'.bak')
        shutil.copy2(__file__, dst)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    top = mel.eval('$viShelfTmp = $gShelfTopLevel')
    shelf = cmds.tabLayout(top, q=True, selectTab=True)
    tag = 'VI_Move_Brush_P01'
    command = 'import vi_move_brush_p01 as vi_move; vi_move.toggle()'
    for b in cmds.shelfLayout(shelf, q=True, childArray=True) or []:
        if cmds.objectTypeUI(b) == 'shelfButton' and cmds.shelfButton(b,q=True,docTag=True)==tag:
            cmds.shelfButton(b,e=True,command=command,sourceType='python')
            break
    else:
        cmds.shelfButton(parent=shelf, label='VI Move', docTag=tag,
            image1='move_M.png', imageOverlayLabel='MOVE', overlayLabelColor=(1.,.65,.2),
            annotation='VI Move  |  LMB Move   Shift Smooth   Ctrl Loop',
            command=command,sourceType='python')
    cmds.inViewMessage(amg='VI Move • Выбери меш и нажми <hl>MOVE</hl>',pos='topCenter',fade=True)


class Ring(W.QWidget):
    # A child widget over the native VP2 surface is never cleared: it leaves an opaque
    # box with ring trails. A click-through layered window composites correctly.
    def __init__(self, viewport):
        super().__init__(viewport.window(), Qt.Tool | Qt.FramelessWindowHint
            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        self.viewport = viewport
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.NoFocus)

    def draw(self, pos, radius, pinch, mode):
        self.r, self.color = radius, ('#ffac45','#56efca','#7ac5ff')[mode]
        self.inner = radius*next(i/100 for i in range(101) if influence(i,100,pinch)<=.5)
        s = radius+4
        corner = self.viewport.mapToGlobal(C.QPoint(pos.x()-s,pos.y()-s))
        self.setGeometry(corner.x(),corner.y(),2*s,2*s)
        self.clip = self.viewport.rect().translated(s-pos.x(),s-pos.y())
        self.show()
        self.update()

    def paintEvent(self,event):
        p = G.QPainter(self)
        try:
            p.setClipRect(self.clip)
            p.setRenderHint(G.QPainter.Antialiasing)
            c = C.QPointF(self.width()/2, self.height()/2)
            for color,width in [('#80000000',3.),(self.color,1.5)]:
                p.setPen(G.QPen(G.QColor(color),width))
                p.drawEllipse(c,float(self.r),float(self.r))
            p.setPen(G.QPen(G.QColor(self.color),1.,Qt.DotLine))
            p.drawEllipse(c,self.inner,self.inner)
        finally:
            p.end()


def focus_viewport(widget):
    # The settings window takes keyboard focus, which would swallow Q, Esc and Undo.
    widget.activateWindow()
    widget.setFocus(Qt.OtherFocusReason)


def focus_visible_viewport():
    if active is None:
        return
    for panel in cmds.getPanel(visiblePanels=True) or []:
        if cmds.getPanel(typeOf=panel)=='modelPanel':
            view=ui.M3dView.getM3dViewFromModelPanel(panel)
            focus_viewport(wrapInstance(int(view.widget()),W.QWidget))
            return


def ray(view,x,y):
    a,b = om.MPoint(),om.MVector()
    view.viewToWorld(int(x),int(y),a,b)
    return a,b.normal()


def plane(view,x,y,origin,normal):
    a,b = ray(view,x,y)
    return a+b*(((origin-a)*normal)/(b*normal))


class Brush(C.QObject):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.stroke = self.ring = self.widget = None
        self.drag = False
        self.controls = []
        if cmds.window(WIN,exists=True):
            cmds.deleteUI(WIN)
        cmds.window(WIN,title='VI  •  MOVE',sizeable=False,closeCommand=lambda *_: C.QTimer.singleShot(0,stop))
        cmds.columnLayout(adjustableColumn=True,rowSpacing=5,width=320)
        cmds.text(label='ЛКМ   Move      Shift   Smooth      Ctrl   Loop',height=26,
                  backgroundColor=(.22,.25,.28))
        for title,lo,hi,val in [('Radius',4,400,64),('Pinch',.2,6.,1.),('Smooth',.01,.9,.28)]:
            key='viMoveP01'+title
            if cmds.optionVar(exists=key):
                val=cmds.optionVar(q=key)
                if title=='Radius':
                    val=int(val)
            func=cmds.intSliderGrp if title=='Radius' else cmds.floatSliderGrp
            extra={} if title=='Radius' else {'precision':2}
            ctl=func(label=title,field=True,minValue=lo,maxValue=hi,value=val,
                     columnWidth3=(65,55,190),changeCommand=lambda v,k=key: cmds.optionVar(fv=(k,float(v))),**extra)
            self.controls.append((func,ctl))
        cmds.text(label='Esc   отменить мазок       Q   выход',height=23)
        cmds.showWindow(WIN)
        self.jobs=[cmds.scriptJob(event=[evt,stop],parent=WIN) for evt in ('NewSceneOpened','SceneOpened')]
        W.QApplication.instance().installEventFilter(self)
        C.QTimer.singleShot(0,focus_visible_viewport)

    def settings(self):
        r,p,s=[fn(ctl,q=True,value=True) for fn,ctl in self.controls]
        return int(r),p,s

    def surface(self,x,y):
        fn=om.MFnMesh(self.path)
        a,b=ray(self.view,x,y)
        hit=fn.closestIntersection(om.MFloatPoint(a.x,a.y,a.z),om.MFloatVector(b.x,b.y,b.z),
                                   WORLD,1.e10,False)
        if not hit:
            return None
        h=hit[0]
        center=om.MPoint(h.x,h.y,h.z)
        r=self.params[0]*self.scale
        radius=(plane(self.view,x+r,y,center,self.normal)-center).length()
        return center,hit[2],radius

    def neighbors(self,i):
        if i not in self.cache:
            self.it.setIndex(i)
            self.cache[i]=self.it.getConnectedVertices()
        return self.cache[i]

    def start(self,x,y):
        if not cmds.undoInfo(q=True,state=True):
            raise RuntimeError('Включи Undo в Maya.')
        if not self.path.isValid() or not self.path.isVisible():
            raise RuntimeError('Выбери видимый меш заново.')
        self.normal=ray(self.view,self.view.portWidth()/2,self.view.portHeight()/2)[1]
        hit=self.surface(x,y)
        if not hit:
            return
        center,face,radius=hit
        fn=om.MFnMesh(self.path)
        if self.mode==2:
            poly=om.MItMeshPolygon(self.path)
            poly.setIndex(face)
            if len(poly.getEdges())!=4:
                raise RuntimeError('Для Loop нажми у ребра четырёхугольника.')
            def distance(edge):
                a,b=fn.getEdgeVertices(edge)
                return segment_distance(center,fn.getPoint(a,WORLD),fn.getPoint(b,WORLD))
            edge=min(poly.getEdges(),key=distance)
            if distance(edge)>radius*14/self.params[0]:
                raise RuntimeError('Нажми ближе к ребру.')
            obj=self.path.fullPathName()
            edges=cmds.polySelect(obj,edgeRing=edge,noSelection=True) or []
            if len(set(edges))<2:
                raise RuntimeError('Не найден ряд квадов.')
            saved=om.MGlobal.getActiveSelectionList()
            cmds.undoInfo(openChunk=True,chunkName='VI Loop')
            try:
                cmds.polySplitRing([obj+'.e[%d]'%i for i in dict.fromkeys(edges)],
                                   rootEdge=edge,weight=.5,constructionHistory=False)
            finally:
                cmds.undoInfo(closeChunk=True)
                om.MGlobal.setActiveSelectionList(saved)
            return
        self.cache={}
        self.it=om.MItMeshVertex(self.path)
        self.base=fn.getPoints(WORLD)
        self.points=fn.getPoints(WORLD)
        self.anchor=plane(self.view,x,y,center,self.normal)
        self.last=(x,y)
        self.stroke=set()
        self.dirty=False
        self.apply(x,y,hit)

    def apply(self,x,y,hit=None):
        if self.mode==1 and hit is None:
            if math.dist((x,y),self.last)<max(2,self.params[0]*.08)*self.scale:
                return
            hit=self.surface(x,y)
            if not hit:
                return
            self.last=(x,y)
        fn=om.MFnMesh(self.path)
        if hit:
            center,face,radius=hit
            self.weights=region(self.points,fn.getPolygonVertices(face),self.neighbors,
                                center,radius,self.params[1])
            if not self.weights:
                return
        if self.mode==1:
            edits=relax(self.points,self.weights,self.neighbors,self.params[2])
        elif hit:
            return
        else:
            d=plane(self.view,x,y,self.anchor,self.normal)-self.anchor
            edits={i:self.base[i]+d*w for i,w in self.weights.items()}
        if edits:
            self.stroke.update(edits)
            for i,p in edits.items():
                self.points[i]=p
            self.dirty=True
            fn.setPoints(self.points,WORLD)
            fn.updateSurface()
            self.it=om.MItMeshVertex(self.path)
            self.view.scheduleRefresh()

    def finish(self,commit):
        self.drag=False
        ids,self.stroke=self.stroke,None
        if ids and self.dirty and self.path.isValid():
            fn=om.MFnMesh(self.path)
            if fn.numVertices!=len(self.base):
                raise RuntimeError('Сетка изменилась во время мазка.')
            # Rewind the fast preview, then record only changed vertices in Maya undo.
            fn.setPoints(self.base,WORLD)
            fn.updateSurface()
            if commit:
                name=self.path.fullPathName()
                unit=om.MDistance(1.,om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit())
                cmds.undoInfo(openChunk=True,chunkName='VI Smooth' if self.mode else 'VI Move')
                try:
                    for i in sorted(ids):
                        p=self.points[i]
                        if (p-self.base[i]).length()>1.e-10:
                            cmds.xform(name+'.vtx[%d]'%i,ws=True,t=(p.x*unit,p.y*unit,p.z*unit))
                finally:
                    cmds.undoInfo(closeChunk=True)
        self.base=self.points=self.it=None

    def eventFilter(self,obj,event):
        try:
            return self.handle(obj,event)
        except Exception as ex:
            self.finish(False)
            cmds.warning('VI Move | '+str(ex))
            return True

    def hide_ring(self):
        if self.ring and isValid(self.ring):
            self.ring.hide()

    def handle(self,obj,e):
        t=e.type()
        if t==E.ApplicationDeactivate:
            if self.drag:
                self.finish(False)
            self.hide_ring()
        if t==E.Leave and obj is self.widget and not self.drag:
            self.hide_ring()
        if t==E.KeyPress and self.drag:
            if e.key()==Qt.Key_Escape:
                self.finish(False)
            return True
        if t not in (E.MouseMove,E.MouseButtonPress,E.MouseButtonDblClick,E.MouseButtonRelease):
            return False
        if not isinstance(obj,W.QWidget):
            return False
        if t==E.MouseButtonRelease:
            if self.drag and e.button()==Qt.LeftButton:
                self.finish(True)
                return True
            return False
        if self.drag and t!=E.MouseMove:
            return True
        if t!=E.MouseMove and (e.button()!=Qt.LeftButton or e.modifiers() & Qt.AltModifier):
            return False
        if not self.drag:
            if t==E.MouseMove and e.buttons()!=Qt.NoButton:
                return False
            panel=cmds.getPanel(underPointer=True)
            if not panel or cmds.getPanel(typeOf=panel)!='modelPanel':
                self.hide_ring()
                return False
            self.view=ui.M3dView.getM3dViewFromModelPanel(panel)
            widget=wrapInstance(int(self.view.widget()),W.QWidget)
            if not isinstance(obj,W.QWidget) or not (obj==widget or widget.isAncestorOf(obj)):
                return False
            if widget!=self.widget or self.ring is None or not isValid(self.ring):
                if self.ring and isValid(self.ring):
                    self.ring.deleteLater()
                self.widget=widget
                self.ring=Ring(widget)
            self.params=self.settings()
            self.scale=self.view.portWidth()/max(1,widget.width())
            self.mode=2 if e.modifiers() & Qt.ControlModifier else int(bool(e.modifiers() & Qt.ShiftModifier))
        pos=self.widget.mapFromGlobal(e.globalPosition().toPoint())
        self.ring.draw(pos,*self.params[:2],self.mode)
        x=round(pos.x()*self.scale)
        y=self.view.portHeight()-1-round(pos.y()*self.scale)
        if t!=E.MouseMove:
            focus_viewport(self.widget)
            self.drag=True
            self.start(x,y)
            return True
        if self.drag and not (e.buttons() & Qt.LeftButton):
            self.finish(False)
        if self.stroke is not None:
            self.apply(x,y)
        return self.drag


def cleanup(*args):
    global active
    brush,active=active,None
    if brush is None:
        return
    W.QApplication.instance().removeEventFilter(brush)
    try:
        brush.finish(False)
    finally:
        if brush.ring and isValid(brush.ring):
            brush.ring.deleteLater()
        if cmds.window(WIN,exists=True):
            cmds.deleteUI(WIN)


def stop(*args):
    if active is not None:
        if cmds.currentCtx()==CTX:
            cmds.setToolTo('selectSuperContext')
        cleanup()


def toggle():
    global active
    if active is not None:
        stop()
        return
    shapes=cmds.ls(sl=True,dag=True,type='mesh',noIntermediate=True,long=True) or []
    if len(shapes)!=1:
        cmds.warning('VI Move | Выбери один полигональный объект.')
        return
    name=shapes[0]
    sel=om.MSelectionList()
    sel.add(name)
    path=sel.getDagPath(0)
    hist=cmds.listHistory(name,pruneDagObjects=True) or []
    if (path.isInstanced() or cmds.referenceQuery(name,isNodeReferenced=True)
        or cmds.lockNode(name,q=True,lock=True)[0]
        or any('geometryFilter' in cmds.nodeType(n,inherited=True) for n in hist)):
        cmds.warning('VI Move | Используй отдельную редактируемую копию без деформеров.')
        return
    if cmds.draggerContext(CTX,exists=True):
        cmds.deleteUI(CTX)
    cmds.draggerContext(CTX,cursor='crossHair',finalize=cleanup)
    cmds.setToolTo(CTX)
    active=Brush(path)
