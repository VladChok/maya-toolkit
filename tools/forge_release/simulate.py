"""Apply all three reviewed side patches in all six orders to private Git indexes."""
import argparse, itertools, json, os, subprocess, tempfile
from pathlib import Path
from rebuild_rc02 import BASE, paths, git, union_paths, canonical

def simulate(repos,pins):
    trees={k:paths(repos[k],pins[k]) for k in ('core','artist','installer','release')}
    base=paths(repos['core'],BASE)
    changes=union_paths(base,trees['core'],trees['artist'],trees['installer'],trees['release'])
    expected=dict(trees['core'])
    sides=('artist','installer','release')
    for role in sides:
        expected.update({p:trees[role][p] for p in changes[role]})
    patches={r:git(repos[r],'diff','--binary','--full-index',BASE,pins[r]) for r in sides}
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        repo=Path(tmp)/'empty.git'
        subprocess.run(['git','init','--bare',str(repo)],check=True,capture_output=True)
        env=os.environ.copy()
        alternates=[git(p,'rev-parse','--path-format=absolute','--git-path','objects').decode().strip() for p in repos.values()]
        env['GIT_ALTERNATE_OBJECT_DIRECTORIES']=os.pathsep.join(dict.fromkeys(alternates))
        def scratch(*args,input=None):
            run=subprocess.run(['git','-C',repo,*args],input=input,capture_output=True,env=env)
            if run.returncode: raise ValueError(run.stderr.decode(errors='replace'))
            return run.stdout
        for index,sequence in enumerate(itertools.permutations(sides)):
            env['GIT_INDEX_FILE']=str(Path(tmp)/(str(index)+'.index'))
            scratch('read-tree',pins['core'])
            for role in sequence:
                scratch('apply','--cached','--check','--binary','-',input=patches[role])
                scratch('apply','--cached','--binary','-',input=patches[role])
            inspected={}
            for line in scratch('ls-files','--stage','-z').split(b'\0'):
                if not line:continue
                meta,name=line.split(b'\t',1)
                mode,oid,stage=meta.decode().split()
                if stage!='0': raise ValueError('Unresolved index entry')
                inspected[name.decode()]=(mode,'blob',oid)
            if inspected!=expected: raise ValueError('Index differs from expected combined tree')
            results.append(dict(order=list(sequence),whole_tree=scratch('write-tree').decode().strip(),members=len(inspected)))
        if len({row['whole_tree'] for row in results})!=1: raise ValueError('Integration is order dependent')
    return dict(status='PASS',base=BASE,sources=pins,branches=changes,indexes=results)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('core','artist','installer','release','lock','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    lock=json.loads(args.lock.read_bytes())
    repos={k:getattr(args,k).resolve() for k in ('core','artist','installer','release')}
    result=simulate(repos,lock['sources'])
    args.out.write_bytes(canonical(result))
    print(result['indexes'])
