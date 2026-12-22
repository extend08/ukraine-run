"""Parts that any city can use: frames, posts, benches, bins, cottages, fences.

Lengths are metres. A frame turns local (u, v, z) into map (east, north, z);
every part is added to the scene passed as g.
"""
import math as m
from math import atan2, cos, dist, pi, sin, tau

from shapely import Polygon


def rect(x,y,w,d,theta=0):
    """A closed rectangle round (x, y), turned by theta radians from east."""
    return [(x+a*cos(theta)-b*sin(theta),y+a*sin(theta)+b*cos(theta))
            for a,b in [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2),(-w/2,-d/2)]]


def frame(x,y,a):
    co,si=m.cos(a),m.sin(a)
    def local(u=0,v=0,z=None):
        xy=x+u*co-v*si,y+u*si+v*co
        return xy if z is None else (*xy,z)
    return local


def beam(g,mat,a,b,r=.05):
    """Closed square section in an arbitrary direction, suitable for box tubing."""
    x,y,z=(b[i]-a[i] for i in range(3))
    length=m.hypot(x,y,z)
    if length<.001:return
    s=m.hypot(x,y)
    u=(-y/s,x/s,0) if s>.0001 else (1,0,0)
    v=(-z*u[1]/length,z*u[0]/length,(x*u[1]-y*u[0])/length)
    rings=[]
    for p in (a,b):
        rings.append([tuple(p[i]+r*(j*u[i]+k*v[i]) for i in range(3))
                   for j,k in [(1,1),(-1,1),(-1,-1),(1,-1)]])
    for j in range(4):
        k=(j+1)%4
        g.quad(mat,rings[0][j],rings[0][k],rings[1][k],rings[1][j],.22,max(1,length/2))
    g.quad(mat,*rings[0][::-1]);g.quad(mat,*rings[1])


def bench(g,x,y,a):
    # The game seats passers-by here: centre, heading of the slats, the
    # backrest on local +v (they face -v).
    if hasattr(g,'benches'):
        g.benches.append([round(x,2),round(y,2),round(a,3)])
    l=frame(x,y,a)
    for s in (-1,1):
        for t in (-1,1):
            beam(g,'dkpatina',l(.91*s,.2*t,.03),l(.91*s,.21*t,.442),.048)
        beam(g,'dkpatina',l(.91*s,-.22,.414),l(.91*s,.22,.414),.041)
        beam(g,'dkoxide',l(.91*s,.215,.415),l(.91*s,.32,1.025),.027)
    for i in range(4):
        g.solid(rect(*l(0,-.211+.137*i),2.57,.118,a),.437,.489,'dkflaked')
    for j in range(3):
        g.solid(rect(*l(0,.245+.026*j),2.57,.057,a),.577+.14*j,.698+.14*j,'dkflaked')
    cx,cy=l(1.67,-.02)
    g.solid(rect(cx,cy,.43,.43,a),0,.662,'dkpatina','dkdark')
    g.solid(rect(cx,cy,.445,.445,a),.66,.71,'dkoxide','dkdark')
    g.solid(rect(cx-.06,cy,.19,.16,a-.36),.65,.75,'dkcream')


def bag(g,x,y,z,r,rng):
    mat=rng.choice(['dkmetal','dkbase','dkdark','dkblue'])
    rings=[]
    for level,rr in [(0,.77),(.34,1),(.75,.82),(1,.15),(1.15,.35)]:
        rings.append([(x+rr*r*m.cos(i*m.pi/4),y+rr*r*m.sin(i*m.pi/4),z+level*r*1.86+rng.random()*.034)
                      for i in range(8)])
    for r1,r2 in zip(rings,rings[1:]):
        for i in range(8):g.quad(mat,r1[i-1],r1[i],r2[i],r2[i-1])
    for i in range(8):
        g.meshes[mat].append(((*rings[-1][i-1],0,0),(*rings[-1][i],.95,0),(x,y,z+2*r,.5,1)))


