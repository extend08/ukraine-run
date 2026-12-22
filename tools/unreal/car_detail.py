"""Build Ukraine Run car meshes and the single ue_car paint/trim/lens atlas.

Run python -B tools/unreal/car_detail.py after export_models.cjs. Only the
fleet metadata is read, never an earlier copy of the meshes or texture. The
parking heights in fleet.json are matched to the ground.
+X points out of the bonnet, +Y toward the right door, +Z up, in cm.
"""
from pathlib import Path
import json
import math
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

DATA = Path(__file__).resolve().parents[2]/"Unreal/UkraineRun/Content/DniproData"
# Around 2010: faded Soviet enamel on the older Zhiguli next to the silver,
# black, cherry and aubergine metallics of the 2000s.
PALETTE = """5c8194 a34532 c0c4c8 5d816c 1c1d21 406481 8f9fad 6e1a24 4e657b
e0daba b9bec4 7b756c 233a5c def0e6 923628 4a2a3e 8b3437 e8e8e4 537578 305d96
24402f c9c4af 5a5f66 435c4a c8b48a 57758a 1e2b44 ad4536 9f4339 7d8287 e2d7ae
924236 d9d1b6 3e5966 a47942 dcded7""".split()
PI = math.pi
T = 512
EDGE = 4*T
WHITE = (0xffffff, 0, .55)
SEAL = (0x19191c, 0, .72)
BLACK = (0x101115, 0, .68)
TRIM = (0x454346, 0, .59)
CHROME = (0xb9bcc0, 0, .19)
STEEL = (0x787979, 0, .4)
GLASS = (0xffffff, 3, .10)
LAMP = (0xffffff, 4, .16)
TURN = (0xffffff, 5, .17)
BRAKE = (0xffffff, 6, .17)
VERTEX = np.dtype([("p","<f4",3),("n","<f4",3),("uv","<f4",2),("col","u1",4)])


