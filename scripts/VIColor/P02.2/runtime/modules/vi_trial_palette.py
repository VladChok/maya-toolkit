"""Native Artist, Compact and Quick palette, backed by the P01.2 v1 library."""
import math
from pathlib import Path
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
import vi_color as stable
import vi_color_core as core

Qt = C.Qt
STYLE = """
QWidget#VITrial {background:#242528;border:1px solid #54555a;border-radius:8px;}
QLabel {color:#c9cad0;} QToolButton,QLineEdit {background:#303136;color:#f4f4f5;border:1px solid #494a50;border-radius:4px;padding:3px;}
QToolButton:hover {border-color:#b6b7be;} QToolButton:checked {background:#555963;border-color:#9499a2;}
QLineEdit {selection-background-color:#68717c;} QMenu {background:#303136;color:white;}
QToolTip {color:white;background:#333439;}
"""

class Ring(stable.Surface):
    def __init__(self):
        super().__init__(True)
        self.setFixedSize(116,116)
    def paintEvent(self,event):
        p=G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        c=self.rect().center()
        gradient=G.QConicalGradient(C.QPointF(c),0)
        for i in range(7):
            gradient.setColorAt(i/6,G.QColor.fromHsvF((i%6)/6,1,1))
        p.setPen(G.QPen(G.QBrush(gradient),12))
        p.drawEllipse(C.QRectF(self.rect().adjusted(8,8,-8,-8)))
        r=(self.width()-16)/2
        point=C.QPointF(c.x()+r*math.cos(self.h*math.tau),c.y()-r*math.sin(self.h*math.tau))
        for color,width in [('black',4),('white',1.5)]:
            p.setPen(G.QPen(G.QColor(color),width));p.drawEllipse(point,5,5)
    def pick(self,event):
        d=event.position()-C.QPointF(self.rect().center())
        self.changed.emit((math.atan2(-d.y(),d.x())/math.tau)%1,0)

class Chip(W.QAbstractButton):
    def __init__(self,panel,index=None,history=False):
        super().__init__(panel)
        self.panel,self.index,self.history=panel,index,history
        self.value=None
        self.origin=None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.NoFocus)
    def paintEvent(self,event):
        p=G.QPainter(self)
        r=self.rect()
        p.fillRect(r,G.QColor(self.value or '#37383c'))
        if not self.value and not self.history:
            p.setPen(G.QColor('#a2a4ab'));p.drawText(r,Qt.AlignCenter,'+')
        selected=not self.history and self.value and self.index==self.panel.selected
        if selected or self.underMouse():
            for inset,color in [(1,'#121316'),(3,'#ffffff' if selected else '#bfc2ca')]:
                p.setPen(G.QPen(G.QColor(color),2));p.drawRect(r.adjusted(inset,inset,-inset-1,-inset-1))
    def enterEvent(self,e): self.update();super().enterEvent(e)
    def leaveEvent(self,e): self.update();super().leaveEvent(e)
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.origin=e.globalPosition().toPoint();e.accept()
    def mouseReleaseEvent(self,e):
        if self.origin is None or e.button()!=Qt.LeftButton:return
        origin,self.origin=self.origin,None
        end=e.globalPosition().toPoint()
        if (end-origin).manhattanLength() >= W.QApplication.startDragDistance():
            dest=W.QApplication.widgetAt(end)
            if isinstance(dest,Chip) and dest.panel is self.panel and not self.history and not dest.history:
                self.panel.reorder(self.index,dest.index)
        elif self.rect().contains(e.position().toPoint()):
            if self.history:
                if self.value:self.panel.choose(self.value)
            else:self.panel.slot(self.index,bool(e.modifiers() & Qt.ShiftModifier))
        e.accept()

class Pair(W.QAbstractButton):
    def __init__(self,panel):
        super().__init__(panel);self.panel=panel;self.setFixedSize(49,29)
        self.setToolTip("Current / Previous · swap");self.clicked.connect(lambda:panel.choose(panel.previous))
    def paintEvent(self,e):
        p=G.QPainter(self)
        for x,y,color in [(19,1,self.panel.previous),(2,6,self.panel.color)]:
            p.setPen(G.QPen(G.QColor('#b7bac0')));p.setBrush(G.QColor(color));p.drawRoundedRect(x,y,27,20,3,3)

