"""ConceptRef: scene-persistent image rigs and session-only viewport paste/drop.

Maya 2025/2026 (PySide6), with PySide2 fallback. No plugins or scriptJobs.
"""
from pathlib import Path
import math
import uuid
from contextlib import contextmanager

from maya import cmds, OpenMayaUI
try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance

_filter = None
_popup = None


@contextmanager
def _undo(label):
    cmds.undoInfo(openChunk=True, chunkName=label)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)


def _curve(name, points, parent=None, reference=False):
    node = cmds.curve(name=name, degree=1, point=points)
    if parent:
        node = cmds.parent(node, parent, relative=True)[0]
    for shape in cmds.listRelatives(node, shapes=True, fullPath=True) or []:
        cmds.setAttr(shape + '.overrideEnabled', 1)
        cmds.setAttr(shape + '.overrideRGBColors', 1)
        cmds.setAttr(shape + '.overrideColorRGB', .12, .42, 1)
        if cmds.attributeQuery('lineWidth', node=shape, exists=True):
            cmds.setAttr(shape + '.lineWidth', 2)
        if reference:
            cmds.setAttr(shape + '.overrideDisplayType', 2)
    return node


def _lock(node, attrs):
    for attr in attrs:
        cmds.setAttr(node + '.' + attr, lock=True, keyable=False, channelBox=False)


def _main_control(root):
    return next((n for n in cmds.listRelatives(root, allDescendents=True,
                                              type='transform', fullPath=True) or []
                 if cmds.attributeQuery('refScale', node=n, exists=True)), None)


def _reference_parts(root):
    """Never pass None to ls: it would search unrelated objects in the scene."""
    ctrl = _main_control(root)
    images = cmds.ls(ctrl, dag=True, type='imagePlane', long=True) if ctrl else []
    if not images:
        cmds.warning('ConceptRef: skipped incomplete reference (missing MOVE/image plane): ' + root)
        return None, None
    return ctrl, images[0]


def _linked_control(root, attr):
    if not cmds.attributeQuery(attr, node=root, exists=True):
        return None
    nodes = cmds.listConnections(root + '.' + attr, source=True, destination=False, type='transform') or []
    return nodes[0] if nodes else None


def _set_rotation(node, rotation):
    for axis, value in zip('xyz', rotation):
        if cmds.connectionInfo(node + '.r' + axis, isDestination=True):
            continue
        cmds.setAttr(node + '.r' + axis, lock=False)
        cmds.setAttr(node + '.r' + axis, value)
    _lock(node, ['rx', 'ry', 'rz'])


def _axis_rotation(node):
    # Snap the plane normal to a cardinal view; never inherit camera roll.
    matrix = cmds.xform(node, query=True, worldSpace=True, matrix=True)
    normal = matrix[8:11]
    axis = max(range(3), key=lambda i: abs(normal[i]))
    if axis == 0:
        return (0, 90 if normal[0] >= 0 else -90, 0)
    if axis == 1:
        return (-90 if normal[1] >= 0 else 90, 0, 0)
    return (0, 0 if normal[2] >= 0 else 180, 0)


def _arrow_points(size, double=False):
    # One consistent outlined arrow; double tips distinguish corner scaling.
    if double:
        points = [(-1,0),(-.4,.5),(-.4,.18),(.4,.18),(.4,.5),(1,0),
                  (.4,-.5),(.4,-.18),(-.4,-.18),(-.4,-.5),(-1,0)]
    else:
        points = [(-.8,-.18),(.1,-.18),(.1,-.5),(1,0),(.1,.5),
                  (.1,.18),(-.8,.18),(-.8,-.18)]
    return [(x*size, y*size, 0) for x, y in points]


