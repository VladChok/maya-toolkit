"""Read real Maya Viewport 2.0 output against the SID neutral-frame corner colors."""
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image

from ..mirror_texture_transfer import maya
from ..mirror_texture_transfer.files import sha256
from ..shared_asset import require
from . import sid_head as sid, store


def camera_matrix(axis):
    view = np.asarray(axis, dtype=float)
    view /= np.linalg.norm(view)
    right = np.cross([0,1,0],view)
    right /= np.linalg.norm(right)
    matrix = np.identity(4)
    matrix[:3,:3] = [right, np.cross(view,right), view]
    # Same orthographic neutral-head framing as the SID producer's six Blender references.
    matrix[3,:3] = np.array([0.,183.,2.]) + 90*view
    return matrix


def samples_for_camera(fn, om, matrix, colors, labels):
    """Cast through pixel centers and their surrounding footprint into the measured, ordered native mesh."""
    right, up, normal = matrix[:3,:3]
    direction = om.MFloatVector(*(-normal))
    acceleration = fn.autoUniformGridParams()
    colors = colors.reshape(-1,3,3)
    width = 56/sid.SIZE

    def hit(x,y):
        origin = matrix[3,:3] + width*((x+.5-sid.SIZE/2)*right+(sid.SIZE/2-y-.5)*up)
        row = fn.closestIntersection(om.MFloatPoint(*origin),direction,om.MSpace.kWorld,200,False,accelParams=acceleration)
        if row is None or row[2]<0:
            return None
        _,_,face,_,a,b = row
        # Maya's returned pair weights the first and second corners of the oriented triangle.
        color = np.array([a,b,1-a-b]) @ colors[face]
        return sid.srgb(color)*255,labels[face]

    samples = []
    for y in range(8,sid.SIZE-8,8):
        for x in range(8,sid.SIZE-8,8):
            center = hit(x,y)
            if center is None:
                continue
            footprint = [hit(x+dx,y+dy) for dx,dy in ((-2,-2),(-2,2),(2,-2),(2,2))]
            if any(p is None or p[1]!=center[1] or abs(p[0]-center[0]).max()>1 for p in footprint):
                continue
            samples.append([x,y,*np.rint(center[0]).astype(int).tolist(),str(center[1])])
    return samples


def render(cmds, camera, path):
    cmds.setAttr('defaultRenderGlobals.imageFilePrefix',str(path.with_suffix('')),type='string')
    saved = cmds.ogsRender(camera=camera,width=sid.SIZE,height=sid.SIZE,currentFrame=True)
    require(Path(saved)==path and path.is_file(), 'HOLD_SID_HEAD_NATIVE_RENDER')
    with Image.open(path) as image:
        require(image.format=='PNG' and image.size==(sid.SIZE,sid.SIZE),'HOLD_SID_HEAD_NATIVE_IMAGE')
        return np.array(image.convert('RGBA'))


def capture_vertex_colors(cmds, args, hashes):
    from .diagnostic_maya import measure
    data, colors, labels, meta, out = args.project_head
    attach = sid.provenance(args.project_source.parent)
    native, geometry = measure(cmds,data)
    require(geometry['normal_equivalence'] and geometry['vertex_index_identity'], 'HOLD_SID_HEAD_CORNERS')
    shape = native['shape']
    om,_ = maya._api()
    fn = om.MFnMesh(maya._shape(shape))
    groups, slots = fn.getConnectedShaders(0)
    alias = {m['fbx_name']:m['name'] for m in meta['materials']}
    names = []
    for group in groups:
        sg = om.MFnDependencyNode(group).name()
        shader, = cmds.listConnections(sg+'.surfaceShader',s=True,d=False)
        names.append(alias[shader.split(':')[-1]])
    require(len(names)==2 and np.array_equal(np.asarray(names)[list(slots)], labels), 'HOLD_SID_HEAD_FACE_MATERIAL')
    require(list(fn.getColorSetNames())==['Color'] and fn.currentColorSetName()=='Color', 'HOLD_SID_HEAD_COLOR_SET '+str([list(fn.getColorSetNames()),fn.currentColorSetName()]))
    imported = np.array([(c.r,c.g,c.b) for c in fn.getFaceVertexColors(colorSet='Color')])
    corner_error = float(np.max(abs(imported-sid.srgb(colors))))
    require(corner_error<=1/255 and imported.shape==colors.shape, 'HOLD_SID_HEAD_COLOR_SPACE')
    out.mkdir()
    previous_renderer = cmds.getAttr('defaultRenderGlobals.currentRenderer')
    previous_color_display = cmds.getAttr(shape+'.displayColors')
    cam, camera_shape = cmds.camera(orthographic=True,orthographicWidth=56)
    cmds.setAttr(camera_shape+'.backgroundColor',0,0,0)
    cmds.setAttr('defaultRenderGlobals.currentRenderer','mayaHardware2',type='string')
    cmds.setAttr('defaultRenderGlobals.imageFormat',32)
    cmds.colorManagementPrefs(e=True,cmEnabled=False)
    cmds.setAttr('hardwareRenderingGlobals.renderMode',4)       # shaded and textured
    cmds.setAttr('hardwareRenderingGlobals.lightingMode',4)     # full ambient
    cmds.polyOptions(shape,colorMaterialChannel='diffuse',colorShadedDisplay=True)
    cmds.select(clear=True)
    frames = {}
    for name,axis in sid.VIEWS.items():
        matrix = camera_matrix(axis)
        cmds.xform(cam,ws=True,matrix=matrix.ravel().tolist())
        samples = samples_for_camera(fn,om,matrix,colors,labels)
        frame = out/(name+'.png')
        rgba = render(cmds,cam,frame)
        sid.verify_samples(rgba,samples)
        frames[name] = dict(sha256=sha256(frame),samples=samples, matrix=matrix.ravel().tolist(),
                            counts=dict(Counter(r[-1] for r in samples)))
    # A white/grey head or an unrelated image must not satisfy the skin and hair checks.
    front = frames['front']
    require(all(front['counts'].get(slot,0)>=10 for slot in sid.FACES),'HOLD_SID_HEAD_FRONT_COVERAGE')
    cmds.xform(cam,ws=True,matrix=front['matrix'])
    cmds.setAttr(shape+'.displayColors',False)
    control = out/'Front_CPV_Off.png'
    off = render(cmds,cam,control)
    errors = sid.control_errors(off,front['samples'])
    cmds.delete(cam)
    cmds.setAttr(shape+'.displayColors',previous_color_display)
    cmds.setAttr('defaultRenderGlobals.currentRenderer',previous_renderer,type='string')
    proof = dict(status='VERIFIED_NATIVE_CPV_DISPLAY',source_sha256=hashes['project_source'],attachment=attach,
                 maya_api=cmds.about(apiVersion=True), renderer='Maya Hardware 2.0 / ogsRender',
                 display='Diffuse CPV / full ambient / color management off', views=frames,
                 control='DISPLAY_COLORS_OFF_REJECTED',control_sha256=sha256(control),
                 control_median_error_codes=errors,
                 faces=sid.FACES, corners=len(imported), native_srgb_corner_max_error=corner_error,
                 source_color='glTF linear sRGB; neutral-pose AO included', native_color='normalized sRGB-encoded FBX CPV',
                 sample_tolerance_codes=2, rig_assembly='NOT_VERIFIED', artistic_acceptance='NOT_VERIFIED')
    store.save(out/'Display.json',proof)
    return dict(profile='sid-head-neutral-color/1',display_sha256=sha256(out/'Display.json'),
                frames=len(frames),mode='DIAGNOSTIC_ONLY',status=proof['status'])
