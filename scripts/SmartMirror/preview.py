"""Scene-free yellow plane drawn over the active viewport."""
from maya import cmds
from .engine import mesh_path
from maya.api import OpenMaya as om, OpenMayaUI as omui
from PySide6 import QtCore, QtGui, QtWidgets
from shiboken6 import isValid, wrapInstance


class Overlay(QtWidgets.QWidget):
    def __init__(self, parent, view, plane, radius, center, draw_plane, seam, points):
        flags = (QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint |
                 QtCore.Qt.WindowTransparentForInput | QtCore.Qt.WindowDoesNotAcceptFocus |
                 QtCore.Qt.NoDropShadowWindowHint)
        super().__init__(parent,flags)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.view, self.plane, self.radius, self.center = view, plane, radius, center
        self.draw_plane, self.seam, self.points = draw_plane, seam, points
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground)
        self.show()

    def paintEvent(self, event):
        def project(point):
            x, y, _ = self.view.worldToView(point)
            return QtCore.QPointF(x*self.width()/max(1,self.view.portWidth()),
                                  self.height()-y*self.height()/max(1,self.view.portHeight()))
        p = self.plane
        reference = om.MVector.kYaxisVector if abs(p.normal.y) < .9 else om.MVector.kZaxisVector
        a = (reference ^ p.normal).normal()*self.radius
        b = (p.normal ^ a).normal()*self.radius
        corners = [project(self.center+a*x+b*y) for x,y in ((1,1),(-1,1),(-1,-1),(1,-1))]
        paint = QtGui.QPainter(self)
        paint.setRenderHint(QtGui.QPainter.Antialiasing)
        if self.draw_plane:
            paint.setPen(QtGui.QPen(QtGui.QColor("#ffd347"),2))
            paint.setBrush(QtGui.QColor(255,210,45,55))
            paint.drawPolygon(QtGui.QPolygonF(corners))
            start = project(self.center+p.source*self.radius*.35)
            end = project(self.center-p.source*self.radius*.55)
            vector = start-end
            length = (vector.x()**2+vector.y()**2)**.5
            paint.drawLine(start,end)
            if length > 1:
                unit = vector/length
                cross = QtCore.QPointF(-unit.y(),unit.x())
                paint.drawLine(end,end+unit*13+cross*6)
                paint.drawLine(end,end+unit*13-cross*6)
            axis = f"({p.normal.x:+.2f}, {p.normal.y:+.2f}, {p.normal.z:+.2f})"
            paint.drawText(end+QtCore.QPointF(10,-10),axis)
        if self.seam and self.seam.vertices:
            color = QtGui.QColor("#ff5d58" if self.seam.state == "ambiguous" else "#63eb7f")
            paint.setPen(QtGui.QPen(color, 2))
            for a, b in self.seam.edges:
                paint.drawLine(project(self.points[a]), project(self.points[b]))
            paint.setBrush(color)
            for vertex in self.seam.vertices:
                paint.drawEllipse(project(self.points[vertex]), 3, 3)



class Preview(QtCore.QObject):
    def __init__(self,parent):
        super().__init__(parent)
        self.widget = None
        self.parameters = None
        self.callbacks = []
        for event in (om.MSceneMessage.kBeforeNew, om.MSceneMessage.kBeforeOpen):
            self.callbacks.append(om.MSceneMessage.addCallback(event,lambda *_: self.clear()))
        self.timer = QtCore.QTimer(self,interval=50)
        self.timer.timeout.connect(self.refresh)

    def show_plane(self,plane,mesh,draw_plane=True,seam=None):
        bounds = cmds.exactWorldBoundingBox(mesh)
        unit = om.MDistance(1,om.MDistance.uiUnit()).asCentimeters()
        radius = max(.1, max(bounds[i+3]-bounds[i] for i in range(3))*.58*unit)
        center = om.MPoint(*[(bounds[i]+bounds[i+3])*.5*unit for i in range(3)])
        center -= plane.source * plane.distance(center)
        points = om.MFnMesh(mesh_path(mesh)).getPoints(om.MSpace.kWorld) if seam else None
        self.parameters = plane,radius,center,draw_plane,seam,points
        self.refresh()
        self.timer.start()

    def refresh(self):
        if self.parameters is None:
            return
        try:
            view = omui.M3dView.active3dView()
            parent = wrapInstance(int(view.widget()),QtWidgets.QWidget) if view.widget() else None
        except RuntimeError:
            parent = None
        if parent is None or not parent.isVisible():
            if self.widget is not None and isValid(self.widget):
                self.widget.hide()
            return
        if self.widget is None or not isValid(self.widget) or self.widget.parentWidget() != parent:
            self.remove_widget()
            self.widget = Overlay(parent,view,*self.parameters)
        (self.widget.plane,self.widget.radius,self.widget.center,
         self.widget.draw_plane,self.widget.seam,self.widget.points) = self.parameters
        self.widget.view = view
        self.widget.setGeometry(QtCore.QRect(parent.mapToGlobal(QtCore.QPoint()),parent.size()))
        if not self.widget.isVisible():
            self.widget.show()
        self.widget.update()

    def remove_widget(self):
        if self.widget is not None and isValid(self.widget):
            self.widget.hide()
            self.widget.deleteLater()
        self.widget = None

    def clear(self):
        self.parameters = None
        self.timer.stop()
        if self.widget is not None and isValid(self.widget):
            self.widget.hide()

    def dispose(self):
        self.clear()
        self.remove_widget()
        for callback in self.callbacks:
            om.MMessage.removeCallback(callback)
        self.callbacks.clear()





