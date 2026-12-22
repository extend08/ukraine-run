"""Partition street_detail fixtures into moving parts, in Chaos local coordinates."""
from collections import defaultdict
from itertools import product
import json
import numpy as np
from export_world import DEFAULT_OUTPUT as DATA, HEADER, SECTION, VERTEX, encode


class Movable:
    def __init__(self):
        self.groups=[]
        self.bodies=[]
        self.sections=[]

    def add(self,static,shape,f):
        local=type(static)()
        local.r=static.r
        shape(local,f)
        typ=shape.__name__
        split=defaultdict(lambda:defaultdict(list))
        start=len(self.bodies)
        for (mat,tint),tris in local.groups.items():
            if mat=='dkraw':
                static.groups[mat,tint].extend(tris)
                continue
            a=np.frombuffer(encode(np.asarray(tris)),dtype=VERTEX).copy().reshape((-1,3))
            a['rgb'][:,:,:3]=tint
            loc=a['p'].mean(axis=1)/100
            u=(loc[:,1]+1120-f.x)*f.c+(loc[:,0]+1120-f.y)*f.s
            h=loc[:,2]
            part=np.zeros(len(a),dtype=int)
            if typ=='bench':
                part[:]=np.where(u>1.15,4,np.where(u>0,2,1))
                if mat=='dkflaked':
                    part[:]=np.where(h>.53,5,3)
            elif typ=='power_box':
                if mat!='dkpatina':part[:]=np.where(u<0,1,2)
            elif typ=='pot':
                part[:]=np.where(h>.535,1,0)
            elif typ=='bicycle' and tint in [(39,39,38),(166,170,163)]:
                part[:]=np.where(u<0,1,2)
            for key in np.unique(part):
                split[key][mat].append(a[part==key])
        for j,parts in split.items():
            streams={k:np.concatenate(v).reshape(-1) for k,v in parts.items()}
            cloud=np.concatenate([v['p'] for v in streams.values()]).astype(float)
            # Oriented hulls keep wheel, seat and armrest collisions compact.
            rot=np.array([[f.s,-f.c,0],[f.c,f.s,0],[0,0,1.]])
            pts=cloud@rot
            lo,hi=pts.min(0),pts.max(0)
            origin=(lo+hi)*.5@rot.T
            ext=np.maximum((hi-lo)*.41,[2,2,2])
            hull=np.asarray(list(product([-1,1],repeat=3)))*ext@rot.T
            for name,vertices in streams.items():
                vertices['p']-=origin
                self.sections.append(SECTION.pack(name.encode(),len(vertices))+vertices.tobytes())
            weight={'bench':.099,'power_box':.34,'pot':.15}.get(typ,.084)
            self.bodies.append(dict(xyz=origin.round(3).tolist(),kind=typ,glass=False,
                count=len(streams),weight=weight,hull=hull.round(3).tolist()))
        w,d,x={'bench':(3.02,.67,.38),'power_box':(1.1,.6,0),
            'bicycle':(1.8,.51,0),'pot':(.88,.88,0),'bin_basket':(.55,.49,0)}[typ]
        self.groups.append([*f(x,0),1.5707963267948966-f.a,w,d,start,len(self.bodies)])

    def write(self):
        assert self.groups and 0<len(self.sections)<=1024
        dest=DATA/'Models/street_bodies'
        dest.with_suffix('.dmesh').write_bytes(HEADER.pack(b'DRN1',len(self.sections))+b''.join(self.sections))
        dest.with_suffix('.json').write_text(json.dumps(dict(groups=self.groups,bodies=self.bodies),separators=(',',':')))
        print(len(self.groups),'street fixtures,',len(self.bodies),'bodies,',len(self.sections),'sections')
