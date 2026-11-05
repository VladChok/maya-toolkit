"""Run fixed phases under pinned local executables and disposable per-process profiles."""
import os
from pathlib import Path
import subprocess
import tempfile

from ..mirror_texture_transfer.files import read_bound_json, sha256
from ..shared_asset import require
from . import store

PHASES={'import-clean','import-preserve','inspect','plan','apply','open','validate','reopen-repair','squid',
        'save-review','verify-review','pack-gltf','received','project-diagnostic','project-reopen'}


class Host:
    def __init__(self,path,*,expected_sha=None):
        self.config_path=store.local(path)
        self.config_sha=sha256(self.config_path)
        require(expected_sha is None or self.config_sha==expected_sha,'HOLD_CHANGED_HOST_CONFIG')
        self.cfg=read_bound_json(self.config_path,self.config_sha)
        required={'jobs','mayapy','mayapy_sha256','maya_exe_sha256','blender','blender_sha256','mesh_scout','dependencies'}
        require(self.cfg.keys()==required,'HOLD_HOST_CONFIG')
        for key in ('jobs','mayapy','blender','mesh_scout','dependencies'):
            require(isinstance(self.cfg[key],str) and Path(self.cfg[key]).is_absolute(),
                    'HOLD_ABSOLUTE_HOST_PATH '+key)
        self.jobs=store.local(self.cfg['jobs'])
        self.exe=store.local(self.cfg['mayapy'])
        self.blender=store.local(self.cfg['blender'])
        self.bridge=store.local(Path(self.cfg['mesh_scout'])/'p09'/'payload'/'maya')
        self.scripts=Path(__file__).resolve().parents[2]
        self.qa_deps=store.local(self.cfg['dependencies'])
        require(not any(p.is_relative_to(self.jobs) for p in
                        (self.config_path,self.exe,self.blender,self.bridge,self.scripts,self.qa_deps)),'HOLD_HOST_IN_JOBS')
        require(not any(self.jobs.is_relative_to(root) for root in
                        (self.bridge,self.scripts,self.qa_deps)),'HOLD_JOBS_IN_HOST')
        self.jobs.mkdir(exist_ok=True,parents=True)

    def verify(self):
        require(sha256(self.config_path)==self.config_sha,'HOLD_CHANGED_HOST_CONFIG')
        require(self.exe.name.lower()=='mayapy.exe' and sha256(self.exe)==self.cfg['mayapy_sha256']
                and sha256(self.exe.with_name('maya.exe'))==self.cfg['maya_exe_sha256'],'HOLD_MAYA_BINARY')
        require(self.blender.name.lower()=='blender.exe' and sha256(self.blender)==self.cfg['blender_sha256'],'HOLD_BLENDER_BINARY')

    def run(self,phase,args,out):
        require(phase in PHASES,'HOLD_UNREGISTERED_PHASE')
        self.verify()
        out=store.local(out)
        out.mkdir(parents=True,exist_ok=False)
        scratch=store.local(self.jobs/'.qa')
        scratch.mkdir(exist_ok=True)
        qa=Path(tempfile.mkdtemp(dir=scratch))
        for d in ('profile','local','workspace','temp','blender'):
            (qa/d).mkdir()
        library=[self.scripts,self.scripts.parent/'tests',self.bridge,self.qa_deps]
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(
            ('PYTHON','MAYA','MTOA','ARNOLD','OCIO','QT_','BLENDER','MESHSCOUT'))}
        env.update(MAYA_APP_DIR=str(qa/'profile'),MAYA_SKIP_USERSETUP_PY='1',PYTHONNOUSERSITE='1',
                   PYTHONDONTWRITEBYTECODE='1',MAYA_DISABLE_CIP='1',MAYA_DISABLE_CER='1',
                   LOCALAPPDATA=str(qa/'local'),TEMP=str(qa/'temp'),TMP=str(qa/'temp'),
                   PYTHONPATH=os.pathsep.join(map(str,library)),BLENDER_USER_RESOURCES=str(qa/'blender'),
                   MESHSCOUT_BLENDER_EXE=str(self.blender),MESHSCOUT_MAYA_IMPORT_ROOT=str(qa/'imports'))
        request=qa/'request.json'
        store.save(request,dict(phase=phase,args=args,out=str(out),qa=str(qa),host=self.cfg))
        with (out/'process.log').open('x',encoding='utf8') as log:
            child=subprocess.run([str(self.exe),'-s','-m','maya_toolkit.forge.worker',str(request),sha256(request)],
                                 cwd=qa/'workspace',env=env,stdout=log,stderr=subprocess.STDOUT,timeout=900)
        result=out/'result.json'
        require(result.is_file(),'HOLD_CHILD_NO_COMMIT '+phase)
        data=store.read(result)
        require(child.returncode==0 and data.get('phase')==phase and data.get('status')=='OK',
                str(data.get('error') or 'HOLD_MAYA_PHASE '+phase))
        return data['data']