def _add_scale_controls(root):
    """Upgrade to v3: four diagonal scales, four movement arrows, locked rotation."""
    ctrl, image = _reference_parts(root)
    if not image:
        return False
    if cmds.attributeQuery('controlsVersion', node=root, exists=True):
        if cmds.getAttr(root + '.controlsVersion') >= 3:
            return _add_rotation_control(root)
    ctrl = _main_control(root)
    images = cmds.ls(ctrl, dag=True, type='imagePlane', long=True) if ctrl else []
    if not images:
        return False
    half = cmds.getAttr(images[0] + '.width') / 2
    high = cmds.getAttr(images[0] + '.height') / 2
    token = root.rsplit('|', 1)[-1].removesuffix('_RIG')
    # Bake the previous handle multiplier into Ref Scale before retiring v2 nodes.
    old_scale = cmds.getAttr(ctrl + '.sx')
    for axis in 'XYZ':
        plug = ctrl + '.scale' + axis
        cmds.setAttr(plug, lock=False)
        for source in cmds.listConnections(plug, source=True, destination=False, plugs=True) or []:
            cmds.disconnectAttr(source, plug)
    if cmds.attributeQuery('scaleUtilities', node=root, exists=True):
        old_nodes = cmds.listConnections(root + '.scaleUtilities', source=True, destination=False) or []
        if old_nodes:
            cmds.delete(old_nodes)
        old_bases = [n for n in cmds.listRelatives(ctrl, children=True, fullPath=True) or []
                     if n.endswith('_SCALE_LEFT_BASE') or n.endswith('_SCALE_RIGHT_BASE')]
        if old_bases:
            cmds.delete(old_bases)
    else:
        cmds.addAttr(root, longName='scaleUtilities', attributeType='message', multi=True)
    cmds.setAttr(ctrl + '.refScale', old_scale)
    utilities = []

    def utility(kind, suffix):
        node = cmds.createNode(kind, name=token + suffix)
        cmds.connectAttr(node + '.message', root + '.scaleUtilities[%d]' % len(utilities), force=True)
        utilities.append(node)
        return node

    motion = cmds.createNode('transform', name=token + '_MOTION', parent=root)
    ctrl = cmds.parent(ctrl, motion, relative=True)[0]
    ctrl = cmds.ls(ctrl, long=True)[0]
    cmds.addAttr(root, longName='motionNode', attributeType='message')
    cmds.connectAttr(motion + '.message', root + '.motionNode')
    if not cmds.attributeQuery('restRotation', node=root, exists=True):
        cmds.addAttr(root, longName='restRotation', attributeType='double3')
        for axis in 'XYZ':
            cmds.addAttr(root, longName='restRotation' + axis, attributeType='double', parent='restRotation')
    cmds.setAttr(root + '.restRotation', *_axis_rotation(root), type='double3')
    factors = []
    radius = math.hypot(half, high)
    size = min(half, high) * .12
    for child in cmds.listRelatives(ctrl, children=True, fullPath=True) or []:
        if child.endswith('_OPACITY_RAIL'):
            cmds.setAttr(child + '.ty', -high - max(half*.36, size*5))
    for label, sx, sy in [('TL',-1,1),('TR',1,1),('BL',-1,-1),('BR',1,-1)]:
        offset = cmds.createNode('transform', name=token + '_SCALE_' + label + '_BASE', parent=ctrl)
        cmds.setAttr(offset + '.tx', sx * (half + size))
        cmds.setAttr(offset + '.ty', sy * (high + size))
        cmds.setAttr(offset + '.rz', math.degrees(math.atan2(sy*high, sx*half)))
        _lock(offset, ['tx','ty','tz','rx','ry','rz','sx','sy','sz','v'])
        knob = _curve(token + '_SCALE_' + label, _arrow_points(size, True), offset)
        cmds.addAttr(knob, longName='refRoot', attributeType='message')
        cmds.connectAttr(root + '.message', knob + '.refRoot')
        _lock(knob, ['ty','tz','rx','ry','rz','sx','sy','sz','v'])
        cmds.transformLimits(knob, translationX=(-radius*.99, radius), enableTranslationX=(True,False))
        divide = utility('multiplyDivide', '_scale' + label + 'Ratio')
        cmds.setAttr(divide + '.operation', 2)
        cmds.setAttr(divide + '.input2X', radius)
        cmds.connectAttr(knob + '.tx', divide + '.input1X')
        add = utility('addDoubleLinear', '_scale' + label + 'Offset')
        cmds.setAttr(add + '.input2', 1)
        cmds.connectAttr(divide + '.outputX', add + '.input1')
        clamp = utility('clamp', '_scale' + label + 'Clamp')
        cmds.setAttr(clamp + '.minR', .01)
        cmds.setAttr(clamp + '.maxR', 1000)
        cmds.connectAttr(add + '.output', clamp + '.inputR')
        factors.append(clamp + '.outputR')
    source = ctrl + '.refScale'
    for index, factor in enumerate(factors):
        product = utility('multDoubleLinear', '_scaleProduct' + str(index))
        cmds.connectAttr(source, product + '.input1')
        cmds.connectAttr(factor, product + '.input2')
        source = product + '.output'
    for axis in 'XYZ':
        cmds.connectAttr(source, ctrl + '.scale' + axis, force=True)
        cmds.setAttr(ctrl + '.scale' + axis, lock=True)
    sums = utility('plusMinusAverage', '_moveSum')
    for index, (label, px, py, axis, angle) in enumerate([
            ('LEFT', -half-size*2.5, 0, 'x', 180), ('RIGHT',half+size*2.5,0,'x',0),
            ('TOP',0,high+size*2.5,'y',90), ('BOTTOM',0,-high-size*2.5,'y',-90)]):
        offset = cmds.createNode('transform', name=token + '_SHIFT_' + label + '_BASE', parent=ctrl)
        cmds.setAttr(offset + '.translate', px, py, 0, type='double3')
        _lock(offset, ['tx','ty','tz','rx','ry','rz','sx','sy','sz','v'])
        # Rotate geometry only, keeping the manipulation axis aligned with the image.
        a = math.radians(angle)
        points = [(x*math.cos(a)-y*math.sin(a), x*math.sin(a)+y*math.cos(a), z)
                  for x,y,z in _arrow_points(size)]
        arrow = _curve(token + '_SHIFT_' + label, points, offset)
        cmds.addAttr(arrow, longName='refRoot', attributeType='message')
        cmds.connectAttr(root + '.message', arrow + '.refRoot')
        _lock(arrow, [p for p in ['tx','ty','tz','rx','ry','rz','sx','sy','sz','v'] if p != 't'+axis])
        cmds.connectAttr(arrow + '.t' + axis, sums + '.input3D[%d].input3D%s' % (index, axis))
    scaled = utility('multiplyDivide', '_moveScaled')
    cmds.connectAttr(sums + '.output3D', scaled + '.input1')
    cmds.connectAttr(ctrl + '.scale', scaled + '.input2')
    cmds.connectAttr(scaled + '.outputX', motion + '.tx')
    cmds.connectAttr(scaled + '.outputY', motion + '.ty')
    for node in [root, ctrl, motion]:
        _lock(node, ['rx','ry','rz'])
    _lock(root, ['sx','sy','sz'])
    for shape in cmds.ls(root, dag=True, type='nurbsCurve', long=True) or []:
        cmds.setAttr(shape + '.overrideColorRGB', .12, .42, 1)
        cmds.setAttr(shape + '.lineWidth', 2)
    if not cmds.attributeQuery('controlsVersion', node=root, exists=True):
        cmds.addAttr(root, longName='controlsVersion', attributeType='long')
    cmds.setAttr(root + '.controlsVersion', 3)
    _add_rotation_control(root)
    return True


