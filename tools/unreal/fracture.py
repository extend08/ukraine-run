"""Build closed, textured, separately movable set pieces for the fictional market.

The intact models and these rigid body meshes share arcade.py's exact surfaces.
Splits are in the stage's local frame. The save step changes to UE centimetres.
"""
from collections import defaultdict
from pathlib import Path
import json
import math
from random import Random

import numpy as np
from shapely import MultiPoint, box, voronoi_polygons
from shapely.geometry.polygon import orient

import arcade
from export_world import HEADER, SECTION, MID, VERTEX, cross

Base = arcade.Mesh
OUT = arcade.OUT
WHITE = (255, 255, 255)


class Shard:
    def __init__(self, poly, axes, normal, thick, material, color, kind, rng):
        self.kind = kind
        self.parts = defaultdict(list)
        self.glass = False
        axis, a, b = axes
        self.axis, self.a, self.b = axes
        self.poly = poly
        self.bounds = poly.bounds
        self.middle = normal
        self.center2 = np.array(poly.centroid.coords[0])
        coords = np.array(orient(poly, sign=1.).exterior.coords[:-1])
        self.planes = []
        for p, q in zip(coords, np.roll(coords, -1, axis=0)):
            edge = q-p
            n = np.array([-edge[1],edge[0]])
            self.planes.append((n[0],n[1],-n.dot(p)))
        # Back, exposed core, and the original plaster. Edges are rough brick.
        def surf(pt, side):
            row = [0.,0.,0.]
            row[axis] = normal+side*thick*.5
            row[a],row[b] = pt
            return row
        faces = [[surf(p, side) for p in coords] for side in (-1,1)]
        self.hull = np.array(faces[0]+faces[1])
        self.mass = float(poly.area*thick)
        for side,face in enumerate(faces):
            if side == 0:
                face = face[::-1]
            for j in range(1,len(face)-1):
                for point in (face[0],face[j],face[j+1]):
                    self.parts[material].append((*point,point[a]/3.4,-point[b]/3.4,*color))
        for n in range(len(coords)):
            pale = rng.randint(145,215)
            tint = (pale, int(pale*.86), int(pale*.71))
            corners = [faces[0][n-1],faces[0][n],faces[1][n],faces[1][n-1]]
            for k in (0,1,2,0,2,3):
                self.parts['dkbroken'].append((*corners[k], float(k in (1,2)), .23*float(k>1), *tint))

    def clip(self, face, tex):
        # Interpolate the original UVs on every fracture line, including the
        # continuous letters, glass and fabric on the outside of the set.
        a,b = self.a,self.b
        for nx,ny,d in self.planes:
            new = []
            last = face[-1]
            prev = last[a]*nx + last[b]*ny + d
            for now in face:
                t = now[a]*nx + now[b]*ny + d
                if (t>=0)!=(prev>=0):
                    s = prev/(prev-t)
                    new.append(tuple(u+(v-u)*s for u,v in zip(last,now)))
                if t>=0:
                    new.append(now)
                prev,last = t,now
            if len(new)<3:
                return
            face = new
        if tex in ('ue_arc_glass','dkglass'):
            self.glass = True
        for j in range(1,len(face)-1):
            self.parts[tex].extend((face[0],face[j],face[j+1]))


