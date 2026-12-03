"""Start only the isolated local T3 server after its parent places this worker in its Windows job."""
import json
import os
from pathlib import Path
import subprocess
import sys

if __name__=='__main__':
    if len(sys.argv)!=3 or sys.stdin.buffer.readline(32)!=b'FORGE_T3_JOB_READY\n':
        raise SystemExit(2)
    run=Path(sys.argv[1]).resolve()
    project=run/'t3-project'
    home=run/'t3-private/t3'
    port=int(sys.argv[2])
    if not (1024<=port<=65535 and Path(os.environ['T3CODE_HOME']).resolve()==home and project.is_dir()):
        raise SystemExit(2)
    exe=Path(os.environ['LOCALAPPDATA'])/'Programs/t3code/T3 Code (Beta).exe'
    entry=exe.parent/'resources/server.asar/apps/server/dist/bin.mjs'
    child=subprocess.Popen([str(exe),str(entry),'serve','--base-dir',str(home),'--host','127.0.0.1',
                           '--port',str(port),'--no-browser',str(project)],cwd=project,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    with (run/'t3-process.json').open('x',encoding='utf8') as fp:
        json.dump(dict(server_pid=child.pid,worker_pid=os.getpid(),memory_gib=4,process_cap=24),fp)
    raise SystemExit(child.wait())