def _add_rotation_control(root):
    """Independent local-Z rotation driver with its pivot at the image center."""
    ctrl, image = _reference_parts(root)
    if not image:
        return False
    if _linked_control(root, 'rotationControl'):
        return _add_tilt_control(root)
    half = cmds.getAttr(image + '.width') / 2
    high = cmds.getAttr(image + '.height') / 2
    size = min(half, high) * .12
    radius = size * 1.2
    center_y = high + size * 6
    # A compact circular arrow above the top move arrow, centered rotation pivot.
    points = [(radius*math.cos(math.radians(a)),
               center_y+radius*math.sin(math.radians(a)),0) for a in range(45, 316, 9)]
    tip = points[-1]
    angle = math.radians(315)
    tangent = (-math.sin(angle), math.cos(angle))
    normal = (math.cos(angle), math.sin(angle))
    points += [(tip[0]-tangent[0]*size*.65+normal[0]*size*.35,
                tip[1]-tangent[1]*size*.65+normal[1]*size*.35,0), tip,
               (tip[0]-tangent[0]*size*.65-normal[0]*size*.35,
                tip[1]-tangent[1]*size*.65-normal[1]*size*.35,0)]
    parent = cmds.listRelatives(ctrl, parent=True, fullPath=True)[0]
    name = root.rsplit('|',1)[-1].removesuffix('_RIG') + '_ROTATE'
    control = _curve(name, points, parent)
    cmds.addAttr(control, longName='refRoot', attributeType='message')
    cmds.connectAttr(root + '.message', control + '.refRoot')
    if not cmds.attributeQuery('rotationControl', node=root, exists=True):
        cmds.addAttr(root, longName='rotationControl', attributeType='message')
    cmds.connectAttr(control + '.message', root + '.rotationControl')
    angle_before = cmds.getAttr(ctrl + '.rz')
    cmds.setAttr(ctrl + '.rz', lock=False)
    cmds.connectAttr(control + '.rz', ctrl + '.rz')
    cmds.setAttr(control + '.rz', angle_before)
    cmds.connectAttr(ctrl + '.translate', control + '.translate')
    cmds.connectAttr(ctrl + '.scale', control + '.scale')
    _lock(control, ['tx','ty','tz','rx','ry','sx','sy','sz','v'])
    _lock(ctrl, ['rx','ry','rz'])
    cmds.setAttr(root + '.controlsVersion', 4)
    _add_tilt_control(root)
    return True


