"""VP2 overlap repro for ConceptRef: same scene and cameras for P02 (imagePlane) and P03 (card).

    import runpy; V = runpy.run_path(r'<repo>/scripts/conceptref/tests/p03_vp2_repro.py')
    V['build'](version='p02', shader=r'D:/path/our_shader.ogsfx', technique='...')   # "before"
    V['build'](version='p03', shader=r'D:/path/our_shader.ogsfx', technique='...')   # "after"
    V['capture'](r'D:/shots/p03')     # opacity 100/50/0 x oblique/persp/front PNGs from an own panel

Scene: a reference at the origin facing +Z, BACK cube behind it (closer to the oblique camera than
the picture centre, which is what makes per-object sorting fail), BACK_HOLE sphere behind the
transparent band of the PNG, FRONT cube in front and CROSS cylinder through the picture.
`shader` is applied to a NEW material on the test meshes only (a copy: no existing material is
edited). Without a shader, `tests/shaders/uber_surrogate.ogsfx` with its transparent technique
reproduces the transparent-pass case. Runs `cmds.file(new=True)`; refuses unsaved changes unless force.
"""
import importlib.util
import os
import sys

from maya import cmds

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = dict(p03=os.path.join(os.path.dirname(HERE), 'concept_ref.py'),
               p02=os.path.join(HERE, 'fixtures', 'concept_ref_p02.py'))
IMAGES = dict(rgb=os.path.join(HERE, 'images', 'ref_rgb.jpg'), png=os.path.join(HERE, 'images', 'ref_alpha.png'))
SURROGATE = os.path.join(HERE, 'shaders', 'uber_surrogate.ogsfx')
_state = {}


def _load(version):
    name = 'concept_ref_repro_' + version
    spec = importlib.util.spec_from_file_location(name, MODULES[version])
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def set_opacity(value):
    """Drive the rig's own opacity slider (P02 and P03 both expose a CR_*_OPACITY handle)."""
    root = _state['root']
    for node in cmds.ls(root, dag=True, long=True, type='transform'):
        if node.endswith('_OPACITY'):
            low, high = cmds.transformLimits(node, query=True, translationX=True)
            cmds.setAttr(node + '.tx', low + (high - low) * value)
            return


def build(version='p03', image='png', shader=None, technique=None, opacity=.5, force=False):
    if cmds.file(query=True, modified=True) and not force:
        raise RuntimeError('Unsaved changes in the current scene. Save first or build(force=True).')
    cr = _load(version)
    cmds.file(new=True, force=True)
    if not cmds.pluginInfo('glslShader', query=True, loaded=True):
        cmds.loadPlugin('glslShader', quiet=True)
    root = cr.create(IMAGES.get(image, image), view='front', width=20.0)
    cmds.select(clear=True)
    meshes = []
    for name, maker, pos in (('BACK', lambda: cmds.polyCube(w=3, h=3, d=3), (6.5, 1.0, -2.0)),
                             ('BACK_HOLE', lambda: cmds.polySphere(r=1.6), (0, .5, -2.5)),
                             ('FRONT', lambda: cmds.polyCube(w=3, h=3, d=3), (-6, -2.5, 2.5)),
                             ('CROSS', lambda: cmds.polyCylinder(r=1.2, h=6, ax=(0, 0, 1)), (-6.5, 3.0, 0))):
        node = cmds.rename(maker()[0], name)
        cmds.xform(node, translation=pos)
        meshes.append(node)
    path = shader or SURROGATE
    if technique is None and not shader:
        technique = 'Uber_transparent'
    material = cmds.shadingNode('GLSLShader', asShader=True, name='REPRO_SHADER_COPY')
    cmds.setAttr(material + '.shader', path.replace('\\', '/'), type='string')
    if technique:
        cmds.setAttr(material + '.technique', technique, type='string')
    group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='REPRO_SHADER_COPYSG')
    cmds.connectAttr(material + '.outColor', group + '.surfaceShader', force=True)
    cmds.sets(meshes, edit=True, forceElement=group)
    cams = {}
    for name, pos, focal in (('oblique', (24, 3, 12), 30), ('persp', (3, 2, 34), 35)):
        cam = cmds.camera(name='REPRO_' + name.upper())[0]
        cmds.xform(cam, translation=pos)
        cmds.viewLookAt(cam, position=(0, 0, 0))
        cmds.setAttr(cam + '.focalLength', focal)
        cams[name] = cam
    cams['front'] = 'front'
    _state.update(root=root, cams=cams, version=version, image=image)
    set_opacity(opacity)
    return root


def capture(folder, opacities=(1.0, .5, 0.0), size=(960, 600)):
    """Playblast from a dedicated panel window; no global display setting is changed."""
    os.makedirs(folder, exist_ok=True)
    win, panel = 'CR_REPRO_WIN', 'CR_REPRO_PANEL'
    if cmds.modelPanel(panel, exists=True):
        cmds.deleteUI(panel, panel=True)
    if cmds.window(win, exists=True):
        cmds.deleteUI(win)
    cmds.window(win, title='ConceptRef VP2 repro', widthHeight=size)
    cmds.paneLayout()
    cmds.modelPanel(panel, menuBarVisible=False)
    cmds.showWindow(win)
    editor = cmds.modelPanel(panel, query=True, modelEditor=True)
    cmds.modelEditor(editor, edit=True, displayAppearance='smoothShaded', displayTextures=True, grid=False,
                     headsUpDisplay=False, imagePlane=True, rendererName='vp2Renderer')
    files = []
    for value in opacities:
        set_opacity(value)
        for tag, cam in _state['cams'].items():
            cmds.modelPanel(panel, edit=True, camera=cam)
            cmds.setFocus(panel)
            cmds.refresh(force=True)
            path = os.path.join(folder, '%s_%s_a%03d_%s.png' % (_state['version'], _state['image'], value * 100, tag))
            cmds.playblast(frame=[cmds.currentTime(query=True)], format='image', compression='png',
                           completeFilename=path, viewer=False, showOrnaments=False, percent=100,
                           widthHeight=size, offScreen=True, editorPanelName=panel, forceOverwrite=True)
            files.append(path)
    cmds.deleteUI(win)
    return files
