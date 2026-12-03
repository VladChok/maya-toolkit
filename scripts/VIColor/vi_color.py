"""VI Color P01.2 for Substance 3D Painter / Qt 6."""
import sys
import tempfile
from pathlib import Path
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
import vi_color_core as core

Qt=C.Qt
STYLE='''QWidget#VIColor {background:#202124;color:#e8e8ea;font-family:Segoe UI;font-size:12px; border:1px solid #414247;border-radius:10px;} QLabel {color:#b7b8bf;} QPushButton,QToolButton,QLineEdit {background:#303137;color:#eeeeef;border:1px solid #46474e;border-radius:5px;padding:4px;min-width:0px;min-height:0px;} QPushButton:hover,QToolButton:hover {border-color:#b0b1b7;} QToolButton:checked,QPushButton:checked {background:#51535c;} QPushButton:disabled {color:#666;} QLineEdit {selection-background-color:#626875;}'''

class Surface(W.QWidget):
    changed=C.Signal(float,float); committed=C.Signal()
    def __init__(self,hue=False):
        super().__init__(); self.is_hue=hue; self.h=0.; self.s=0.; self.v=0.; self.setFixedSize(20 if hue else 244,244); self.setCursor(Qt.CursorShape.CrossCursor)
    def paintEvent(self,e):
        p=G.QPainter(self); p.setRenderHint(G.QPainter.RenderHint.Antialiasing); r=self.rect().adjusted(1,1,-1,-1)
        if self.is_hue:
            grad=G.QLinearGradient(0,1,0,self.height()-1)
            for i in range(7): grad.setColorAt(i/6,G.QColor.fromHsvF((i%6)/6,1,1))
            p.fillRect(r,grad); y=1+self.h*(self.height()-3); p.setPen(G.QPen(G.QColor('white'),2)); p.drawRect(C.QRectF(1,y-3,self.width()-3,6))
        else:
            grad=G.QLinearGradient(1,0,self.width()-1,0); grad.setColorAt(0,G.QColor('white')); grad.setColorAt(1,G.QColor.fromHsvF(self.h%1,1,1)); p.fillRect(r,grad)
            shade=G.QLinearGradient(0,1,0,self.height()-1); shade.setColorAt(0,G.QColor(0,0,0,0)); shade.setColorAt(1,G.QColor('black')); p.fillRect(r,shade)
            pt=C.QPointF(1+self.s*(self.width()-3),1+(1-self.v)*(self.height()-3)); p.setPen(G.QPen(G.QColor('black'),3)); p.drawEllipse(pt,5,5); p.setPen(G.QPen(G.QColor('white'),1.5)); p.drawEllipse(pt,5,5)
    def pick(self,e):
        x=max(0,min(1,(e.position().x()-1)/(self.width()-3))); y=max(0,min(1,(e.position().y()-1)/(self.height()-3))); self.changed.emit(min(y,.999999) if self.is_hue else x,1-y)
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton: self.pick(e)
    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.MouseButton.LeftButton: self.pick(e)
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton: self.pick(e); self.committed.emit()

class ScreenOverlay(W.QWidget):
    def __init__(self,screen,pix,session):
        super().__init__(None,Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint); self.pix=pix; self.img=pix.toImage(); self.session=session; self.setGeometry(screen.geometry()); self.setMouseTracking(True); self.setCursor(Qt.CursorShape.CrossCursor); self.pos=None
    def sample(self,pos):
        x=max(0,min(self.img.width()-1,int(pos.x()*self.img.width()/max(1,self.width())))); y=max(0,min(self.img.height()-1,int(pos.y()*self.img.height()/max(1,self.height())))); return self.img.pixelColor(x,y)
    def paintEvent(self,e):
        p=G.QPainter(self); p.drawPixmap(self.rect(),self.pix,self.pix.rect());
        if self.pos is not None:
            col=self.sample(self.pos); x=min(max(0,int(self.pos.x())+18),max(0,self.width()-134)); y=min(max(0,int(self.pos.y())+18),max(0,self.height()-42)); p.fillRect(x,y,132,40,G.QColor('#222222')); p.fillRect(x+5,y+5,30,30,col); p.setPen(G.QColor('white')); p.drawText(x+42,y+25,col.name().upper())
    def mouseMoveEvent(self,e): self.pos=e.position(); self.update()
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton: self.session.finish(self.sample(e.position()).name())
        elif e.button()==Qt.MouseButton.RightButton: self.session.finish(None)
    def keyPressEvent(self,e):
        if e.key()==Qt.Key.Key_Escape: self.session.finish(None)

