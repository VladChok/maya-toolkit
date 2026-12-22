# -*- coding: utf-8 -*-
"""VI Move P03 | Maya 2026, PySide6. Drop this file onto a Maya viewport.
Choose a polygon object, click VI Move. B+drag radius, LMB grab, Shift relax, Ctrl midpoint
loop near an edge. Escape cancels a stroke, Q exits. Intended for modeling
cages, not rigs. Test on a duplicate. No autostart or hotkey changes.
"""
import math
import os
import shutil
import sys


def radius_drag(initial, dx):
    return max(4, min(400, round(initial+dx)))


def quad_strip(root, adjacent, edges_of):
    # Walk both ways from root. A strip that meets itself stops there: Maya cannot
    # split a face twice in one loop, and the preview must match the cut.
    faces=adjacent(root)
    if len(faces)>2:
        return [], []
    todo=[(root,face) for face in faces]
    seen, used, segments = {root}, set(), []
    while todo:
        edge,face=todo.pop(0)
        if face in used:
            continue
        edges=edges_of(face)
        if len(edges)!=4:
            continue
        used.add(face)
        opposite=edges[(edges.index(edge)+2)%4]
        segments.append((edge,opposite))
        if opposite in seen:
            continue
        seen.add(opposite)
        faces=adjacent(opposite)
        if len(faces)>2:
            return [], []
        todo.extend((opposite,f) for f in faces if f!=face)
    return sorted(seen), segments


def loop_path(segments):
    # Edges in walking order; a closed loop repeats its first edge.
    links={}
    for a,b in segments:
        links.setdefault(a,[]).append(b)
        links.setdefault(b,[]).append(a)
    ends=[e for e,n in links.items() if len(n)==1]
    path=[min(ends or links)]
    left=len(segments)
    while left:
        edge=links[path[-1]].pop()
        links[edge].remove(path[-1])
        path.append(edge)
        left-=1
    return path


def influence(distance, radius, pinch):
    if distance>=radius:
        return 0.
    if isinstance(pinch,tuple):
        power, curve=pinch
        x=max(0.,distance/radius)*(len(curve)-1)
        i=min(len(curve)-2,int(x))
        return (curve[i]+(curve[i+1]-curve[i])*(x-i))**power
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
        if (points[i]-center).length()<radius:
            todo.extend(neighbors(i))
        if w > 0:
            weights[i] = w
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
            backup, n = dst+'.bak', 2
            while os.path.exists(backup):  # Never overwrite an earlier backup.
                backup, n = dst+'.bak%d'%n, n+1
            shutil.copy2(dst, backup)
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
            annotation='VI Move  |  LMB Move   Shift Smooth   Ctrl Loop   B+drag Radius',
            command=command,sourceType='python')
    cmds.inViewMessage(amg='VI Move • Выбери меш и нажми <hl>MOVE</hl>',pos='topCenter',fade=True)


CURVE='viMoveP02Falloff'


