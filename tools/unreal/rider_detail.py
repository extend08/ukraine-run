"""Rebuild both Tact poses after export_models.cjs and car_detail.py.

The first 20436 vertices are the original vehicle, in cm. Its base shape and
decals are never regenerated from earlier additions. Re-running this step
replaces only the supplementary geometry, rider and generated fabric texture.
"""
import math
import struct

import numpy as np
from PIL import Image
from car_detail import DATA, VERTEX, Mesh, BLACK, SEAL, CHROME, STEEL, TRIM
from locals import Surface

BLUE=0x143e57
RUST=0xaa4225
COAT=0xe87637
CANVAS=0x2e4553
SEAM=0x162736
DENIM=0x303d50
GOLD=0xe3a94c
TAPE=0xe3dbc3
N=20436


def finish(s,rough):
    verts=np.frombuffer(s.bytes(),VERTEX).copy()
    verts['col'][:,3]=round(255*rough)
    verts['uv']=.125
    return verts


def helmet():
    h=Surface()
    # Composite touring shell, contrast bands extending over its crown.
    def color(x,y,z):
        if abs(y)<1.72: return BLUE
        if 2.44<abs(y)<3.14: return 0xd88937
        return 0xe2dbca
    h.loft(color,[(136.,-1.,0,11,10.2),(138.4,-1,0,14.6,12.8),
                  (144.,-.9,0,16.6,14.1),(150.,-.8,0,17.2,14.85),
                  (155.,-.6,0,16.8,14.4),(159.,0.,0,15.4,13.1),
                  (163.,.1,0,12.3,10.8),(166.,.2,0,8.6,7.8),
                  (167.6,.3,0,4.1,4.2),(168.,.3,0,1.4,1.4)],48)
    shell=finish(h,.265)
    y=shell['p'][:,1].reshape(-1,3).mean(axis=1)
    for key,mask in [(BLUE,np.abs(y)<1.72),(0xd88937,(np.abs(y)>2.1)&(np.abs(y)<2.9))]:
        shell['col'][np.repeat(mask,3),:3]=list(key.to_bytes(3,'big'))
    trim=Surface()
    trim.loft(0x202125,[(134.,-.5,0,10,9),(136.,-.8,0,12.8,11),
                        (138.,-.9,0,14.6,12.65),(138.9,-1,0,14.8,12.99)],36)
    trim.loft(0x191a1e,[(126,-3,0,7,7),(136,-1.8,0,8,7.2)],24)
    for side in [-1,1]:
        trim.oval(0x191f2a,(.8,14.66*side,149),(4.65,1.24,4.46),18,9)
        trim.oval(0x56575a,(.8,15.8*side,149),(2.97,.42,2.81),18,8)
        trim.oval(0x1b2126,(.8,16.25*side,149),(.91,.21,.91),10,6)
        for z in (145,146.5,148):
            trim.cord(0x272b2e,[(-17.5-.09*(z-145),side*3.6,z),
                               (-16.91-.09*(z-145),side*5.4,z+.25),
                               (-15.9-.09*(z-145),side*7.6,z+.7)],.43)
    visor=Surface()
    rows=[]
    for z,r,w in [(141,14.,12.8),(144.,17.9,14.4),(151.,19.4,15.6),
                  (155.,18.55,15.),(158.,16.7,14.)]:
        rows.append([(.25+r*math.cos(a),w*math.sin(a),z+1.8*math.sin(a)**2)
                     for a in np.linspace(-1.52,1.52,25)])
    p=np.array(rows)
    ix=np.arange(100).reshape(4,25)[:,:-1].ravel()
    visor.faces(p,np.stack((ix,ix+1,ix+26,ix,ix+26,ix+25),axis=1),0x314858,smooth=True)
    for j in (0,-1): trim.cord(0x181e26,p[j],.71)
    return np.concatenate((shell,finish(trim,.51),finish(visor,.094)))


