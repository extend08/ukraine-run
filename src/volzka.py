"""The old Volzka tram street and private sector on its approach to BAM."""
from math import dist,cos,sin,atan2,pi
from random import Random
from shapely import Polygon, Point, LineString
from .district import ROADS,rect
from .yard import beam,frame
from .garages import _fence,_cottage,_block,_pit

ANGLE=.283
VOL=frame(1435.23,354.13,ANGLE)
SIX=frame(1852.37,287.75,ANGLE+pi/2)

def project(x,y):
    x-=1435.23;y-=354.13
    return cos(ANGLE)*x+sin(ANGLE)*y,cos(ANGLE)*y-sin(ANGLE)*x

def home(g,b,p):
    """Place a ridge along a real wall, including on slightly skewed lots."""
    if b['kind'] not in ('yes','house') or b['floors']>1 or not 32<p.area<220:return False
    x,y=p.centroid.coords[0]
    u,v=project(x,y)
    if not ((-80<u<377 and abs(v)<51) or (1810<x<1890 and 180<y<452) or (1715<x<1798 and 464<y<592)):
        return False
    if len(p.exterior.coords)!=5:return False
    pts=list(p.exterior.coords)
    a,c=max(zip(pts,pts[1:]),key=lambda ab:dist(*ab))
    theta=atan2(c[1]-a[1],c[0]-a[0])-pi/2
    _cottage(g,p,b['id'],frame(x,y,theta))
    return True

def verge(g,f,u,v,y,rng,crowns=True):
    # Each plot ends in a gate and a concrete or corrugated fence.
    n=max(1,round((v-u)/18))
    for j in range(n):
        a=u+(v-u)*j/n
        b=u+(v-u)*(j+1)/n
        x=a+(b-a)*rng.uniform(.24,.70)
        material=rng.choice(['dgblock','dgwhite','dgwood','dgblock','dggate'])
        gate=rng.choice(['dggate','dkpatina','dgwood','dgwine','dkribs'])
        h=rng.uniform(1.31,1.78)
        for lo,hi in [(a,x-1.58),(x+1.58,b)]:_fence(g,f,lo,hi,y,material,h)
        _fence(g,f,x-1.58,x+1.58,y,gate,h+.17)
        side=1 if y<0 else -1
        if crowns and rng.random()<.84:
            g.trees.append((*f(a+1,y+side*.87),rng.uniform(5.4,10.8),rng.choice([1,2,4,5])))
        for _ in range(rng.randrange(5,12)):
            k=rng.uniform(a,b)
            if abs(k-x)<1.94:continue
            g.trees.append((*f(k,y+side*rng.uniform(.45,1.17)),rng.uniform(.65,2.98),rng.choice([1,2,4,5])))
        g.lid(Polygon([f(x-1.68,y),f(x-1.84,y+side*3.1),f(x+1.63,y+side*3.1),f(x+1.61,y)]),.062,'dkfilth',2.8)

def wires(g,f,x0,x1,y):
    n=round((x1-x0)/36)
    spacing=(x1-x0)/n
    prev=x0
    for i in range(n+1):
        x=x0+i*spacing
        if 146<x<158 and y>0:x+=10
        dx=.14*sin(11*i)
        beam(g,'dkfilth',f(x,y,.03),f(x+dx,y,8.41),.105)
        beam(g,'dkpale',f(x,y,.025),f(x+.016,y,1.02),.108)
        for k in [0,1]:
            z=7.23+k*.56
            beam(g,'dkmetal',f(x+dx,y-.44,z),f(x+dx,y+.44,z),.046)
            if not i:continue
            for j in [-.35,.35]:
                def span(t):
                    return f(prev+(x+dx-prev)*t,y+j,z+.08-.66*sin(pi*t))
                for h in range(6):
                    beam(g,'dkmetal',span(h/6),span((h+1)/6),.011)

        prev=x+dx

def volzka(g):
    rng=Random(28560716)
    # Single embedded rail pair along the north edge of a narrow unmarked lane.
    # Real centrelines are kept for both trams and buses.
    for r in ROADS:
        if r['id'] in (27107514,27158204):
            line=LineString(r['pts'])
            g.ground['dkroad'].append(line.offset_curve(1.32 if r['id']==27158204 else -1.32).buffer(5.22,quad_segs=4))
    for u,v in [(-68,-7),(6,70),(83,148),(161,221),(235,302),(315,371)]:
        verge(g,VOL,u,v,-7.65,rng)
    for u,v in [(83,121),(180,221),(235,281),(338,363)]:
        verge(g,VOL,u,v,12.92,rng)
    for u,v in [(3,118),(-63,-45)]:
        verge(g,SIX,u,v,8.15,rng)
    for i in range(27):
        x=rng.uniform(-60,361)
        _pit(g,VOL,x,rng.uniform(-3.11,2.58),rng.uniform(.08,.31),rng)
    # Gravel awaiting a fence repair.
    for x,y,r in [(98,-6.19,1.02),(101.4,-6.09,.86),(104,-6.25,.9)]:
        def p(i):return (*VOL(x+r*cos(i*pi/6),y+.64*r*sin(i*pi/6),.064),.5+.43*cos(i*pi/6),.5+.43*sin(i*pi/6))
        for j in range(12):
            g.meshes['dkrubble'].append((p(j),p(j+1),(*VOL(x-.17,y+.12,r*.57),.5,.5)))
    wires(g,VOL,-55,356,-5.97)
    wires(g,VOL,82.7,361.1,9.35)
    # Garage forecourts and the faded tin watchman's booth at the fifth lane.
    for x in (287,308,330):
        g.ground['dkpath'].append(Polygon(rect(*VOL(x,12),8.2,7.15,ANGLE)))
        for side in [-1,1]:
            u=x+side*3.31
            beam(g,'dkoxide',VOL(u,9.5,.08),VOL(u,9.5,1.06),.047)
            beam(g,'dkoxide',VOL(u,9.5,1.06),VOL(u,13.1,1.06),.051)
    _block(g,VOL,334.82,12.29,3.66,2.55,0,2.23,'dkplinth',True)
    _block(g,VOL,334.82,12.29,3.89,2.78,2.23,2.36,'dkribs')
    _block(g,VOL,334.6,10.99,1.41,.09,1.28,1.89,'dkmetal')
    _block(g,VOL,335.59,10.94,.41,.094,.81,1.42,'dkads2')
    beam(g,'dkoxide',VOL(335.8,12.4,2.11),VOL(335.8,12.4,3.85),.085)
    for u,v in [(277,284),(292,304),(313,324),(337,343)]:
        for i in range(12):
            x=rng.uniform(u,v)
            g.trees.append((*VOL(x,rng.uniform(10.71,13.75)),rng.uniform(.63,2.42),rng.choice([1,2,4,5])))
    # Low green screens and mature trees along No. 39 behind the Dunaiska bend.
    for i in range(16):
        f=frame(1778.1,599.35,1.855)
        g.trees.append((*f(i*5.98,.38*sin(i)),rng.uniform(9,15),rng.choice([0,1,4,5])))
        for d in range(3):
            g.trees.append((*f(i*5.98+d*1.85,rng.uniform(-1,1)),rng.uniform(.8,3.2),rng.choice([1,4,5])))
    # Street whitewash along the old tram line.
    for i in range(21):
        x=80.5+i*13.68
        if 120<x<181 or 221<x<234 or x>277:continue
        g.trees.append((*VOL(x,10.71),rng.uniform(8,13),rng.choice([0,7,4])))
