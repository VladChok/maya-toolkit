"""ConceptRef: scene-persistent image rigs and session-only viewport paste/drop.

Maya 2025/2026 (PySide6), with PySide2 fallback. No compiled plugins and no scriptJobs.

Rig v6 (P03). Every handle sits outside the transform it drives, so a gesture is applied once:

    CR_x_RIG      view orientation (restRotation); not touched by gestures
      CR_x_MOVE   the frame outline. Select it and use the Move tool: translate only.
        CR_x_TILT_X   tilt handle (rx)               -> CR_x_TILT.rx
        CR_x_TILT     rx (+ internal ry kept by migration)
          CR_x_ROTATE   in-plane rotation handle (rz) -> CR_x_SPIN.rz
          CR_x_SPIN     rz
            CR_x_SIZE     uniform scale k
              CR_x_IMAGE  the picture (GLSL card, imagePlane fallback)
            CR_x_GRIPS    corner scale handles + opacity slider (handlesVisible)

Corner scale is proportional about the image centre. With R0 the unscaled half diagonal,
d = refScale * R0 + sum(corner.tx) is the corner distance and k = d / R0. Each corner handle
sits in a socket placed at d - own tx along its diagonal, so the socket never depends on the
handle that is being dragged and the grip stays exactly at the corner, without feedback.

The frame outline lives on MOVE, its geometry follows TILT/SPIN/SIZE through a transformGeometry
node, so clicking the frame selects MOVE and the Move tool moves the picture 1:1.

The picture is a polygon card with ConceptRefCard.ogsfx: opaque pass, depth write and an ordered
screen-door for opacity/alpha, so meshes behind it stay behind whatever their shader's pass is.
Without the glslShader plugin or OpenGL VP2 the rig falls back to the previous imagePlane.
"""
from pathlib import Path
import hashlib
import math
import uuid
from contextlib import contextmanager

from maya import cmds
try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets

CONTROLS_VERSION = 6
# Old rigs are never rebuilt silently: enable()/Ref+ only report them; reset/orient/lock and the
# menu ask before migrating. Tests set this to False.
MIGRATION_PROMPT = True
SHADER_FILE = Path(__file__).resolve().with_name('ConceptRefCard.ogsfx')
COLOR = (.12, .42, 1)

_filter = None
_popup = None


# --------------------------------------------------------------------------- helpers

@contextmanager
def _undo(label):
    cmds.undoInfo(openChunk=True, chunkName=label)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)


def _lock(node, attrs, lock=True):
    for attr in attrs:
        plug = node + '.' + attr
        if cmds.connectionInfo(plug, isDestination=True):
            cmds.setAttr(plug, keyable=False, channelBox=False)
            continue
        cmds.setAttr(plug, lock=lock, keyable=False, channelBox=False)


_ALL = ['tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz']


def _keep(node, free):
    """Lock every TRS channel except `free`, which stay keyable for the manipulators."""
    _lock(node, [a for a in _ALL if a not in free])
    for attr in free:
        cmds.setAttr(node + '.' + attr, lock=False, keyable=True)


def _style(shape, reference=False):
    cmds.setAttr(shape + '.overrideEnabled', 1)
    cmds.setAttr(shape + '.overrideRGBColors', 1)
    cmds.setAttr(shape + '.overrideColorRGB', *COLOR)
    if cmds.attributeQuery('lineWidth', node=shape, exists=True):
        cmds.setAttr(shape + '.lineWidth', 2)
    if reference:
        cmds.setAttr(shape + '.overrideDisplayType', 2)


def _curve_shape(name, points, parent, reference=False, closed=False, style=True):
    """Linear curve shape created in place with createNode/setAttr only.

    Undo/redo of createNode + setAttr is exact. The previous curve/parent -shape/delete/rename
    sequence (and polyPlane -ch 0 for the card) did not survive Redo of the create chunk.
    """
    points = list(points) + ([points[0]] if closed else [])
    shape = cmds.ls(cmds.createNode('nurbsCurve', name=name, parent=parent), long=True)[0]
    count = len(points)
    cmds.setAttr(shape + '.cc', 1, count - 1, 0, False, 3, list(range(count)), count, count,
                 *points, type='nurbsCurve')
    if style:
        _style(shape, reference)
    return shape


def _curve(name, points, parent, reference=False, closed=False):
    node = _transform(name, parent)
    _curve_shape(name + 'Shape', points, node, reference, closed)
    return node


def _transform(name, parent):
    return cmds.ls(cmds.createNode('transform', name=name, parent=parent), long=True)[0]


def _arrow_points(size, double=False):
    # One consistent outlined arrow; double tips distinguish corner scaling.
    if double:
        points = [(-1, 0), (-.4, .5), (-.4, .18), (.4, .18), (.4, .5), (1, 0),
                  (.4, -.5), (.4, -.18), (-.4, -.18), (-.4, -.5), (-1, 0)]
    else:
        points = [(-.8, -.18), (.1, -.18), (.1, -.5), (1, 0), (.1, .5),
                  (.1, .18), (-.8, .18), (-.8, -.18)]
    return [(x * size, y * size, 0) for x, y in points]