def jacket():
    s=Surface()
    s.oval(DENIM,(-15,0,81),(17.3,17.1,10.4),24,12)
    s.cloth(COAT,[(82,-16,0,12.,15.),(86,-15.6,0,13.3,17.4),
                  (90,-15,0,14.1,18.),(93,-14.4,0,12.9,16.8),
                  (99,-13,0,12.8,17.3),(109,-10,0,13.,18.4),
                  (119,-8,0,13.4,20.2),(124,-6,0,13.,21.9),
                  (128,-5.1,0,10.,17.9),(131,-4.4,0,8.,10.)],32)
    s.loft(RUST,[(82,-15,0,13.6,16.2),(85,-15,0,13.7,17.5),(87,-15,0,14.1,18.3)],32)
    # Folds on the folded hood and raised, lightly padded collar.
    s.cloth(RUST,[(121,-14,0,7,14),(124,-15,0,12,19),
                  (129,-13,0,11,18),(131,-11,0,10,15)],28)
    s.cord(COAT,[(-3,-11,128),(-10,-15,130),(-18,-11,130),
                 (-21,0,128),(-18,11,130),(-10,15,130),(-3,11,128)],
           [3.2,3.8,3.3,3.7,3.3,3.8,3.2],12)
    s.cord(RUST,[(-3,-10,130),(-13,-15,132),(-22,-11,130),
                 (-24,0,127),(-22,11,130),(-13,15,132),(-3,10,130)],.48)
    s.cord(0x4d3728,[(-3,0,85),(.5,0,92),(.5,0,100),(4,0,110),(6,0,120),(5,0,127)],.42)
    for sign in (-1,1):
        def tube(col,pts,r,n=10):
            s.cord(col,[(x,sign*y,z) for x,y,z in pts],r,n)
        # Layered gathers and dark cuffs around the bent arm.
        tube(COAT,[(-6,16,123),(-5,19,122),(-3,22,119),(-.7,23.2,115.7),
                   (1,24,114),(2,25,112),(3.1,25.6,111.1),(5,26,108.4),
                   (7,26.6,106),(10,27,104.5),(12,27,104),(13,27,103),
                   (14,27.7,103),(17,28,102),(23,28,101),(29,29,100)],
             [7.2,8.1,8.32,7.77,8.,7.11,7.58,6.6,7.2,7.22,6.4,7.1,6.31,6.2,5.6,4.6],18)
        tube(RUST,[(4.1,25.2,109), (8,26.8,106), (13.,27.,103.7)],[6.7,7.5,6.6],16)
        tube(TAPE,[(-1,23,116.4),(.5,24,114.3)],[8.15,8.11],16)
        tube(SEAM,[(26.,28.4,100.3),(30.3,29,99.7)],[5.,4.2],12)
        tube(0x763626,[(-7,19,131),(-7,25,126),(-5.7,29,120),(-2,31,113),(2,32,108)],.31,6)
        s.oval(0x1f252a,(34.3,29*sign,99.5),(6.2,4.1,4.8),16,8)
        for k in range(4):
            tube(0x303239,[(35,26.6+1.55*k,102),(39.,26.6+1.55*k,101),(39.,26.6+1.55*k,98)],1.1,6)
        tube(DENIM,[(-18,10,81),(-10,13,79.),(0,14,75.),(11,16,71),
                    (15.5,16.5,69),(16.,16.7,66),(13.8,16,62.),
                    (11,15.5,50),(8.1,15.5,37),(7.2,15.5,34)],
             [8.3,9.,8.1,8.6,7.6,7.8,6.9,6.8,5.4,6],15)
        tube(0x727478,[(-15,19,80),(-10,22,79),(0,22.3,75),(10,24.6,71),(17,24,67),(12,22.6,51),(7,21,35)],.22,5)
        s.oval(0x2a2928,(12.,sign*15.5,29.8),(12.1,5.8,5.6),18,10)
        s.oval(0xc3ba9e,(12.,sign*15.5,25.6),(12.1,5.8,1.85),18,6)
        tube(SEAM,[(-23,12,114),(-19,14,127),(-9,14.5,129.5),
                   (4.,14,125),(6.,14.,117),(4.,15.,109),
                   (-10,17.1,98),(-24,14,97)],[2.8,2.8,2.76,2.75,2.3,2.1,1.8,1.8])
    # Rounded, tensioned backpack panels with an independent zip pocket.
    def pack(col,rows):
        a=np.arange(28)*math.tau/28
        rounder=lambda x:np.sign(x)*np.abs(x)**.48
        s.rings([np.column_stack((x+d*rounder(np.cos(a)),w*rounder(np.sin(a)),z+np.zeros_like(a)))
                 for z,x,d,w in rows],col)
    pack(0x243545,[(92,-26,6,12),(94,-27,8,14.9),(98,-28,8.6,15.6),
                    (118,-24.5,8.7,15),(123,-23,8,14.7),(126,-22,7,12)])
    pack(CANVAS,[(95,-34,2,10),(97,-35.,3.7,12.8),(105,-34.9,4.,13.4),
                  (110,-34.2,3.8,13.),(112,-33,3,11.2)])
    for side in (-1,1):
        s.cord(SEAM,[(-35,side*11,95),(-35,side*14,99),(-32,side*14,116),
                     (-30,side*13,123),(-28,side*10,125),(-28,0,126)],.58)
        s.cord(0x73858b,[(-34,side*12.5,95),(-34,side*14.4,99),(-31.4,side*14.5,116),
                         (-29,side*13.5,123),(-27,side*10,125),(-27,0,126)],.25)
        s.cord(0x152436,[(-38.4,side*9,96),(-39,side*10,98),
                         (-38,side*10,108),(-37.4,side*9,111)],.55)
        s.cord(0x344c5c,[(-26,side*11,92),(-26.5,side*13,89),(-25,side*14,86)],.81)
    s.cord(SEAM,[(-22,-5,124),(-23,-4,129),(-23,4,129),(-22,5,124)],1.06)
    cloth=finish(s,.8)
    x,y,z=cloth['p'].T
    cloth['uv'][:,0]=(y+.41*x)*.052
    cloth['uv'][:,1]=z*.052
    return cloth