def reset_curve():
    cmds.optionVar(clearArray=CURVE)
    for entry in ('0,1,2','1,0,2'):
        cmds.optionVar(stringValueAppend=(CURVE,entry))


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

    def preview(self, lines):
        self.lines=lines
        box=self.viewport.rect()
        self.setGeometry(C.QRect(self.viewport.mapToGlobal(box.topLeft()),box.size()))
        self.show()
        self.update()

    def draw(self, pos, radius, pinch, mode, resizing=False):
        self.lines=None
        self.resizing=resizing
        self.r, self.color = radius, ('#ffac45','#56efca','#7ac5ff')[mode]
        self.inner = radius*next(i/100 for i in range(101) if influence(i,100,pinch)<=.5)
        s = max(65,radius+4)
        corner = self.viewport.mapToGlobal(C.QPoint(pos.x()-s,pos.y()-s))
        self.setGeometry(corner.x(),corner.y(),2*s,2*s)
        self.clip = self.viewport.rect().translated(s-pos.x(),s-pos.y())
        self.show()
        self.update()

    def paintEvent(self,event):
        p = G.QPainter(self)
        try:
            if getattr(self,'lines',None):
                p.setRenderHint(G.QPainter.Antialiasing)
                for color,width in [('#99000000',4.),('#55dfff',2.)]:
                    p.setPen(G.QPen(G.QColor(color),width))
                    for a,b in self.lines:
                        p.drawLine(a,b)
                return
            if not hasattr(self,'clip'):
                return
            p.setClipRect(self.clip)
            p.setRenderHint(G.QPainter.Antialiasing)
            c = C.QPointF(self.width()/2, self.height()/2)
            for color,width in [('#80000000',3.),(self.color,1.5)]:
                p.setPen(G.QPen(G.QColor(color),width))
                p.drawEllipse(c,float(self.r),float(self.r))
            for color,width,style in [('#90000000',3.,Qt.SolidLine),(self.color,1.5,Qt.DashLine)]:
                p.setPen(G.QPen(G.QColor(color),width,style))
                p.drawEllipse(c,self.inner,self.inner)
            if self.resizing:
                font=p.font()
                font.setPixelSize(16)
                font.setBold(True)
                p.setFont(font)
                box=C.QRectF(c.x()-32,c.y()-13,64,26)
                p.setPen(Qt.NoPen)
                p.setBrush(G.QColor('#d0202227'))
                p.drawRoundedRect(box,5,5)
                p.setPen(G.QColor('#ffca77'))
                p.drawText(box,Qt.AlignCenter,str(self.r)+' px')
        finally:
            p.end()


def focus_viewport(widget):
    # The settings window takes keyboard focus, which would swallow Q, Esc and Undo.
    widget.activateWindow()
    widget.setFocus(Qt.OtherFocusReason)


def focus_visible_viewport():
    if active is None:
        return
    panels=cmds.getPanel(visiblePanels=True) or []
    if active.clean.panel in panels:
        panels=[active.clean.panel]
    for panel in panels:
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


PINCH_PRESETS=(('Мягко',0.5),('Средне',1.0),('Остро',4.0))


class CleanView:
    """Only the panel carrying the brush owns a temporary display override."""
    def __init__(self):
        self.panel=None
        self.enabled=True
        self.saved={}

    def restore(self):
        panel,saved=self.panel,self.saved
        self.panel,self.saved=None,{}
        for key,(old,temporary) in saved.items():
            try:
                if cmds.modelEditor(panel,exists=True) and cmds.modelEditor(panel,q=True,**{key:True})==temporary:
                    cmds.modelEditor(panel,e=True,**{key:old})
            except RuntimeError as exc:
                cmds.warning('VI Move | '+str(exc))

    def enter(self,panel):
        if panel==self.panel:
            return
        self.restore()
        self.panel=panel
        if not panel or not self.enabled:
            return
        try:
            for key,value in [('displayAppearance','smoothShaded'),
                              ('wireframeOnShaded',False),('selectionHiliteDisplay',False)]:
                old=cmds.modelEditor(panel,q=True,**{key:True})
                if old==value or (key=='displayAppearance' and old=='flatShaded'):
                    continue
                self.saved[key]=(old,value)
                cmds.modelEditor(panel,e=True,**{key:value})
        except RuntimeError as exc:
            self.restore()
            self.panel=panel
            cmds.warning('VI Move | '+str(exc))

    def enable(self,value):
        panel=self.panel
        self.restore()
        self.enabled=bool(value)
        self.enter(panel)