def _rotate_points(center_y, size):
    radius = size * 1.2
    points = [(radius * math.cos(math.radians(a)), center_y + radius * math.sin(math.radians(a)), 0)
              for a in range(45, 316, 9)]
    tip = points[-1]
    angle = math.radians(315)
    tangent = (-math.sin(angle), math.cos(angle))
    normal = (math.cos(angle), math.sin(angle))
    points += [(tip[0] - tangent[0] * size * .65 + normal[0] * size * .35,
                tip[1] - tangent[1] * size * .65 + normal[1] * size * .35, 0), tip,
               (tip[0] - tangent[0] * size * .65 - normal[0] * size * .35,
                tip[1] - tangent[1] * size * .65 - normal[1] * size * .35, 0)]
    return points


def _tilt_points(cx, size):
    points = [(cx + size * .65 * math.cos(math.radians(a)), size * 1.3 * math.sin(math.radians(a)), 0)
              for a in range(45, 316, 9)]
    tip = points[-1]
    return points + [(tip[0] - size * .65, tip[1], 0), tip, (tip[0], tip[1] - size * .65, 0)]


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


def _set_rotation(node, rotation):
    for axis, value in zip('xyz', rotation):
        cmds.setAttr(node + '.r' + axis, lock=False)
        cmds.setAttr(node + '.r' + axis, value)
    _lock(node, ['rx', 'ry', 'rz'])


# --------------------------------------------------------------------------- rig lookup

def _part(root, suffix):
    """Rig parts are linked by message attributes on the RIG, never looked up by name."""
    attr = 'cr' + suffix
    if not cmds.attributeQuery(attr, node=root, exists=True):
        return None
    nodes = cmds.listConnections(root + '.' + attr, source=True, destination=False) or []
    return cmds.ls(nodes[0], long=True)[0] if nodes else None


def _link(root, suffix, node):
    attr = 'cr' + suffix
    if not cmds.attributeQuery(attr, node=root, exists=True):
        cmds.addAttr(root, longName=attr, attributeType='message')
    cmds.connectAttr(node + '.message', root + '.' + attr, force=True)


def _is_v6(root):
    return (cmds.attributeQuery('controlsVersion', node=root, exists=True)
            and cmds.getAttr(root + '.controlsVersion') >= CONTROLS_VERSION and bool(_part(root, 'Move')))


def _main_control(root):
    if _is_v6(root):
        return _part(root, 'Move')
    return next((n for n in cmds.listRelatives(root, allDescendents=True,
                                              type='transform', fullPath=True) or []
                 if cmds.attributeQuery('refScale', node=n, exists=True)), None)


def all_roots():
    return [n for n in cmds.ls('*.conceptRef', objectsOnly=True, long=True, recursive=True) or []
            if cmds.getAttr(n + '.conceptRef')]


def selected_root():
    for node in cmds.ls(selection=True, long=True) or []:
        while node:
            if cmds.attributeQuery('conceptRef', node=node, exists=True):
                return node
            parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
            node = parents[0] if parents else None
    return None


def _selected_roots():
    roots = []
    for node in cmds.ls(selection=True, long=True) or []:
        while node:
            if cmds.attributeQuery('conceptRef', node=node, exists=True):
                if node not in roots:
                    roots.append(node)
                break
            parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
            node = parents[0] if parents else None
    return roots


# --------------------------------------------------------------------------- image drawing

def _card_supported():
    if not SHADER_FILE.is_file():
        return False
    try:
        if not cmds.pluginInfo('glslShader', query=True, loaded=True):
            cmds.loadPlugin('glslShader', quiet=True)
    except RuntimeError:
        return False
    engine = cmds.optionVar(query='vp2RenderingEngine') if cmds.optionVar(exists='vp2RenderingEngine') else 'OpenGL'
    return not str(engine).startswith('DirectX')


def _alpha_mask(path):
    """Grey PNG holding the image alpha, or None for images without alpha."""
    image = QtGui.QImage(str(path))
    if image.isNull() or not image.hasAlphaChannel():
        return None
    alpha = image.convertToFormat(QtGui.QImage.Format_Alpha8)
    try:
        data = bytes(alpha.constBits())
    except TypeError:
        data = alpha.constBits().tobytes()
    mask = QtGui.QImage(data, alpha.width(), alpha.height(), alpha.bytesPerLine(),
                        QtGui.QImage.Format_Grayscale8).copy()
    stat = Path(path).stat()
    key = hashlib.sha1(('%s|%d|%d' % (Path(path).resolve(), stat.st_size, stat.st_mtime_ns)).encode()).hexdigest()[:10]
    folder = Path(cmds.workspace(query=True, rootDirectory=True)) / 'sourceimages' / 'ConceptRef' / 'masks'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ('%s_%s_alpha.png' % (Path(path).stem, key))
    if not target.is_file() and not mask.save(str(target), 'PNG'):
        raise RuntimeError('Could not save alpha mask: ' + str(target))
    return str(target)