def _add_tilt_control(root):
    """Second rotation axis: local X tilts a horizontal reference upright."""
    ctrl, image = _reference_parts(root)
    if not image:
        return False
    if _linked_control(root, 'tiltControl'):
        cmds.setAttr(root + '.controlsVersion', 5)
        return False
    half = cmds.getAttr(image + '.width') / 2
    high = cmds.getAttr(image + '.height') / 2
    size = min(half, high) * .12
    cx = half + size * 6
    # Upright elliptical arrow, distinct from the round in-plane rotate glyph.
    points = [(cx+size*.65*math.cos(math.radians(a)),
               size*1.3*math.sin(math.radians(a)),0) for a in range(45,316,9)]
    tip = points[-1]
    points += [(tip[0]-size*.65,tip[1],0), tip,
               (tip[0],tip[1]-size*.65,0)]
    parent = cmds.listRelatives(ctrl, parent=True, fullPath=True)[0]
    control = _curve(root.rsplit('|',1)[-1].removesuffix('_RIG') + '_TILT_X', points, parent)
    cmds.addAttr(control, longName='refRoot', attributeType='message')
    cmds.connectAttr(root + '.message', control + '.refRoot')
    if not cmds.attributeQuery('tiltControl', node=root, exists=True):
        cmds.addAttr(root, longName='tiltControl', attributeType='message')
    cmds.connectAttr(control + '.message', root + '.tiltControl')
    angle_before = cmds.getAttr(ctrl + '.rx')
    cmds.setAttr(ctrl + '.rx', lock=False)
    cmds.connectAttr(control + '.rx', ctrl + '.rx')
    cmds.setAttr(control + '.rx', angle_before)
    cmds.connectAttr(ctrl + '.translate', control + '.translate')
    cmds.connectAttr(ctrl + '.scale', control + '.scale')
    _lock(control, ['tx','ty','tz','ry','rz','sx','sy','sz','v'])
    _lock(ctrl, ['rx','ry','rz'])
    cmds.setAttr(root + '.controlsVersion', 5)
    return True


def _reset_rotation(root):
    if not _reference_parts(root)[1]:
        return False
    _add_scale_controls(root)
    controls = cmds.listConnections(root + '.rotationControl', source=True, destination=False) or []
    if controls:
        cmds.setAttr(controls[0] + '.rz', 0)
    tilts = cmds.listConnections(root + '.tiltControl', source=True, destination=False) or []
    if tilts:
        cmds.setAttr(tilts[0] + '.rx', 0)
    _set_rotation(_main_control(root), (0,0,0))
    _set_rotation(root, cmds.getAttr(root + '.restRotation')[0])
    return True


def reset_rotation_selected():
    root = selected_root()
    if not root:
        cmds.warning('Select a ConceptRef control, then Reset Rot.')
        return False
    with _undo('ConceptRef reset rotation only'):
        return _reset_rotation(root)