def header_icon(symbol):
    pix=G.QPixmap(32,32);pix.fill(Qt.transparent);pix.setDevicePixelRatio(2)
    p=G.QPainter(pix);p.setRenderHint(G.QPainter.Antialiasing)
    p.setPen(G.QPen(G.QColor('#e3e5eb'),1.3,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    if symbol=='×':
        p.drawLine(4,4,12,12);p.drawLine(12,4,4,12)
    elif symbol=='▥':
        p.drawRoundedRect(1,3,14,10,1.5,1.5);p.drawLine(8,3,8,13);p.drawLine(9,8,14,8)
    elif symbol=='⚲':
        p.drawPolygon(G.QPolygon([C.QPoint(x,y) for x,y in [(5,2),(11,2),(10,6),(12,9),(4,9),(6,6)]]));p.drawLine(8,9,8,14)
    else:
        p.drawEllipse(4,4,8,8);p.drawEllipse(7,7,2,2)
        for i in range(8):
            p.save();p.translate(8,8);p.rotate(i*45);p.drawLine(0,-5,0,-6);p.restore()
    p.end();return G.QIcon(pix)

class Palette(W.QWidget):
    def __init__(self, bridge, path):
        super().__init__(bridge.main,Qt.Tool|Qt.FramelessWindowHint)
        self.bridge,self.path=bridge,Path(path)
        self.setObjectName("VITrial");self.setStyleSheet(STYLE)
        self.setWindowTitle("VI Color · P02.2 RC")
        self.setFont(G.QFont("Segoe UI",9))
        self.settings=C.QSettings(str(self.path.with_name("p02-layout.ini")),C.QSettings.IniFormat)
        self.mode=str(self.settings.value("layout","Artist"))
        if self.mode not in ("Artist","Compact","Quick"):self.mode="Artist"
        self.use_ring=self.settings.value("ring",False,type=bool)
        self.fields_open=self.settings.value("fields",False,type=bool)
        self.state=core.load(self.path)
        self.color=self.previous=self.state['current']
        self.h,self.s,self.v=core.hsv(self.color)
        self.pinned=False;self.drag=None;self.selected=None;self.undo=[];self.sample_mode="Base Color"
        self.input=None
        root=W.QVBoxLayout(self);root.setContentsMargins(12,10,12,10);root.setSpacing(6)
        top=W.QHBoxLayout();root.addLayout(top)
        name=W.QLabel('VI Color');name.setStyleSheet('font-size:16px;font-weight:600;color:#f4f4f6');top.addWidget(name)
        self.layout_name=W.QLabel();top.addWidget(self.layout_name);top.addStretch()
        def tool(label,tip,fn=None):
            w=W.QToolButton();w.setText(label);w.setToolTip(tip);w.setAccessibleName(tip);w.setFocusPolicy(Qt.NoFocus)
            if label in ('⚲','▥','⚙','×'):
                w.setIcon(header_icon(label));w.setToolButtonStyle(Qt.ToolButtonIconOnly);w.setFixedSize(26,25)
            if fn:w.clicked.connect(fn)
            return w
        self.pin=tool('⚲','Pin position',self.toggle_pin);self.pin.setCheckable(True);top.addWidget(self.pin)
        def menu_button(icon,tip):
            w=tool(icon,tip);menu=W.QMenu(w);w.setMenu(menu);w.setPopupMode(W.QToolButton.InstantPopup)
            w.setStyleSheet('QToolButton::menu-indicator{image:none;}');top.addWidget(w);return menu
        layouts=menu_button('▥','Layout')
        for label in ('Artist','Compact','Quick'):
            layouts.addAction(label,lambda value=label:self.set_layout(value))
        opts=menu_button('⚙','Settings')
        self.ring_action=opts.addAction('Hue ring');self.ring_action.setCheckable(True);self.ring_action.setChecked(self.use_ring)
        self.ring_action.toggled.connect(self.ring_changed)
        self.undo_action=opts.addAction('Undo swatch edit',self.undo_edit)
        top.addWidget(tool('×','Close palette',self.hide))
        row=W.QHBoxLayout();root.addLayout(row)
        row.addWidget(Pair(self));self.pair=row.itemAt(0).widget()
        row.addStretch()
        self.modes={}
        for m in ('Base Color','Screen'):
            b=tool(m,'Pick '+m+' · hold J over the target',lambda checked=False,n=m:self.start_pick(n))
            b.setCheckable(True);self.modes[m]=b;row.addWidget(b)
        self.body=W.QBoxLayout(W.QBoxLayout.LeftToRight);self.body.setSpacing(8);root.addLayout(self.body)
        self.surfaces=W.QWidget();sl=W.QHBoxLayout(self.surfaces);sl.setContentsMargins(0,0,0,0);sl.setSpacing(4)
        self.square=stable.Surface();self.bar=stable.Surface(True);self.ring=Ring()
        self.square.changed.connect(self.sv_changed)
        for w in (self.bar,self.ring):w.changed.connect(self.h_changed)
        for w in (self.square,self.bar,self.ring):w.committed.connect(self.commit_surface)
        sl.addWidget(self.square);sl.addWidget(self.bar);sl.addWidget(self.ring)
        self.body.addWidget(self.surfaces)
        self.gridbox=W.QWidget();self.grid=W.QGridLayout(self.gridbox);self.grid.setContentsMargins(0,0,0,0);self.grid.setSpacing(0)
        self.slots=[Chip(self,i) for i in range(16)];self.body.addWidget(self.gridbox)
        self.histlabel=W.QLabel('History');root.addWidget(self.histlabel)
        history=W.QHBoxLayout();history.setSpacing(2);root.addLayout(history)
        self.recents=[Chip(self,i,True) for i in range(8)]
        for chip in self.recents:chip.setFixedHeight(25);history.addWidget(chip,1)
        self.details=tool('','Show or hide HSV / RGB / HEX',self.toggle_fields)
        root.addWidget(self.details)
        self.fields=W.QWidget();line=W.QFormLayout(self.fields);line.setContentsMargins(0,0,0,0);line.setSpacing(3)
        self.edits={}
        for label in ('HSV','RGB','HEX'):
            edit=W.QLineEdit();edit.setAccessibleName(label);edit.returnPressed.connect(lambda n=label:self.enter_value(n));line.addRow(label,edit);self.edits[label]=edit
        root.addWidget(self.fields)
        self.status=W.QLabel();self.status.setWordWrap(True);self.status.setStyleSheet('color:#c2c4cc;font-size:11px')
        root.addWidget(self.status)
        self.set_layout(self.mode)
        self.refresh()
    def report(self,message):
        self.status.setText(str(message));self.status.setVisible(bool(message));self.adjustSize()
    def set_layout(self,name):
        self.mode=name;self.settings.setValue('layout',name);self.layout_name.setText(name)
        artist=name=='Artist';compact=name=='Compact'
        self.body.setDirection(W.QBoxLayout.LeftToRight if artist else W.QBoxLayout.TopToBottom)
        self.surfaces.setVisible(name!='Quick');self.bar.setVisible(not self.use_ring);self.ring.setVisible(self.use_ring)
        self.use_ring_effective=self.use_ring and name!='Quick'
        side=144 if artist else 136
        if self.use_ring:side=98 if artist else 96
        self.square.setFixedSize(side,side);self.bar.setFixedSize(13,side);self.ring.setFixedSize(side,side)
        count=8 if compact else 4
        for i,chip in enumerate(self.slots):
            self.grid.removeWidget(chip);self.grid.addWidget(chip,i//count,i%count)
            size=34 if artist else (29 if compact else 50);chip.setFixedSize(size,size)
        self.details.setText(('▾' if self.fields_open else '▸')+'   HSV / RGB / HEX')
        self.fields.setVisible(self.fields_open);self.status.setMaximumWidth(300 if artist else 224)
        self.status.setVisible(bool(self.status.text()))
        self.layout().setSizeConstraint(W.QLayout.SetFixedSize);self.layout().activate();self.adjustSize()
        if self.isVisible():self.clamp(self.pos())
    def ring_changed(self,value):
        self.use_ring=value;self.settings.setValue('ring',value);self.set_layout(self.mode)
    def toggle_fields(self):
        self.fields_open=not self.fields_open;self.settings.setValue('fields',self.fields_open);self.set_layout(self.mode)
    def refresh(self):
        for w in (self.square,self.bar,self.ring):
            w.h,w.s,w.v=self.h,self.s,self.v;w.update()
        self.pair.update()
        for group,values in ((self.slots,self.state['slots']),(self.recents,self.state['recent'])):
            for i,w in enumerate(group):
                w.value=values[i] if i<len(values) else None
                w.setToolTip(w.value or 'Save current color');w.update()
        self.edits['HEX'].setText(self.color)
        self.edits['RGB'].setText('  '.join(str(round(v*255)) for v in core.rgb(self.color)))
        self.edits['HSV'].setText(f'{round(self.h*360)}  {round(self.s*100)}  {round(self.v*100)}')
        for m,b in self.modes.items():b.setChecked(m==self.sample_mode)
        self.undo_action.setEnabled(bool(self.undo))
    def mutate(self,fn):
        ok=stable.Palette.mutate(self,fn)
        if not ok:self.report(self.status.text())
        return ok
    def choose(self,color,send=True):
        try:color=core.normalize(color)
        except ValueError as e:self.report(e);return
        if not self.mutate(lambda state:core.remember(state,color)):return
        if self.color!=color:self.previous=self.color
        self.color=color;self.h,self.s,self.v=core.hsv(color)
        if self.selected is not None and self.state['slots'][self.selected]!=color:self.selected=None
        self.refresh()
        try:
            if send:self.bridge.brush(color)
            self.report('');self.bridge.restore_focus()
        except Exception as e:self.report(str(e))
    def enter_value(self,label):
        try:
            value=self.edits[label].text()
            if label!='HEX':
                parts=[int(t) for t in value.replace(',',' ').split()]
                limits=(360,100,100) if label=='HSV' else (255,255,255)
                if len(parts)!=3 or any(not 0<=v<=limit for v,limit in zip(parts,limits)):raise ValueError('Enter three in-range values')
                v=[v/limit for v,limit in zip(parts,limits)]
                value=core.hex_hsv(*v) if label=='HSV' else core.hex_rgb(v)
            self.choose(value)
        except ValueError as e:self.report(e)
    def sv_changed(self,s,v):self.s,self.v=s,v;self.refresh()
    def h_changed(self,h,_):self.h=h;self.refresh()
    def commit_surface(self):self.choose(core.hex_hsv(self.h,self.s,self.v))
    def edit_slots(self,mutator):
        delta=[]
        def edit(st):
            before=st['slots'][:];mutator(st['slots'])
            delta.extend((i,a,b) for i,(a,b) in enumerate(zip(before,st['slots'])) if a!=b)
        if self.mutate(edit) and delta:self.undo=(self.undo+[delta])[-32:]
        self.refresh()
    def slot(self,i,replace=False):
        if replace or self.state['slots'][i] is None:
            self.edit_slots(lambda slots:slots.__setitem__(i,self.color))
        else:
            self.selected=i;self.choose(self.state['slots'][i])
    def reorder(self,a,b):
        if a==b:return
        def move(slots):slots.insert(b,slots.pop(a))
        self.selected=None;self.edit_slots(move)
    def undo_edit(self):
        if not self.undo:return
        change=self.undo[-1]
        def undo(st):
            if any(st['slots'][i]!=after for i,_,after in change):raise ValueError('Swatches changed in another window')
            for i,before,_ in change:st['slots'][i]=before
        if self.mutate(undo):self.undo.pop();self.selected=None;self.refresh()
    def clamp(self,pos):
        screen=G.QGuiApplication.screenAt(pos) or self.screen()
        rect=screen.availableGeometry()
        self.move(max(rect.left(),min(pos.x(),rect.right()-self.width()+1)),max(rect.top(),min(pos.y(),rect.bottom()-self.height()+1)))
    def popup(self):
        try:
            self.state=core.load(self.path)
            if self.color!=self.state['current']:
                self.previous,self.color=self.color,self.state['current'];self.h,self.s,self.v=core.hsv(self.color)
            self.refresh()
        except Exception as e:self.report(e)
        if not self.pinned:self.clamp(G.QCursor.pos()+C.QPoint(9,10))
        self.show();self.raise_()
    def toggle_pin(self):self.pinned=self.pin.isChecked()
    def toggle(self):
        if self.isVisible():self.hide()
        else:self.popup()
    def start_pick(self,mode):
        self.sample_mode=mode;self.refresh()
        if self.input:self.input.arm(False)
    def hideEvent(self,e):
        if self.input:self.input.cancel()
        super().hideEvent(e)
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:self.drag=e.globalPosition().toPoint()-self.pos()
    def mouseMoveEvent(self,e):
        if self.drag is not None and e.buttons()&Qt.LeftButton:self.clamp(e.globalPosition().toPoint()-self.drag)
    def mouseReleaseEvent(self,e):self.drag=None