def bike():
    m=Mesh()
    # A luggage loop and folded handle over the rear cushion.
    for s in (-1,1):
        points=[(-42,s*19,66),(-49,s*21.2,69),(-63,s*20.6,72),
                (-71,s*16,72),(-73.5,s*9,72.6),(-73.5,0,72.6)]
        for a,b in zip(points,points[1:]):
            m.pipe(CHROME,a,b,1.18,10)
        m.pipe(STEEL,(-58,s*20.,64.8),(-62,s*20,72),1.04)
        for z in (47,50,53):
            m.pipe(SEAL,(-57,s*23.1,z),(-67,s*21.5,z+1.),.62)
        m.pipe(CHROME,(-35,s*22.7,59.),(-60,s*21.4,60.),.43)
        # Rear wheel spring, alternate coils catching the sunlight.
        q=[(-58+17*t/34+2.6*math.cos(1.55*t),s*(8+3*t/34+2.6*math.sin(1.55*t)),
            23+23*t/34) for t in range(35)]
        for a,b in zip(q,q[1:]): m.pipe(STEEL,a,b,.59,5)
        for x in (-58.3,55.5):
            m.pipe(STEEL,(x,s*5.,21.9),(x,s*6.7,21.9),4.5,12)
            m.pipe(BLACK,(x,s*6.7,21.9),(x,s*7.3,21.9),2.2,6)
            for a in np.arange(6)*math.tau/6:
                xx=x+3.4*math.sin(a)
                zz=21.9+3.4*math.cos(a)
                m.pipe(CHROME,(xx,s*6.4,zz),(xx,s*7.2,zz),.57,6)
        # Ribs under the tail lamp, rubber bezel and registration fasteners.
        for y in (7.,):
            m.box(STEEL,-80.,s*y,42.2,.62,.75,.75)
        m.pipe(BLACK,(-82.1,s*11.9,56.2),(-84.1,s*11.9,63.5),.53)
        m.pipe(STEEL,(-82.,s*11.6,56.3),(-82.,0.,56.3),.41)
        m.pipe(SEAL,(-84.1,s*11.8,63.5),(-84.1,0.,63.5),.58)
        for z in (58.,59.4,60.8,62.2):
            x=-82.3-(z-57)*.315
            m.pipe((0x932d25,0,.24),(x,s*11.45,z),(x,0,z),.14)
        m.pipe(CHROME,(35,23*s,99),(32,s*34,99.4),.58)
        m.pipe(BLACK,(35,19*s,99),(32,s*21,92.),.45)
        m.pipe(BLACK,(32,s*21,92.),(33,s*12,85.),.45)
        for j in range(5):
            m.box(SEAL,4.,s*(5.+j*2.6),24.1,46.,1.,.6)
    # Chromed exhaust shield and actual recessed outlet.
    m.pipe(STEEL,(-43.,16.,25.),(-76.,17.,29.5),2.9,14)
    for i in range(6):
        m.pipe(BLACK,(-49-4*i,18.8,25.5+.55*i),(-51-4*i,18.8,27.8+.55*i),.54)
    m.pipe(CHROME,(-81.,12.7,27.),(-83.5,12.7,27.),3.81,20)
    disc=[(-83.6,12.7+3.31*math.sin(t),27+3.31*math.cos(t)) for t in np.arange(20)*math.tau/20]
    m.face((0x0d1013,0,.95),disc,(-1.,0.,0.),[(0,0)]*20)
    m.box(BLACK,-73.6,0,28.,2.1,18.,12.)
    m.box((0xffffff,6,.24),-76.,0,29.,1.18,9.,2.85)
    m.pipe(SEAL,(-74.,-9,22),(-74.,9,22),.73)
    return m.finish()


