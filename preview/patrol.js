import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// Front is -Z. The flashing lamp materials belong to this car only.
export function makePatrol() {
  const car = new THREE.Group(), panels = [], decals = [];
  car.name = 'Патруль';
  const body = 0xf5f6f7, blue = 0x1555ae, yellow = 0xffc933;
  const glass = 0x283f58, steel = 0xaab9c1, trim = 0x192332;
  function add(geo, color, x,y,z, rx=0,ry=0,rz=0) {
    const g = geo.index ? geo.toNonIndexed() : geo;
    g.rotateX(rx).rotateY(ry).rotateZ(rz).translate(x,y,z);
    if (color===null) { decals.push(g);return; }
    g.deleteAttribute('uv');
    const tint = new THREE.Color(color), colors = new Float32Array(g.attributes.position.count*3);
    for (let i=0;i<colors.length;i+=3) tint.toArray(colors,i);
    g.setAttribute('color',new THREE.BufferAttribute(colors,3));
    panels.push(g);
  }
  function box(color,x,y,z,w,h,d,r=0,rx=0,ry=0,rz=0) {
    add(r ? new RoundedBoxGeometry(w,h,d,1,r) : new THREE.BoxGeometry(w,h,d),
        color,x,y,z,rx,ry,rz);
  }
  function wheel(x,z,r,w,color) {
    add(new THREE.CylinderGeometry(r,r,w,18),color,x,.332,z,0,0,Math.PI/2);
  }
  box(trim,0,.32,0,1.721,.254,4.19,.098);
  box(body,0,.632,0,1.793,.67,4.314,.124);
  box(trim,0,.378,-2.116,1.775,.135,.15,.058);
  box(trim,0,.371,2.125,1.769,.139,.142,.058);
  box(blue,0,.973,-1.646,1.081,.017,.741,.008);
  box(yellow,0,.986,-1.647,.089,.012,.737);
  box(trim,0,.698,-2.15,1.438,.234,.045);
  for (let i=0;i<4;i++) box(steel,0,.632+i*.041,-2.176,.741,.018,.013);
  box(trim,0,.65,2.146,1.64,.235,.031);
  box(0xd5ecf8,0,.645,2.17,.52,.113,.031);
  box(0xd5ecf8,0,.45,-2.19,.52,.112,.031);
  // Sloped cabin with wraparound glass. Horizontal rings circulate CCW looking down.
  const base = [[-.812,.934,-1.223],[-.812,.934,1.472],[.812,.934,1.472],[.812,.934,-1.223]];
  const top = [[-.684,1.458,-.627],[-.684,1.458,1.031],[.684,1.458,1.031],[.684,1.458,-.627]];
  for(let i=0; i<4; ++i) {
    const j=(i+1)%4;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.Float32BufferAttribute(
      [base[i],base[j],top[j], base[i],top[j],top[i]].flat(),3));
    g.computeVertexNormals();
    const n = g.attributes.normal;
    if (n.getX(0)*base[i][0]+n.getZ(0)*base[i][2]<0) {
      g.setAttribute('position',new THREE.Float32BufferAttribute(
        [base[i],top[j],base[j], base[i],top[i],top[j]].flat(),3));
      g.computeVertexNormals();
    }
    add(g,glass,0,0,0);
    const lo = new THREE.Vector3(...base[i]), hi = new THREE.Vector3(...top[i]);
    const dir = hi.clone().sub(lo), mid = lo.lerp(hi,.5);
    const beam = new THREE.CylinderGeometry(.043,.055,dir.length(),6);
    beam.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),dir.normalize()));
    add(beam,body,mid.x,mid.y,mid.z);
  }
  box(body,0,1.466,.187,1.438,.105,1.762,.052);
  box(trim,0,1.552,-.073,1.234,.094,.308,.027);
  for(const s of [-1,1]) {
    box(0xfff9d7,s*.598,.708,-2.172,.347,.173,.043,.015);
    box(0xff951f,s*.814,.706,-2.134,.109,.171,.077,.018);
    box(0xde2423,s*.562,.669,2.17,.444,.151,.026);
    box(0xff8714,s*.794,.671,2.169,.072,.146,.029);
    box(blue,s*.892,.787,0,.023,.269,4.064);
    box(yellow,s*.911,.669,0,.021,.045,4.043);
    box(trim,s*.754,1.206,.109,.059,.591,.097,0,0,0,s*.24);
    box(trim,s*.885,1.037,-.946,.246,.124,.158,.056);
    box(steel,s*.945,1.044,-.869,.112,.069,.014);
    add(new THREE.PlaneGeometry(1.375,.211),null,s*.915,.795,0,0,s*Math.PI/2);
    for(const z of [-1.36,1.369]){
      wheel(s*.869,z,.332,.214,0x1a1d24);
      wheel(s*.982,z,.198,.021,steel);
      wheel(s*.998,z,.126,.022,trim);
      wheel(s*1.012,z,.075,.016,steel);
    }
  }
  const c = document.createElement('canvas');
  c.width=512;c.height=80;
  const ctx=c.getContext('2d');
  ctx.fillStyle='#ffffff';ctx.font='900 72px Arial, sans-serif';
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('ПОЛІЦІЯ',256,44);
  const map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace;
  const shell = new THREE.Mesh(mergeGeometries(panels),new THREE.MeshStandardMaterial({
    vertexColors:true,roughness:.47,metalness:.16
  }));
  shell.castShadow=shell.receiveShadow=true;
  car.add(shell,new THREE.Mesh(mergeGeometries(decals),new THREE.MeshBasicMaterial({
    map, transparent:true, depthWrite:false, toneMapped:false
  })));
  const lamps = [0x1469ff,0xff2825].map((color,i)=>{
    const mat=new THREE.MeshStandardMaterial({color,emissive:color,emissiveIntensity:1});
    const led=new THREE.Mesh(new RoundedBoxGeometry(.572,.128,.274,1,.034),mat);
    led.position.set(i ? .302 : -.302,1.652,-.073);
    car.add(led);
    return mat;
  });
  car.userData.flash = seconds => {
    const cycle = seconds*2.2%1;
    const pulse = cycle%.5 < .15 || (cycle%.5 > .22 && cycle%.5 < .34);
    lamps[0].emissiveIntensity = cycle<.5 && pulse ? 4.6 : .12;
    lamps[1].emissiveIntensity = cycle>=.5 && pulse ? 4.6 : .12;
  };
  return car;
}