def _load_card_shader(shader):
    journal = cmds.undoInfo(query=True, state=True)
    if journal:
        cmds.undoInfo(stateWithoutFlush=False)
    try:
        cmds.setAttr(shader + '.shader', SHADER_FILE.as_posix(), type='string')
    finally:
        if journal:
            cmds.undoInfo(stateWithoutFlush=True)


def _repath_card_shaders():
    """Scenes store the absolute .ogsfx path; point cards at this install when that file is gone."""
    if not SHADER_FILE.is_file():
        return 0
    count = 0
    for root in all_roots():
        for node in _owned_nodes(root):
            if cmds.nodeType(node) != 'GLSLShader':
                continue
            current = cmds.getAttr(node + '.shader') or ''
            if not Path(current).is_file():
                _load_card_shader(node)
                count += 1
    return count


def _image_card(root, token, path, width, height, parent, own):
    card = _transform(token + '_IMAGE', parent)
    shape = cmds.ls(cmds.createNode('mesh', name=token + '_IMAGEShape', parent=card), long=True)[0]
    plane = own(cmds.createNode('polyPlane', name=token + '_cardPlane'))
    for attr, value in (('width', width), ('height', height), ('subdivisionsWidth', 1),
                        ('subdivisionsHeight', 1)):
        cmds.setAttr(plane + '.' + attr, value)
    cmds.setAttr(plane + '.axis', 0, 0, 1)
    cmds.connectAttr(plane + '.output', shape + '.inMesh')
    for attr, value in (('overrideEnabled', 1), ('overrideDisplayType', 2), ('castsShadows', 0),
                        ('receiveShadows', 0), ('primaryVisibility', 0), ('visibleInReflections', 0),
                        ('visibleInRefractions', 0), ('doubleSided', 1), ('motionBlur', 0)):
        if cmds.attributeQuery(attr, node=shape, exists=True):
            cmds.setAttr(shape + '.' + attr, value)
    if cmds.attributeQuery('aiVisibility', node=shape, exists=True):
        cmds.setAttr(shape + '.aiVisibility', 0)
    shader = own(cmds.createNode('GLSLShader', name=token + '_cardShader'))
    # Maya 2026.3: redoing `setAttr .shader` regenerates the uniform attributes, and the later
    # redo of a setAttr/connectAttr on the old uniforms crashes Maya. Keep the shader load out of
    # the journal: undo/redo of createNode then restores the same node with its uniforms intact.
    _load_card_shader(shader)
    group = own(cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=token + '_cardSG'))
    cmds.connectAttr(shader + '.outColor', group + '.surfaceShader', force=True)
    cmds.sets(card, edit=True, forceElement=group)
    image = own(cmds.shadingNode('file', asTexture=True, isColorManaged=True, name=token + '_imageFile'))
    cmds.setAttr(image + '.fileTextureName', str(path), type='string')
    # Raw sampling keeps the file's sRGB values; the card shader linearises them itself.
    cmds.setAttr(image + '.ignoreColorSpaceFileRules', 1)
    cmds.setAttr(image + '.colorSpace', 'Raw', type='string')
    cmds.connectAttr(image + '.outColor', shader + '.ImageTex', force=True)
    mask = _alpha_mask(path)
    if mask:
        mask_file = own(cmds.shadingNode('file', asTexture=True, isColorManaged=True, name=token + '_alphaFile'))
        cmds.setAttr(mask_file + '.fileTextureName', mask, type='string')
        cmds.setAttr(mask_file + '.ignoreColorSpaceFileRules', 1)
        cmds.setAttr(mask_file + '.colorSpace', 'Raw', type='string')
        cmds.connectAttr(mask_file + '.outColor', shader + '.MaskTex', force=True)
        cmds.setAttr(shader + '.UseMask', 1)
    return card, shader + '.Opacity'


def _image_plane(token, path, width, height, parent):
    plane, shape = cmds.imagePlane(name=token + '_IMAGE', fileName=str(path), showInAllViews=True)
    plane = cmds.ls(cmds.parent(plane, parent, relative=True)[0], long=True)[0]
    shape = cmds.listRelatives(plane, shapes=True, fullPath=True)[0]
    cmds.setAttr(shape + '.width', width)
    cmds.setAttr(shape + '.height', height)
    cmds.setAttr(shape + '.overrideEnabled', 1)
    cmds.setAttr(shape + '.overrideDisplayType', 2)
    for attr in ('visibleInReflections', 'visibleInRefractions', 'primaryVisibility'):
        if cmds.attributeQuery(attr, node=shape, exists=True):
            cmds.setAttr(shape + '.' + attr, 0)
    return plane, shape + '.alphaGain'


# --------------------------------------------------------------------------- build

