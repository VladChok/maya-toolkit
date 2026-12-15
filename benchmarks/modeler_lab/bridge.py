"""Session-local proposal store. No file paths, Python code or native authorization from the model."""
from uuid import uuid4
import json
from .plan import BUDGET, TARGET, encode, digest, require, save


class Forge:
    """A one-use receipt bound to a revision, a single session and exact canonical mesh bytes.
    The compact envelope is for the lab host; it does not extend the released P04 registry.
    """
    def __init__(self, folder, witness, write, validate):
        self.folder, self.witness, self.write, self.validate = folder,witness,write,validate
        self.session=str(uuid4())
        self.pending=None
        self.held=False

    def preview(self, mesh):
        require(not self.held and self.pending is None,'PENDING_OR_HELD')
        before=self.witness()
        data=encode(mesh)
        require(len(data)<=BUDGET['payload_bytes'] and mesh.get('name')==TARGET,'MESH_SCOPE')
        self.validate(json.loads(data))
        key=str(uuid4())
        envelope=dict(version='lab-p01/1',kind='mesh.create',preview=key,session=self.session,
                      scene=digest(encode(before)),sha256=digest(data),size=len(data))
        require(len(encode(envelope))<=1024 and before==self.witness(),'STALE_PREVIEW')
        with (self.folder/(key+'.mesh')).open('xb') as f:
            f.write(data)
        save(self.folder/(key+'.json'),envelope)
        self.pending=encode(envelope)
        return envelope

    def apply(self, key):
        require(not self.held and self.pending is not None,'NO_PREVIEW')
        envelope=json.loads(self.pending)
        require(key==envelope['preview'] and self.session==envelope['session'],'OTHER_PREVIEW')
        path=self.folder/(key+'.mesh')
        require(path.resolve()==path and path.stat().st_size==envelope['size'],'BLOB_SIZE')
        data=path.read_bytes()
        require(digest(data)==envelope['sha256'],'BLOB_CHANGED')
        payload=json.loads(data)
        self.validate(payload)
        self.held=True
        self.pending=None
        save(self.folder/(key+'.intent'),envelope)
        require(digest(encode(self.witness()))==envelope['scene'],'SCENE_CHANGED')
        result=self.write(payload)
        require(isinstance(result,dict) and result,'UNKNOWN')
        save(self.folder/(key+'.receipt'),result)
        self.held=False
        return result


def schema():
    def array(item,low,high):
        return dict(type='array',items=item,minItems=low,maxItems=high)
    def obj(**props):
        return dict(type='object',properties=props,required=list(props),additionalProperties=False)
    def vector(n):
        return array(dict(type='number'),n,n)
    faces=array(array(dict(type='integer',minimum=0),3,32),4,384)
    mesh=obj(name=dict(type='string',const=TARGET),vertices=array(vector(3),4,1024),
             faces=faces,uvs=array(vector(2),3,1152),uv_faces=faces,normals=array(vector(3),12,1152))
    return obj(mesh=mesh,observation=dict(type='string',minLength=1,maxLength=1000),
               frame=dict(type='string',pattern='^[a-f0-9]{64}$'))


def catalog(arm):
    require(arm in ('A','B'),'ARM')
    proposal=dict(type='function',name='maya_python_create' if arm=='A' else 'forge_mesh_preview',
                  description='Submit one complete replacement mesh. Include the current frame hash and specific visual observations. '+
                  ('Create with the fixed Maya Python writer.' if arm=='A' else 'Validate only. Apply exactly the returned preview.'),
                  inputSchema=schema())
    if arm=='A':
        return [proposal]
    return [proposal,dict(type='function',name='forge_mesh_apply',
                         description='Create exactly one previously previewed mesh.',
                         inputSchema=dict(type='object',properties=dict(preview=dict(type='string',format='uuid')),
                                          required=['preview'],additionalProperties=False))]
