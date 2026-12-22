"""Modular pedestrians and pets for Ukraine Run.

Run python -B tools/unreal/locals.py. All measurements are centimetres.
The common reference frame for every section has +X forward, +Y right and
+Z up. Section order and the pivot constants below match the game rig.
Rebuilding adults downloads pinned CC0 data to build/actors03. The game
loads only the final meshes and character atlases, with no network access.
"""

from math import cos, pi, sin, tau
from pathlib import Path
from struct import Struct

import numpy as np


OUT = Path(__file__).resolve().parents[2] / "Unreal/UkraineRun/Content/DniproData/Models/Locals"
HEADER = Struct("<4sI")
PART = Struct("<32sI")
VERTEX = np.dtype([("p", "<f4", 3), ("n", "<f4", 3), ("uv", "<f4", 2), ("rgb", "u1", 4)])
HUMAN = [(0, 0, 91), (0, 0, 153), (0, -17.4, 142), (0, 17.4, 142),
         (0, -9, 91), (0, 9, 91), (-2.9,-22.8,114), (-2.9,22.8,114),
         (0,-9,48), (0,9,48), (0,-9,8), (0,9,8), (0,0,168)]
DOG = [(0, 0, 0), (25, 0, 51), (22, -8, 44), (22, 8, 44),
       (-22, -8, 44), (-22, 8, 44), (-31, 0, 50),
       (19.65,-8.53,26),(19.65,8.53,26),(-17,-8.53,29),(-17,8.53,29)]
CAT = [(0, 0, 0), (14, 0, 26), (12, -4.5, 23), (12, 4.5, 23),
       (-12, -4.5, 23), (-12, 4.5, 23), (-17, 0, 26),
       (10.43,-4.46,14.82),(10.43,4.46,14.82),(-8.77,-4.46,15.44),(-8.77,4.46,15.44)]


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-10)


def rgb(color):
    return np.array([(color >> 16) & 255, (color >> 8) & 255, color & 255], float)


def shade(color, k):
    r, g, b = np.clip(np.round(rgb(color)*k), 0, 255).astype(int)
    return int(r*65536 + g*256 + b)


def circle(n):
    theta = np.arange(n)*tau/n
    return np.cos(theta), np.sin(theta)


class Surface:
    """Smooth ring surfaces for figures, with hard-edged caps and accessories."""

    def __init__(self):
        self.buffers = []

    def faces(self, vertices, indices, color, normals=None, smooth=False):
        positions = np.asarray(vertices, dtype=float).reshape(-1, 3)
        indices = np.asarray(indices, dtype=int).reshape(-1, 3)
        tri = positions[indices]
        face = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
        keep = np.linalg.norm(face, axis=1)>1e-6
        if not keep.any():
            return
        if normals is not None:
            ns = np.asarray(normals).reshape(-1, 3)[indices]
        elif smooth:
            acc = np.zeros_like(positions)
            for k in range(3):
                np.add.at(acc, indices[:, k], unit(face))
            ns = unit(acc)[indices]
        else:
            ns = np.broadcast_to(unit(face)[:, None, :], tri.shape)
        v = np.empty((len(indices), 3), dtype=VERTEX)
        v["p"] = tri
        v["n"] = ns
        v["uv"] = 0
        v["rgb"][:, :, 3] = 255
        if callable(color):
            colors = np.asarray([rgb(color(*p)) for p in tri.mean(axis=1)])[:, None, :]
        else:
            colors = rgb(color)
        # Small baked falloff on the undersides of hems, ears and the chin.
        v["rgb"][:, :, :3] = np.clip(colors*(.966+.034*ns[:, :, 2:3]), 0, 255)
        # The loader treats (C-A) x (B-A) as the outward winding.
        self.buffers.append(v[keep, ::-1].copy().reshape(-1))

    def rings(self, points, color, normals=None, caps=True):
        r = np.asarray(points)
        n = len(r[0])
        a = np.arange((len(r)-1)*n)
        b = a+1-n*((a+1)%n == 0)
        indices = np.stack([a, b, b+n, a, b+n, a+n], axis=1).reshape(-1, 3)
        self.faces(r, indices, color, normals=normals, smooth=True)
        if caps:
            fan = [(0, j, j+1) for j in range(1, n-1)]
            self.faces(r[0, ::-1], fan, color)
            self.faces(r[-1], fan, color)

    def loft(self, color, profile, n=10, along_x=False):
        # (height, centre X, centre Y, radius X, radius Y), or
        # (forward, centre Y, centre Z, radius Y, radius Z) along X.
        c, s = circle(n)
        rings = [np.column_stack([x+rx*c, y+ry*s, np.full(n, z)]) for z,x,y,rx,ry in profile]
        a = np.asarray(rings)
        self.rings(a[:, :, [2,0,1]] if along_x else a, color)

    def cloth(self, color, profile, n=22):
        # Thin flutes from the seam downwards and bias creases where the
        # fabric bunches against the hip, elbow or cuff.
        c,s = circle(n)
        theta=np.arange(n)*tau/n
        source=np.asarray(profile).T
        heights=np.linspace(source[0,0],source[0,-1],max(5,round(np.ptp(source[0])/2.3)))
        rings=[]
        for j,z in enumerate(heights):
            x,y,rx,ry=(np.interp(z,source[0],row) for row in source[1:])
            f=sin(pi*j/(len(heights)-1))
            bias=np.sin(1.25*z+2.8*s)
            crease=(.33*np.cos(8*theta+z*.082)+.21*np.cos(5*theta+z*.16)+
                    .31*bias+.12*np.cos(3*theta-z*.72))*f
            rings.append(np.column_stack([x+(rx+crease)*c,y+(ry+crease)*s,
                                           z+.76*np.sin(theta*3+z*.112)*f]))
        self.rings(rings,color)

    def oval(self, color, center, radii, n=8, m=4, pitch=0):
        c, s = circle(n)
        latitudes = np.linspace(-pi/2, pi/2, m+1)
        p = np.stack([np.column_stack([c*cos(t), s*cos(t), np.full(n, sin(t))]) for t in latitudes])
        turn = np.array([[cos(pitch),0,sin(pitch)], [0,1,0], [-sin(pitch),0,cos(pitch)]])
        self.rings((p*radii)@turn+center, color, normals=unit(p/radii)@turn, caps=False)

    def cord(self, color, points, radius, n=6):
        p = np.asarray(points, float)
        t = unit(np.gradient(p,axis=0))
        u = np.eye(3)[np.argmin(abs(t[0]))]
        rings = []
        c,s = circle(n)
        for a,d,r in zip(p,t,np.broadcast_to(radius, len(p))):
            u = unit(u-np.dot(d,u)*d)
            v = np.cross(d,u)
            rings.append(a+r*(c[:,None]*u+s[:,None]*v))
        self.rings(rings, color)

    def patch(self, color, *points):
        self.faces(points, [(0,i,i+1) for i in range(1,len(points)-1)],color)

    def bytes(self):
        return np.concatenate(self.buffers).tobytes()