def _build(token, path, width, height, opacity=.6, mode=None, parent=None):
    """Create a v6 rig at the identity pose of its parent. Returns the RIG node."""
    half, high = width / 2.0, height / 2.0
    r0 = math.hypot(half, high)
    size = min(half, high) * .12
    mode = mode or ('card' if _card_supported() else 'imagePlane')
    root = cmds.createNode('transform', name=token + '_RIG', parent=parent) if parent else \
        cmds.createNode('transform', name=token + '_RIG')
    root = cmds.ls(root, long=True)[0]
    cmds.addAttr(root, longName='conceptRef', attributeType='bool', defaultValue=True)
    cmds.addAttr(root, longName='sourceImage', dataType='string')
    cmds.setAttr(root + '.sourceImage', str(path), type='string')
    cmds.addAttr(root, longName='controlsVersion', attributeType='long')
    cmds.setAttr(root + '.controlsVersion', CONTROLS_VERSION)
    cmds.addAttr(root, longName='imageMode', dataType='string')
    cmds.setAttr(root + '.imageMode', mode, type='string')
    cmds.addAttr(root, longName='restRotation', attributeType='double3')
    for axis in 'XYZ':
        cmds.addAttr(root, longName='restRotation' + axis, attributeType='double', parent='restRotation')
    for attr, value in (('baseWidth', width), ('baseHeight', height)):
        cmds.addAttr(root, longName=attr, attributeType='double')
        cmds.setAttr(root + '.' + attr, value, lock=True)
    cmds.addAttr(root, longName='rigNodes', attributeType='message', multi=True, indexMatters=False)
    owned = []

    def own(node):
        cmds.connectAttr(node + '.message', root + '.rigNodes', nextAvailable=True)
        owned.append(node)
        return node

    def util(kind, suffix, **values):
        node = own(cmds.createNode(kind, name=token + suffix))
        for attr, value in values.items():
            cmds.setAttr(node + '.' + attr, value)
        return node

    # Frame: MOVE carries translation only. Its outline is driven from the template below.
    move = _transform(token + '_MOVE', root)
    _link(root, 'Move', move)
    cmds.addAttr(move, longName='refRoot', attributeType='message')
    cmds.connectAttr(root + '.message', move + '.refRoot')
    cmds.addAttr(move, longName='refScale', attributeType='double', minValue=.001, defaultValue=1, keyable=True)
    cmds.addAttr(move, longName='imageVisible', attributeType='bool', defaultValue=True, keyable=True)
    cmds.addAttr(move, longName='handlesVisible', attributeType='bool', defaultValue=True, keyable=True)
    cmds.addAttr(move, longName='locked', attributeType='bool', defaultValue=False, keyable=True)
    tilt = _transform(token + '_TILT', move)
    spin = _transform(token + '_SPIN', tilt)
    scaled = _transform(token + '_SIZE', spin)
    grips = _transform(token + '_GRIPS', spin)
    for suffix, node in (('Tilt', tilt), ('Spin', spin), ('Size', scaled), ('Grips', grips)):
        _link(root, suffix, node)

    # Size: d = refScale*R0 + sum(corner tx), k = d / R0.
    base = util('multDoubleLinear', '_baseDist', input2=r0)
    cmds.connectAttr(move + '.refScale', base + '.input1')
    total = util('plusMinusAverage', '_cornerSum')
    dist = util('addDoubleLinear', '_cornerDist')
    cmds.connectAttr(base + '.output', dist + '.input1')
    cmds.connectAttr(total + '.output1D', dist + '.input2')
    limit = util('clamp', '_cornerDistClamp', minR=r0 * .01, maxR=r0 * 1e5)
    cmds.connectAttr(dist + '.output', limit + '.inputR')
    ratio = util('multiplyDivide', '_scaleRatio', operation=2, input2X=r0)
    cmds.connectAttr(limit + '.outputR', ratio + '.input1X')
    k = ratio + '.outputX'
    for axis in 'XYZ':
        cmds.connectAttr(k, scaled + '.scale' + axis)
    margin = util('multDoubleLinear', '_cornerMargin', input2=size * 1.4)
    cmds.connectAttr(move + '.refScale', margin + '.input1')

    # Image.
    if mode == 'card':
        image, opacity_plug = _image_card(root, token, path, width, height, scaled, own)
    else:
        image, opacity_plug = _image_plane(token, path, width, height, scaled)
    _link(root, 'Image', image)
    cmds.connectAttr(move + '.imageVisible', image + '.visibility')
    _lock(image, _ALL)

    # Outline on MOVE, following TILT * SPIN * SIZE.
    outline = [(-half, -high, 0), (half, -high, 0), (half, high, 0), (-half, high, 0)]
    template_shape = _curve_shape(token + '_FRAME_TEMPLATEShape', outline, move, closed=True, style=False)
    cmds.setAttr(template_shape + '.intermediateObject', 1)
    frame_shape = _curve_shape(token + '_FRAMEShape', outline, move, closed=True)
    chain = util('multMatrix', '_frameMatrix')
    for index, node in enumerate((scaled, spin, tilt)):
        cmds.connectAttr(node + '.matrix', chain + '.matrixIn[%d]' % index)
    geo = util('transformGeometry', '_frameGeometry')
    cmds.connectAttr(template_shape + '.local', geo + '.inputGeometry')
    cmds.connectAttr(chain + '.matrixSum', geo + '.transform')
    cmds.connectAttr(geo + '.outputGeometry', frame_shape + '.create', force=True)
    _keep(move, ['tx', 'ty', 'tz'])

    shapes = [frame_shape]

    # Corner scale handles: socket at (d - own tx + margin) along the diagonal.
    for index, (label, sx, sy) in enumerate([('TL', -1, 1), ('TR', 1, 1), ('BL', -1, -1), ('BR', 1, -1)]):
        dx, dy = sx * half / r0, sy * high / r0
        socket = _transform(token + '_SCALE_' + label + '_SOCKET', grips)
        cmds.setAttr(socket + '.rz', math.degrees(math.atan2(dy, dx)))
        knob = _curve(token + '_SCALE_' + label, _arrow_points(size, True), socket)
        cmds.addAttr(knob, longName='refRoot', attributeType='message')
        cmds.connectAttr(root + '.message', knob + '.refRoot')
        cmds.connectAttr(knob + '.tx', total + '.input1D[%d]' % index)
        own_tx = util('plusMinusAverage', '_scale%sSocketDist' % label, operation=2)
        cmds.connectAttr(limit + '.outputR', own_tx + '.input1D[0]')
        cmds.connectAttr(knob + '.tx', own_tx + '.input1D[1]')
        with_margin = util('addDoubleLinear', '_scale%sSocketMargin' % label)
        cmds.connectAttr(own_tx + '.output1D', with_margin + '.input1')
        cmds.connectAttr(margin + '.output', with_margin + '.input2')
        place = util('multiplyDivide', '_scale%sSocketPlace' % label, input2X=dx, input2Y=dy)
        cmds.connectAttr(with_margin + '.output', place + '.input1X')
        cmds.connectAttr(with_margin + '.output', place + '.input1Y')
        cmds.connectAttr(place + '.outputX', socket + '.tx')
        cmds.connectAttr(place + '.outputY', socket + '.ty')
        cmds.connectAttr(move + '.refScale', knob + '.sx')
        cmds.connectAttr(move + '.refScale', knob + '.sy')
        cmds.connectAttr(move + '.refScale', knob + '.sz')
        cmds.transformLimits(knob, translationX=(-r0 * .95, r0 * 1e4), enableTranslationX=(True, False))
        _lock(socket, _ALL + ['v'])
        _keep(knob, ['tx'])
        _link(root, 'Scale' + label, knob)
        shapes += cmds.listRelatives(knob, shapes=True, fullPath=True)

    # Opacity slider under the bottom edge, following k.
    length = width * .4
    rail = _curve(token + '_OPACITY_RAIL', [(0, 0, 0), (length, 0, 0)], grips, reference=True)
    rail_place = util('multiplyDivide', '_opacityRailPlace', input2X=-length / 2, input2Y=-high - size * 2.2)
    cmds.connectAttr(k, rail_place + '.input1X')
    cmds.connectAttr(k, rail_place + '.input1Y')
    cmds.connectAttr(rail_place + '.outputX', rail + '.tx')
    cmds.connectAttr(rail_place + '.outputY', rail + '.ty')
    for axis in 'xyz':
        cmds.connectAttr(k, rail + '.s' + axis)
    r = width * .018
    knob = _curve(token + '_OPACITY', [(-r, 0, 0), (0, r, 0), (r, 0, 0), (0, -r, 0)], rail, closed=True)
    cmds.addAttr(knob, longName='refRoot', attributeType='message')
    cmds.connectAttr(root + '.message', knob + '.refRoot')
    cmds.transformLimits(knob, translationX=(0, length), enableTranslationX=(True, True))
    remap = util('setRange', '_opacityRange', oldMaxX=length, maxX=1)
    cmds.connectAttr(knob + '.tx', remap + '.valueX')
    cmds.connectAttr(remap + '.outValueX', opacity_plug)
    cmds.setAttr(knob + '.tx', length * min(max(opacity, 0), 1))
    _lock(rail, _ALL + ['v'])
    _keep(knob, ['tx'])
    _link(root, 'Opacity', knob)

    # In-plane rotation: child of TILT, sibling of SPIN, pivot at the image centre.
    rotate = _curve(token + '_ROTATE', _rotate_points(high + size * 3.2, size), tilt)
    cmds.addAttr(rotate, longName='refRoot', attributeType='message')
    cmds.connectAttr(root + '.message', rotate + '.refRoot')
    cmds.connectAttr(rotate + '.rz', spin + '.rz')
    for axis in 'xyz':
        cmds.connectAttr(k, rotate + '.s' + axis)
    _keep(rotate, ['rz'])
    _link(root, 'Rotate', rotate)
    shapes += cmds.listRelatives(rotate, shapes=True, fullPath=True)

    # Tilt about the frame X axis: child of MOVE, sibling of TILT. Outside the spun image.
    tilter = _curve(token + '_TILT_X', _tilt_points(r0 + size * 2.5, size), move)
    cmds.addAttr(tilter, longName='refRoot', attributeType='message')
    cmds.connectAttr(root + '.message', tilter + '.refRoot')
    cmds.connectAttr(tilter + '.rx', tilt + '.rx')
    for axis in 'xyz':
        cmds.connectAttr(k, tilter + '.s' + axis)
    _keep(tilter, ['rx'])
    _link(root, 'TiltHandle', tilter)
    shapes += cmds.listRelatives(tilter, shapes=True, fullPath=True)

    # Handle visibility is independent of the picture.
    for node in (grips, rotate, tilter):
        cmds.connectAttr(move + '.handlesVisible', node + '.visibility')
    # Locked rigs cannot be picked in the viewport (reference display), opacity stays usable.
    lock_display = util('multDoubleLinear', '_lockDisplay', input2=2)
    cmds.connectAttr(move + '.locked', lock_display + '.input1')
    for shape in shapes:
        cmds.connectAttr(lock_display + '.output', shape + '.overrideDisplayType', force=True)

    cmds.setAttr(tilt + '.rotateOrder', 0)
    _keep(tilt, [])
    _keep(spin, [])
    _keep(scaled, [])
    _keep(grips, [])
    _lock(root, ['rx', 'ry', 'rz', 'sx', 'sy', 'sz'])
    return root


