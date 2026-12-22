import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// The maps use metres east and north. Both rail tops must coincide with the
// traffic transform at +.122 m. Asphalt (+.085) covers the lower ballast and
// sleepers at crossings, leaving the flangeway and running surface visible.
function railTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 512; canvas.height = 512;
  const ctx = canvas.getContext('2d');
  let state = 1942;
  const rand = () => ((state = (Math.imul(state, 1664525)+1013904223) >>> 0) / 4294967296);
  ctx.fillStyle = '#695e50'; ctx.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 19537; i++) {
    const x = rand()*512, y = rand()*512;
    const w = 1 + rand()*7, h = 1 + rand()*5;
    const shade = Math.round(61 + rand()*99), warm = Math.floor(rand()*23);
    ctx.fillStyle = 'rgba(31,25,23,.42)';
    ctx.fillRect(x, y+h*.42, w, h);
    ctx.fillStyle = 'rgb('+(shade+warm)+','+shade+','+(shade-11)+')';
    ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(x+.75*w,y-h*.17);
    ctx.lineTo(x+w,y+h*.78); ctx.lineTo(x+.2*w,y+h); ctx.fill();
  }
  // Oil darkening between the tracks and rain streaks below the rail foot.
  const dirt = ctx.createLinearGradient(0,0,512,0);
  for (const [f, color] of [[0,'#696331b0'],[.12,'#a3945e22'],[.246,'#2d1b159d'],
    [.31,'#24181545'],[.5,'#221d198b'],[.69,'#35231c40'],[.754,'#291b1598'],
    [.88,'#9b905822'],[1,'#68692db0']]) dirt.addColorStop(f, color);
  ctx.fillStyle=dirt; ctx.fillRect(0,0,512,512);
  const map = new T.CanvasTexture(canvas);
  map.wrapT=T.RepeatWrapping;
  map.anisotropy=4; map.colorSpace=T.SRGBColorSpace;
  return map;
}

function sleeperTexture() {
  const canvas=document.createElement('canvas');
  canvas.width=512;canvas.height=64;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='#f1ecdf';ctx.fillRect(0,0,512,64);
  for(let i=0;i<1050;i++) {
    const x=(i*11.147)%512, y=(i*i*2.71828)%64;
    ctx.fillStyle=i%3?'#81603c2c':'#17120c1b';
    ctx.fillRect(x,y,1+i%8,1.2);
  }
  for(const x of [90,422]) {
    ctx.fillStyle='#664934a8';ctx.fillRect(x-40,0,80,64);
    ctx.fillStyle='#473932';ctx.fillRect(x-32,3,64,58);
    ctx.fillStyle='#a99b86';ctx.fillRect(x-30,6,60,52);
    for(const side of [-1,1]) for(const y of [16,46]) {
      ctx.fillStyle='#392821';ctx.beginPath();ctx.arc(x+side*25,y,5.8,0,6.29);ctx.fill();
      ctx.fillStyle='#c4ae91';ctx.beginPath();ctx.arc(x+side*25-1,y-1,2.4,0,6.29);ctx.fill();
    }
  }
  const map=new T.CanvasTexture(canvas);
  map.colorSpace=T.SRGBColorSpace; map.anisotropy=4;
  return map;
}