class Brush(C.QObject):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.clean=CleanView()
        panels=cmds.getPanel(visiblePanels=True) or []
        initial=next((p for p in [cmds.getPanel(underPointer=True),cmds.getPanel(withFocus=True)]+list(panels)
                      if p in panels and cmds.getPanel(typeOf=p)=='modelPanel'),None)
        self.stroke = self.ring = self.widget = None
        self.drag = False
        self.controls = []
        self.b=False
        self.resize=None
        self.curve=None
        if cmds.window(WIN,exists=True):
            cmds.deleteUI(WIN)
        cmds.window(WIN,title='VI  •  MOVE   P03',sizeable=False,closeCommand=lambda *_: C.QTimer.singleShot(0,stop))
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
        cmds.rowLayout(numberOfColumns=3,columnWidth3=(105,105,105))
        for name,power in PINCH_PRESETS:
            cmds.button(label='%s   %g'%(name,power),width=102,height=25,
                        command=lambda *_,v=power:self.set_pinch(v))
        cmds.setParent('..')
        cmds.checkBox(label='Скрыть сетку и подсветку выделения',value=True,
                      changeCommand=self.set_clean)
        if not cmds.optionVar(exists=CURVE):
            reset_curve()
        cmds.text(label='Falloff     •     Центр   →   Край')
        self.ramp=cmds.gradientControlNoAttr(height=85)
        cmds.gradientControlNoAttr(self.ramp,e=True,optionVar=CURVE,changeCommand=self.invalidate)
        cmds.button(label='Сброс кривой',command=self.reset)
        cmds.text(label='B + ЛКМ   Радиус      Esc   Отмена      Q   Выход',height=23)
        cmds.showWindow(WIN)
        self.jobs=[cmds.scriptJob(event=[evt,stop],parent=WIN) for evt in ('NewSceneOpened','SceneOpened')]
        W.QApplication.instance().installEventFilter(self)
        self.clean.enter(initial)
        C.QTimer.singleShot(0,focus_visible_viewport)

    def set_clean(self,value):
        self.clean.enable(value)
        focus_visible_viewport()

    def set_pinch(self,power):
        fn,ctl=self.controls[1]
        fn(ctl,e=True,value=power)
        cmds.optionVar(fv=('viMoveP01Pinch',float(power)))
        focus_visible_viewport()

    def invalidate(self,*args):
        self.curve=None

    def reset(self,*args):
        # Re-reading the optionVar keeps the edited points, so set the control itself.
        cmds.gradientControlNoAttr(self.ramp,e=True,asString='0,1,2,1,0,2')
        reset_curve()
        self.invalidate()
        focus_visible_viewport()

    def settings(self):
        r,p,s=[fn(ctl,q=True,value=True) for fn,ctl in self.controls]
        if self.curve is None:
            self.curve=tuple(max(0.,min(1.,cmds.gradientControlNoAttr(
                self.ramp,q=True,valueAtPoint=i/128.))) for i in range(129))
        return int(r),(p,self.curve),s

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

    def loop_plan(self,hit):
        if not hit:
            return
        center,face,radius=hit
        fn=om.MFnMesh(self.path)
        poly=om.MItMeshPolygon(self.path)
        it=om.MItMeshEdge(self.path)
        def adjacent(e):
            it.setIndex(e)
            return list(it.getConnectedFaces())
        def edges_of(f):
            poly.setIndex(f)
            return list(poly.getEdges())
        def distance(edge):
            a,b=fn.getEdgeVertices(edge)
            return segment_distance(center,fn.getPoint(a,WORLD),fn.getPoint(b,WORLD))
        quad=edges_of(face)
        if len(quad)!=4:
            return
        edge=min(quad,key=distance)
        if distance(edge)>radius*14/self.params[0]:
            return
        edges,segments=quad_strip(edge,adjacent,edges_of)
        if segments:
            return edges,segments

    def preview(self,x,y):
        self.normal=ray(self.view,self.view.portWidth()/2,self.view.portHeight()/2)[1]
        plan=self.loop_plan(self.surface(x,y))
        if not plan:
            return False
        fn=om.MFnMesh(self.path)
        screen={}
        for edge in plan[0]:
            a,b=fn.getEdgeVertices(edge)
            p=fn.getPoint(a,WORLD)
            u,v,visible=self.view.worldToView(p+(fn.getPoint(b,WORLD)-p)*.5)
            screen[edge]=C.QPointF(u/self.scale,(self.view.portHeight()-1-v)/self.scale)
        self.ring.preview([(screen[a],screen[b]) for a,b in plan[1]])
        return True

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
            plan=self.loop_plan(hit)
            if not plan:
                return
            edges,segments=plan
            obj=self.path.fullPathName()
            self.hide_ring()
            saved=om.MGlobal.getActiveSelectionList()
            cmds.undoInfo(openChunk=True,chunkName='VI Loop')
            try:
                # polySplitRing stops early where a strip meets itself; this cuts the exact
                # previewed path. The angle keeps the new edges soft.
                cmds.polySplit(obj,edgepoint=[(i,.5) for i in loop_path(segments)],
                               smoothingangle=180,constructionHistory=False)
            finally:
                cmds.undoInfo(closeChunk=True)
                om.MGlobal.setActiveSelectionList(saved)
            return
        self.cache={}
        self.it=om.MItMeshVertex(self.path)
        self.base=fn.getPoints(WORLD)
        self.points=fn.getPoints(WORLD)
        self.axis=None
        if cmds.symmetricModelling(q=True,symmetry=True):
            space=cmds.symmetricModelling(q=True,about=True).lower()
            if space not in ('object','world'):
                raise RuntimeError('MOVE поддерживает Object и World symmetry.')
            self.axis='xyz'.index(cmds.symmetricModelling(q=True,axis=True).lower())
            self.local=self.path.inclusiveMatrixInverse() if space=='object' else om.MMatrix()
            self.world=self.local.inverse()
            self.shell=None
            # Same seam width as Maya's own symmetry, so a slightly uneven seam stays closed.
            self.seam=max(1.e-5,cmds.symmetricModelling(q=True,tolerance=True))
        self.anchor=plane(self.view,x,y,center,self.normal)
        self.last=(x,y)
        self.stroke=set()
        self.dirty=False
        self.apply(x,y,hit)

    def reflected(self,p):
        q=p*self.local
        q[self.axis]=-q[self.axis]
        return q*self.world

    def mirrored_weights(self,fn,center,radius,face):
        self.reverse=set()
        if self.axis is None:
            return
        target=self.reflected(center)
        near,other=fn.getClosestPoint(target,WORLD)
        if (near-target).length()>radius:
            return
        seeds=fn.getPolygonVertices(other)
        # Reject another shell, even when its surface lies directly under the mirror.
        if self.shell is None:
            self.shell=set()
            todo=[fn.getPolygonVertices(face)[0]]
            while todo:
                i=todo.pop()
                if i not in self.shell:
                    self.shell.add(i)
                    todo.extend(self.neighbors(i))
        if seeds[0] not in self.shell:
            # Another shell lies closer to the mirror point: continue on our own one.
            nearest=min(self.shell,key=lambda i: (self.points[i]-target).length())
            if (self.points[nearest]-target).length()>radius:
                return
            seeds=[nearest]
        reflected=region(self.points,seeds,self.neighbors,target,radius,self.params[1])
        for i,w in reflected.items():
            old=self.weights.get(i,0.)
            if w>old or (w==old and (self.base[i]*self.local)[self.axis]<0):
                self.weights[i]=w
                self.reverse.add(i)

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
            self.mirrored_weights(fn,center,radius,face)
            if not self.weights:
                return
        if self.mode==1:
            edits=relax(self.points,self.weights,self.neighbors,self.params[2])
        elif hit:
            return
        else:
            d=plane(self.view,x,y,self.anchor,self.normal)-self.anchor
            mirror=self.reflected(d) if self.axis is not None else d
            edits={i:self.base[i]+(mirror if i in self.reverse else d)*w
                   for i,w in self.weights.items()}
        if self.axis is not None:
            for i,p in edits.items():
                a=(self.base[i]*self.local)[self.axis]
                if abs(a)<=self.seam:
                    q=p*self.local
                    q[self.axis]=a
                    edits[i]=q*self.world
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
        if self.resize is not None:
            initial,_,_=self.resize
            self.resize=None
            if commit:
                cmds.optionVar(fv=('viMoveP01Radius',float(self.params[0])))
            elif cmds.window(WIN,exists=True):
                cmds.intSliderGrp(self.controls[0][1],e=True,value=initial)
            self.hide_ring()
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
        self.base=self.points=self.it=self.shell=None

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

    def prepare(self,modifiers):
        self.params=self.settings()
        self.scale=self.view.portWidth()/max(1,self.widget.width())
        self.mode=2 if modifiers & Qt.ControlModifier else int(bool(modifiers & Qt.ShiftModifier))

    def port(self,pos):
        return round(pos.x()*self.scale), self.view.portHeight()-1-round(pos.y()*self.scale)

    def hover(self,pos):
        if self.mode!=2 or not self.preview(*self.port(pos)):
            self.ring.draw(pos,*self.params[:2],self.mode)

    def refresh(self,modifiers):
        if (active is not self or self.drag or not self.path.isValid()
                or not self.ring or not isValid(self.ring) or not isValid(self.widget)
                or not self.widget.underMouse()
                or W.QApplication.mouseButtons()!=Qt.NoButton):
            return
        self.prepare(modifiers)
        self.hover(self.widget.mapFromGlobal(G.QCursor.pos()))

    def handle(self,obj,e):
        t=e.type()
        # The native code keeps B working on a non-Latin keyboard layout.
        if t in (E.KeyPress,E.KeyRelease,E.ShortcutOverride) and (
                e.key()==Qt.Key_B or e.nativeVirtualKey()==0x42):
            if self.b or (self.widget and isValid(self.widget) and self.widget.underMouse()
                          and not e.modifiers() and not self.drag):
                if not e.isAutoRepeat() and t!=E.ShortcutOverride:
                    self.b=t==E.KeyPress
                e.accept()
                return True
        if (t==E.KeyPress and e.nativeVirtualKey()==0x51 and e.key()!=Qt.Key_Q and not self.drag
                and not e.modifiers() and self.widget and isValid(self.widget) and self.widget.underMouse()):
            C.QTimer.singleShot(0,stop)  # Maya itself misses Q on a non-Latin layout.
            return True
        if t in (E.KeyPress,E.KeyRelease) and not self.drag and not e.isAutoRepeat():
            flag={Qt.Key_Control:Qt.ControlModifier,Qt.Key_Shift:Qt.ShiftModifier}.get(e.key())
            if flag or t==E.KeyRelease:
                # Follow Ctrl and Shift, and the mesh after Undo, without a mouse move.
                mods=e.modifiers()
                if flag:
                    mods=mods|flag if t==E.KeyPress else mods&~flag
                C.QTimer.singleShot(0,lambda: self.refresh(mods))
        if t==E.ApplicationDeactivate:
            self.b=False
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
            self.clean.enter(panel)
            self.prepare(e.modifiers())
        pos=self.widget.mapFromGlobal(e.globalPosition().toPoint())
        if self.b and not self.drag and t!=E.MouseMove:
            self.drag=True
            self.resize=(self.params[0],pos.x(),pos)
        if self.resize is not None:
            if t==E.MouseMove and not e.buttons() & Qt.LeftButton:
                self.finish(False)
                return True
            initial,start,anchor=self.resize
            r=radius_drag(initial,pos.x()-start)
            self.params=(r,*self.params[1:])
            cmds.intSliderGrp(self.controls[0][1],e=True,value=r)
            self.ring.draw(anchor,r,self.params[1],0,True)
            return True
        if t==E.MouseMove and not self.drag:
            window=W.QApplication.activeWindow()
            if window is not None and window.objectName()==WIN:
                focus_viewport(self.widget)  # Back from the sliders: Q and Undo work at once.
            self.hover(pos)
            return False
        x,y=self.port(pos)
        self.ring.draw(pos,*self.params[:2],self.mode)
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
        brush.clean.restore()
        if brush.ring and isValid(brush.ring):
            brush.ring.deleteLater()
        if cmds.window(WIN,exists=True):
            cmds.deleteUI(WIN)


def tool_closed(*args):
    # Saving, autosave included, closes the current tool and reopens it at once.
    # Leave only when Maya has really switched to another tool.
    brush=active
    def check():
        if brush is not None and active is brush and cmds.currentCtx()!=CTX:
            cleanup()
    C.QTimer.singleShot(0,check)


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
    cmds.draggerContext(CTX,cursor='crossHair',finalize=tool_closed)
    cmds.setToolTo(CTX)
    active=Brush(path)