def refuse(g,x,y,a,count,rng):
    l=frame(x,y,a)
    w=1.75*count+.85
    g.solid(rect(x,y,w,2.58,a),0,.108,'dkfilth')
    for j in range(count):
        cx=1.75*(j-(count-1)/2)
        paint=['dkpatina','dkfaded','dkrust'][j%3]
        base=rect(*l(cx,0),1.12,.89,a)
        lip=rect(*l(cx,0),1.49,1.13,a)
        g.solids.append(base)
        for k in range(4):
            g.quad(paint,(*base[k],.22),(*base[k+1],.22),(*lip[k+1],1.19),(*lip[k],1.19))
            beam(g,'dkoxide',(*lip[k],1.195),(*lip[k+1],1.195),.043)
            g.solid(rect(*base[k],.12,.16,a),.11,.27,'dkdark')
        g.quad('dkrubble',*((*p,1.07)for p in lip[:4]))
        for k in range(5):
            bag(g,*l(cx+rng.uniform(-.42,.42),rng.uniform(-.29,.29)),.96,rng.uniform(.16,.30),rng)
        if j==1:
            g.quad('dkpatina',l(cx-.76,.5,1.19),l(cx+.76,.5,1.19),l(cx+.76,.92,2.05),l(cx-.76,.92,2.05))
        for k in range(3):bag(g,*l(cx+rng.uniform(-.70,.77),-.9-rng.uniform(-.06,.16)),.115,rng.uniform(.14,.275),rng)
    # A broken pallet and a flattened carton.
    for i in range(7):
        g.solid(rect(*l(-w/2+.17,.72+.037*i),.65,.06,a),.12+i*.141,.223+i*.141,'dkflaked')
    g.solid(rect(*l(w/2-.42,-.84),.55,.58,a-.23),.12,.31,'dkbox')
    for i in range(18):
        px,py=l(rng.uniform(-w*.55,w*.55),rng.uniform(-1.84,-.65))
        g.solid(rect(px,py,rng.uniform(.05,.19),rng.uniform(.06,.22),rng.random()*m.pi),.063,.13,
                rng.choice(['dkivory','dkcream','dkred','dkbox','dkblue']))


def local_rect(loc,u,v,w,d):
    return [loc(u+i*w/2,v+j*d/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1),(-1,-1))]


def block(g,loc,u,v,w,d,lo,hi,mat,collision=False):
    pts=local_rect(loc,u,v,w,d)
    g.solid(pts,lo,hi,mat)
    if collision:
        g.solids.append([list(p) for p in pts])
        g.obstacles.append(Polygon(pts))


def local_bounds(p,loc):
    x,y=loc()
    dx,dy=loc(1,0)
    c,s=dx-x,dy-y
    corners=[((a-x)*c+(b-y)*s,(b-y)*c-(a-x)*s) for a,b in p.exterior.coords]
    xs,ys=zip(*corners)
    return min(xs),min(ys),max(xs),max(ys)


