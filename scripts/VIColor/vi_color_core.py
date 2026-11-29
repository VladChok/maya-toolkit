"""Host-independent color state. Values are 8-bit sRGB hex, never linear."""
import colorsys, json, os, re, tempfile
from pathlib import Path

DEFAULT = '#C99A52'
SLOTS = 16

def normalize(value):
    if not isinstance(value, str) or not re.fullmatch(r'#?[0-9a-fA-F]{6}', value.strip()):
        raise ValueError('Expected six hexadecimal digits')
    return '#' + value.strip().lstrip('#').upper()

def rgb(value):
    h = normalize(value)[1:]
    return tuple(int(h[i:i+2], 16)/255 for i in (0,2,4))

def hex_rgb(values):
    return '#' + ''.join(f'{round(max(0,min(1,float(v)))*255):02X}' for v in values)

def hsv(value): return colorsys.rgb_to_hsv(*rgb(value))
def hex_hsv(h,s,v): return hex_rgb(colorsys.hsv_to_rgb(h%1,max(0,min(1,s)),max(0,min(1,v))))

def state_path():
    return Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'.local/share')))/'VI'/'Color'/'palette-v1.json'

def load(path):
    path=Path(path)
    if not path.exists(): return {'slots':[None]*SLOTS,'recent':[], 'current':DEFAULT}
    raw=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(raw,dict) or raw.get('version')!=1: raise ValueError('Unsupported palette file')
    slots=raw.get('slots'); recent=raw.get('recent')
    if not isinstance(slots,list) or len(slots)!=SLOTS or not isinstance(recent,list): raise ValueError('Invalid palette data')
    return {'slots':[normalize(x) if x is not None else None for x in slots], 'recent':list(dict.fromkeys(normalize(x) for x in recent))[:8], 'current':normalize(raw['current'])}

def save(path,state):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.vi-color-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump({'version':1,**state},f,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def remember(state,color):
    color=normalize(color); state['current']=color
    state['recent']=[color]+[x for x in state['recent'] if x!=color][:7]

def slot_action(state,index,color,replace=False,delete=False):
    if not 0<=index<SLOTS: raise IndexError(index)
    if delete: state['slots'][index]=None; return None
    if replace or state['slots'][index] is None:
        state['slots'][index]=normalize(color); return None
    return state['slots'][index]