# --------------------------------------------------------------------------- public API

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


def create(path, view='current', width=20.0, mode=None):
    """Create a reference rig. Paths stay external; clipboard images are copied to sourceimages."""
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
    with _undo('ConceptRef create'):
        root = _build(token, path, width, height, mode=mode)
        _set_rotation(root, rotation)
        cmds.setAttr(root + '.restRotation', *rotation, type='double3')
        cmds.select(_part(root, 'Move'), replace=True)
    return root


def set_opacity(root, value):
    knob = _part(root, 'Opacity')
    high = cmds.transformLimits(knob, query=True, translationX=True)[1]
    cmds.setAttr(knob + '.tx', high * min(max(float(value), 0.0), 1.0))


def get_opacity(root):
    knob = _part(root, 'Opacity')
    high = cmds.transformLimits(knob, query=True, translationX=True)[1]
    return cmds.getAttr(knob + '.tx') / high


def _bake_scale(root):
    """Fold corner offsets into refScale; the evaluated size does not change."""
    move = _part(root, 'Move')
    width, height = cmds.getAttr(root + '.baseWidth'), cmds.getAttr(root + '.baseHeight')
    r0 = math.hypot(width / 2, height / 2)
    k = cmds.getAttr(_part(root, 'Size') + '.sx')
    for label in ('TL', 'TR', 'BL', 'BR'):
        knob = _part(root, 'Scale' + label)
        locked = cmds.getAttr(knob + '.tx', lock=True)
        cmds.setAttr(knob + '.tx', lock=False)
        cmds.setAttr(knob + '.tx', 0)
        cmds.setAttr(knob + '.tx', lock=locked)
        cmds.transformLimits(knob, translationX=(-r0 * k * .95, r0 * 1e4), enableTranslationX=(True, False))
    cmds.setAttr(move + '.refScale', k)


