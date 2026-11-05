"""Explicit, read-only SID #9 profile. Unreviewed multi-primitive inputs stay on HOLD."""
import numpy as np

from ..mirror_texture_transfer.files import read_bound_json, sha256
from ..portable_clean import copy_checked
from ..shared_asset import artifact, require
from . import store

SOURCE_PIN = '08d1b6dc715fc65e7b6aabcecd20a8b6b0ec6eb12d7546456f0836e63491c449'
RECEIPT = '500b8962c877c1160881ee66055bcf238caf02b0da07058b588eb12b4e305317'
ATTACHMENT = 'a2353fa1845578037181e2600824c0c5b730983aa8e8d963014ee80f357f7b90'
COMPANIONS = {'Head_Receipt.json': RECEIPT, 'part-manifest.json': ATTACHMENT}
FACES = {'P01B_skin': 3768, 'P01B_hair': 16232}
VIEWS = {'front':(0,0,1), 'back':(0,0,-1), 'left':(1,0,0), 'right':(-1,0,0),
         'front3q':(1,.4,2), 'back3q':(-1,.4,-2)}
SIZE = 256


def stage_provenance(source, job, state):
    require(state['source_sha256']==SOURCE_PIN and state['profile']=='INSPECT_ONLY', 'HOLD_SID_HEAD_DIGEST')
    for name, pin in COMPANIONS.items():
        copy_checked(artifact(source.parent, name), job/'inputs'/name, pin)
        state['originals'][name] = pin
        store.pin(job,state,'head_receipt' if name=='Head_Receipt.json' else 'head_attachment',job/'inputs'/name)
    provenance(job/'inputs')


def provenance(folder):
    receipt = read_bound_json(artifact(folder, 'Head_Receipt.json'), RECEIPT)
    manifest = read_bound_json(artifact(folder, 'part-manifest.json'), ATTACHMENT)
    obj, = manifest['objects']
    require(receipt['output_sha256']==SOURCE_PIN and receipt['source_files']['parts/head/manifest.json']==ATTACHMENT
            and receipt['source_rig_sha256']==manifest['source_scene_sha256'] and manifest['part_id']=='head'
            and obj['parent_object']=='SID_rig' and obj['parent_bone']=='DEF-spine.006'
            and receipt['faces_per_material']==FACES, 'HOLD_SID_HEAD_PROVENANCE')
    return dict(receipt_sha256=RECEIPT, attachment_sha256=ATTACHMENT, original_glb_sha256=receipt['source_glb_sha256'],
                source_rig_sha256=receipt['source_rig_sha256'], source_rig_access='NEVER_OPENED',
                parent=obj['parent_object'], bone=obj['parent_bone'], pose=manifest['pose'],
                socket_world_blender_m=obj['replacement_socket_pivot_world'], assembly='NOT_VERIFIED')


def geometry(source, pin):
    from mesh_scout_preserve import read_embedded_glb
    require(pin==SOURCE_PIN, 'HOLD_SID_HEAD_DIGEST')
    doc, _, array = read_embedded_glb(source, pin)
    provenance(source.parent)
    node, = doc['nodes']
    mesh, = doc['meshes']
    require(doc['scenes'][0]['nodes']==[0] and node=={'name':'P02_SIDB_head','extras':{'P02_PART_ID':'head'},'mesh':0}
            and len(mesh['primitives'])==2 and [m['name'] for m in doc['materials']]==list(FACES)
            and not any(k in doc for k in ('animations','skins','textures','images')), 'HOLD_SID_HEAD_PROFILE')
    xyz, normals, rgb, labels, indices = [], [], [], [], []
    for i,(name,count) in enumerate(FACES.items()):
        primitive = mesh['primitives'][i]
        attr = primitive['attributes']
        require(primitive['material']==i and set(attr)=={'POSITION','NORMAL','COLOR_0'}, 'HOLD_SID_HEAD_PRIMITIVE')
        ids = array(primitive['indices'], 1, True).ravel()
        require(np.array_equal(np.sort(ids), np.arange(count*3)), 'HOLD_SID_HEAD_ORDER')
        indices.append(ids.astype(int)+len(labels)*3)
        for dest, key in ((xyz,'POSITION'),(normals,'NORMAL'),(rgb,'COLOR_0')):
            rows = array(attr[key], 3)
            require(len(rows)==len(ids) and np.isfinite(rows).all(), 'HOLD_SID_HEAD_ATTRIBUTE')
            dest.append(rows)
        labels.extend([name]*count)
    colors = np.vstack(rgb)
    require(np.min(colors)>=0 and np.max(colors)<=1,'HOLD_SID_HEAD_COLOR_RANGE')
    record = dict(node=node['name'], vertices=len(colors), triangles=len(labels), material=doc['materials'],
                  uv0=False, texture_count=0, translation_m=[0,0,0], rotation_xyzw=[0,0,0,1], unit='m', up='y',
                  scene_nodes=1, primitive_count=2, color_semantics='LINEAR_SRGB_CORNER_RGB', faces_per_material=FACES)
    return (record, np.vstack(xyz), np.vstack(normals), None, np.concatenate(indices)), colors[np.concatenate(indices)], np.asarray(labels)