IVORY = 0xFCF3DA
INK = 0x25252F
BRASS = 0xEAB361
# Imported art only. MakeHuman system meshes, morphs and textures in the
# CharacterCreator CC0 export. No external runtime plugin or generator code.
# https://github.com/kblood/CharacterCreator/blob/master/LICENSE-NOTES.md
import io
import json
import struct
from functools import lru_cache
from urllib.request import urlopen
from PIL import Image,ImageDraw

CACHE=Path(__file__).resolve().parents[2]/'build/actors03'
REV='852e48f316b90a0937234886630e4fb4cdfd1f78'
TEX=OUT.parents[1]/'Textures'
TOPS=['shirt','tshirt','hoodie']
HAIRS=['short02','bob02','short04','ponytail01','afro01','bob01','short02','long01']
SKIN_TINT=[0xC99872,0xDEAB8A,0xC99372,0xB27751,0x87543A,0xD59878,0xD7AD8B,0xD0926B]
TOPS_BY_ID=['shirt','tshirt','shirt','hoodie','hoodie','tshirt','tshirt','shirt']
COATS=[0x7F9DAD,0xAD4537,0xE7D4AC,0xE6D8CB,0x494F60,0x57796B,0x504A46,0xEAE9D5]
JEANS=[0x464E5E,0x485B77,0x62544B,0x344254,0x74839B,0x4E4641,0x38618D,0x667587]
HAIR_TINT=[0x5E4232,0x895330,0xC3B69F,0x493831,0x43312C,0xAC8052,0xA07653,0x5E3E30]

def asset(name):
    CACHE.mkdir(exist_ok=True,parents=True)
    path=CACHE/name
    if not path.is_file():
        url=f'https://raw.githubusercontent.com/kblood/CharacterCreator/{REV}/output/{name}'
        with urlopen(url,timeout=30) as s: path.write_bytes(s.read())
    return path.read_bytes()