def cottage(g,p,key,loc):
    x0,y0,x1,y1=local_bounds(p,loc)
    # Place the ridge along the eaves' perpendicular, above the mapped walls.
    x=(x0+x1)/2
    half=min((x1-x0)/2,6.5)
    h=3.06+(key%4)*.112
    rise=min(3.09,half*.659)
    coat=('dgblock','dgwhite','dkeroded','dkpale')[key%4]
    trim=('dkgreen','dggate','dkblue','dkwood')[key%4]
    if key in (331638055,830408799):
        trim='dggate'
        coat='dgblock'
    pts=list(p.exterior.coords)
    for a,b in zip(pts,pts[1:]):
        length=dist(a,b)
        g.wall(coat,a,b,.41,h,length/3.1,1)
        g.wall('dkbase',a,b,.0,.41,length/2.86,.17)
        if length<4.5: continue
        f=frame(*a,atan2(b[1]-a[1],b[0]-a[0]))
        n=3 if length>10.1 else 2 if length>6 else 1
        for j in range(n):
            u=(j+1)*length/(n+1)
            block(g,f,u,-.07,1.18,.175,.89,2.514,'dkivory')
            variant=(key+j)%12
            left=.25*(variant%4)+.002
            bottom=.25*(variant//4)+.002
            window=[(*f(u+du,-.175,z),left+vx,bottom+vy)
                    for du,z,vx,vy in [(-.497,.992,0,0),(.497,.992,.246,0),
                                       (.497,2.407,.246,.246),(-.497,2.407,0,.246)]]
            g.meshes['dkglass'].extend(((window[0],window[1],window[2]),(window[0],window[2],window[3])))
            block(g,f,u,-.19,.048,.047,.99,2.413,'dkivory')
            block(g,f,u,-.19,1.08,.05,1.902,1.955,'dkivory')
            block(g,f,u,-.14,1.289,.266,.848,.931,'dkstone')
    g.lid(p,h,'dkraw')
    # Both gable triangles, contrasting attic hatches and projecting fascia.
    for v,side in [(y0,-1),(y1,1)]:
        a=loc(x+side*half,v,h)
        b=loc(x-side*half,v,h)
        c=loc(x,v,h+rise)
        g.meshes['dgwhite' if key!=331638055 else 'dgblock'].append(
            ((*a,0,0),(*b,half*.68,0),(*c,half*.34,rise/3.05)))
        block(g,loc,x,v,.896,.166,h+.31,h+rise*.625,trim)
        block(g,loc,x,v+side*.093,.706,.071,h+.389,h+rise*.57,
               'dggate' if key in (331638055,830408799) else 'dkteal')
        block(g,loc,x,v,half*2,.2,h-.17,h+.073,'dkstone')
        for s in (-1,1):
            beam(g,trim,loc(x+s*(half+.32),v+side*.368,h-.124),
                 loc(x,v+side*.368,h+rise+.127),.092)
    for s in (-1,1):
        e=x+(half+.37)*s
        ends=[loc(x,y0-.36,h+rise+.09),loc(e,y0-.36,h-.112),
              loc(e,y1+.36,h-.112),loc(x,y1+.36,h+rise+.09)]
        if s<0: ends=ends[::-1]
        # Across the corrugations runs the length of the ridge.
        g.quad('dgslate',ends[1],ends[2],ends[3],ends[0],(y1-y0)/3.58,1.51)
        beam(g,'dkoxide',loc(e,y0-.388,h-.143),loc(e,y1+.388,h-.143),.068)
    beam(g,'dkzinc',loc(x,y0-.463,h+rise+.152),loc(x,y1+.463,h+rise+.152),.108)
    block(g,loc,x-1.48,y0+.338*(y1-y0),.458,.54,h+rise-1.35,h+rise+.52,'dgblock')
    block(g,loc,x-1.48,y0+.338*(y1-y0),.571,.63,h+rise+.52,h+rise+.663,'dkmetal')
    g.volumes.append((key,1,h+rise))


def plank_fence(g,loc,x1,x2,y,mat,h=1.52):
    """Fence with a narrow concrete plinth and fence posts at real intervals."""
    width=x2-x1
    if width<.15:
        return
    mid=(x1+x2)/2
    block(g,loc,mid,y,width,.136,0,.19,'dkfilth',True)
    pitch=2.8 if mat=='dgblock' else 1.69
    for a,b in [(x1,x2),(x2,x1)]:
        edge=y+(.057 if a>b else -.057)
        g.wall(mat,loc(a,edge),loc(b,edge),.164,h,width/pitch,h/2.43 if mat=='dgblock' else 1)
    count=max(1,round(width/2.63))
    for i in range(count+1):
        block(g,loc,x1+i*width/count,y,.132,.147,0,h+.061,'dkoxide' if mat!='dgblock' else 'dkraw')
    beam(g,'dkoxide' if mat!='dgblock' else 'dkstone',loc(x1,y,h),loc(x2,y,h),.043)


def pole(g,loc,x,y,tilt=0,lamp=False):
    block(g,loc,x,y,.247,.25,0,1.27,'dkfilth',True)
    beam(g,'dkstone',loc(x,y,.84),loc(x+tilt,y,7.88),.095)
    beam(g,'dkmetal',loc(x+tilt,y-.498,7.48),loc(x+tilt,y+.498,7.48),.053)
    for d in (-.42,.42):
        block(g,loc,x+tilt,y+d,.081,.08,7.49,7.652,'dkivory')
    if lamp:
        side=1 if y < -2 else -1
        beam(g,'dkoxide',loc(x+tilt,y,6.492),loc(x+tilt,y+side*1.07,6.827),.035)
        block(g,loc,x+tilt,y+side*1.156,.264,.498,6.764,6.899,'dkzinc')
        block(g,loc,x+tilt,y+side*1.156,.234,.435,6.713,6.762,'dklamp')
    return x+tilt,y


def spans(g,loc,a,b,sag=.58):
    for d in (-.42,.42):
        prev=loc(a[0],a[1]+d,7.612)
        for i in range(1,7):
            t=i/6
            p=loc(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t+d,7.612-4*sag*t*(1-t))
            beam(g,'dkmetal',prev,p,.009)
            prev=p


def pothole(g,loc,x,y,r,rng):
    # Ragged asphalt lip, darker broken edge and exposed gravel. These are
    # very thin decals at road level, deliberately absent from the walkmesh.
    ring=[]
    for i in range(13):
        theta=tau*i/13
        radius=r*rng.uniform(.62,1.24)
        ring.append((radius*cos(theta),radius*.72*sin(theta)))
    for scale,z,mat in ((1.0,.105,'dgchip'),(.925,.109,'dgravel')):
        for a,b in zip(ring,ring[1:]+ring[:1]):
            g.meshes[mat].append(tuple((*loc(x+u*scale,y+v*scale,z),.5+u*.45,.5+v*.45)
                                       for u,v in ((0,0),a,b)))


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
        for lo,hi in [(a,x-1.58),(x+1.58,b)]:plank_fence(g,f,lo,hi,y,material,h)
        plank_fence(g,f,x-1.58,x+1.58,y,gate,h+.17)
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