def upgrade_existing():
    roots = [n for n in cmds.ls('*.conceptRef', objectsOnly=True, long=True) or []
             if cmds.getAttr(n + '.conceptRef') and
             (not cmds.attributeQuery('controlsVersion', node=n, exists=True)
              or cmds.getAttr(n + '.controlsVersion') < 5
              or not _linked_control(n, 'rotationControl')
              or not _linked_control(n, 'tiltControl'))]
    if not roots:
        return 0
    # UUIDs survive reparenting the MOVE control during migration.
    selection_ids = cmds.ls(selection=True, uuid=True) or []
    with _undo('ConceptRef upgrade controls'):
        count = sum(bool(_add_scale_controls(root)) for root in roots)
        restored = [n for uid in selection_ids for n in (cmds.ls(uid, long=True) or [])]
        if restored:
            cmds.select(restored, replace=True)
        else:
            cmds.select(clear=True)
    return count


def reset_selected():
    """Return to origin/cardinal orientation; keep exact evaluated scale/opacity."""
    root = selected_root()
    if not root:
        cmds.warning('Select a ConceptRef control, then Reset Ref.')
        return False
    if not _reference_parts(root)[1]:
        return False
    with _undo('ConceptRef reset position and rotation'):
        _add_scale_controls(root)
        ctrl = _main_control(root)
        for node in cmds.listRelatives(ctrl, allDescendents=True, type='transform', fullPath=True) or []:
            if '_SHIFT_' in node.rsplit('|',1)[-1] and not node.endswith('_BASE'):
                for axis in 'xy':
                    if not cmds.getAttr(node + '.t' + axis, lock=True):
                        cmds.setAttr(node + '.t' + axis, 0)
        for node in (root, ctrl):
            for axis in 'xyz':
                cmds.setAttr(node + '.t' + axis, 0)
        _reset_rotation(root)
    return True


def _panel():
    for p in (cmds.getPanel(underPointer=True), cmds.getPanel(withFocus=True)):
        if p and cmds.getPanel(typeOf=p) == 'modelPanel':
            return p
    return None


def _view_rotation(view):
    rotations = {'front': (0, 0, 0), 'side': (0, 90, 0),
                 'top': (-90, 0, 0), 'back': (0, 180, 0)}
    if view in rotations:
        return rotations[view]
    if view != 'current':
        raise ValueError('Unknown view: ' + view)
    panel = _panel()
    if panel:
        camera = cmds.modelPanel(panel, query=True, camera=True)
        return _axis_rotation(camera)
    return rotations['front']