@lru_cache(None)
def load(name):
    b=asset(name+'.glb')
    size=struct.unpack_from('<I',b,12)[0]
    gltf=json.loads(b[20:20+size])
    raw=memoryview(b)[28+size:]
    @lru_cache(None)
    def read(index):
        q=gltf['accessors'][index]
        n=q['count']
        h={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[q['type']]
        k={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[q['componentType']]
        def view(a,k,m):
            v=gltf['bufferViews'][a['bufferView']]
            return np.frombuffer(raw,dtype=k,offset=v.get('byteOffset',0)+a.get('byteOffset',0),count=m)
        arr=np.zeros((n,h),k)
        if 'bufferView' in q:
            spec=gltf['bufferViews'][q['bufferView']]
            stride=spec.get('byteStride',np.dtype(k).itemsize*h)//np.dtype(k).itemsize
            arr=view(q,k,n*stride).reshape(n,stride)[:,:h]
        if 'sparse' in q:
            s=q['sparse']; m=s['count']
            ind=view(s['indices'],{5121:'u1',5123:'<u2',5125:'<u4'}[s['indices']['componentType']],m)
            arr=arr.copy()
            arr[ind]=view(s['values'],k,m*h).reshape(m,h)
        if q.get('normalized'): arr=arr.astype(float)/np.iinfo(k).max
        return arr
    def im(index):
        x=gltf['images'][index]
        v=gltf['bufferViews'][x['bufferView']]
        at=v.get('byteOffset',0)
        return Image.open(io.BytesIO(raw[at:at+v['byteLength']]))
    return gltf,read,im

def transform_axis(v):
    return np.asarray(v)[...,[2,0,1]]*[100,-100,100]

def rotation(src,dst):
    a=unit(src)
    b=unit(dst)
    x,y,z=np.cross(a,b)
    k=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return np.eye(3)+k+k@k/(1+np.dot(a,b))

def morph_set(i):
    params={'gender_female' if i%2 else 'gender_male':.92,
            'age_old':[.24,0,.53,.04,.06,.08,.17,.19][i],
            'weight_max':[.15,0,.31,.09,0,0,0,.19][i],
            'muscle_max':[.4,0,.06,0,.26,.04,.17,.03][i],
            'face_lips_incr':[.04,.24,0,.44,.29,.05,0,.16][i],
            'face_nose_width_incr':[.15,0,.2,.18,.37,.04,0,.23][i],
            'face_cheekbones_incr':.18 if i%2 else .11,
            'face_jaw_width_incr':0 if i%2 else .18,
            'blink_left':.025, 'blink_right':.025}
    return {k:v for k,v in params.items() if v}

def rig(params):
    source=json.loads(asset('base_body.joints.json'))
    j={n:transform_axis(v) for n,v in source['bones'].items()}
    for key,weight in params.items():
        for name,delta in source['morphs'].get(key,{}).items():
            j[name]+=weight*transform_axis(delta)
    trans={}
    def fit(bone,start,stop,p,q):
        src=j[stop]-j[start]
        stretch=np.linalg.norm(q-p)/np.linalg.norm(src)
        # Lengthen along the bone only. Uniform scaling inflated the
        # deltoids disproportionately and widened the sleeve openings.
        if bone.startswith(('upperarm','lowerarm','hand')):
            radial=.95 if bone.startswith('upperarm') else .99
            mat=rotation(src,q-p)@(radial*np.eye(3)+(stretch-radial)*np.outer(unit(src),unit(src)))
        else:
            mat=rotation(src,q-p)*stretch
        trans[bone]=mat,p-mat@j[start]
    fit('body','pelvis','neck_01',np.array([0.,0.,91.]),np.array([0.,0.,151.]))
    trans['head']=(np.eye(3)*1.035,np.array([3.4,0.,162.])-j['head']*1.035)
    for suffix,side in [('_l',-1),('_r',1)]:
        shoulder=np.array([0.,17.9*side,143.])
        elbow=np.array([-2.9,22.8*side,114.])
        hand=np.array([3.,23.6*side,89.])
        fit('upperarm'+suffix,'upperarm'+suffix,'lowerarm'+suffix,shoulder,elbow)
        fit('lowerarm'+suffix,'lowerarm'+suffix,'hand'+suffix,elbow,hand)
        fit('hand'+suffix,'hand'+suffix,'middle_03'+suffix,hand,np.array([6.,23.4*side,75.]))
        thigh=np.array([0.,9*side,91.])
        knee=np.array([0.,9*side,48.])
        foot=np.array([0.,9*side,8.])
        fit('thigh'+suffix,'thigh'+suffix,'calf'+suffix,thigh,knee)
        fit('calf'+suffix,'calf'+suffix,'foot'+suffix,knee,foot)
        trans['foot'+suffix]=(np.eye(3),foot-j['foot'+suffix])
    return trans

def warp(g,r,p,m,params,trans,hair):
    a=p['attributes']
    pos=r(a['POSITION']).astype(float)
    for key,weight in params.items():
        n=m['extras']['targetNames'].index(key)
        target=p['targets'][n]
        pos+=weight*r(target['POSITION'])
    xyz=transform_axis(pos)
    mats=[]
    offsets=[]
    parts=[]
    for index in g['skins'][0]['joints']:
        name=g['nodes'][index]['name']
        s=name[-2:]
        if name.startswith(('index_','middle_','ring_','pinky_','thumb_')): name='hand'+s
        if name.startswith('ball_'):name='foot'+s
        if name=='neck_01':name='body'
        key='head' if hair else name if name in trans else 'body'
        matrix,offset=trans[key]
        mats.append(matrix)
        offsets.append(offset)
        first={'upperarm':2,'lowerarm':6,'hand':6,'foot':10,'calf':8,'thigh':4}.get(key[:-2])
        parts.append(first+(s=='_r') if first else (1 if key=='head' else 0))
    bones=r(a['JOINTS_0'])
    weights=r(a['WEIGHTS_0'])
    mat=np.array(mats)[bones]
    ofs=np.array(offsets)[bones]
    bound=((np.einsum('nijk,nk->nij',mat,xyz)+ofs)*weights[:,:,None]).sum(axis=1)
    x,y,z=bound.T
    lateral=np.abs(y)
    # The acromion sits below the neck. The slope continues into the
    # upper arm rather than ending in a horizontal line across the chest.
    drop=np.clip((z-119)/25,0,1)*np.clip((lateral-6.5)/15,0,1)
    z-=drop*(3.15 if 'gender_female' in params else 2.35)
    y-=np.sign(y)*np.clip((lateral-8.)/11.,0,1)*np.clip((z-119.)/14.,0,1)*(
        1.13 if 'gender_female' in params else .4)
    # Slightly curl the last finger joints instead of extending every digit.
    fingertips=np.clip((83.-z)/10.,0.,1.)**2*np.clip((lateral-17.)/4.,0.,1.)*(z>64)
    y-=np.sign(y)*fingertips*1.64
    z+=fingertips*1.21
    return bound,np.array(parts)[bones[np.arange(len(bones)),weights.argmax(1)]]

# The atlas uses only the visible face, neck, arms and hands of the skinned
# mesh. Everything under the clothes is culled before export.
def atlases():
    TEX.mkdir(exist_ok=True,parents=True)
    g,r,im=load("base_body")
    p=g["meshes"][0]['primitives'][0]
    a=p['attributes']
    pos=r(a['POSITION'])
    idx=r(p['indices']).reshape(-1,3)
    xyz=pos[idx].mean(1)
    shown=idx[(xyz[:,1]>1.32)|((abs(xyz[:,0])>.19)&(xyz[:,1]>.84))]
    uv=r(a['TEXCOORD_0'])
    skin=Image.new('RGB',(2048,2048),(220,220,220))
    mask=Image.new('L',skin.size)
    draw=ImageDraw.Draw(mask)
    for tri in (uv[shown]*2048).astype(int):
        pts=list(map(tuple,tri.tolist()))
        draw.polygon(pts,255)
        draw.line(pts+[pts[0]],255,5)
    skin.paste(im(1),(0,0),mask)
    face=Image.new('RGBA',(3072,2048),'white')
    face.paste(skin,(0,0))
    face.paste(im(4),(2048,0))
    face.paste(im(2),(2048,1024))
    face.paste(im(3),(2560,1024))
    face.save(TEX/'dr_hairFace.png')
    outfits=Image.new('RGB',(4096,2048),'white')
    outfits.paste(skin,(0,0))
    for j,name in enumerate(TOPS+['jeans','shoes','boots']):
        model,_,texture=load('clothing_'+name)
        source=texture(next(k for k,v in enumerate(model['images']) if 'albedo' in v['name']))
        if j<3:
            outfits.paste(source.resize((1024,680)),(2048,j*682))
        elif name=='jeans':
            outfits.paste(source.resize((1024,1024)),(3072,0))
        else:
            source.save(TEX/('dr_cloth_'+name+'.png'))
    outfits.save(TEX/'dr_cloth.png')
    for name in set(HAIRS):
        _,_,texture=load('hair_'+name)
        texture(0).save(TEX/('dr_hair_'+name+'.png'))
    # Short overlapping tufts with continuous edges.
    rng=np.random.default_rng(171)
    grain=rng.normal(size=(512,512))
    y,x=np.mgrid[:512,:512]
    fur=sum(np.roll(grain,(-j//4,j),axis=(0,1)) for j in range(13))
    wave=np.round(2*np.sin(x*tau/128.+1.7*np.sin(y*tau/256.))).astype(int)
    pixels=221.+9.3*fur[(y+wave)%512,x]+7.4*grain
    Image.fromarray(np.clip(pixels,106,255).astype(np.uint8)).convert('RGB').save(TEX/'dr_cloth_fur.png')


def add_mesh(parts, xyz, tri, uv, owner, tint):
    # The source is right-handed, UE's procedural sections are left-handed.
    # Generate smooth bind normals and add inward underlaps at joint cuts.
    v=xyz[tri]
    normal=np.cross(v[:,2]-v[:,0],v[:,1]-v[:,0])
    valid=np.linalg.norm(normal,axis=1)>2.e-5
    tri,normal,owner=tri[valid],normal[valid],owner[valid]
    accum=np.zeros_like(xyz)
    for j in range(3):np.add.at(accum,tri[:,j],unit(normal))
    normals=unit(accum)
    for k in np.unique(owner):
        ix=tri[owner==k]
        data=np.zeros((len(ix),3),dtype=VERTEX)
        data["p"]=xyz[ix]
        data["n"]=normals[ix]
        data["uv"]=uv[ix]
        data["rgb"][:,:,:3]=np.clip(tint[ix],0,255)
        data["rgb"][:,:,3]=255
        parts[k].buffers.append(data.ravel())
    if np.unique(owner).size==1:return
    edges=np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]])
    own=np.tile(owner,3)
    key=np.sort(edges,axis=1)
    ids=np.lexsort((key[:,0],key[:,1]))
    a,b=ids[:-1],ids[1:]
    match=(key[a]==key[b]).all(1)&(own[a]!=own[b])
    for frm,to in [(a[match],b[match]),(b[match],a[match])]:
        for k in np.unique(own[frm]):
            subset=own[frm]==k
            e=edges[frm[subset]]
            other=own[to[subset]]
            use=(other!=k+1)&(other!=k-1) if k>1 else np.ones(len(e),bool)
            e,other=e[use],other[use]
            if not len(e):continue
            joint=np.array(HUMAN)[np.maximum(k,other)]
            core=xyz[e]
            # Extend both sides of a joint into the adjacent piece to
            # conceal cuts through the sleeves and trousers during motion.
            shift=(joint[:,None,:]-core)*.41
            inner=core+shift
            for j in range(len(inner)):
                upper=k<other[j]
                if max(k,other[j]) in (2,3):
                    inner[j,:,1]+=(1 if k<other[j] else -1)*np.sign(joint[j,1])*2.7
                elif max(k,other[j])==1:
                    inner[j,:,2]+=2.2 if upper else -2.2
                else:inner[j,:,2]+=-3.9 if upper else 3.9
            bridge=np.zeros((len(e),5),dtype=VERTEX)
            bridge['p'][:,:2]=core
            bridge['p'][:,2:4]=inner
            bridge['p'][:,4]=joint
            bridge['n']=normals[e[:,[0,1,0,1,0]]]
            bridge['uv']=uv[e[:,[0,1,0,1,0]]]
            bridge['rgb'][:,:,:3]=np.clip(tint[e[:,[0,1,0,1,0]]]*np.array([1.,1.,.83,.83,.64])[None,:,None],0,255)
            bridge['rgb'][:,:,3]=255
            rows=bridge[:,[1,0,2,1,2,3,3,2,4]].reshape(-1,3)
            a0,a1,a2=rows['p'].transpose(1,0,2)
            parts[k].buffers.append(rows[np.linalg.norm(np.cross(a1-a0,a2-a0),axis=1)>1e-5].reshape(-1))

def adult(i):
    parts=[Surface() for _ in HUMAN]
    top=TOPS_BY_ID[i]
    shoe='boots' if i in (0,2,3,7) else 'shoes'
    params=morph_set(i)
    trans=rig(params)
    for name in ['base_body','clothing_'+top,'clothing_jeans','clothing_'+shoe,'hair_'+HAIRS[i]]:
        g,r,_=load(name)
        for m in g['meshes']:
            for p in m['primitives']:
                mat=g['materials'][p['material']]['name']
                if mat in ('Tongue','Teeth','Cornea'):continue
                hair=name.startswith('hair_')
                xyz,bones=warp(g,r,p,m,params,trans,hair)
                a=p['attributes']
                tri=r(p['indices']).ravel().reshape(-1,3).astype(int)
                uv=np.clip(r(a['TEXCOORD_0']),.001,.999).astype(float)
                face=xyz[tri].mean(1)
                x,y,z=face.T
                side=(y>0).astype(int)
                if name=='base_body' and mat=='Skin':
                    zone=r(a['_CCZONE']).ravel().astype(int)
                    mask={'tshirt':8,'hoodie':1024,'shirt':512}[top]
                    visible=((zone[tri]&mask)==0).any(1)
                    armside=np.isin(bones[tri],[2,3,6,7]).any(1)
                    show=visible&((z>137.)|armside)
                    skin=np.broadcast_to(rgb(SKIN_TINT[i]),xyz.shape).copy()
                    neck=(xyz[:,2]<153.)&(abs(xyz[:,1])<12.)
                    skin[neck]*=.89
                    skull=z>153.
                    arm=(abs(y)>14.)&(z<148.)
                    own=np.where(arm,np.where(z<114,6,2)+side,0)
                    own[skull]=1
                    add_mesh(parts,xyz,tri[show],uv*[.5,1.],own[show],skin)
                    for buf in parts[1].buffers: buf['uv'][:,0]*=4/3
                    continue
                if name=='base_body':
                    owner=np.ones(len(tri),int)
                    if mat in ('Iris','Eye'):
                        color=[0x83A6BA,0x76A29C,0x79A4B4,0x9D6D46][i%4] if mat=='Iris' else 0xFFF8F1
                        xyz[:,0]+=.11
                        if mat=='Iris':
                            for sign in (-1,1):
                                eye=xyz[xyz[:,1]*sign>0.]
                                pt=[eye[:,0].max()+.021,eye[:,1].mean()-.196,eye[:,2].mean()+.14]
                                parts[1].oval(0xFFFFF5,pt,(.06,.139,.13),7,4)
                        uv=uv*[1/3,.5]+[2/3,0]
                    elif mat in ('Eyebrow','Eyelash'):
                        color=0x3F312D if mat=='Eyebrow' else 0x251D1E
                        uv=uv*[1/6,.25]+[2/3 if mat=='Eyebrow' else 5/6,.5]
                    else:continue
                elif hair:
                    color=HAIR_TINT[i]
                    owner=np.full(len(tri),12)
                elif name=='clothing_jeans':
                    color=JEANS[i]
                    owner=np.where((z>89.)|((abs(y)<4.)&(z>78.)),0,np.where(z>48.,4,8)+side)
                    uv=uv*[.25,.5]+[.75,0.]
                elif name=='clothing_'+shoe:
                    color=0x6F5246 if shoe=='boots' else (0xAA6357 if i==4 else 0xDED2BA)
                    owner=10+side
                    xyz[:,2]-=xyz[:,2].min()
                else:
                    color=COATS[i]
                    arms=(bones[tri]>=2)&(bones[tri]<=7)&(bones[tri]!=4)&(bones[tri]!=5)
                    sleeve=(arms.sum(1)>=2)&(abs(y)>13.)
                    owner=np.where(sleeve,np.where(z<114.,6,2)+side,0)
                    # A loose lower hem slides over the moving hips.
                    hem=np.clip((107.-xyz[:,2])/14.,0,1)*(abs(xyz[:,1])<20.)*(bones==0)
                    xyz[:,:2]*=(1.+.113*hem[:,None])
                    uv=uv*[.25,680/2048]+[.5,TOPS.index(top)*682/2048]
                tint=np.broadcast_to(rgb(color),xyz.shape).copy()
                if name.startswith('clothing_'):
                    x0,y0,z0=xyz.T
                    # Bunch denim at knees and ankles, shade stitched creases,
                    # keep faces at the waist and cuff boundaries aligned.
                    band=(np.exp(-((z0-46)/9)**2)+np.exp(-((z0-15)/5)**2) if name=='clothing_jeans'
                          else np.exp(-((z0-104.)/14.)**2))
                    ridge=np.sin(z0*1.6+y0*.8+x0*.3)*band
                    xyz[:,0]+=ridge*.22
                    tint*=np.clip(.99+.108*ridge-.1*band,.76,1.15)[:,None]
                add_mesh(parts,xyz,tri,uv,owner,tint)
    for j,part in enumerate(parts):
        part.slug='dr_hairFace' if j==1 else 'dr_hair_'+HAIRS[i] if j==12 else 'dr_cloth_'+shoe if j in (10,11) else 'dr_cloth'
    return parts


def pet_eye(g, x, y, z, iris, scale, cat=False):
    def point(color, dx,dy,dz, rx,ry,rz, n=8):
        g.oval(color,(x+dx*scale,y+dy*scale,z+dz*scale),(rx*scale,ry*scale,rz*scale),n,4)
    point(INK,0,0,0,.741,1.37,1.04,12)
    point(iris,.408,0,0,.503,1.106,.866,12)
    point(0x171722,.733,0,0,.321,.39 if cat else .716,.77,12)
    point(0xFFFFFF,1.036,-.237,.39,.108,.188,.18,8)
    g.cord(0x342B28,[(x+.21*scale,y-1.51*scale,z+.11*scale),
                       (x+.41*scale,y-.72*scale,z+.84*scale),
                       (x+.37*scale,y+.42*scale,z+.92*scale),
                       (x+.13*scale,y+1.43*scale,z+.26*scale)],
                       [.075*scale,.17*scale,.19*scale,.06*scale],6)

def coat_detail(parts,dog):
    for k,part in enumerate(parts):
        part.slug='dr_cloth_fur'
        for buf in part.buffers:
            x,y,z=buf['p'].T
            buf['uv'][:,0]=(x*.85+y*.54+z*.31)/17.
            buf['uv'][:,1]=(z*.82-y*.53+x*.39)/17.
            shade=.96+.075*np.sin(x*.88+y*.67+z*.59)+.065*np.cos(x*.26+y*.25-z*1.03)
            if k==0:
                shade*=.92+.16*buf['n'][:,2]
            if k==1:
                n=1. if dog else .52
                brow=np.exp(-((x/n-39.)/4.)**2-((z/n-62.)/2.6)**2-((abs(y)/n-5.4)/2.9)**2)
                shade*=1-.22*brow
            buf['rgb'][:,:3]=np.clip(buf['rgb'][:,:3]*shade[:,None],0,255)
    return parts


def dog_leg(upper,g, i, front, side, fur, marking):
    s=side
    step=(2.35 if i==0 else -2.1)*s*(1 if front else -1)
    y=s*8.53
    x=(22.73 if front else -24.15)+step
    sock=IVORY if i==0 else 0xCC9055
    if front:
        rows=[(4,x,y,2.58,2.15),(9,x-.67,y,2.03,1.92),
              (15,x-.5,y,2.09,1.98),(26,19.65+.34*step,y,3.1,2.6),
              (31,17.73,y,3.76,3.05),(39,20.67,y,5.79,3.86),
              (44,22,s*8.04,6.04,4.31),(48,22,s*7.51,4.12,3.04)]
    else:
        rows=[(4,x,y,2.29,2.12),(12,x-1.71,y,2.21,1.93),(16,x-2.63,y,2.41,2.09),
              (21,-23.63+.43*step,y,3.34,2.58),(29,-16.94+.29*step,y,5.21,3.86),
              (33,-16.31,y,6.63,4.08),(40,-20.06,y,8.71,5.18),
              (45,-22,s*7.87,7.43,4.71),(49,-22,s*6.77,5.19,3.6)]
    def leg_color(x,y,z):
        if z < (10.1 if front else 12.1):return sock
        return marking if z<32 and i else fur
    split=3 if front else 4
    z,x0,y0,w,d=rows[split]
    rows[split]=(z,19.65 if front else -17,y0,w,d)
    upper.loft(leg_color,rows[split:],12)
    upper.oval(leg_color,(rows[split][1],y0,z),(w,d,w),10,5)
    g.loft(leg_color,rows[:split+1],12)
    g.loft(sock,[(0,x+1.47,y,4.48,2.97),(.914,x+1.68,y,4.86,3.51),
                 (2.41,x+1.21,y,4.62,3.17),(4.24,x+.375,y,3.06,2.46),(5.61,x,y,2.28,1.97)],10)
    for k in [-1,0,1]:
        g.oval(shade(sock,.91),(x+5.26-.57*abs(k),y+k*1.86,1.21),(1.77,1.193,1.19),6,3)


def dog(i):
    parts=[Surface() for _ in DOG]
    body, head, tail=parts[0],parts[1],parts[6]
    fur=(0xB57E50,0x655447)[i]
    mark=(0xEADCC0,0xBC8B59)[i]
    dark=(0x794332,0x322D2B)[i]
    def coat(x,y,z):
        if i and z>43 and abs(x)<22:return dark
        if z<34 or (x>24 and z<44):return mark
        return fur
    body.loft(coat,[(-32.59,0,44.3,4.5,6.01),(-28,0,43.87,9.23,9.81),
                    (-22,0,43.04,11.61,12.6),(-11,0,44,9.89,10.23),
                    (-4,0,43.39,10.45,10.87),(7,0,42.66,12.04,12.89),
                    (18.69,0,41.53,12.59,14.79),(24.73,0,42.49,10.83,12.1),
                    (30.61,0,43.92,7.41,9.51)],14,True)
    body.loft(fur,[(35,21,0,9.54,8.98),(42,22.75,0,11.12,11.2),
                   (48.91,23.72,0,10.02,10.41),(55.43,26.66,0,8.52,8.11),
                   (59.16,29.4,0,7.91,7.29)],12)
    body.oval(mark,(28.92,0,40.71),(4.41,7.34,10.58),10,5,-.29)
    collar=0x359392 if i==0 else 0xD5533D
    body.cord(collar,[(24.81,0,51.09),(25.81,0,53.24)],[10.64,10.27],24)
    body.oval(BRASS,(35.01,0,46.19),(.46,1.83,1.81),9,4)
    head.loft(fur,[(50.98,31,0,5.43,5.33),(53.66,32.38,0,9.43,7.46),
                   (58.16,32,0,10.69,9.63),(63.02,31.56,0,10.11,9.06),
                   (67.38,31,0,7.97,7.55),(69.49,30.94,0,4.05,4.16)],14)
    # Open retriever mouth, closed dark shepherd muzzle.
    muzzle=mark if i==0 else dark
    head.oval(muzzle,(40.44,0,53.79),(7.76,4.62,2.25),10,4,-.13)
    head.oval(0x3C2227,(42.33,0,54.81),(6.73,4.91,1.55),11,4,-.093)
    if not i:
        head.oval(0xE38583,(47.12,0,52.98),(4.31,2.39,1.28),11,5,-.91)
    head.loft(muzzle,[(35.16,0,57.84,7.68,6.12),(40.9,0,58.0,6.37,4.94),
                      (47.21,0,57.46,5.02,3.93),(50.13,0,57.16,3.09,2.54)],12,True)
    head.oval(0x242128,(49.86,0,59.26),(2.69,3.42,2.37),15,8)
    head.oval(0x6E6260,(51.96,-.57,60.612),(.33,1.57,.38),6,3,-.48)
    for j,s in enumerate((-1,1)):
        head.oval(0x141317,(52.18,s*1.71,59.15),(.29,.78,.72),6,3)
        head.oval(shade(mark,.73),(38.13,5.1*s,64.67),(1.37,1.59,.57),10,6,.13)
        pet_eye(head,39.83,5.49*s,62.21,0xAC754C,1.13)
        for j0 in range(3):
            head.cord(0xD6CBB1,[(44.4,5.59*s,56.96+.32*j0),
                             (43.5,7.74*s,56.1+.65*j0),(41.5,10.25*s,55.73+1.28*j0)],
                             [.055,.045,.01],4)
        if i==0:
            head.loft(dark,[(50.82,29,11.74*s,1.81,1.32),
                            (54,28.01,11.69*s,5.02,2.54),
                            (60.01,27.95,10.59*s,5.61,2.78),
                            (65.35,28.98,8.73*s,4.9,3.58),
                            (67.48,28.47,6.41*s,2.84,2.31)],9)
        else:
            head.loft(dark,[(63.51,27.13,5.47*s,4.84,4.26),
                            (68.19,27.01,7.02*s,3.88,4.43),
                            (74.8,25.99,8.16*s,2.06,2.48),
                            (79.72,25,9.17*s,.39,.414)],9)
            head.patch(0xA96D54,(31.16,4.01*s,67.15),(31.18,9.42*s,67.69),
                       (26.19,9.12*s,77.48))
        for k in range(15):
            h=39.2+.69*k
            a=22.32+sin(k*1.25)*3.7
            b=(10.88-.12*(h-40))*s
            body.cord(shade(fur,.87+.2*sin(k*1.69)),[(a,b*.89,h+2.6),
                 (a-.91,b,h),(a-4.3,b*1.08,h-1.42)],[.66,.94,.07],5)
        dog_leg(parts[2+j],parts[7+j],i,True,s,fur,mark)
        dog_leg(parts[4+j],parts[9+j],i,False,s,fur,mark)
    if i:
        tail.cord(lambda x,y,z: dark if z<32 else fur,
                  [(-29,0,49.1),(-35,0,46),(-41,1.4,38),(-48,2,30),(-55,4.78,27),(-60,6,28)],
                  [3.06,4.31,4.13,3.93,2.67,.65],9)
    else:
        tail.cord(lambda x,y,z: mark if z>61 else fur,
                  [(-29,0,49.1),(-38,0,51),(-45,-2,56),(-50,-5,63),(-51.64,-8,69)],
                  [3.37,3.09,3.11,2.23,.93],9)
    return coat_detail(parts,True)


def cat_leg(upper,g, i, front, side, fur):
    s=side
    step=1.1*s*(1 if front else -1)
    x=(12.66 if front else -13.17)+step
    y=4.46*s
    if front:
        rows=[(2.02,x,y,1.35,1.13),(8.84,x-.45,y,1.11,.963),
              (14.82,10.43+step*.37,y,1.62,1.34),(18.39,10.47,y,2.131,1.65),
              (22.37,12,y,3.171,2.172),(25.1,12,y,2.29,1.63)]
    else:
        rows=[(2,x,y,1.49,1.22),(7.3,x-1.92,y,1.31,1.16),
              (10.2,x-1.74,y,1.58,1.31),(15.44,-8.77,y,2.93,2.17),
              (19.43,-10.04,y,4.23,2.55),(23,-12,y,4.86,2.67),
              (26.03,-12.4,y,3.57,1.793)]
    def band(x,y,z):
        if z<8.9:return IVORY
        if not i and (14.9<z<18.32):return 0x9E552D
        return fur
    split=2 if front else 3
    z,x0,y0,w,d=rows[split]
    rows[split]=(z,10.43 if front else -8.77,y0,w,d)
    upper.loft(band,rows[split:],10)
    upper.oval(band,(rows[split][1],y0,z),(w,d,w),10,5)
    g.loft(band,rows[:split+1],10)
    g.loft(IVORY,[(0,x+.73,y,2.24,1.53),(.74,x+.88,y,2.52,1.72),
                  (1.57,x+.68,y,2.17,1.55),(2.72,x,y,1.36,1.18)],8)
    for k in [-1,0,1]:
        g.oval(0xF3E6CF,(x+2.7-.24*abs(k),y+k*.87,.659),(.812,.54,.63),6,3)


def cat(i):
    parts=[Surface() for _ in CAT]
    body,head,tail=parts[0],parts[1],parts[6]
    fur=(0xD88A46,0x323542)[i]
    dark=(0x8D4422,0x252833)[i]
    def coat(x,y,z):
        if z<16 or (x>12 and z<25):return IVORY
        if not i and z>23 and (x+abs(y)*.43)%6<1.53:return dark
        return fur
    body.loft(coat,[(-17.26,0,22.8,2.62,3.11),(-15,0,22.26,5.26,5.7),
                    (-12,0,22.48,6.45,6.92),(-9,0,22.54,6.29,6.57),
                    (-6,0,22.28,5.96,6.16),(-3,0,22.11,5.63,6.18),
                    (0,0,21.82,5.61,6.64),(3,0,21.71,5.74,6.73),
                    (6,0,21.56,5.92,6.84),(9,0,21.66,6.07,7.12),
                    (12,0,22.45,5.87,6.74),(16.41,0,23.72,3.81,4.69)],12,True)
    body.oval(fur,(12.93,0,25.43),(5.18,5.196,6.61),11,5,-.19)
    body.oval(IVORY,(15.56,0,22.52),(3.06,4.58,6.57),10,5,-.25)
    head.loft(fur,[(26.88,18.49,0,4.53,4.71),(28.49,18.63,0,5.77,6.72),
                   (31.61,18.25,0,6.38,7.07),(34.5,17.84,0,5.78,6.41),
                   (36.79,17.26,0,4.5,5.32),(38.11,17.69,0,2.18,2.67)],14)
    if not i:
        for k in (-1,0,1):
            head.cord(dark,[(22.49,1.46*k,34.89),(21.34,1.81*k,36.67),
                            (19.15,1.83*k,37.73)],[.186,.457,.316],5)
    else:
        head.oval(IVORY,(23.9,0,31.15),(1.04,1.28,3.42),9,4,.13)
    for j,s in enumerate([-1,1]):
        head.loft(fur,[(34.44,16.89,4.3*s,3.08,2.87),(37.02,17.02,4.98*s,2.48,2.53),
                       (40.94,16.43,6.34*s,1.08,1.14),(42.87,16.07,7.05*s,.24,.29)],9)
        head.patch(0xBF796E,(19.58,3.331*s,36.49),(19.28,6.39*s,36.63),
                   (16.88,6.95*s,41.4))
        pet_eye(head,23.71,3.02*s,32.46,0x85B77A if i else 0xDDB951,1.12,True)
        head.oval(IVORY,(24.15,s*1.63,29.09),(2.41,2.22,1.81),9,4)
        for level in (-1,0,1):
            head.cord(0xD9D1BD,[(25.69,2.71*s,29.21+.361*level),
                                (25.9,6.22*s,29.16+level*.824),
                                (24.43,10.3*s,28.62+level*1.6)], [.086,.069,.034],4)
        for k in range(12):
            h=28.4+.47*k
            y=(6.67-.095*abs(6-k))*s
            head.cord(shade(fur,.87+.23*sin(k*1.49)),[(19,y*.87,h+.57),
                  (18,y,h),(15.9,y*1.18,h-.84)],[.47,.51,.06],5)
        cat_leg(parts[2+j],parts[7+j],i,True,s,fur)
        cat_leg(parts[4+j],parts[9+j],i,False,s,fur)
    head.oval(0xC16F66,(26.41,0,30.04),(.91,1.087,.653),8,4)
    head.oval(IVORY,(23.66,0,27.27),(2.56,2.58,1.31),9,4)
    if i:
        tail.cord(lambda x,y,z: IVORY if x< -33 else fur,
                  [(-15,0,25),(-21,0,25.68),(-27,-2,25),(-33,-4,22),
                   (-37,-6,18.86),(-38.5,-9,19.13),(-37,-12,21.4)],
                  [1.84,1.94,1.87,1.75,1.66,1.38,.61],9)
    else:
        tail.cord(lambda x,y,z: dark if z%5.51<2.31 or z>42 else fur,
                  [(-15,0,25),(-20,0,26),(-22,0,29.5),(-23,0,32),(-23.5,.36,34.84),
                   (-24,1.03,37.41),(-25,2.04,40.15),(-26.34,3.1,42.78),
                   (-29.54,4.02,43.7),(-31.48,4.22,42.26)],
                  [1.76,1.987,2.05,1.98,1.94,1.84,1.66,1.58,1.42,.658],9)
    return coat_detail(parts,False)


def check(data, pivots):
    assert HEADER.unpack_from(data,0)==(b"DRN1",len(pivots))
    offset=HEADER.size
    vertices=[]
    for j,pivot in enumerate(pivots):
        label,count=PART.unpack_from(data,offset)
        offset+=PART.size
        slug=label.rstrip(b"\0").decode()
        assert (slug=="white" or (TEX/(slug+".png")).is_file()) and count>0 and count%3==0
        v=np.frombuffer(data,dtype=VERTEX,count=count,offset=offset)
        offset+=count*VERTEX.itemsize
        assert np.isfinite(v['p']).all() and np.isfinite(v['n']).all()
        assert np.allclose(np.linalg.norm(v['n'],axis=1),1,atol=.0001)
        assert v['rgb'][:,3].min()==255
        a,b,c=v['p'].reshape(-1,3,3).transpose(1,0,2)
        assert np.linalg.norm(np.cross(c-a,b-a),axis=1).min()>1e-6
        if j>0 and j!=12:
            # Prevent accidental local re-centring of a limb before animation.
            p=v['p']
            assert (p.min(axis=0)-.1<=pivot).all() and (p.max(axis=0)+.1>=pivot).all()
        vertices.append(v)
    p=np.concatenate(vertices)['p']
    assert offset==len(data) and p[:,2].min()==0
    assert 2000<=len(p)//3<=45000
    return len(p)//3, np.ptp(p,axis=0)


def export():
    OUT.mkdir(parents=True,exist_ok=True)
    atlases()
    for make,rig,count in [(adult,HUMAN,8),(dog,DOG,2),(cat,CAT,2)]:
        for i in range(count):
            parts=make(i)
            data=bytearray(HEADER.pack(b'DRN1',len(parts)))
            for part in parts:
                buf=part.bytes()
                data.extend(PART.pack(getattr(part,"slug","white").encode(),len(buf)//VERTEX.itemsize))
                data.extend(buf)
            triangles,size=check(data,rig)
            name=f'{make.__name__}{i}.dmesh'
            (OUT/name).write_bytes(data)
            print(name,len(parts),'sections',triangles,'triangles',np.round(size,1),'cm')


if __name__=='__main__':
    export()