class ScreenSession:
    def __init__(self,callback): self.callback=callback; self.overlays=[]; self.done=False
    def start(self):
        shots=[(s,s.grabWindow(0)) for s in G.QGuiApplication.screens()]
        if not shots or any(p.isNull() for s,p in shots): raise RuntimeError('Screen capture unavailable')
        self.overlays=[ScreenOverlay(s,p,self) for s,p in shots]
        for w in self.overlays: w.show(); w.raise_()
        w=next((w for w in self.overlays if w.geometry().contains(G.QCursor.pos())),self.overlays[0]); w.activateWindow(); w.setFocus()
    def finish(self,color):
        if self.done: return
        self.done=True
        for w in self.overlays: w.hide(); w.deleteLater()
        self.overlays=[]; self.callback(color)

class PainterAdapter:
    def __init__(self,sp): self.sp=sp
    def channel_image(self):
        """Read the composited, unlit Base Color for the active single-tile stack."""
        from substance_painter import export
        stack = self.sp.textureset.get_active_stack()
        if self.sp.textureset.ChannelType.BaseColor not in stack.all_channels():
            raise ValueError("This texture set has no Base Color")
        if stack.material().has_uv_tiles():
            raise ValueError("UV tiles: use Painter's native channel picker")
        preset = "VI Base Color"
        channels = [
            dict(destChannel=c, srcChannel=c, srcMapType="documentMap", srcMapName="basecolor")
            for c in "RGB"
        ]
        with tempfile.TemporaryDirectory(prefix="vi-base-") as folder:
            result = export.export_project_textures({
                "exportPath": folder, "exportShaderParams": False,
                "defaultExportPreset": preset,
                "exportPresets": [{"name": preset, "maps": [{
                    "fileName": "VI_$colorSpace", "channels": channels,
                    "parameters": {"fileFormat": "png", "bitDepth": "8", "dithering": False},
                }]}],
                "exportList": [{"rootPath": str(stack)}],
                "exportParameters": [{"parameters": {"paddingAlgorithm": "infinite",
                                                      "fileFormat": "png", "bitDepth": "8",
                                                      "dithering": False}}],
            })
            if result.status != export.ExportStatus.Success:
                raise ValueError("Base Color export cancelled")
            files = [Path(path) for paths in result.textures.values() for path in paths]
            if len(files) != 1:
                raise ValueError("Expected one Base Color map")
            path = files[0]
            image = G.QImage(str(path))
            if image.isNull():
                raise ValueError("Could not read the Base Color map")
            srgb = G.QColorSpace(G.QColorSpace.NamedColorSpace.SRgb)
            if image.colorSpace().isValid():
                image = image.convertedToColorSpace(srgb)
            elif path.stem.casefold() == "vi_":
                # Painter's legacy RGB document-map export has no profile or token.
                # Keep that distinction visible when the project supplies neither.
                image.setText("vi-color-space", "Untagged RGB · sRGB assumed")
            elif path.stem.casefold() not in ("vi_srgb", "vi_srgb texture", "vi_utility - srgb - texture"):
                raise ValueError("Cannot verify export color space: " + path.stem[3:])
            if image.isNull():
                raise ValueError("Cannot convert the Base Color map to sRGB")
            return image

    def brush_hex_editor(self):
        """Bridge to the open native brush editor only in its verified sRGB context."""
        sp = self.sp
        stack = sp.textureset.get_active_stack()
        nodes = sp.layerstack.get_selected_nodes(stack)
        if (len(nodes) != 1 or not isinstance(nodes[0], sp.layerstack.PaintLayerNode)
                or sp.layerstack.get_selection_type(nodes[0]) != sp.layerstack.SelectionType.Content):
            raise ValueError("Select the content of one Paint Layer")
        matches = [w for w in W.QApplication.topLevelWidgets() if w.isVisible()
                   and w.metaObject().className() == "Alg::ColorWidget"
                   and w.windowTitle().casefold() == "base color color"]
        if len(matches) != 1:
            raise ValueError("Open the brush Base color swatch first")
        editor = matches[0]
        space = editor.findChild(W.QComboBox, "displaytransformsCombobox")
        if space is None or not space.isVisible() or space.currentText().strip().casefold() != "srgb":
            raise ValueError("Choose sRGB in the native color editor")
        fields = [w for w in editor.findChildren(W.QLineEdit, "colorHexa")
                  if w.isVisible() and w.isEnabled() and not w.isReadOnly()]
        if len(fields) != 1:
            raise ValueError("Native hex editor unavailable")
        return fields[0]
    def source(self):
        sp=self.sp; stack=sp.textureset.get_active_stack(); nodes=sp.layerstack.get_selected_nodes(stack)
        if len(nodes)!=1 or not isinstance(nodes[0],sp.layerstack.FillLayerNode): raise ValueError('Select one Fill Layer')
        if sp.layerstack.get_selection_type(nodes[0]) != sp.layerstack.SelectionType.Content: raise ValueError('Select layer content, not mask')
        src=nodes[0].get_source(sp.textureset.ChannelType.BaseColor)
        if not isinstance(src,sp.source.SourceUniformColor): raise ValueError('Base Color must already be a uniform color; texture preserved')
        return src
    def read(self): return core.hex_rgb(self.source().get_color().sRGB)
    def apply(self,color):
        cm=self.sp.colormanagement; self.source().set_color(cm.Color(*core.rgb(color),cm.GenericColorSpace.sRGB))