def _reset_rotation(root):
    root = _ensure_v6(root)
    if not root:
        return False
    for suffix, attr in (('Rotate', 'rz'), ('TiltHandle', 'rx')):
        node = _part(root, suffix)
        locked = cmds.getAttr(node + '.' + attr, lock=True)
        cmds.setAttr(node + '.' + attr, lock=False)
        cmds.setAttr(node + '.' + attr, 0)
        cmds.setAttr(node + '.' + attr, lock=locked)
    tilt = _part(root, 'Tilt')
    cmds.setAttr(tilt + '.ry', lock=False)
    cmds.setAttr(tilt + '.ry', 0)
    cmds.setAttr(tilt + '.ry', lock=True)
    _set_rotation(root, cmds.getAttr(root + '.restRotation')[0])
    return root


def reset_rotation_selected():
    root = selected_root()
    if not root:
        cmds.warning('Select a ConceptRef control, then Reset Rot.')
        return False
    with _undo('ConceptRef reset rotation only'):
        return bool(_reset_rotation(root))


def reset_selected():
    """Return to origin/cardinal orientation; keep exact evaluated scale/opacity."""
    root = selected_root()
    if not root:
        cmds.warning('Select a ConceptRef control, then Reset Ref.')
        return False
    with _undo('ConceptRef reset position and rotation'):
        root = _reset_rotation(root)
        if not root:
            return False
        move = _part(root, 'Move')
        for node in (root, move):
            for axis in 'xyz':
                locked = cmds.getAttr(node + '.t' + axis, lock=True)
                cmds.setAttr(node + '.t' + axis, lock=False)
                cmds.setAttr(node + '.t' + axis, 0)
                cmds.setAttr(node + '.t' + axis, lock=locked)
        cmds.select(move, replace=True)
    return True


