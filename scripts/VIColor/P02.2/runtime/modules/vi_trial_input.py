"""Route an entire picker gesture before returning input to Painter."""
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
import os
import time
import vi_color as stable
from vi_trial_palette import Chip, Pair
import vi_color_core as core

Qt=C.Qt
E=C.QEvent.Type
PRESS=(E.MouseButtonPress,E.MouseButtonDblClick,E.TabletPress)
RELEASE=(E.MouseButtonRelease,E.TabletRelease)

class BaseShield(stable.ScreenOverlay):
    """A native input window above the canvas. Wintab can bypass QWidget event filters."""
    def paintEvent(self,e):
        painter=G.QPainter(self)
        painter.drawPixmap(self.rect(),self.pix,self.pix.rect())
        point=self.mapFromGlobal(G.QCursor.pos())
        if self.rect().contains(point):
            label="Base Color  ·  "+("Release J" if self.session.held else "Tap to pick")
            width=painter.fontMetrics().horizontalAdvance(label)+18
            x=max(0,min(point.x()+18,self.width()-width))
            y=max(0,min(point.y()+20,self.height()-27))
            painter.fillRect(x,y,width,26,G.QColor('#292a2e'))
            painter.setPen(G.QColor('#f3f4f5'))
            painter.drawText(C.QRect(x,y,width,26),Qt.AlignCenter,label)

class Shields(stable.ScreenSession):
    def __init__(self,base,held):
        super().__init__(lambda color:None)
        self.base=base
        self.held=held
    def start(self):
        captures=[(s,s.grabWindow(0)) for s in G.QGuiApplication.screens()]
        if not captures or any(p.isNull() for _,p in captures):raise ValueError("Display capture unavailable")
        widget=BaseShield if self.base else stable.ScreenOverlay
        for screen,pix in captures:
            w=widget(screen,pix,self)
            w.setAttribute(Qt.WA_NativeWindow)
            w.setAttribute(Qt.WA_TabletTracking)
            w.setAttribute(Qt.WA_ShowWithoutActivating)
            self.overlays.append(w)
            w.show();w.raise_()