class StageMesh(Base):
    def __init__(self,*args):
        super().__init__(*args)
        self.shards = []
        self.groups = []
        self.rng = Random(round(self.x*137+self.y*901))

    def slab(self, center, dims, axis, material, tint, kind, spacing):
        a,b = ((1,2),(0,2),(0,1))[axis]
        u,v = center[a],center[b]
        w,h = dims[a],dims[b]
        lo,bt = u-w/2,v-h/2
        rect = box(lo,bt,lo+w,bt+h)
        nx,ny = max(1,round(w/spacing)),max(1,round(h/spacing))
        sites = [(lo+(i+self.rng.uniform(.16,.84))*w/nx,
                  bt+(j+self.rng.uniform(.18,.82))*h/ny) for i in range(nx) for j in range(ny)]
        polys = [rect] if len(sites)<2 else [c.intersection(rect) for c in
            voronoi_polygons(MultiPoint(sites),extend_to=rect).geoms]
        group = []
        for poly in polys:
            if poly.area<.001: continue
            group.append(Shard(poly,(axis,a,b),center[axis],dims[axis],material,tint,kind,self.rng))
        self.shards.extend(group)
        self.groups.append((center,dims,axis,a,b,group))

    def box(self,c,x,y,z,w,d,h,mat="white",spin=0.,tilt=0.):
        if w>=3. and d>=4. and h>1.:
            for sign in (-1,1):
                self.slab((x,y+sign*(d/2-.132),z+h/2),(w,.264,h),1,mat,c,'front' if sign<0 else 'back',1.63)
                self.slab((x+sign*(w/2-.131),y,z+h/2),(.262,d-.533,h),0,mat,c,'side',1.9)
        elif w>=3. and d>=4. and h<=1.:
            if z<.1:
                # Low foundation trim stays in place.
                self.slab((x,y,z+h*.5),(w,d,h),2,mat,c,'plinth',4.2)
            else:
                self.slab((x,y,z+h*.5),(w,d,h),2,mat,c,'deck',2.65)
        elif w>3 and d<.18 and 0.7<h<1.1 and 2.8<z<3.01:
            self.slab((x,y,z+h*.5),(w,d,h),1,mat,c,'sign',8.)
        else:
            super().box(c,x,y,z,w,d,h,mat,spin,tilt)

    def save(self,name):
        if name.endswith('_ruins'): return ''
        # Associate window casings, balconies, tile ridges etc. with their
        # host panel. Recessed fittings are clipped by the same Voronoi cell.
        for tex,rows in self.parts.items():
            for j in range(0,len(rows),6):
                face = [rows[j+k] for k in (0,1,2,5)]
                p = [sum(r[i] for r in face)*.25 for i in range(3)]
                def score(group):
                    pos,size,k,a,b,shards = group
                    g = shards[0].kind
                    if (tex=='ue_arc_signs') != (g=='sign'): return 1e6
                    outside = sum(max(0,abs(p[i]-pos[i])-size[i]/2)**2 for i in [a,b])
                    return abs(p[k]-pos[k])**2 + outside*3. + (.8 if g=='plinth' else 0)
                pos,size,k,a,b,group = min(self.groups,key=score)
                # Project outlying trims onto nearest cells by extending only
                # perimeter edges (their real positions and UVs stay intact).
                left,right = min(q[a] for q in face),max(q[a] for q in face)
                low,high = min(q[b] for q in face),max(q[b] for q in face)
                for piece in group:
                    xa,ya,xb,yb = piece.bounds
                    if (xa>right+.0001 and xa>pos[a]-size[a]/2+.0001 or
                        xb<left-.0001 and xb<pos[a]+size[a]/2-.0001 or
                        ya>high+.0001 and ya>pos[b]-size[b]/2+.0001 or
                        yb<low-.0001 and yb<pos[b]+size[b]/2-.0001): continue
                    old = piece.planes
                    piece.planes=[(x1,y1,t) for x1,y1,t in old if not (
                        abs(x1)<1e-8 and min(abs(t+y1*(pos[b]+s*size[b]/2)) for s in (-1,1))<1e-7 or
                        abs(y1)<1e-8 and min(abs(t+x1*(pos[a]+s*size[a]/2)) for s in (-1,1))<1e-7)]
                    piece.clip(face,tex)
                    piece.planes=old
        self.write(name)
        return name

    def write(self,name):
        bodies = []
        blobs = []
        def transform(p):
            return p[..., [1,0,2]]*np.array([self.side*100,self.side*100,100])
        for piece in self.shards:
            centroid = piece.hull.mean(axis=0)
            pivot = transform(centroid)+np.array([(self.y-MID)*100,(self.x-MID)*100,0])
            start=len(blobs)
            for tex,rows in piece.parts.items():
                a=np.array(rows).reshape(-1,3,8)
                p=transform(a[:,:,:3]-centroid)
                norm=cross(p)
                length=np.linalg.norm(norm,axis=1)
                ok=length>.015
                if not ok.any(): continue
                out=np.empty((int(sum(ok)),3),dtype=VERTEX)
                out['p']=p[ok]
                out['n']=(norm[ok]/length[ok,None])[:,None,:]
                out['uv']=a[ok,:,3:5]
                out['rgb'][:,:,:3]=a[ok,:,5:]
                out['rgb'][:,:,3]=255
                blobs.append(SECTION.pack(tex.encode(),len(out)*3)+out.tobytes())
            assert start<len(blobs)
            hull=transform(piece.hull-centroid)*.954
            assert np.linalg.matrix_rank(hull)==3
            bodies.append(dict(xyz=pivot.round(3).tolist(),hull=hull.round(3).tolist(),
                count=len(blobs)-start,kind=piece.kind,glass=piece.glass,weight=round(piece.mass,5)))
        assert 0<len(blobs)<1024
        (OUT/(name+'_cut.dmesh')).write_bytes(HEADER.pack(b'DRN1',len(blobs))+b''.join(blobs))
        (OUT/(name+'_cut.json')).write_text(json.dumps(dict(bodies=bodies),separators=(',',':')))
        print(name,len(bodies),'pieces',len(blobs),'sections',sum(r['glass'] for r in bodies),'glazed')


if __name__=='__main__':
    arcade.Mesh=StageMesh
    for idx,lot in enumerate(arcade.LOTS):
        arcade.building(idx,lot)
