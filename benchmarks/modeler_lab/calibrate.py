"""Compare four offline projections to the frozen masks, never render a new asset."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import re,numpy as np
from PIL import Image
from modeler_lab import plan,qa
text=(plan.source.SOURCE/'Tron_baseline.ma').read_text(encoding='utf8',errors='replace')
def triples(field,cast):
 values=[cast(v) for block in re.findall(r'setAttr "\.'+field+r'\[\d+:\d+\]"\s+([^;]+);',text) for v in block.split()]
 return [values[i:i+3] for i in range(0,len(values),3)]
vertices=triples('vt',float)
edges=triples('ed',int)
tris=[]
for line in re.findall(r'^\s*f (\d+ [\d -]+)',text,re.M):
 f=[edges[i][0] if i>=0 else edges[-i-1][1] for i in map(int,line.split()[1:])]
 for i in range(1,len(f)-1): tris.append([f[0],f[i],f[i+1]])
for name in plan.VIEWS:
 mask=np.isfinite(qa.raster(dict(vertices=vertices,triangles=tris),name))
 actual=np.asarray(Image.open(plan.source.VIEWS/(name+'_mask.png')).convert('L'))>127
 iou=float((actual&mask).sum()/(actual|mask).sum())
 plan.require(iou>=.995,'PROJECTION_'+name)
 print(name,iou)