def srgb(linear):
    return np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)


def control_errors(pixels, samples):
    errors = {name:[] for name in FACES}
    for x,y,r,g,b,slot in samples:
        errors[slot].append(float(np.max(abs(pixels[y,x,:3].astype(float)-[r,g,b]))))
    require(all(v and np.median(v)>2 for v in errors.values()), 'HOLD_SID_HEAD_RENDER_CONTROL')
    return {k:float(np.median(v)) for k,v in errors.items()}


def verify_proof(record, report, package, folder):
    from PIL import Image
    require(record['source_sha256']==SOURCE_PIN and record['source']['faces_per_material']==FACES
            and report['inputs']['head_receipt']==package['inputs']['head_receipt']==RECEIPT
            and report['inputs']['head_attachment']==package['inputs']['head_attachment']==ATTACHMENT
            and report['sid_head']==record['sid_head'] and package.get('sid_head_display')==record['sid_head'],
            'HOLD_SID_HEAD_REPORT_BINDING')
    proof = read_bound_json(artifact(folder,'Display.json'), record['sid_head']['display_sha256'])
    require(proof['source_sha256']==SOURCE_PIN and proof['attachment']['attachment_sha256']==ATTACHMENT
            and proof['faces']==FACES and proof['status']=='VERIFIED_NATIVE_CPV_DISPLAY'
            and set(proof['views'])==set(VIEWS) and proof['control']=='DISPLAY_COLORS_OFF_REJECTED',
            'HOLD_SID_HEAD_DISPLAY_PROOF')
    expected_files = {'Display.json','Front_CPV_Off.png'} | {name+'.png' for name in VIEWS}
    require(set(store.inventory(folder))==expected_files and sha256(artifact(folder,'Front_CPV_Off.png'))==proof['control_sha256'],
            'HOLD_SID_HEAD_DISPLAY_INVENTORY')
    for view, row in proof['views'].items():
        image = artifact(folder,view+'.png')
        require(sha256(image)==row['sha256'],'HOLD_SID_HEAD_DISPLAY_IMAGE')
        with Image.open(image) as im:
            require(im.size==(SIZE,SIZE) and im.format=='PNG','HOLD_SID_HEAD_DISPLAY_IMAGE')
            pixels = np.array(im.convert('RGBA'))
        verify_samples(pixels, row['samples'])
    with Image.open(artifact(folder,'Front_CPV_Off.png')) as control:
        require(control.size==(SIZE,SIZE) and control.format=='PNG','HOLD_SID_HEAD_CONTROL_IMAGE')
        observed = control_errors(np.asarray(control.convert('RGBA')), proof['views']['front']['samples'])
    require(observed==proof['control_median_error_codes'], 'HOLD_SID_HEAD_RENDER_CONTROL')
    return proof


def verify_samples(pixels, samples):
    """Interior samples exclude edges. One code unit each for FBX quantization and render rounding."""
    require(len(samples)>=25, 'HOLD_SID_HEAD_DISPLAY_COVERAGE')
    require(len({(s[0],s[1]) for s in samples})==len(samples)
            and all(sum(s[-1]==slot for s in samples)>=10 for slot in FACES),
            'HOLD_SID_HEAD_DISPLAY_COVERAGE')
    for x,y,r,g,b,slot in samples:
        require(0 <= x < SIZE and 0 <= y < SIZE and all(0<=v<=255 for v in [r,g,b]), 'HOLD_SID_HEAD_DISPLAY_SAMPLE')
        expected = np.array([r,g,b],dtype=float)
        actual = pixels[y,x]
        require(slot in FACES and actual[3]==255 and np.max(abs(actual[:3]-expected))<=2,
                'HOLD_SID_HEAD_DISPLAY_PIXEL '+str([x,y,actual.tolist(),expected.tolist()]))