class MapView(W.QWidget):
    picked = C.Signal(str)

    def __init__(self, image, parent, source="Base Color"):
        super().__init__(parent, Qt.WindowType.Tool)
        self.image = image
        self.source = source
        self.setWindowTitle(source + " · " + (image.text("vi-color-space") or "sRGB"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.resize(384, 384)

    def image_rect(self):
        size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return W.QStyle.alignedRect(Qt.LayoutDirection.LeftToRight, Qt.AlignmentFlag.AlignCenter, size, self.rect())

    def paintEvent(self, event):
        painter = G.QPainter(self)
        painter.fillRect(self.rect(), G.QColor("#212225"))
        painter.drawImage(self.image_rect(), self.image)

    def mousePressEvent(self, event):
        rect = self.image_rect()
        pos = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton and rect.contains(pos):
            x = (pos.x() - rect.x()) * self.image.width() // rect.width()
            y = (pos.y() - rect.y()) * self.image.height() // rect.height()
            self.picked.emit(self.image.pixelColor(x, y).name())
            self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class Palette(W.QWidget):
    def __init__(self,adapter=None,parent=None):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setObjectName('VIColor')
        self.setWindowTitle('VI Color')
        self.setStyleSheet(STYLE)
        self.adapter = adapter
        self.path = core.state_path()
        self.session = self.map_view = self.drag = None
        self.pinned = False
        self.state = {'slots': [None]*16, 'recent': [], 'current': core.DEFAULT}
        self.load_error = ''
        try:
            self.state = core.load(self.path)
        except Exception as error:
            self.load_error = str(error)
        self.color = self.previous = self.state['current']
        self.h, self.s, self.v = core.hsv(self.color)

        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)
        def line():
            row = W.QHBoxLayout()
            row.setSpacing(4)
            layout.addLayout(row)
            return row

        row = line()
        title = W.QLabel('VI Color')
        title.setStyleSheet('font-size:15px;font-weight:600;color:#f2f2f4')
        row.addWidget(title)
        row.addStretch()
        self.pin = self.tool('⚲', 'Pin palette', self.toggle_pin)
        self.pin.setCheckable(True)
        row.addWidget(self.pin)
        self.dismiss = self.tool('×', 'Close palette (Esc)', self.hide)
        row.addWidget(self.dismiss)
        self.escape_shortcut = G.QShortcut(G.QKeySequence('Esc'), self)
        self.escape_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.escape_shortcut.activated.connect(self.hide)

        row = line()
        self.sv, self.hue = Surface(), Surface(True)
        self.sv.setFixedSize(244, 244)
        self.hue.setFixedSize(20, 244)
        row.addWidget(self.sv)
        row.addWidget(self.hue)
        self.sv.changed.connect(self.set_sv)
        self.hue.changed.connect(self.set_hue)
        self.sv.committed.connect(self.commit)
        self.hue.committed.connect(self.commit)

        row = line()
        self.preview = self.tool('', 'Swap colors', self.swap)
        self.preview.setFixedWidth(32)
        row.addWidget(self.preview)
        self.hex = W.QLineEdit()
        self.hex.setAccessibleName('sRGB hex')
        self.hex.setToolTip('sRGB hex · paste and press Enter')
        self.hex.setMaxLength(7)
        self.hex.setMinimumWidth(75)
        self.hex.returnPressed.connect(self.enter_hex)
        row.addWidget(self.hex)
        row.addWidget(self.tool('⧉', 'Copy sRGB hex', self.copy))
        picker = self.tool('⌖', 'Pick display RGB · right click to open a reference image', self.pick)
        picker.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        picker.customContextMenuRequested.connect(lambda _: self.open_reference())
        row.addWidget(picker)
        if adapter:
            row.addWidget(self.tool('▦', 'Sample texture set Base Color (2D)', self.pick_map))
        layout.addWidget(W.QLabel('History'))
        self.recents, self.slots = [], []
        for group, total in ((self.recents, 8), (self.slots, 16)):
            if group is self.slots:
                layout.addWidget(W.QLabel('Palette'))
            for i in range(total):
                if i % 8 == 0:
                    row = line()
                is_slot = group is self.slots
                action = self.slot if is_slot else self.recent
                b = self.button('', lambda i=i, action=action: action(i))
                b.setFixedSize(30, 30 if is_slot else 20)
                if is_slot:
                    b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                    b.customContextMenuRequested.connect(lambda _, i=i: self.slot(i, True))
                group.append(b)
                row.addWidget(b)
        if adapter:
            row = line()
            row.addWidget(W.QLabel('Fill'))
            row.addStretch()
            row.addWidget(self.tool('↓', 'Read selected uniform Fill Base Color', self.read_fill))
            row.addWidget(self.tool('↑', 'Apply to selected uniform Fill Base Color', self.apply_fill))
            self.auto = W.QCheckBox('Auto')
            self.auto.setStyleSheet('color:#ccc')
            self.auto.setToolTip('Apply committed colors to the selected uniform Fill')
            row.addWidget(self.auto)
            row.addSpacing(4)
            row.addWidget(W.QLabel('Brush'))
            row.addWidget(self.tool('↓', 'Read open brush Base Color (sRGB)', self.read_brush))
            row.addWidget(self.tool('↑', 'Apply to open brush Base Color (sRGB)', self.apply_brush))
        self.status = W.QLabel('sRGB')
        self.status.setFixedWidth(268)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.refresh()
        if self.load_error:
            self.status.setText('Palette read error: ' + self.load_error)
        self.setFixedWidth(layout.sizeHint().width())

    def tool(self, symbol, label, callback):
        button = self.button(symbol, callback)
        button.setToolTip(label)
        button.setAccessibleName(label)
        button.setStyleSheet('font-family:"Segoe UI Symbol";font-size:16px;padding:0;'
                             'min-height:25px;max-height:25px;min-width:25px')
        button.setFixedSize(27, 27)
        return button

    def hideEvent(self, event):
        if self.map_view is not None:
            self.map_view.close()
        super().hideEvent(event)

    def pick_map(self):
        if self.map_view is not None:
            self.map_view.raise_()
            return
        try:
            self.show_image(self.adapter.channel_image(), "Base Color")
        except Exception as error:
            self.status.setText(str(error))
            return
    def open_reference(self):
        filename, _ = W.QFileDialog.getOpenFileName(self, "Reference image", "", "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)")
        if filename:
            self.load_reference(filename)

    def load_reference(self, filename):
        reader = G.QImageReader(filename)
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            self.status.setText(reader.errorString())
            return
        if image.colorSpace().isValid():
            image = image.convertedToColorSpace(G.QColorSpace.NamedColorSpace.SRgb)
        else:
            image.setText("vi-color-space", "Untagged RGB · sRGB assumed")
        if image.isNull():
            self.status.setText("Cannot convert reference to sRGB")
            return
        self.show_image(image, "Reference")

    def show_image(self, image, source):
        if self.map_view is not None:
            self.map_view.close()
        view = self.map_view = MapView(image, self, source)
        view.destroyed.connect(lambda: self.forget_view(view))
        self.map_view.picked.connect(self.map_picked)
        self.map_view.show()

    def forget_view(self, view):
        if self.map_view is view:
            self.map_view = None

    def map_picked(self, color):
        self.select(color)
        space = self.map_view.image.text("vi-color-space") or "sRGB"
        self.status.setText(self.map_view.source + " · " + space)

    def read_brush(self):
        try:
            field = self.adapter.brush_hex_editor()
            with C.QSignalBlocker(self.auto):
                auto_apply = self.auto.isChecked()
                self.auto.setChecked(False)
                try:
                    self.select(field.text())
                finally:
                    self.auto.setChecked(auto_apply)
            self.status.setText('Brush Base Color · sRGB')
        except Exception as error:
            self.status.setText(str(error))

    def apply_brush(self):
        try:
            field = self.adapter.brush_hex_editor()
            value = self.color[1:]
            field.setText(value)
            field.textEdited.emit(value)
            field.editingFinished.emit()
            self.status.setText('Sent to brush Base Color · sRGB')
        except Exception as error:
            self.status.setText(str(error))

    def button(self,text,fn):
        b=W.QPushButton(text); b.clicked.connect(lambda checked=False:fn()); return b
    def mutate(self,fn):
        try: self.path.parent.mkdir(parents=True,exist_ok=True)
        except OSError as e: self.status.setText('Palette not saved: '+str(e)); return False
        lock=C.QLockFile(str(self.path)+'.lock')
        if not lock.tryLock(200): self.status.setText('Palette busy; retry'); return False
        try:
            state=core.load(self.path); fn(state); core.save(self.path,state); self.state=state; return True
        except Exception as e: self.status.setText('Palette not saved: '+str(e)); return False
        finally: lock.unlock()
    def refresh(self):
        for w in (self.sv,self.hue): w.h,w.s,w.v=self.h,self.s,self.v; w.update()
        self.hex.setText(self.color); self.preview.setStyleSheet(f'background:{self.color};border:2px solid {self.previous};'); self.preview.setToolTip('Current '+self.color+' / previous '+self.previous+'; click to swap')
        for i,b in enumerate(self.recents):
            color=self.state['recent'][i] if i<len(self.state['recent']) else None; self.paint_swatch(b,color,False)
        for b,color in zip(self.slots,self.state['slots']): self.paint_swatch(b,color,True)
    def paint_swatch(self,b,color,slot):
        b.setText('+' if slot and not color else '')
        height = 28 if slot else 18
        b.setStyleSheet(f'background:{color or "#2a2b30"};border:1px solid #55565c;'
                       f'border-radius:4px;padding:0;min-height:{height}px;max-height:{height}px;'
                       'min-width:28px;max-width:28px')
        b.setToolTip((color + ' · Shift: replace · Right click: clear') if color and slot
                     else (color or ('Save current color' if slot else 'Empty')))
        b.setEnabled(bool(color) or slot)
    def set_sv(self,s,v): self.s,self.v=s,v; self.color=core.hex_hsv(self.h,s,v); self.refresh()
    def set_hue(self,h,_): self.h=h; self.color=core.hex_hsv(h,self.s,self.v); self.refresh()
    def select(self,color):
        self.color=core.normalize(color); h,self.s,self.v=core.hsv(self.color); self.h=h if self.s else self.h; self.commit()
    def commit(self):
        old=self.state['current'];
        if old!=self.color: self.previous=old
        saved = self.mutate(lambda st:core.remember(st,self.color))
        self.refresh()
        if not saved: return
        if self.adapter and self.auto.isChecked(): self.apply_fill()
    def slot(self,i,delete=False):
        replace=bool(W.QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier); result=[]
        if self.mutate(lambda st:result.append(core.slot_action(st,i,self.color,replace,delete))):
            self.refresh();
            if result[0]: self.select(result[0])
    def recent(self,i):
        if i<len(self.state['recent']): self.select(self.state['recent'][i])
    def swap(self): self.select(self.previous)
    def enter_hex(self):
        try: self.select(self.hex.text())
        except ValueError as e: self.status.setText(str(e)); self.refresh()
    def copy(self): W.QApplication.clipboard().setText(self.color); self.status.setText('Copied '+self.color)
    def pick(self):
        if self.session: return
        self.session=ScreenSession(self.picked)
        try: self.session.start()
        except Exception as e: self.session.finish(None); self.status.setText(str(e))
    def picked(self,color):
        self.session=None; self.raise_(); self.activateWindow()
        if color:
            self.status.setText('Screen sample · display RGB, not raw Base Color'); self.select(color)
    def read_fill(self):
        try:
            c=self.adapter.read(); enabled=self.auto.isChecked(); self.auto.setChecked(False)
            try: self.select(c)
            finally: self.auto.setChecked(enabled)
            self.status.setText('Read uniform Base Color (sRGB)')
        except Exception as e: self.status.setText(str(e))
    def apply_fill(self):
        try: self.adapter.apply(self.color); self.status.setText('Applied to selected uniform Fill')
        except Exception as e: self.status.setText(str(e))
    def toggle_pin(self):
        self.pinned=self.pin.isChecked(); self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,self.pinned); self.show()
    def popup(self):
        try: self.state=core.load(self.path); self.color=self.state['current']; self.h,self.s,self.v=core.hsv(self.color); self.refresh()
        except Exception as e: self.status.setText(str(e))
        if not self.pinned:
            pt=G.QCursor.pos(); screen=G.QGuiApplication.screenAt(pt) or G.QGuiApplication.primaryScreen(); r=screen.availableGeometry(); self.adjustSize(); self.move(max(r.left(),min(pt.x()+8,r.right()-self.width()+1)),max(r.top(),min(pt.y()+8,r.bottom()-self.height()+1)))
        self.show(); self.raise_(); self.activateWindow()
    def toggle_popup(self):
        if self.session is not None: return
        if self.isVisible(): self.hide()
        else: self.popup()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key.Key_Escape: self.hide()
        else: super().keyPressEvent(e)
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton: self.drag=e.globalPosition().toPoint()-self.frameGeometry().topLeft()
    def mouseMoveEvent(self,e):
        if self.drag is not None and e.buttons() & Qt.MouseButton.LeftButton: self.move(e.globalPosition().toPoint()-self.drag)
    def mouseReleaseEvent(self,e): self.drag=None

_panel=None; _action=None

def start_plugin():
    global _panel,_action
    if _panel is not None: return
    import substance_painter as sp
    import substance_painter.ui, substance_painter.layerstack, substance_painter.textureset, substance_painter.source, substance_painter.colormanagement
    parent=sp.ui.get_main_window(); _panel=Palette(PainterAdapter(sp),parent)
    _action=G.QAction('VI Color',_panel); _action.setShortcut(G.QKeySequence('Ctrl+Alt+Shift+C')); _action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut); _action.triggered.connect(_panel.toggle_popup)
    try: sp.ui.add_action(sp.ui.ApplicationMenu.Edit,_action)
    except Exception:
        _panel.deleteLater(); _panel=None; _action=None; raise

def close_plugin():
    global _panel,_action
    import substance_painter.ui as ui
    if _panel and _panel.session: _panel.session.finish(None)
    if _action: ui.delete_ui_element(_action)
    if _panel: _panel.hide(); _panel.deleteLater()
    _panel=None; _action=None

if __name__=='__main__':
    app=W.QApplication(sys.argv); panel=Palette(); panel.popup(); app.setQuitOnLastWindowClosed(True); sys.exit(app.exec())