def _apply_lock(root, state):
    move = _part(root, 'Move')
    cmds.setAttr(move + '.locked', bool(state))
    for node, attrs in ((move, ['tx', 'ty', 'tz']), (_part(root, 'Rotate'), ['rz']),
                        (_part(root, 'TiltHandle'), ['rx'])) + tuple(
            (_part(root, 'Scale' + label), ['tx']) for label in ('TL', 'TR', 'BL', 'BR')):
        for attr in attrs:
            cmds.setAttr(node + '.' + attr, lock=bool(state))


def toggle_lock():
    """Lock the selected references against accidental moves, or unlock all when none is selected."""
    roots = _selected_roots()
    with _undo('ConceptRef lock'):
        if roots:
            roots = [_ensure_v6(r) for r in roots]
            state = not all(cmds.getAttr(_part(r, 'Move') + '.locked') for r in roots if r)
            for root in roots:
                if root:
                    _apply_lock(root, state)
            if state:
                cmds.select(clear=True)
        else:
            roots = [r for r in all_roots() if _is_v6(r) and cmds.getAttr(_part(r, 'Move') + '.locked')]
            for root in roots:
                _apply_lock(root, False)
            state = False
    cmds.inViewMessage(amg='ConceptRef: %d reference(s) %s' % (len(roots), 'locked' if state else 'unlocked'),
                       pos='topCenter', fade=True)
    return state


def toggle_handles():
    """Show/hide handles on the selected references (all references when none is selected)."""
    selected = _selected_roots()
    roots = [_ensure_v6(r) for r in selected] if selected else [r for r in all_roots() if _is_v6(r)]
    roots = [r for r in roots if r]
    if not roots:
        return None
    with _undo('ConceptRef handles'):
        state = not all(cmds.getAttr(_part(r, 'Move') + '.handlesVisible') for r in roots)
        for root in roots:
            cmds.setAttr(_part(root, 'Move') + '.handlesVisible', state)
    return state


def orient(view):
    root = selected_root()
    if not root:
        cmds.warning('Select a ConceptRef frame or opacity handle first.')
        return
    with _undo('ConceptRef orient'):
        root = _ensure_v6(root)
        if not root:
            return
        rotation = _view_rotation(view)
        _set_rotation(root, rotation)
        cmds.setAttr(root + '.restRotation', *rotation, type='double3')


def remove_selected():
    roots = _selected_roots()
    if roots:
        with _undo('ConceptRef remove'):
            for root in roots:
                _delete_rig(root)


def _owned_nodes(root):
    nodes = []
    for attr in ('rigNodes', 'opacityUtility', 'scaleUtilities'):
        if cmds.attributeQuery(attr, node=root, exists=True):
            nodes += cmds.listConnections(root + '.' + attr, source=True, destination=False) or []
    return [n for n in dict.fromkeys(nodes) if cmds.objExists(n)]


def _delete_rig(root):
    utilities = _owned_nodes(root)
    cmds.delete([root] + utilities)


# --------------------------------------------------------------------------- migration

def _legacy_state(root):
    """Evaluated state of a pre-v6 rig, read from the scene, independent of its version."""
    planes = cmds.ls(root, dag=True, type='imagePlane', long=True) or []
    if not planes:
        cmds.warning('ConceptRef: skipped incomplete reference (missing image plane): ' + root)
        return None
    shape = planes[0]
    plane = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    path = cmds.getAttr(root + '.sourceImage') if cmds.attributeQuery('sourceImage', node=root, exists=True) else ''
    if not path:
        path = cmds.getAttr(shape + '.imageName')
    ctrl = _main_control(root)
    visible = cmds.getAttr(ctrl + '.imageVisible') if ctrl and cmds.attributeQuery(
        'imageVisible', node=ctrl, exists=True) else cmds.getAttr(plane + '.visibility')
    rest = cmds.getAttr(root + '.restRotation')[0] if cmds.attributeQuery(
        'restRotation', node=root, exists=True) else tuple(cmds.getAttr(root + '.rotate')[0])
    return dict(path=path, width=cmds.getAttr(shape + '.width'), height=cmds.getAttr(shape + '.height'),
                opacity=cmds.getAttr(shape + '.alphaGain'), visible=bool(visible),
                image_matrix=cmds.xform(plane, query=True, worldSpace=True, matrix=True),
                root_translate=cmds.getAttr(root + '.translate')[0], root_rotate=cmds.getAttr(root + '.rotate')[0],
                rest=rest, parent=(cmds.listRelatives(root, parent=True, fullPath=True) or [None])[0],
                name=root.rsplit('|', 1)[-1])