class Picker(C.QObject):
    def __init__(self,panel):
        super().__init__(panel)
        self.panel,self.bridge=panel,panel.bridge
        self.armed=self.held=self.down=self.drain=self.forward=False
        self.overlay=None
        self.blocked=False
        self.pending_point=None
        self.last_pen_hover=0.0
        self.release_timer=C.QTimer(self)
        self.release_timer.setSingleShot(True)
        self.release_timer.timeout.connect(self.finish_pending)
        self.stable_instance=None
        self.stable_path=None
        self.bind_stable()

    def bind_stable(self):
        other=getattr(stable,"_panel",None)
        if os.environ.get("VI_COLOR_TRIAL_PALETTE") and other is not None and other is not self.stable_instance:
            self.stable_instance,self.stable_path=other,other.path
            other.path=self.panel.path
            other.state=core.load(other.path)
            other.color=other.state["current"]
            other.h,other.s,other.v=core.hsv(other.color)
            other.refresh()

    def detach(self):
        self.cancel()
        if self.stable_instance is not None and self.stable_instance is getattr(stable,"_panel",None):
            self.stable_instance.path=self.stable_path
            self.stable_instance.hide()

    def arm(self,held):
        if self.armed or self.drain:return
        if W.QApplication.mouseButtons()!=Qt.NoButton:return
        try:
            self.held=held;self.armed=True
            if self.panel.sample_mode=="Base Color":
                self.bridge.arm()
                if not held:self.bridge.restore_focus()
            self.overlay=Shields(self.panel.sample_mode=="Base Color",held)
            self.overlay.start()
            self.panel.report("Release J to pick · Esc cancels" if held else "Pick a color · Esc cancels")
        except Exception as error:
            self.cancel();self.blocked=held;self.panel.report(error)

    def cancel(self):
        self.armed=self.held=False
        self.blocked=False
        self.pending_point=None
        self.release_timer.stop()
        self.drain=self.drain or self.down
        self.down=False
        if self.overlay:
            session,self.overlay=self.overlay,None
            session.finish(None)
        self.bridge.disarm()

    def finish(self,point):
        color=None
        brush_has_color=False
        view=None
        error=None
        self.forward=True
        try:
            if self.overlay and not self.overlay.base:
                overlay=next((w for w in self.overlay.overlays if w.geometry().contains(point)),None)
                if overlay:color=overlay.sample(overlay.mapFromGlobal(point)).name()
            else:
                if self.overlay:
                    session,self.overlay=self.overlay,None
                    session.finish(None)
                widget=W.QApplication.widgetAt(point)
                panel=self.panel
                if isinstance(widget,Chip) and widget.panel is panel:
                    color=widget.value
                elif widget is panel.square:
                    p=widget.mapFromGlobal(point)
                    s=max(0,min(1,(p.x()-1)/(widget.width()-3)))
                    v=1-max(0,min(1,(p.y()-1)/(widget.height()-3)))
                    color=core.hex_hsv(panel.h,s,v)
                elif isinstance(widget,Pair) and widget.panel is panel:
                    color=panel.color if widget.mapFromGlobal(point).x()<30 else panel.previous
                else:
                    view=self.bridge.viewer(point)
                    if view is not None:
                        color=self.bridge.native_pick(view,point)
                        brush_has_color=True
            if color is None:raise ValueError("No color at this position")
        except Exception as exc:error=exc
        finally:
            try:self.cancel()
            finally:self.forward=False
        if color:self.panel.choose(color,send=not brush_has_color)
        if error:self.panel.report(error)
        self.bridge.restore_focus(view)

    def finish_pending(self):
        if self.armed and self.pending_point is not None and not self.down:
            self.finish(self.pending_point)

    def eventFilter(self,obj,e):
        t=e.type()
        if self.forward:return False
        if t==E.TabletMove:self.last_pen_hover=time.monotonic()
        if t==E.Show and obj is getattr(stable,"_panel",None):
            self.bind_stable()
            self.panel.hide()
        if self.drain and t in PRESS+RELEASE+(E.MouseMove,E.TabletMove):
            if t in RELEASE:self.drain=False
            e.accept()
            return True
        if not self.panel.isVisible():return False
        if t==E.ApplicationDeactivate and (self.armed or self.blocked):
            self.cancel();self.panel.report("");return False
        if self.blocked:
            if t==E.KeyRelease and e.key()==Qt.Key_J:self.cancel();return True
            if t in PRESS+RELEASE:
                self.down=t in PRESS;e.accept();return True
        if t in (E.ShortcutOverride,E.KeyPress,E.KeyRelease):
            key=e.key()
            if key==Qt.Key_Escape and (self.armed or self.panel.isActiveWindow()):
                if t==E.ShortcutOverride:e.accept();return True
                if t==E.KeyPress:
                    if self.armed:self.cancel();self.panel.report('')
                    else:self.panel.hide()
                return True
            if key!=Qt.Key_J or e.modifiers()!=Qt.NoModifier:return False
            if isinstance(W.QApplication.focusWidget(),(W.QLineEdit,W.QTextEdit,W.QPlainTextEdit,W.QAbstractSpinBox)):return False
            viewer_event=isinstance(obj,W.QWidget) and obj.metaObject().className()=="Alg::PaintViewer"
            if not self.armed and not viewer_event and self.bridge.viewer(G.QCursor.pos()) is None and not self.panel.underMouse():return False
            if t==E.ShortcutOverride:e.accept();return True
            if e.isAutoRepeat():return True
            if t==E.KeyPress:self.arm(True)
            elif self.armed and self.held:
                self.pending_point=G.QCursor.pos()
                if time.monotonic()-self.last_pen_hover<1:
                    self.release_timer.start(100)
                else:self.finish_pending()
            return True
        if not self.armed:return False
        if t in PRESS:
            e.accept()
            if e.button()==Qt.RightButton:self.down=True;self.cancel();self.panel.report('');return True
            self.down=True;return True
        if t in RELEASE:
            e.accept()
            self.down=False
            if self.pending_point is not None:
                if t==E.TabletRelease:self.release_timer.start(100)
                elif not self.release_timer.isActive():self.finish_pending()
            elif not self.held:self.finish(e.globalPosition().toPoint())
            return True
        if t in (E.MouseMove,E.TabletMove) and self.down:return True
        return False

