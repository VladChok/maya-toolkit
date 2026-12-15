"""Dedicated Maya panels, configured only during disposable fixture setup.
Controller-side PNG decoding and feedback packaging are separate from Maya.
"""
from pathlib import Path
import base64
import math
from .plan import PINS, VIEWS, LAB, digest, require, pin


def pose(view):
    spec=PINS['views'][view]
    a,e=map(math.radians,(spec['azimuth'],spec['elevation']))
    ca,sa,ce,se=math.cos(a),math.sin(a),math.cos(e),math.sin(e)
    right=(ca,0,-sa)
    up=(-sa*se,ce,-ca*se)
    back=(sa*ce,se,ca*ce)
    x,y,z=spec['view_center']
    eye=tuple(x*r-y*u+(z+400)*b for r,u,b in zip(right,up,back))
    return [*right,0,*up,0,*back,0,*eye,1],spec['size']/spec['pixels_per_cm']


def assert_disposable(c, scene, profile):
    require(profile.is_dir() and profile.resolve()==profile and scene.resolve()==scene
            and profile.parent==scene.parent and scene.name=='Tron.ma' and profile.name=='profile'
            and scene.parent.name in ('A','B') and scene.parent.parent.parent==LAB
            and scene.stat().st_nlink==1
            and pin(scene)==PINS['source_sha256']['Tron_baseline.ma'], 'FIXTURE')
    require(Path(c.internalVar(userAppDir=True)).resolve()==profile
            and Path(c.file(q=True,sceneName=True)).resolve()==scene
            and c.currentUnit(q=True,linear=True)=='cm' and c.about(apiVersion=True)==20260300,
            'FOREIGN_MAYA')


class Rig:
    """Only create in an already admitted disposable host, before its initial snapshot."""
    def __init__(self,c,scene,profile):
        self.c,self.scene,self.profile=c,scene,profile
        assert_disposable(c,scene,profile)
        self.panels={}
        self.windows=[]
        for view in VIEWS:
            matrix,width=pose(view)
            camera,shape=c.camera(name='Lab_'+view,orthographic=True,orthographicWidth=width)
            c.xform(camera,worldSpace=True,matrix=matrix)
            for wire in (False,True):
                win=c.window(title='Modeler Lab '+view,widthHeight=(640,640))
                self.windows.append(win)
                area=c.paneLayout(parent=win)
                panel=c.modelPanel(parent=area,camera=camera,menuBarVisible=False)
                c.modelEditor(panel,edit=True,allObjects=False)
                c.modelEditor(panel,edit=True,displayAppearance='smoothShaded',displayLights='default',
                              useDefaultMaterial=True,displayTextures=False,grid=False,headsUpDisplay=False,
                              selectionHiliteDisplay=False,wireframeOnShaded=wire,polymeshes=True)
                c.showWindow(win)
                self.panels[view,wire]=(panel,camera,shape)

    def check(self,view,wire):
        c=self.c
        panel,cam,shape=self.panels[view,wire]
        matrix,width=pose(view)
        actual=c.xform(cam,q=True,worldSpace=True,matrix=True)
        current=c.modelPanel(panel,q=True,camera=True)
        require(current.split('|')[-1] in (cam,shape) and c.getAttr(shape+'.orthographic')
                and abs(c.getAttr(shape+'.orthographicWidth')-width)<1e-5
                and len(actual)==16 and all(abs(x-y)<1e-5 for x,y in zip(matrix,actual))
                and bool(c.modelEditor(panel,q=True,wireframeOnShaded=True))==wire,'CAMERA_DRIFT')
        return panel

    def capture(self,folder,witness):
        """witness returns an immutable scene, time, selection and history digest."""
        c=self.c
        assert_disposable(c,self.scene,self.profile)
        require(folder.resolve()==folder and folder.parent==self.scene.parent,'CAPTURE_PATH')
        folder.mkdir()
        before=witness()
        for view in VIEWS:
            for wire in (False,True):
                panel=self.check(view,wire)
                target=folder/(view+('_wire' if wire else '')+'.png')
                c.refresh(force=True)
                c.playblast(frame=c.currentTime(q=True),viewer=False,format='image',
                            completeFilename=target.as_posix(),compression='png',offScreen=True,
                            showOrnaments=False,forceOverwrite=False,widthHeight=(1200,1200),
                            percent=100,editorPanelName=panel)
                require(target.is_file() and target.resolve()==target,'CAPTURE_MISSING')
                self.check(view,wire)
        require(witness()==before,'CAPTURE_MUTATED_SCENE')
        return before


def frames(folder):
    """Reject partial PNGs, placeholder frames and duplicated cameras."""
    from PIL import Image
    result={}
    for v in VIEWS:
        for suffix in ('','_wire'):
            key=v+suffix
            p=folder/(key+'.png')
            require(p.resolve()==p and 0<p.stat().st_size<=8*1024*1024,'PNG_SIZE')
            with Image.open(p) as im:
                require(im.format=='PNG' and im.size==(1200,1200) and not im.is_animated,'PNG_FORMAT')
                im.verify()
            with Image.open(p) as im:
                pixels=im.convert('RGB')
                require(max(hi-lo for lo,hi in pixels.getextrema())>=10,'EMPTY_FRAME')
                result[key]=dict(sha256=pin(p),pixels=digest(pixels.tobytes()))
    require(len({r['pixels'] for r in result.values()})==8,'DUPLICATE_FRAME')
    return result


def image_inputs(folder, expected):
    """Use Codex turn input image items. No screenshot of the desktop, paths or model-chosen URLs."""
    require(frames(folder)==expected,'FRAME_DRIFT')
    inputs=[]
    for key in (*VIEWS,'front_wire','three_quarter_wire'):
        raw=(folder/(key+'.png')).read_bytes()
        require(digest(raw)==expected[key]['sha256'],'FRAME_DRIFT')
        inputs.extend([dict(type='text',text=key),dict(type='image',
            url='data:image/png;base64,'+base64.b64encode(raw).decode('ascii'))])
    if (folder/'measurements.json').is_file():
        from PIL import Image
        import io
        # Use the fixed projection of the work area, with a margin around the crest.
        with Image.open(io.BytesIO(base64.b64decode(inputs[1]['url'].split(',',1)[1]))) as im:
            detail=im.crop((500,325,720,605))
            stream=io.BytesIO()
            detail.save(stream,format='PNG')
        inputs.extend([dict(type='text',text='front detail'),dict(type='image',
                       url='data:image/png;base64,'+base64.b64encode(stream.getvalue()).decode('ascii'))])
    return inputs