def _mat(values):
    return [values[i * 4:i * 4 + 4] for i in range(4)]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _apply_pose(root, image_matrix):
    """Pose a fresh v6 rig so its picture lands on `image_matrix` (world)."""
    from maya.api import OpenMaya as om
    inverse = om.MMatrix(cmds.xform(root, query=True, worldSpace=True, matrix=True)).inverse()
    local = om.MMatrix(image_matrix) * inverse
    rows = [[local.getElement(r, c) for c in range(4)] for r in range(4)]
    scale = math.sqrt(sum(v * v for v in rows[0][:3]))
    rotation = om.MMatrix([[rows[r][c] / scale if c < 3 and r < 3 else (1.0 if r == c == 3 else 0.0)
                            for c in range(4)] for r in range(4)])
    euler = om.MTransformationMatrix(rotation).rotation(asQuaternion=False)
    euler = euler.reorder(om.MEulerRotation.kZXY)
    a, b, c = (math.degrees(v) for v in (euler.z, euler.x, euler.y))
    move = _part(root, 'Move')
    for axis, value in zip('xyz', rows[3][:3]):
        cmds.setAttr(move + '.t' + axis, value)
    cmds.setAttr(move + '.refScale', scale)
    cmds.setAttr(_part(root, 'Rotate') + '.rz', a)
    cmds.setAttr(_part(root, 'TiltHandle') + '.rx', b)
    tilt = _part(root, 'Tilt')
    cmds.setAttr(tilt + '.ry', lock=False)
    cmds.setAttr(tilt + '.ry', c)
    cmds.setAttr(tilt + '.ry', lock=True)
    _bake_scale(root)


def _migrate(root):
    state = _legacy_state(root)
    if not state:
        return None
    token = state['name'][:-4] if state['name'].endswith('_RIG') else state['name']
    _delete_rig(root)
    new = _build(token, state['path'], state['width'], state['height'], opacity=state['opacity'],
                 parent=state['parent'])
    for axis, value in zip('xyz', state['root_translate']):
        cmds.setAttr(new + '.t' + axis, value)
    _set_rotation(new, state['root_rotate'])
    cmds.setAttr(new + '.restRotation', *state['rest'], type='double3')
    _apply_pose(new, state['image_matrix'])
    cmds.setAttr(_part(new, 'Move') + '.imageVisible', state['visible'])
    return new


def old_roots():
    """References built by an older ConceptRef (P02 and earlier) that are not migrated yet."""
    return [n for n in all_roots() if not _is_v6(n)]


def _confirm_migration(count):
    """Old rigs are rebuilt only after the user agrees. MIGRATION_PROMPT=False skips the dialog (tests)."""
    if not MIGRATION_PROMPT or cmds.about(batch=True):
        return True
    answer = cmds.confirmDialog(
        title='ConceptRef P03',
        message=('%d reference(s) use the old ConceptRef rig.\n'
                 'Upgrade to P03 controls? Image, pose, size and opacity are kept; one Undo step.') % count,
        button=['Upgrade', 'Cancel'], defaultButton='Upgrade', cancelButton='Cancel', dismissString='Cancel')
    return answer == 'Upgrade'


def _ensure_v6(root):
    if _is_v6(root):
        return root
    if not _confirm_migration(1):
        cmds.warning('ConceptRef: old reference left unchanged: ' + root)
        return None
    return _migrate(root)


def upgrade_existing(confirm=True):
    """Rebuild every pre-v6 rig as v6 in one Undo step, after confirmation. Migrated rigs are left alone."""
    _repath_card_shaders()
    roots = old_roots()
    if not roots:
        return 0
    if confirm and not _confirm_migration(len(roots)):
        return 0
    selection_ids = cmds.ls(selection=True, uuid=True) or []
    with _undo('ConceptRef upgrade controls'):
        count = sum(bool(_migrate(root)) for root in roots)
        restored = [n for uid in selection_ids for n in (cmds.ls(uid, long=True) or [])]
        if restored:
            cmds.select(restored, replace=True)
        else:
            cmds.select(clear=True)
    return count


# --------------------------------------------------------------------------- input

def _panel():
    for p in (cmds.getPanel(underPointer=True), cmds.getPanel(withFocus=True)):
        if p and cmds.getPanel(typeOf=p) == 'modelPanel':
            return p
    return None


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
    """Install viewport paste/drop. Never migrates: old rigs are only reported (menu: Upgrade old references)."""
    global _filter
    _repath_card_shaders()
    if _filter is None:
        _filter = _ViewportInput(QtWidgets.QApplication.instance())
        QtWidgets.QApplication.instance().installEventFilter(_filter)
    old = len(old_roots())
    note = (' &middot; %d old rig(s): Ref+ right-click &gt; Upgrade old references' % old) if old else ''
    cmds.inViewMessage(amg='ConceptRef: <hl>Ctrl+V / drop image</hl> in viewport' + note, pos='topCenter', fade=True)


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
    _popup.addAction('Show / hide handles (selected, or all)', lambda checked=False: toggle_handles())
    _popup.addAction('Lock / unlock selected (none selected: unlock all)', lambda checked=False: toggle_lock())
    _popup.addAction('Reset rotation only (keep position / scale)', lambda checked=False: reset_rotation_selected())
    _popup.addAction('Reset position / rotation (keep scale)', lambda checked=False: reset_selected())
    _popup.addAction('Upgrade old references (%d)...' % len(old_roots()), lambda checked=False: upgrade_existing())
    _popup.addAction('Remove selected reference', lambda checked=False: remove_selected())
    _popup.popup(QtGui.QCursor.pos())


def run():
    enable()
    choose()
