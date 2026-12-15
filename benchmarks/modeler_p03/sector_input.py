"""Extract the same authored arch, arcade window and support for both P02 writers."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from arena import build,HOME,save
def extract(data):
    g=data['groups']
    refs=[('Arcades/Bay_01',i) for i in range(15)]
    refs+=[('Arcades/Bay_00',i) for i in [32,33,34,35,36,43,44,46,47]]
    refs+=[('Supports/Spur_00',i) for i in range(7)]
    out=[]
    for k,i in refs:
        s=g[k][i]
        f=[h for face in s['f'] for h in ([face] if len(face)<5 else [[face[0],j,l] for j,l in zip(face[1:],face[2:])])]
        out.append(dict(vertices=[[(v-j)/8 for v,j in zip(p,(3,-4,11))] for p in s['v']],faces=f,rgb=data['colors'][s['m']]))
    return out
if __name__=='__main__':
    path=HOME/'sector-final.json'
    payload=extract(json.loads((HOME/'final02/source.json').read_bytes()))
    if path.exists():
        assert payload==json.loads(path.read_bytes())
    else:
        save(payload,path)