def atlas():
    out = Image.new("RGB", (EDGE,EDGE), "white")
    rng = np.random.default_rng(3097)
    y,x = np.mgrid[:T,:T]/T
    u,v = (x-.5)*2,(y-.5)*2
    r = np.hypot(u,v)
    noise = lambda n: rng.normal(0,n,x.shape)
    def font(n):
        for f in ["arialbd.ttf","DejaVuSans-Bold.ttf"]:
            try:
                return ImageFont.truetype(f,n)
            except OSError:
                pass
        return ImageFont.load_default()
    def slot(i, base, tint=(1.,1.,1.)):
        tile = Image.fromarray(np.clip(base[:,:,None]*np.array(tint),0,255).astype('uint8'))
        def save():
            out.paste(tile,(T*(i%4),T*(i//4)))
        save()
        return tile, ImageDraw.Draw(tile), save
    # Body enamel and accumulated road film, keyed to world height on doors.
    _,p,save = slot(1,248-13*y+noise(2))
    for _ in range(52):
        a,b=rng.integers(T,size=2)
        p.line((a,b,a+int(rng.random()*24),b+int(rng.random()*2)),fill='#b5afa6')
    save()
    base=250-8*y-27*y**4+noise(2)+noise(16)*y**4
    base-=rng.uniform(0,22,(1,T))*y**3
    _,p,save=slot(2,base)
    for _ in range(4200):
        a,b=int(rng.random()*T),int((1-rng.random()**3)*T)
        p.line((a,b,a+1,b+int(6*rng.random())),fill=('#937e68','#bab2a2','#d9d5c8')[rng.integers(3)])
    save()
    # Shaded interiors and low-contrast sky through slightly tinted glass.
    clouds=np.asarray(Image.fromarray(rng.integers(0,12,(8,9),dtype=np.uint8)).resize((T,T)),float)
    g=24+44*(1-y)**1.7+8*np.exp(-18*(u-v+.5)**2)+clouds+noise(1)
    _,p,save=slot(3,g,(.76,.91,1.04))
    for a in [20,484]:
        p.line((a,0,a+24,T),fill='#495758',width=2)
    save()
    # Prismatic headlamp reflectors and amber/red lenses.
    for j,tint in enumerate([(1.02,1,.93),(1.28,.61,.096),(.94,.14,.082)]):
        q=np.hypot(u*1.18,v)
        l=143+65*np.sin(q*7)+34*np.cos(v*2.8)+17*np.sin(164*u)+8*np.sin(125*v)+noise(6)
        l+=67*np.exp(-60*(q-.59)**2)+75*np.exp(-75*q*q)
        if j: l=177+21*np.cos(125*u)+24*np.sin(110*v)+46*np.cos(q*9)+noise(8)
        slot(j+4,l,tint)
    slot(7,124+80*np.sin(x*68)+34*np.cos(82*y)+noise(13),(.89,.91,.94))
    tread=(np.abs(np.sin(PI*(u*6)))<.31)|(np.sin((v+abs(u)*.28)*PI*10)>.45)
    slot(8,np.where(tread,22,48)+noise(6),(.98,1.,1.03))
    # The polar UV of the sidewall continues into the dished steel rim.
    for col in range(3):
        base=40+12*np.cos(69*r)+noise(5)
        base[r<.642]=[181,153,116][col]
        base+=np.where(r<.636,noise(13)+23*v+15*np.sin(65*r),0)
        im,p,save=slot(9+col,base,(1.02,1.,.97))
        def circ(x,y,r,c,stroke=None,w=1):
            p.ellipse((x-r,y-r,x+r,y+r),fill=c,outline=stroke,width=w)
        for rad,c,w in [(237,'#17191a',3),(218,'#434141',2),(195,'#17171d',2),
                        (166,'#191b1b',8),(159,'#dfdbd3',5),(148,'#5c5755',5),(88,'#565356',4)]:
            circ(256,256,rad,None,c,w)
        for i in range([8,12,10][col]):
            a=math.tau*i/[8,12,10][col]
            bx,by=256+118*math.cos(a),256+118*math.sin(a)
            circ(bx,by,22,'#414140','#ddd8d3',3)
            circ(bx,by-3,17,'#151619')
        circ(256,256,49,'#717071','#292826',4)
        circ(256,256,40,'#8b8681','#c1bcb4',4)
        for i in range(4):
            a=PI*i*.5
            bx,by=256+69*math.cos(a),256+69*math.sin(a)
            circ(bx,by,18,'#32312f')
            p.regular_polygon((bx,by,13),6,fill='#aaa399',outline='#d7d1bf')
        for j,ch in enumerate("RADIAL   165/70 R13   M+S    CITY TYRE"):
            a=3.19+j*.075
            f=Image.new('L',(27,27))
            ImageDraw.Draw(f).text((13,13),ch,fill=230,font=font(16),anchor='mm')
            im.paste((74,73,69),(int(243+205*math.cos(a)),int(243+205*math.sin(a))),
                     f.rotate(-math.degrees(a)-90))
        save()
    # Fictional registration numbers and canvas cargo cover.
    for j in range(3):
        _,p,save=slot(12+j,219+noise(9))
        for k in range(4):
            b=k*128
            p.rounded_rectangle((0,b+1,510,b+126),9,outline='#242526',width=8)
            p.rectangle((10,b+10,47,b+61),fill='#2b65aa')
            p.rectangle((10,b+62,47,b+115),fill='#eab536')
            p.text((61,b+61),f'AE {2107+137*j+939*k} {["KT","AX","BM"][j]}',
                   fill='#262522',font=font(79),anchor='lm')
        save()
    slot(15,156+noise(6)+np.sin(93*x+4*y)*12-27*y+7*np.sin(22*x-13*y),(.95,1.,.86))
    return out


class Mesh:
    def __init__(self):
        self.faces=[]

    def face(self,mat,points,normal,uv=None):
        if uv is None: uv=((0,1),(1,1),(1,0),(0,0))
        for i in range(1,len(points)-1):
            for j in (0,i,i+1):
                self.faces.append((points[j],normal,uv[j],mat))

    def box(self,mat,x,y,z,l,w,h):
        a,b=x-l/2,x+l/2
        c,d=y-w/2,y+w/2
        e,f=z-h/2,z+h/2
        q=[(a,c,e),(a,d,e),(b,d,e),(b,c,e),(a,c,f),(a,d,f),(b,d,f),(b,c,f)]
        for ids,n in [((0,1,5,4),(-1,0,0)),((1,2,6,5),(0,1,0)),((2,3,7,6),(1,0,0)),
                      ((3,0,4,7),(0,-1,0)),((0,1,2,3),(0,0,-1)),((4,5,6,7),(0,0,1))]:
            self.face(mat,[q[i] for i in ids],n)

    def pipe(self,mat,a,b,r,n=10):
        d=np.subtract(b,a)
        d=d/np.linalg.norm(d)
        u=np.cross(d,(0,0,1) if abs(d[2])<.9 else (1,0,0))
        u=u/np.linalg.norm(u)
        v=np.cross(d,u)
        q=[r*(math.cos(t)*u+math.sin(t)*v) for t in np.arange(n)*math.tau/n]
        for i in range(n):
            j=(i+1)%n
            self.face(mat,[a+q[i],b+q[i],b+q[j],a+q[j]],q[i]+q[j])

    def cushion(self,mat,x,y,z,l,w,h):
        top=None
        for k,g in [(-1,.77),(-.73,1),(.72,1),(1,.76)]:
            ring=[(x+l*a*g,y+w*b*g,z+h*k) for a,b in
                  ((.68,1),(-.68,1),(-1,.8),(-1,-.8),(-.68,-1),(.68,-1),(1,-.8),(1,.8))]
            if top is not None:
                for i in range(8):
                    p,q=ring[i-1],ring[i]
                    n=((p[0]+q[0]-2*x)/l,(p[1]+q[1]-2*y)/w,k*.3)
                    self.face(mat,[top[i-1],top[i],q,p],n)
            top=ring
        self.face(mat,top,(0,0,1),[(0,0)]*8)

    def finish(self):
        p,hint,uv,mat=zip(*self.faces)
        rgb,slot,rough=map(np.array,zip(*mat))
        verts=np.empty(len(p),dtype=VERTEX)
        verts["p"]=p
        uv=np.array(uv)
        uv[:,0]=(uv[:,0]*.984+.008+slot%4)/4.
        uv[:,1]=(uv[:,1]*.984+.008+slot//4)/4.
        verts["uv"]=uv
        for k in range(3):
            verts["col"][:,k]=(rgb>>(16-8*k))&255
        verts["col"][:,3]=np.round(rough*255)
        q=verts['p'].reshape(-1,3,3)
        cross=np.cross(q[:,2]-q[:,0],q[:,1]-q[:,0])
        mag=np.linalg.norm(cross,axis=1)
        flip=(cross*np.array(hint)[::3]).sum(axis=1)<0
        cross[flip]*=-1
        verts['n']=np.repeat(cross/np.maximum(mag[:,None],1e-8),3,axis=0)
        tri=verts.reshape(-1,3)
        tri[flip]=tri[flip,::-1]
        verts=tri[mag>.001].reshape(-1)
        assert np.allclose(np.linalg.norm(verts['n'],axis=1),1,atol=1e-5)
        return verts

WHEEL_SIDES=48
WHEEL_PROFILE=[(-13,.68),(-13.7,.8),(-13.9,.9),(-12.8,.965),(-10.8,.995),(-7.,1.),
               (1.8,1.),(4.8,.985),(6.6,.945),(7.6,.87),(7.8,.628),(6.2,.568),(8.2,.264)]
# Bands plus the two fan caps: VehicleDamage.cpp separates exactly this many.
WHEEL_TRIS=(len(WHEEL_PROFILE)-1)*WHEEL_SIDES*2+2*(WHEEL_SIDES-2)


def wheel(m,x,sign,half,radius,style):
    """Lathed tyre and rim: inner wall, rounded tread, outer wall, rim lip."""
    n=WHEEL_SIDES
    angles=np.arange(n)*math.tau/n
    cs,sn=np.sin(angles),np.cos(angles)
    rings=[]
    uv=[]
    for offset,rad in WHEEL_PROFILE:
        rings.append([(x+radius*rad*c,sign*(half+offset),radius*(1+rad*s)) for c,s in zip(cs,sn)])
        uv.append([(.5+.5*rad*c,.5-.5*rad*s) for c,s in zip(cs,sn)])
    rim=(0xffffff,9+style,.43)
    bands=len(WHEEL_PROFILE)-1
    for j in range(bands):
        for i in range(n):
            k=(i+1)%n
            pts=[rings[j][i],rings[j][k],rings[j+1][k],rings[j+1][i]]
            unit=(angles[i]+PI/n)
            normal=(math.sin(unit),sign*.18*(j-5),math.cos(unit))
            tex=[uv[j][i],uv[j][k],uv[j+1][k],uv[j+1][i]]
            if j<2:
                m.face(SEAL,pts,normal)
            elif j<6:
                a,b=(i%4)*.25,(i%4+1)*.25
                h,t=(j-2)/4,(j-1)/4
                m.face((0xf4f4f4,8,.87),pts,normal,[(h,a),(h,b),(t,b),(t,a)])
            elif j<9:
                m.face((0x202022,0,.8),pts,(math.sin(unit)*.6,sign,math.cos(unit)*.6))
            else:
                m.face(rim if j>=10 else (0xffffff,9+style,.84),pts,(0,sign,0),tex)
    m.face(SEAL,rings[0],(0,-sign,0),uv[0])
    m.face(rim,rings[-1],(0,sign,0),uv[-1])


def sweep(m,mat,path,profile,closed=False):
    """Extrude a cross-section (offset along the plan normal, height) along a
    plan path of (x, y, z) points, for bumpers and rubbing strips."""
    path=[np.array(p,float) for p in path]
    rings=[]
    for i,p in enumerate(path):
        a=path[max(i-1,0)]; b=path[min(i+1,len(path)-1)]
        t=b-a; t[2]=0; t/=max(np.linalg.norm(t),1e-9)
        nrm=np.array([t[1],-t[0],0.])
        rings.append([p+nrm*o+np.array([0,0,h]) for o,h in profile])
    k=len(profile)
    for i in range(len(rings)-1):
        for j in range(k if closed else k-1):
            q=(j+1)%k
            a,b,c,d=rings[i][j],rings[i+1][j],rings[i+1][q],rings[i][q]
            hint=(a+b+c+d)/4-(path[i]+path[i+1])/2
            m.face(mat,[tuple(a),tuple(b),tuple(c),tuple(d)],tuple(hint))
    for i,sgn in ((0,-1),(-1,1)):
        t=path[min(1,len(path)-1)]-path[0] if i==0 else path[-1]-path[-2]
        m.face(mat,[tuple(p) for p in rings[i]],tuple(sgn*t),[(0,0)]*k)


def rounded(w,h,r,n=4):
    """Rounded rectangle cross-section, w across the path normal, h tall."""
    pts=[]
    for cx,cz,a0 in ((w/2-r,h/2-r,0),(-w/2+r,h/2-r,PI/2),(-w/2+r,-h/2+r,PI),(w/2-r,-h/2+r,1.5*PI)):
        for k in range(n+1):
            a=a0+PI/2*k/n
            pts.append((cx+r*math.cos(a),cz+r*math.sin(a)))
    return pts


def bumper(m,mat,sign,length,width,z,depth,height,wrap):
    """A bar across the end of the car that wraps round both corners."""
    R=12.
    Rb=R+depth/2-2
    pts=[(length-R-wrap,-(width-R)-Rb)]
    for k in range(13):
        a=-PI/2+PI/2*k/12
        pts.append((length-R+Rb*math.cos(a),-(width-R)+Rb*math.sin(a)))
    for k in range(13):
        a=PI/2*k/12
        pts.append((length-R+Rb*math.cos(a),(width-R)+Rb*math.sin(a)))
    pts.append((length-R-wrap,(width-R)+Rb))
    sweep(m,mat,[(sign*x,y,z) for x,y in pts],rounded(depth,height,min(depth,height)*.38),True)


def cabin(m,paint,idx,hatch,van,small):
    # Door lower line, roof and window frame extents.
    if van:
        nose,back,a,b,z,h,low,high=218,44,173,45,121,194,88,80
        split=87
    elif hatch:
        nose,back,a,b,z,h,low,high=116,-183,47,-129,91,137,72,62
        split=-39 if small else -9
    else:
        nose,back,a,b,z,h,low,high=112,-142,64,-103,92,140,71,61
        split=3
    # Padded roof with rolled corners, drip edges and backlit headliner.
    rings=[]
    for y1,x1,x2,q,r in [(high+3,a+3,b-3,h,5),(high+2,a+1,b-1,h+3,7),
                           (high-3,a-4,b+4,h+5,8),(high-11,a-9,b+9,h+6.3,10)]:
        ring=[(x1-r,-y1,q),(x1,-y1+r,q),(x1,y1-r,q),(x1-r,y1,q),
              (x2+r,y1,q),(x2,y1-r,q),(x2,-y1+r,q),(x2+r,-y1,q)]
        if rings:
            for i in range(8):
                j=(i+1)%8
                m.face(paint,[rings[-1][i],rings[-1][j],ring[j],ring[i]],(0,0,1))
        rings.append(ring)
    m.face(paint,rings[-1],(0,0,1),[(.5+x/500,.5+y/300) for x,y,_ in rings[-1]])
    m.face((0x645c50,0,.8),rings[0],(0,0,-1),[(0,0)]*8)
    for side in [-1,1]:
        n=(0,side,.2)
        def pt(x,t,out=0):
            return (x,side*(low+(high-low)*t+out),z+(h-z)*t)
        front=pt(nose,0)
        rear=pt(back,0)
        top=pt(a,1)
        tail=pt(b,1)
        m.face(paint,[front,pt(nose-8,0),pt(a-6,1),top],n)
        m.face(paint,[rear,pt(back+13,0),pt(b+11,1),tail],n)
        m.face(SEAL,[pt(split-4,0),pt(split+4,0),pt(split+4,1),pt(split-4,1)],n)
        m.pipe(CHROME if not hatch else SEAL,pt(b,1,2),pt(a,1,2),1.05)
        m.pipe(CHROME if not hatch else BLACK,pt(back,.015,1),pt(nose,.015,1),1.5)
        for x1,x2,t1,t2,forward in [(nose-8,split+3,a-6,split+3,True),
                                     (split-3,back+13,split-3,b+11,False)]:
            if van and not forward:
                m.face(paint,[pt(x1,0),pt(x2,0),pt(t2,1),pt(t1,1)],n)
                continue
            # Retain the glass below the opening and a thin bright top edge.
            # Different window heights leave sightlines to the seats and dash.
            up=[.36,.58,.47,.7][(idx+side)%4] if forward else (.8 if idx%3==1 else .985)
            l=pt(x1+(t1-x1)*up,up)
            r=pt(x2+(t2-x2)*up,up)
            m.face(GLASS,[pt(x1,0),pt(x2,0),r,l],n)
            m.pipe((0x819697,0,.16),l,r,.52,5)
            outline=[pt(x1,0),pt(x2,0),pt(t2,1),pt(t1,1)]
            for c,d in zip(outline,outline[1:]+outline[:1]):
                m.pipe(SEAL,c,d,1.65,6)
        m.pipe(TRIM,pt(back,0),pt(b,1),1.45)
        # Inner door cards cover the return behind the lowered windows.
        m.box((0x393633,0,.8),(nose+back)/2,side*(low-3),z-9,
              nose-back-12,3,16)
        if not hatch and not van:
            m.pipe(CHROME,pt(split,.03,1.2),pt(split,.99,1.2),.81)
            m.pipe(SEAL,pt(nose-31,0),pt(a-12,1),.76)
        # Mirrors, rubber stalks and inset reflective surfaces.
        mx=nose-22
        m.pipe(SEAL,pt(mx,.08),pt(mx,.17,18),2.2)
        pod(m,SEAL,(mx,side*(low+20),z+9),(3.6,8.6,5.2))
        dome(m,(0x8ba0a3,0,.11),mx-3.4,side*(low+20),z+9,7.4,4.3,.25,-1,20,3)
    for sign,xlower,xupper in [(1,nose,a),(-1,back,b)]:
        p=[(xlower,-low,z),(xlower,low,z),(xupper,high,h),(xupper,-high,h)]
        m.face(GLASS if not(van and sign<0) else paint,p,(sign,0,.6))
        for c,d in zip(p,p[1:]+p[:1]):
            m.pipe(SEAL,c,d,2.05,6)
        if sign>0:
            for y in [-28,28]:
                m.pipe(SEAL,(nose+1,y-23,z+1),(nose-5,y+14,z+6),.93)
                m.pipe(BLACK,(nose-2,y-16,z+3),(nose-5,y+31,z+6),1.1)
        elif hatch:
            m.pipe(SEAL,(back-1,3,z+1),(back+4,-34,z+6),1.08)
        elif not van:
            for i in range(1,10):
                t=i/11
                q=back+(b-back)*t-.22
                y=low+(high-low)*t-1
                m.pipe((0x4c3b32,0,.55),(q,-y,z+(h-z)*t),(q,y,z+(h-z)*t),.13,4)
    # Benches, seat cushions, headrests, belts, mirror and wheel.
    trim=[0x665c51,0x44464b,0x645e5b,0x394044][idx%4]
    cloth=(trim,0,.83)
    seat=nose-(89 if van else 87)
    m.box(TRIM,nose-14,0,z+1,28,low*1.88,9)
    for s in [-1,1]:
        y=s*33
        m.box(cloth,seat,y,z-6,46,45,19)
        m.cushion(cloth,seat-15,y,z+5,6,23.5,15)
        m.cushion((0x28272a,0,.84),seat-10,y,z+6,3,17,12)
        for j in [-1,1]:
            m.pipe(STEEL,(seat-16,y+j*8,z+16),(seat-16,y+j*8,z+28),.77)
        m.cushion(cloth,seat-16,y,z+26,5,13.5,5.5)
        m.pipe(SEAL,(split,s*62,z+32),(seat+3,s*9,z-6),1.8)
    if not van:
        m.box(cloth,back+42,0,z+4,19,123,24)
        for y in [-37,37]:
            m.cushion(cloth,back+42,y,z+19,5,13,5.5)
    m.box(SEAL,a-2,0,h-9,3,22,7)
    m.pipe(SEAL,(a,0,h),(a-2,0,h-7),1.1)
    center=np.array([nose-43,-34,z+3])
    m.pipe(SEAL,center,(nose-12,-34,z-14),3.5)
    pts=[center+np.array([6*math.sin(t),17*math.cos(t),15*math.sin(t)])
         for t in np.arange(16)*math.tau/16]
    for i in range(16):
        m.pipe(BLACK,pts[i-1],pts[i],1.69,5)
        if i in [0,8,12]:
            m.pipe(SEAL,center,pts[i],2.4,5)
    m.box(SEAL,*center,7,17,7)
    m.box(SEAL,nose-29,-34,z+6,13,37,13)
    for y in [-43,-25]:
        ring=[(nose-35.6,y+4.8*math.sin(t),z+6+4.8*math.cos(t)) for t in np.arange(12)*PI/6]
        m.face(BLACK,ring,(-1,0,0),[(0,0)]*12)
        m.pipe((0xd3b4a0,0,.31),(nose-36,y,z+6),(nose-36,y-2.7,z+8),.3,4)
    m.pipe(BLACK,(seat+9,0,z-16),(seat+5,0,z+2),1.23)
    m.cushion(SEAL,seat+5,0,z+2,3,3,3.1)
    return nose,back,z,split

def sgnpow(v,e):
    return np.sign(v)*np.abs(v)**e


def pod(m,mat,c,r,n=18,k=10,e=2.6):
    """Superellipsoid housing for mirrors, lamps and caps."""
    c=np.array(c,float)
    grid=[]
    for i in range(k+1):
        lat=-PI/2+PI*i/k
        row=[]
        for j in range(n):
            lon=math.tau*j/n
            q=np.array([sgnpow(math.cos(lat),2/e)*sgnpow(math.cos(lon),2/e),
                        sgnpow(math.cos(lat),2/e)*sgnpow(math.sin(lon),2/e),
                        sgnpow(math.sin(lat),2/e)])*r
            row.append(c+q)
        grid.append(row)
    for i in range(k):
        for j in range(n):
            a,b,cc,d=grid[i][j],grid[i][(j+1)%n],grid[i+1][(j+1)%n],grid[i+1][j]
            mid=(a+b+cc+d)/4
            m.face(mat,[tuple(a),tuple(b),tuple(cc),tuple(d)],tuple(mid-c))


def loop_frame(m,mat,x,pts,profile,sign=1):
    """A closed bezel: a rounded profile swept round a loop in the y-z plane."""
    P=[np.array((x,y,z),float) for y,z in pts]
    n=len(P)
    rings=[]
    centre=np.mean(P,axis=0)
    for i in range(n):
        t=P[(i+1)%n]-P[i-1]
        t/=max(np.linalg.norm(t),1e-9)
        out=P[i]-centre; out[0]=0
        out-=t*np.dot(out,t); out/=max(np.linalg.norm(out),1e-9)
        ax=np.array((sign,0.,0.))
        rings.append([P[i]+out*o+ax*h for o,h in profile])
    k=len(profile)
    for i in range(n):
        for j in range(k):
            q=(j+1)%k
            a,b,c,d=rings[i][j],rings[(i+1)%n][j],rings[(i+1)%n][q],rings[i][q]
            mid=(a+b+c+d)/4
            ring_mid=(P[i]+P[(i+1)%n])/2
            m.face(mat,[tuple(a),tuple(b),tuple(c),tuple(d)],tuple(mid-ring_mid))


def rrect(cy,cz,w,h,r,n=5):
    pts=[]
    for oy,oz,a0 in ((w/2-r,h/2-r,0),(-w/2+r,h/2-r,PI/2),(-w/2+r,-h/2+r,PI),(w/2-r,-h/2+r,1.5*PI)):
        for k in range(n+1):
            a=a0+PI/2*k/n
            pts.append((cy+oy+r*math.cos(a),cz+oz+r*math.sin(a)))
    return pts


def lens(m,mat,x,cy,cz,w,h,r,bulge,sign=1,nu=12,nv=6):
    """A domed lamp lens filling a rounded rectangle, facing +x or -x."""
    def at(u,v):
        y,z=u*w/2,v*h/2
        # Pull the grid into the rounded corners.
        dy,dz=max(0,abs(y)-(w/2-r)),max(0,abs(z)-(h/2-r))
        d=math.hypot(dy,dz)
        if d>r:
            y=math.copysign(w/2-r+dy*r/d,y); z=math.copysign(h/2-r+dz*r/d,z)
        return (x+sign*bulge*(1-u*u)*(1-v*v),cy+y,cz+z)
    us=np.linspace(-1,1,nu+1); vs=np.linspace(-1,1,nv+1)
    for i in range(nu):
        for j in range(nv):
            a,b,c,d=at(us[i],vs[j]),at(us[i+1],vs[j]),at(us[i+1],vs[j+1]),at(us[i],vs[j+1])
            m.face(mat,[a,b,c,d],(sign,0,0),[((us[i]+1)/2,(vs[j]+1)/2),((us[i+1]+1)/2,(vs[j]+1)/2),
                                            ((us[i+1]+1)/2,(vs[j+1]+1)/2),((us[i]+1)/2,(vs[j+1]+1)/2)])


def dome(m,mat,x,cy,cz,ry,rz,bulge,sign=1,n=28,k=5):
    """Elliptical domed disc facing +x or -x: round lamp lenses and badges."""
    rings=[]
    for i in range(k+1):
        t=i/k
        rings.append([(x+sign*bulge*(1-t*t),cy+ry*t*math.cos(a),cz+rz*t*math.sin(a)) for a in np.arange(n)*math.tau/n])
    for i in range(k):
        for j in range(n):
            q=(j+1)%n
            a,b,c,d=rings[i][j],rings[i][q],rings[i+1][q],rings[i+1][j]
            uv=[(.5+.5*i/k*math.cos(j*math.tau/n),.5+.5*i/k*math.sin(j*math.tau/n)),
                (.5+.5*i/k*math.cos(q*math.tau/n),.5+.5*i/k*math.sin(q*math.tau/n)),
                (.5+.5*(i+1)/k*math.cos(q*math.tau/n),.5+.5*(i+1)/k*math.sin(q*math.tau/n)),
                (.5+.5*(i+1)/k*math.cos(j*math.tau/n),.5+.5*(i+1)/k*math.sin(j*math.tau/n))]
            if i==0:
                m.face(mat,[a,c,d],(sign,0,0),[uv[0],uv[2],uv[3]])
            else:
                m.face(mat,[a,b,c,d],(sign,0,0),uv)


def ring(m,mat,x,cy,cz,R,t,sign=1,n=32):
    """Chrome surround of a round lamp."""
    loop_frame(m,mat,x,[(cy+R*math.cos(a),cz+R*math.sin(a)) for a in np.arange(n)*math.tau/n],
               [(t*math.cos(b),t*math.sin(b)) for b in np.arange(8)*math.tau/8],sign)


def shell(m,paint,skirt,rubber,length,width,belt,nose,back,topw,axles,radius,hatch,van):
    """Lofted lower body: rolled sill, slight tumblehome, rounded shoulder,
    crowned bonnet and boot, corners rounded in plan, real wheel arches."""
    A=radius+5.8
    Rp=14.
    def inset(x):
        e=abs(x)-(length-Rp)
        return Rp-math.sqrt(max(0.,Rp*Rp-e*e)) if e>0 else 0.
    def upper(x):
        t=max(0,abs(x)-abs(nose if x>0 else back))/(length-abs(nose if x>0 else back))
        return belt-2.2*t-3.1*max(0,abs(x)-(length-11))/11
    def arch(x):
        for cx in axles:
            if abs(x-cx)<A:
                return radius+3+math.sqrt(max(0.,A*A-(x-cx)**2))
        return None
    xs=set(np.linspace(-length,length,90))
    for cx in axles:
        xs|={cx+A*math.cos(t) for t in np.linspace(0,PI,31)}
    xs|=set(np.linspace(length-Rp,length,10))|set(np.linspace(-length,-length+Rp,10))
    xs=sorted(x for x in xs if -length<=x<=length)
    def section(x):
        d=inset(x)
        w=width-d
        tw=topw-d
        za=arch(x)
        zb=32. if za is None else za
        up=upper(x)
        pts=[(w-3.5,zb+.2),(w-1.2,zb+1.3)]
        for z in np.linspace(zb+4,72,7):
            pts.append((w-.102*(72-z),z))
        pts.append((w,77.))
        for f,dz in ((.985,None),(.95,-5.),(.86,-2.8),(.72,-1.2),(.5,-.35),(0.,0.)):
            z=(77+up-5)/2 if dz is None else up+dz
            pts.append((tw+(w-tw)*f,z))
        return pts,za
    secs=[section(x) for x in xs]
    for s in (-1,1):
        for (x0,(p0,za0)),(x1,(p1,za1)) in zip(zip(xs,secs),zip(xs[1:],secs[1:])):
            u0,u1=(x0+length)/(2*length),(x1+length)/(2*length)
            for k in range(len(p0)-1):
                (ya,za),(yb,zb)=p0[k],p0[k+1]
                (yc,zc),(yd,zd)=p1[k+1],p1[k]
                low=max(za,zb)<=77.01
                mat=skirt if low else paint
                if k==0:mat=SEAL
                def vv(z):
                    return min(1,max(0,(81-z)/52)) if low else min(1,max(0,(160-z)/160))
                dy,dz=yb-ya,zb-za
                m.face(mat,[(x0,s*ya,za),(x0,s*yb,zb),(x1,s*yc,zc),(x1,s*yd,zd)],(0,s*dz,-dy),
                       [(u0,vv(za)),(u0,vv(zb)),(u1,vv(zc)),(u1,vv(zd))])
            ya,za=p0[0];yb,zb=p1[0]
            if za0 is not None or za1 is not None:
                # Black wheel-well return and the painted arch lip.
                m.face(BLACK,[(x0,s*ya,za),(x1,s*yb,zb),(x1,s*55,zb-7),(x0,s*55,za-7)],(0,0,-1))
                if za0 is not None and za1 is not None:
                    m.pipe(SEAL if hatch else paint,(x0,s*p0[1][0],p0[1][1]),(x1,s*p1[1][0],p1[1][1]),1.62,6)
            else:
                m.face(rubber,[(x0,s*ya,za),(x1,s*yb,zb),(x1,s*(width-7-inset(x1)),23),(x0,s*(width-7-inset(x0)),23)],(0,s,-.5))
    # Bonnet and boot lids, crowned two centimetres across.
    crown=1.2 if hatch else 1.8
    for lo,hi in ((nose,length),(-length,back)):
        stations=[x for x in xs if lo<=x<=hi]
        for x0,x1 in zip(stations,stations[1:]):
            rows=[]
            for x in (x0,x1):
                tw=topw-inset(x); up=upper(x)
                rows.append([(x,y,up+crown*(1-(y/tw)**2)) for y in np.linspace(-tw,tw,15)])
            for k in range(14):
                m.face(paint,[rows[0][k],rows[0][k+1],rows[1][k+1],rows[1][k]],(0,0,1),
                       [(.5+rows[0][k][0]/500,.5+rows[0][k][1]/300),(.5+rows[0][k+1][0]/500,.5+rows[0][k+1][1]/300),
                        (.5+rows[1][k+1][0]/500,.5+rows[1][k+1][1]/300),(.5+rows[1][k][0]/500,.5+rows[1][k][1]/300)])
    # Nose and tail panels close the loft.
    for x,(pts,_),sign in ((xs[0],secs[0],-1),(xs[-1],secs[-1],1)):
        tw=topw-inset(x); up=upper(x)
        ring=[(x,y,z) for y,z in pts]+[(x,y,up+crown*(1-(y/tw)**2)) for y in np.linspace(tw,-tw,15)[1:-1]]
        ring+=[(x,-y,z) for y,z in reversed(pts)]
        c=tuple(np.mean(ring,axis=0))
        m.face(paint,[c]+ring+[ring[0]],(sign,0,0),[(.5,.5)]*(len(ring)+2))


def body(m,paint,idx,hatch,van,small):
    nose,back,belt,split=cabin(m,paint,idx,hatch,van,small)
    if van:
        length,width,radius,axles=257,94,35.7,(172,-164)
    else:
        length,width,radius,axles=(198 if hatch else 204),83,(28 if small else 30.5),(124.6,-121.2)
    skirt=(paint[0],2,.4)
    rubber=(0x28272a,0,.73)
    belt_trim=SEAL if hatch else CHROME
    zhead=86 if van else 69
    # Lower half, recess behind the four arches, shadowed chassis and rocker.
    m.box(BLACK,0,0,32,2*length-17,width*1.37,24)
    m.box(SEAL,0,0,58,2*length-10,width*1.69,36)
    topw=88 if van else 72 if hatch else 71
    def pane(s,x,w,z):
        return (x,s*(w-.58*max(0,abs(x)-(length-11))),z)
    A=radius+5.8
    shell(m,paint,skirt,rubber,length,width,belt,nose,back,topw,axles,radius,hatch,van)
    for s in [-1,1]:
        for cx in axles:
            m.box(BLACK,cx-A,s*(width-10),22,1.4,16,23)
        # Wheel arch return, sill and door shuts, each follows the curved panel.
        m.box(TRIM,-1,s*(width-5.3),30,172,4,5.1)
        m.box(CHROME if not hatch else SEAL,-1,s*(width-4.6),32.7,172,2.1,1.35)
        stripe=80 if van else 72
        m.box(SEAL,0,s*(width+.45),stripe,length*2-19,2,3.7 if not hatch else 6.5)
        if not hatch: m.box(CHROME,0,s*(width+1.54),stripe+.6,length*2-22,.85,1.99)
        m.pipe(belt_trim,pane(s,back,topw+1,belt),pane(s,nose,topw+1,belt),1.15)
        for x in ([nose-24,split] if van else [90,split] if small else [90,split,-100]):
            coords=[pane(s,x,topw,belt),pane(s,x,width-2,belt-5),pane(s,x-.7,width+.6,77)]
            bot=34 if abs(x)<70 else 55
            coords.extend([pane(s,x-.7,width,69),pane(s,x+2,width-.102*(72-bot),bot)])
            for p,q in zip(coords,coords[1:]):
                m.pipe(BLACK,p,q,.54,4)
        for x in ([split+12] if small or van else [split+12,-85]):
            handle=101 if van else 79.8
            m.box(SEAL,x,s*(width-.57),handle,16,2.4,4.2)
            sweep(m,belt_trim,[(x+t,s*(width+1.05),handle+.9) for t in np.linspace(-6.5,6.5,9)],
                  rounded(2.2,2.1,.8,3))
            pod(m,STEEL,(x+8.6,s*(width+.75),handle+.9),(1.,.6,1.),12,6)
        m.box(TURN,length-31,s*(width+.5),76,8,2,3)
        if s>0 and not van:
            m.box(SEAL,-164,width+.6,76.7,11.5,1,8)
            m.box(paint,-164,width+1.3,76.7,10,1,6.7)
        # Hood ridges curve inward toward the cowl.
        if not van:
            m.pipe(paint,(nose+4,s*52,belt+1),(length-9,s*59,belt-2),1.)
            m.pipe(SEAL,(nose+3,s*66,belt+.3),(length-8,s*66,belt-2.5),.55)
    # Front and rear planes. The opening between the roof pillars is not
    # capped at shoulder height, so headrests and dashboard remain visible.
    for sign,start in [(1,nose),(-1,back)]:
        h=belt-5.3
        outer=topw-6.38
        fold=(length-11)*sign
        hf=belt-2.2*(length-11-abs(start))/(length-abs(start))
        trim=SEAL if hatch or van else CHROME
        bumper(m,trim,sign,length,width-4,44,10,16 if hatch else 11,26)
        m.box(rubber,sign*(length+8),0,44,2.2,2*width-6,5)
        for s in [-1,1]:
            m.box(rubber,sign*(length-1),s*(width-3),44,21,6,12)
            m.box(SEAL,sign*(length+8),s*42,44,4,6,14)
        # License insert, recess, surround and screw heads.
        plate_height=58 if sign<0 else 44
        xx=sign*(length+10.4 if sign>0 else length+3.1)
        m.box(BLACK,xx-sign*.7,0,plate_height,1.1,49,12.2)
        row=(idx//3)%4
        a,b=(row+.035)*.25,(row+.965)*.25
        m.face((0xffffff,12+idx%3,.51),
               [(xx,-sign*23,plate_height-5.2),(xx,sign*23,plate_height-5.2),
                (xx,sign*23,plate_height+5.2),(xx,-sign*23,plate_height+5.2)],
               (sign,0,0),[(1,b),(0,b),(0,a),(1,a)])
        for y in [-20,20]:
            m.box(STEEL,xx+sign*.25,y,plate_height,.48,.92,.92)
    # Underhood vents, the folded edges of the grille and its horizontal ribs.
    for s in [-1,1]:
        for i in range(14):
            m.box(SEAL,nose+10,s*(7+2.36*i),belt+.2,8.8,1.24,.78)
    m.box(BLACK,length+1,0,zhead,2.6,86,19.5)
    slat=TRIM if hatch else STEEL
    for i in range(7):
        sweep(m,slat,[(length+2.71,y,zhead-8.1+2.67*i) for y in np.linspace(-42,42,7)],rounded(1.1,1.,.4,3))
    for i in range(1,8):
        y=-42+84*i/8
        m.box(BLACK,length+2.2,y,zhead,.8,.6,18.5)
    loop_frame(m,belt_trim,length+2.6,rrect(0,zhead,87,21.2,3.2,5),rounded(1.6,1.5,.6,3))
    # Oval maker's badge, an original plain medallion.
    ring(m,CHROME,length+3.4,0,zhead,4.6,.55,1,28)
    dome(m,(0x832825,0,.29),length+3.4,0,zhead,4.1,4.9,.7,1,28,4)
    dome(m,WHITE,length+4.15,0,zhead+.8,1.7,.55,.15,1,16,2)
    m.pipe(STEEL,(-length+34,-53,22),(-length-6,-55,20),3.,9)
    exhaust=[(-length-6.06,-55+2.75*math.sin(a),20+2.75*math.cos(a))
             for a in np.arange(9)*math.tau/9]
    m.face(BLACK,exhaust,(-1,0,0),[(0,0)]*9)
    if not van:
        m.box(SEAL,-length-1,0,78,2.4,128,1.35)
        m.box(CHROME,-length-1.91,0,79,1.1,128,.7)
        m.box(SEAL,-length-1,0,70,2.8,18,3.4)
        m.box(STEEL,-length-2.4,0,71,1,14,1.35)
        m.box(SEAL,-length-1,35,81,2.4,14,3.)
        for k in range(5):
            m.box(CHROME,-length-2.4,30+2.5*k,81,.9,1.8,1.6)
    for s in [-1,1]:
        y=s*(width-22)
        m.box(BLACK,length+2,y,zhead,4,34,20.5)
        if idx in (1,7,11,16,20,23,28,30,32):
            for cy in [y-7.2,y+7.2]:
                dome(m,STEEL,length+4.0,cy,zhead,7.4,7.4,-1.6,1,28,3)
                ring(m,CHROME,length+4.9,cy,zhead,7.0,.75,1,32)
                dome(m,LAMP,length+5.0,cy,zhead,6.35,6.35,1.3,1,28,5)
        else:
            m.box(STEEL,length+4,y-s*3,zhead,2,26,18)
            loop_frame(m,CHROME,length+4.6,rrect(y-s*3,zhead,26.4,17.6,2.6,4),rounded(1.3,1.3,.5,3))
            lens(m,LAMP,length+4.8,y-s*3,zhead,24,15.9,2.2,.9,1,14,7)
        m.box(SEAL,length+3.6,s*(width-7),zhead,2.4,6.5,18.8)
        lens(m,TURN,length+4.6,s*(width-7),zhead,5.5,17.8,1.2,.5,1,4,8)
        m.box(SEAL,-length-1.6,y,67,4.3,36.,18.2)
        lens(m,BRAKE,-length-4.0,y-s*3.7,67,26.,15.75,1.6,.8,-1,12,6)
        lens(m,TURN,-length-4.0,y+s*13.4,67,6.6,15.72,1.2,.6,-1,4,6)
        lens(m,LAMP,-length-4.9,y-s*12,65,5.,8.,1.,.4,-1,4,4)
        loop_frame(m,CHROME,-length-3.9,rrect(y,67,35.4,17.8,2.4,4),rounded(1.1,1.1,.45,3),-1)
        m.box(CHROME,-length-5.7,y,76,.7,34,.9)
    # Rack and strapped canvas on utility variants.
    if idx in (4,9,18,34):
        for y in [-55,55]:
            for x in [-69,39]:
                m.box(BLACK,x,y,146,11,6,4)
                m.pipe(STEEL,(x,y,145),(x,y,158),1.15)
            m.pipe(CHROME,(-88,y,158),(57,y,158),1.25)
        for x in range(-87,58,24):
            m.pipe(STEEL,(x,-55,155),(x,55,155),1.05)
    if van:
        m.box((0xede8d9,15,.85),-111,0,176,298,202,121)
        m.box((0xb9b4a9,2,.53),-111,0,100,298,202,37)
        for s in [-1,1]:
            for x in range(-259,41,58):
                m.box(STEEL,x,s*102,100,3.6,1.5,39)
                m.pipe(SEAL,(x,s*103,88),(x+4,s*102,144),1.23)
            m.pipe(TRIM,(-260,s*101,120),(37,s*101,120),2.)
    for cx in axles:
        for s in [-1,1]:
            wheel(m,cx,s,width-6,radius,idx%3)

def validate(v):
    assert np.min(v["col"][:,3])>=24 and np.max(v["col"][:,3])>200
    assert np.isfinite(v["p"]).all() and np.isfinite(v["uv"]).all()
    assert np.all((v["uv"]>=0.)&(v["uv"]<=1.))
    # Mirror the C++ wheel extraction contract before publishing a mesh.
    per=WHEEL_TRIS*3
    assert len(v)%3==0 and len(v)>4*per
    for i,group in enumerate(v["p"][-4*per:].reshape(4,per,3)):
        lo,hi=group.min(axis=0),group.max(axis=0)
        center=(lo+hi)/2
        assert abs(lo[2])<.1 and 50<hi[2]<74 and hi[1]-lo[1]<30
        assert center[0]*(1 if i<2 else -1)>80 and center[1]*(1 if i%2 else -1)>60


def build(idx,entry):
    van=entry["length"]>5
    small=entry["length"]<4
    hatch=entry["length"]<4.2
    mesh=Mesh()
    paint=(int(PALETTE[idx],16),1,.28+.027*(idx%5))
    body(mesh,paint,idx,hatch,van,small)
    v=mesh.finish()
    if small:
        v["p"] *= (.906,.926,.98)
        v["n"] /= (.906,.926,.98)
        v["n"] /= np.linalg.norm(v["n"],axis=1,keepdims=True)
    validate(v)
    return struct.pack("<4sI32sI",b"DRN1",1,b"ue_car",len(v))+v.tobytes()


def settle(cars):
    """Stand the cars of the sunken ATB forecourt on its floor, once."""
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from src.district import hook
    for car in cars:
        if car["lift"]>=0:
            car["lift"]=round(car["lift"]-hook("depth",car["x"],car["y"],default=0),3)


def main():
    data=json.loads((DATA/"fleet.json").read_text(encoding="utf8"))
    fleet=data["cars"]
    assert len(fleet)==len(PALETTE)
    meshes=[build(i,car) for i,car in enumerate(fleet)]
    out=atlas()
    out.save(DATA/"Textures/ue_car.png")
    for car,mesh in zip(fleet,meshes):
        (DATA/car['file']).write_bytes(mesh)
    settle(fleet)
    (DATA/"fleet.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    print(len(meshes),"cars",sum((len(m)-44)//108 for m in meshes),"triangles, all 144 wheel batches of",WHEEL_TRIS,"verified")


if __name__=="__main__":
    main()