def create(path, view='current', width=20.0):
    """Create free image plane with selectable frame and local-X opacity slider.

    Paths stay external; clipboard images are copied to project sourceimages.
    """
    path = Path(path).expanduser().resolve()
    reader = QtGui.QImageReader(str(path))
    size = reader.size()
    if not path.is_file() or not reader.canRead() or size.width() <= 0:
        raise ValueError('Cannot read image: ' + str(path))
    width = float(width)
    if not math.isfinite(width) or width <= 0:
        raise ValueError('Width must be positive')
    height = width * size.height() / size.width()
    rotation = _view_rotation(view)
    token = 'CR_' + uuid.uuid4().hex[:8]
    x, y = width / 2, height / 2
    with _undo('ConceptRef create'):
        root = cmds.createNode('transform', name=token + '_RIG')
        cmds.addAttr(root, longName='conceptRef', attributeType='bool', defaultValue=True)
        cmds.addAttr(root, longName='sourceImage', dataType='string')
        cmds.setAttr(root + '.sourceImage', str(path), type='string')
        ctrl = _curve(token + '_MOVE', [(-x,-y,0),(x,-y,0),(x,y,0),(-x,y,0),(-x,-y,0)], root)
        cmds.addAttr(ctrl, longName='refRoot', attributeType='message')
        cmds.connectAttr(root + '.message', ctrl + '.refRoot')
        cmds.addAttr(ctrl, longName='imageVisible', attributeType='bool', defaultValue=True, keyable=True)
        cmds.addAttr(ctrl, longName='refScale', attributeType='double', minValue=.001, defaultValue=1, keyable=True)
        for axis in 'XYZ':
            cmds.connectAttr(ctrl + '.refScale', ctrl + '.scale' + axis)
        _lock(ctrl, ['sx','sy','sz'])
        plane, shape = cmds.imagePlane(name=token + '_IMAGE', fileName=str(path),
                                       showInAllViews=True)
        plane = cmds.parent(plane, ctrl, relative=True)[0]
        shape = cmds.listRelatives(plane, shapes=True, fullPath=True)[0]
        cmds.setAttr(shape + '.width', width)
        cmds.setAttr(shape + '.height', height)
        cmds.setAttr(shape + '.overrideEnabled', 1)
        cmds.setAttr(shape + '.overrideDisplayType', 2)
        cmds.connectAttr(ctrl + '.imageVisible', plane + '.visibility')
        for attr in ('visibleInReflections', 'visibleInRefractions', 'primaryVisibility'):
            if cmds.attributeQuery(attr, node=shape, exists=True):
                cmds.setAttr(shape + '.' + attr, 0)
        _lock(plane, ['tx','ty','tz','rx','ry','rz','sx','sy','sz'])
        length = width * .4
        rail = _curve(token + '_OPACITY_RAIL', [(0,0,0),(length,0,0)], ctrl, True)
        cmds.setAttr(rail + '.tx', -length / 2)
        cmds.setAttr(rail + '.ty', -y - width * .08)
        r = width * .018
        knob = _curve(token + '_OPACITY', [(-r,0,0),(0,r,0),(r,0,0),(0,-r,0),(-r,0,0)], rail)
        cmds.transformLimits(knob, translationX=(0,length), enableTranslationX=(True,True))
        _lock(knob, ['ty','tz','rx','ry','rz','sx','sy','sz','v'])
        cmds.addAttr(knob, longName='refRoot', attributeType='message')
        cmds.connectAttr(root + '.message', knob + '.refRoot')
        remap = cmds.createNode('setRange', name=token + '_opacityRange')
        cmds.setAttr(remap + '.oldMaxX', length)
        cmds.setAttr(remap + '.maxX', 1)
        cmds.connectAttr(knob + '.tx', remap + '.valueX')
        cmds.connectAttr(remap + '.outValueX', shape + '.alphaGain')
        # Own the utility node so deletion can remove it without orphaning it.
        cmds.addAttr(root, longName='opacityUtility', attributeType='message')
        cmds.connectAttr(remap + '.message', root + '.opacityUtility')
        cmds.setAttr(knob + '.tx', length * .6)
        cmds.xform(root, worldSpace=True, rotation=rotation)
        _add_scale_controls(root)
        cmds.select(_main_control(root), replace=True)
    return root


