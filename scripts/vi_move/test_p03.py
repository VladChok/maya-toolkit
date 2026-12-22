from pathlib import Path
import textwrap
s=Path(__file__).with_name('VI_Move_P03.py').read_text(encoding='utf-8')
compile(s,'VI_Move_P03.py','exec')
exec(s.split('import maya.cmds')[0])
class V(float):
    def length(self):return abs(self)
    def __sub__(self,b):return V(float(self)-b)
    def __add__(self,b):return V(float(self)+b)
    def __mul__(self,b):return V(float(self)*b)
for p in (.2,1,6):
    w=[influence(i,100,p) for i in range(121)]
    assert w[0]==1 and w[100:]==[0]*21 and w==sorted(w,reverse=True)
assert influence(.5,1,1)==.5
assert influence(.5,1,5)<influence(.5,1,1)
pts=list(map(V,[0,.5,2,.1,.2]))
adj=[[1],[0,2],[1,3],[2],[]].__getitem__
assert region(pts,[0],adj,V(0),1,1)=={0:1,1:.5}
assert region(pts,[0],adj,V(0),3,1).keys()=={0,1,2,3}
assert relax(pts,{0:1,1:1,4:1},adj,.5)=={0:.25,1:.75}
assert pts[0]==0
assert segment_distance(V(2),V(0),V(1))==1
assert segment_distance(V(.5),V(0),V(1))==0
assert segment_distance(V(1),V(0),V(0))==1

assert [radius_drag(64,i) for i in (-300,0,64,500)]==[4,64,128,400]
assert influence(.25,1,(2,(1,.5,0)))==.75**2
assert influence(1,1,(1,(1,1)))==0
def strip(faces):
    return quad_strip(0,lambda e:[i for i,x in enumerate(faces) if e in x],faces.__getitem__)
assert strip([[0,4,1,5],[1,6,2,7],[2,8,9]])==([0,1,2],[(0,1),(1,2)])
ring=strip([[0,4,1,5],[1,6,2,7],[2,8,0,9]])
assert len(ring[1])==3 and ring[0]==[0,1,2]
assert loop_path(ring[1]) in ([0,1,2,0],[0,2,1,0])
assert loop_path([(1,2),(1,0),(2,3)])==[0,1,2,3]
assert loop_path([(0,1),(1,0)])==[0,1,0]
assert strip([[0,1,2,3],[0,4,5,6],[0,7,8,9]])==([],[])
# Face 0 is crossed both ways: each face is cut once and the strip stops there.
assert strip([[0,4,1,5],[1,6,4,7],[5,8,9]])==([0,1,4],[(0,1),(1,4)])

exec(textwrap.dedent(s[s.index('    def reflected'):s.index('    def apply')]))
class Vector(list):
    def __mul__(self,m):
        return Vector(self)
    def __sub__(self,b):
        return Vector(x-y for x,y in zip(self,b))
    def length(self):
        return math.sqrt(sum(x*x for x in self))
class Mock:
    local=world=1
    params=(1,1)
    shell=None
    reflected=reflected
    base=points=[Vector([x,0,0]) for x in [-1,0,1,-1]]
    def neighbors(self,i):
        return [[1],[0,2],[1],[]][i]
    def getClosestPoint(self,p,space):
        return p,self.other
    def getPolygonVertices(self,f):
        return [f]
WORLD=1
m=Mock()
for i in range(3):
    m.axis=i
    d=Vector([1,2,3])
    assert m.reflected(d)[i]==-d[i] and m.reflected(m.reflected(d))==d
m.axis=0
for f in (0,3):
    m.other=f
    m.weights={2:1.}
    mirrored_weights(m,m,m.base[2],.5,2)
    # The other shell (vertex 3) never moves, even when it is the closest surface.
    assert m.reverse=={0}
print('PASS')

exec(s[s.index('PINCH_PRESETS='):s.index('class Brush(')])
class Editors:
    def modelEditor(self,p,exists=False,q=False,e=False,**kw):
        if exists:
            return p in self.views
        if q:
            return self.views[p][next(iter(kw))]
        assert e
        self.views[p].update(kw)
cmds=Editors()
for style in ('wireframe','flatShaded','smoothShaded','boundingBox','points'):
    for wire in (False,True):
        for hilite in (False,True):
            old=dict(displayAppearance=style,wireframeOnShaded=wire,selectionHiliteDisplay=hilite)
            cmds.views={'A':old.copy(),'B':old.copy()}
            c=CleanView()
            c.enter('A')
            c.enter('A')
            assert cmds.views['A']==dict(displayAppearance='flatShaded' if style=='flatShaded' else 'smoothShaded',
                                        wireframeOnShaded=False,selectionHiliteDisplay=False)
            assert cmds.views['B']==old
            c.enable(False)
            assert cmds.views['A']==old
            c.enable(True)
            c.enter('B')
            assert cmds.views['A']==old
            c.restore()
            assert cmds.views['B']==old
            c.enter('B')
            del cmds.views['B']
            c.restore()
            c.restore()
assert len(PINCH_PRESETS)==3
for x in range(1,100):
    a,b,c=[influence(x,100,(power,(1,.5,0))) for _,power in PINCH_PRESETS]
    assert 1>a>b>c>0
print('P03 PASS')