def trim():
    m=Mesh()
    # Reflective piping on the pouch and a stitched patch with a folded tab.
    m.box(SEAL,-39.,0,105.1,.7,24.,3.6)
    m.box((GOLD,0,.32),-39.43,0,105.1,.35,22.6,2.44)
    m.box((0xaba998,0,.49),-39.35,0,101.9,.29,20.5,.54)
    m.box((0x6a3922,0,.74),-34.,0,117.,.74,10.8,5.9)
    m.box((0xc59154,0,.67),-34.45,0,117.,.44,9.9,5.27)
    m.box(SEAL,-34.81,0,117.3,.34,6.5,1.1)
    for s in (-1,1):
        for k in range(6):
            m.box((0xc1aea0,0,.8),-34.77,s*(.5+.73*k),115.12,.14,.34,.18)
        m.box(SEAL,-36.,s*13.,109,.84,1.47,4.4)
        m.box(CHROME,-36.59,s*13.,109,.34,1.16,2.24)
        m.box(SEAL,-36.78,s*13.,108,.34,.55,2.8)
        m.box(BLACK,-36.,s*12.,97,.65,2.46,2.52)
        # Rear helmet extractors and rear certification strip.
        m.pipe(SEAL,(-13.4,s*5.,159.2),(-15.1,s*2.,159.9),1.18)
        m.pipe(STEEL,(-13.3,s*5.,160.1),(-15.,s*2.,160.8),.37)
    m.box(SEAL,-16.65,0,142.7,.68,7.,2.77)
    m.box((TAPE,0,.38),-17.18,0,142.8,.48,6.15,1.81)
    return m.finish()