export function addTracks(scene, world) {
  const result = new T.Group();
  result.name = 'Колія №2 · Соцмісто — БАМ';
  const routes = world.roads.filter(r => r.kind === 'tram');
  const metal = new T.MeshStandardMaterial({vertexColors:true, roughness:.67, metalness:.19,
    side:T.DoubleSide});
  const ballast = new T.MeshLambertMaterial({map:railTexture(),side:T.DoubleSide});
  const sleeper = new T.BoxGeometry(2.34,.038,.215);
  const timber = new T.MeshLambertMaterial({map:sleeperTexture()});
  const clip = new T.Object3D(), swatch = new T.Color();
  const spans = [];
  const allSegments = [];
  const add = (geometry,mat) => {
    const mesh = new T.Mesh(geometry,mat);
    mesh.receiveShadow = true;
    result.add(mesh);
    return mesh;
  };

  for (const {pts} of routes) {
    const bed = [], uv = [], pos = [], colors = [], ties = [];
    const normals = [];
    for (let i=1; i<pts.length; i++) {
      const [x,y]=pts[i-1], [u,v]=pts[i];
      const len = Math.hypot(u-x,v-y);
      if(len < .00001) continue;
      const normal = [(y-v)/len,(u-x)/len];
      allSegments.push([x,y,u-x,v-y,len*len]);
      normals.push(normal);
    }
    if (!normals.length) continue;
    let along=0, nextTie=.31;
    const stripAt = pts.map(([x,y], i) => {
      const a = normals[i-1] ?? normals[0], b = normals[i] ?? normals.at(-1);
      const f = 1/Math.max(.86, 1 + a[0]*b[0] + a[1]*b[1]);
      const dx = (a[0]+b[0])*f, dy = (a[1]+b[1])*f;
      return (width,height) => [x+width*dx, height, -y-width*dy];
    });
    for (let i=1; i<pts.length; i++) {
      const [x,y]=pts[i-1], [u,v]=pts[i], len=Math.hypot(u-x,v-y);
      if (!len) continue;
      const a=stripAt[i-1], b=stripAt[i];
      function ribbon(left, height, right, rise, color) {
        const p = a(left,height), q=b(left,height), r=b(right,rise), s=a(right,rise);
        if (color !== undefined) {
          pos.push(...p,...q,...r,...p,...r,...s);
          swatch.setHex(color);
          for(let j=0;j<6;j++) colors.push(swatch.r,swatch.g,swatch.b);
        } else {
          bed.push(...p,...q,...r,...p,...r,...s);
          const l=.5+left/3.08, h=.5+right/3.08, t=along/3.08, z=(along+len)/3.08;
          uv.push(l,t,l,z,h,z,l,t,h,z,h,t);
        }
      }
      ribbon(-1.54,-.01,-1.21,.046);
      ribbon(-1.21,.046,1.21,.046);
      ribbon(1.21,.046,1.54,-.01);
      for (const center of [-.76,.76]) {
        ribbon(center-.109,.074,center+.109,.074,0x624335);
        ribbon(center-.059,.072,center-.059,.119,0x6c4536);
        ribbon(center+.059,.072,center+.059,.119,0x784b37);
        ribbon(center-.074,.119,center+.074,.119,0x443d37);
        ribbon(center-.036,.124,center+.036,.124,0xd6d3bf);
      }
      // Maintain one spacing across all segments of a curve.
      while (nextTie < along+len) {
        const t=(nextTie-along)/len;
        clip.position.set(x+(u-x)*t,.052,-y-(v-y)*t);
        clip.rotation.y=Math.atan2(v-y,u-x)+Math.PI*.5;
        clip.updateMatrix();
        ties.push(clip.matrix.clone());
        nextTie+=.695;
      }
      along+=len;
    }
    const bedGeo = new T.BufferGeometry(), railGeo = new T.BufferGeometry();
    bedGeo.setAttribute('position', new T.Float32BufferAttribute(bed,3));
    bedGeo.setAttribute('uv', new T.Float32BufferAttribute(uv,2));
    bedGeo.computeVertexNormals(); add(bedGeo,ballast);
    railGeo.setAttribute('position', new T.Float32BufferAttribute(pos,3));
    railGeo.setAttribute('color', new T.Float32BufferAttribute(colors,3));
    railGeo.computeVertexNormals(); add(railGeo,metal);
    // Local batches allow far sections of the line to fall outside the view.
    for(let n=0;n<ties.length;n+=410) {
      const mesh=new T.InstancedMesh(sleeper,timber,Math.min(410,ties.length-n));
      for(let i=0;i<mesh.count;i++) {
        mesh.setMatrixAt(i,ties[n+i]);
        const wood=(n+i)%217<49;
        mesh.setColorAt(i,swatch.setHex(wood?0x71533f:0xa59b8b)
          .multiplyScalar(.73+.25*Math.sin(19.5*(n+i))));
      }
      mesh.receiveShadow=true;
      result.add(mesh);
    }
  }

  // Double-track crossings share support masts. Join the existing cantilever
  // at each support to the nearest parallel contact wire over the other track.
  function support(a,b,r,color) {
    const p = new T.Vector3(...a), q = new T.Vector3(...b), delta=q.clone().sub(p);
    const geo = new T.CylinderGeometry(r,r,delta.length(),6,1,true).toNonIndexed();
    geo.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),delta.normalize()));
    p.lerp(q,.5); geo.translate(p.x,p.y,p.z);
    const rgb = new Float32Array(geo.attributes.position.count*3);
    swatch.setHex(color);
    for(let i=0;i<rgb.length;i+=3) swatch.toArray(rgb,i);
    geo.setAttribute('color',new T.BufferAttribute(rgb,3));
    spans.push(geo);
  }
  for (const [x,y,a,kind] of world.lights) {
    if (kind!=='rail') continue;
    let nearest=null, min=6.85;
    for (const [u,v,dx,dy,L] of allSegments) {
      const t=((x-u)*dx+(y-v)*dy)/L;
      if (t<0 || t>1 || Math.abs(dx*Math.cos(a)+dy*Math.sin(a))<.93*Math.sqrt(L)) continue;
      const X=u+t*dx, Y=v+t*dy, d=Math.hypot(X-x,Y-y);
      if(d<2.75 || d>=min) continue;
      min=d; nearest=[X,Y];
    }
    if (!nearest) continue;
    const [X,Y]=nearest;
    support([x,6.37,-y],[X,6.37,-Y],.031,0x59616a);
    support([X,6.37,-Y],[X,5.62,-Y],.021,0x37383b);
    support([X,6.36,-Y],[X,6.12,-Y],.071,0x845f43);
  }
  if (spans.length) {
    add(mergeGeometries(spans),metal);
    for(const g of spans) g.dispose();
  }
  scene.add(result);
  return result;
}