def _paths(mime):
    result = []
    if mime.hasUrls():
        result = [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
    elif mime.hasText():
        text = mime.text().strip().strip('"')
        if '\n' not in text:
            result = [text]
    return [p for p in result if Path(p).is_file() and QtGui.QImageReader(p).canRead()]


def _clipboard_file(mime):
    image = QtWidgets.QApplication.clipboard().image()
    if image.isNull():
        return None
    dest = Path(cmds.workspace(query=True, rootDirectory=True)) / 'sourceimages' / 'ConceptRef'
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / ('paste_' + uuid.uuid4().hex + '.png')
    if not image.save(str(path), 'PNG'):
        raise RuntimeError('Could not save clipboard image: ' + str(path))
    return str(path)


def paste(view='current'):
    mime = QtWidgets.QApplication.clipboard().mimeData()
    paths = _paths(mime)
    if not paths and mime.hasImage():
        path = _clipboard_file(mime)
        paths = [path] if path else []
    if not paths:
        return False
    for path in paths:
        create(path, view=view)
    return True


def _picker_panel():
    visible = set(cmds.getPanel(visiblePanels=True) or ())
    panels = [panel for panel in cmds.getPanel(type='modelPanel') or () if panel in visible]
    panel = _panel()
    if panel in panels:
        return panel
    if len(panels) == 1:
        return panels[0]
    if panels:
        editor = cmds.playblast(activeEditor=True)
        if editor:
            return next((panel for panel in panels
                         if cmds.modelPanel(panel, query=True, modelEditor=True) == editor.rsplit('|', 1)[-1]), None)
    return None


def choose(view='current'):
    # The file dialog can take focus away from the viewport that invoked Ref+.
    panel = _picker_panel()
    paths = cmds.fileDialog2(fileMode=4, caption='ConceptRef',
                             fileFilter='Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.exr)')
    for index, path in enumerate(paths or []):
        create(path, view=view)
        if index == 0 and panel and cmds.modelPanel(panel, exists=True):
            # All other viewport filters and panels keep their current values.
            if not cmds.modelEditor(panel, query=True, imagePlane=True):
                cmds.modelEditor(panel, edit=True, imagePlane=True)


def selected_root():
    for node in cmds.ls(selection=True, long=True) or []:
        while node:
            if cmds.attributeQuery('conceptRef', node=node, exists=True):
                return node
            parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
            node = parents[0] if parents else None
    return None


def orient(view):
    root = selected_root()
    if not root:
        cmds.warning('Select a ConceptRef frame or opacity handle first.')
        return
    with _undo('ConceptRef orient'):
        rotation = _view_rotation(view)
        _set_rotation(root, rotation)
        if cmds.attributeQuery('restRotation', node=root, exists=True):
            cmds.setAttr(root + '.restRotation', *rotation, type='double3')


def remove_selected():
    root = selected_root()
    if root:
        with _undo('ConceptRef remove'):
            utility = cmds.listConnections(root + '.opacityUtility', source=True, destination=False) or []
            if cmds.attributeQuery('scaleUtilities', node=root, exists=True):
                utility += cmds.listConnections(root + '.scaleUtilities', source=True, destination=False) or []
            cmds.delete([root] + utility)


def _viewport_widget(widget):
    """Restrict interception to modelPanel ancestry; never editors/text fields."""
    if not isinstance(widget, QtWidgets.QWidget):
        return False
    focus = QtWidgets.QApplication.focusWidget()
    if isinstance(focus, (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit,
                          QtWidgets.QAbstractSpinBox)):
        return False
    names = set()
    while widget:
        names.add(widget.objectName())
        widget = widget.parentWidget()
    return any(p in names for p in cmds.getPanel(type='modelPanel'))


class _ViewportInput(QtCore.QObject):
    def eventFilter(self, obj, event):
        kind = event.type()
        E = QtCore.QEvent
        if kind not in (E.KeyPress, E.ShortcutOverride, E.DragEnter, E.DragMove, E.Drop):
            return False
        if not _viewport_widget(obj):
            return False
        try:
            if kind in (E.KeyPress, E.ShortcutOverride):
                if event.matches(QtGui.QKeySequence.Paste):
                    mime = QtWidgets.QApplication.clipboard().mimeData()
                    if _paths(mime) or mime.hasImage():
                        if kind == E.KeyPress:
                            paste()
                        event.accept()
                        return True
            elif _paths(event.mimeData()):
                if kind == E.Drop:
                    for path in _paths(event.mimeData()):
                        create(path)
                event.acceptProposedAction()
                return True
        except Exception as exc:
            cmds.warning('ConceptRef: ' + str(exc))
            event.accept()
            return True
        return False


def enable():
    global _filter
    upgrade_existing()
    if _filter is None:
        _filter = _ViewportInput(QtWidgets.QApplication.instance())
        QtWidgets.QApplication.instance().installEventFilter(_filter)
    cmds.inViewMessage(amg='ConceptRef: <hl>Ctrl+V / drop image</hl> in viewport', pos='topCenter', fade=True)


def disable():
    global _filter
    if _filter is not None:
        QtWidgets.QApplication.instance().removeEventFilter(_filter)
        _filter.deleteLater()
        _filter = None


def menu():
    """Optional shelf right-click menu. No permanent tool window."""
    global _popup
    _popup = QtWidgets.QMenu()
    for label, callback in [('Paste', paste), ('Choose images...', choose),
                            ('Enable viewport paste / drop', enable),
                            ('Disable viewport paste / drop', disable)]:
        _popup.addAction(label, lambda checked=False, cb=callback: cb())
    _popup.addSeparator()
    for view in ('front', 'side', 'top', 'back', 'current'):
        _popup.addAction('Selected reference: ' + view, lambda checked=False, v=view: orient(v))
    _popup.addSeparator()
    _popup.addAction('Reset rotation only (keep position / scale)', reset_rotation_selected)
    _popup.addAction('Reset position / rotation (keep scale)', reset_selected)
    _popup.addAction('Remove selected reference', remove_selected)
    _popup.popup(QtGui.QCursor.pos())


def run():
    enable()
    choose()