def read(name):
    path=DATA/f"Models/{name}.dmesh"
    buf=path.read_bytes()
    magic,count=struct.unpack_from('<4sI',buf)
    assert magic==b'DRN1'
    off=8
    sections=[]
    for _ in range(count):
        tag,n=struct.unpack_from('<32sI',buf,off)
        data=np.frombuffer(buf,VERTEX,n,off+36)
        off+=36+36*n
        sections.append((tag.rstrip(b'\0').decode('ascii'),data))
    name,v=sections[0]
    assert name in ('white','ue_car') and len(v)>=N
    v=v[:N].copy()
    if name=='white':
        # Restore native car shading per shell. Lamp faces are separate boxes.
        v['uv']=.125
        v['col'][:,3]=140
        for rgb,rough in [(0x134568,.307),(0x245f83,.306),(0xb9d1d6,.112),
                          (0x9babb5,.23),(0xaab2b0,.2),(0xb2b6b6,.235),
                          (0x141923,.81),(0x212633,.71)]:
            mask=np.all(v['col'][:,:3]==list(rgb.to_bytes(3,'big')),axis=1)
            v['col'][mask,3]=round(rough*255)
        uv=np.array([(.01,.01),(.01,.99),(.99,.01),(.01,.99),(.99,.99),(.99,.01)])
        for rgb,cell in [(0xd52012,6),(0xfff4ce,4),(0xf57f22,5),(0xffbd55,5)]:
            mask=np.all(v['col'][:,:3]==list(rgb.to_bytes(3,'big')),axis=1)
            v['uv'][mask]=np.tile((uv+[cell%4,cell//4])/4.,(mask.sum()//6,1))
            v['col'][mask]=[255,255,255,43]
    return path,v,[(t,p) for t,p in sections if t in ('ue_honda','ue_plate')]


def shade(v,limit=38.):
    """Round the shading across edges softer than the limit, in degrees. The
    panels are coarse, and with flat normals the sun picked out every facet."""
    p=v['p'].reshape(-1,3,3).astype(float)
    n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    area=np.linalg.norm(n,axis=1)
    n/=np.maximum(area,1e-9)[:,None]
    n[(n*v['n'].reshape(-1,3,3).mean(1)).sum(1)<0]*=-1
    corner=np.unique(np.round(v['p'],2),axis=0,return_inverse=True)[1].ravel()
    order=np.argsort(corner,kind='stable')
    out=v.copy()
    for at in np.split(order,np.flatnonzero(np.diff(corner[order]))+1):
        face=at//3
        near=n[face]@n[face].T>math.cos(math.radians(limit))
        mean=near@(n[face]*area[face][:,None])
        size=np.linalg.norm(mean,axis=1)
        ok=size>1e-9
        out['n'][at[ok]]=mean[ok]/size[ok][:,None]
    return out


def build():
    rider,base,stickers=read('rider')
    parked,lean,decals=read('scooter')
    # The parked pose rests on a stand. Recover its transform from the
    # untouched chassis points, rather than scaling or re-posing the decals.
    a=np.column_stack((base['p'],np.ones(len(base))))
    mat=np.linalg.lstsq(a,lean['p'],rcond=None)[0]
    assert np.max(np.abs(a@mat-lean['p']))<.001
    base,lean,metal=shade(base),shade(lean),shade(bike())
    side=metal.copy()
    side['p']=metal['p']@mat[:3]+mat[3]
    side['n']=metal['n']@mat[:3]
    assemblies=[
        (parked,[('ue_car',lean),*decals,('ue_car',side)]),
        (rider,[('ue_car',base),*stickers,('ue_car',np.concatenate((metal,helmet(),trim()))),
                ('dr_cloth_rider',jacket())])]
    results=[]
    for path,parts in assemblies:
        data=bytearray(struct.pack('<4sI',b'DRN1',len(parts)))
        for key,v in parts:
            assert np.allclose(np.linalg.norm(v['n'],axis=1),1.,atol=.0001), key
            assert np.isfinite(v['p']).all() and np.isfinite(v['uv']).all()
            assert v['p'][:,2].min()>-.01 and v['p'][:,2].max()<170.
            data.extend(struct.pack('<32sI',key.encode('ascii'),len(v)))
            data.extend(v.tobytes())
        print(path.name,sum(len(v)//3 for _,v in parts),'triangles')
        results.append((path,data))
    return results


def main():
    y,x=np.mgrid[:512,:512]
    weave=np.sin(2*math.pi*x/5.12)*np.cos(2*math.pi*y/5.12)
    thread=227+np.random.default_rng(415).normal(0,8,x.shape)+weave*17+7*np.sin((x-y)*math.pi/8)
    data=build()
    texture=np.repeat(np.clip(thread,0,255).astype(np.uint8)[:,:,None],3,axis=2)
    Image.fromarray(texture).save(DATA/'Textures/dr_cloth_rider.png')
    for path,buf in data: path.write_bytes(buf)


if __name__=='__main__':
    main()

