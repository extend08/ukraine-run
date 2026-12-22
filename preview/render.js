import * as T from 'three';
import {chase} from './chase.js';
import {streetMaterial} from './street-material.js';
import { decorate } from './decor.js';
import { makeBus } from './bus.js';
import { makeTram } from './tram.js';
import { makePatrol } from './patrol.js';
import { makeTact } from './tact.js';
import { sidewalks } from './streets.js';

import { addLitter } from './litter.js';
import { addParking } from './parking.js';
import { addTracks } from './rails.js';
function skyDome(){
  const mat=new T.ShaderMaterial({side:T.BackSide,depthWrite:false,
    vertexShader:'varying vec3 ray;void main(){ray=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'varying vec3 ray;\n'+
    'float hash(vec2 x){return fract(sin(dot(x,vec2(44.119,32.43)))*4733.87);}\n'+
    'float noise(vec2 p){vec2 i=floor(p), t=fract(p);t=t*t*(3.-2.*t);return mix(mix(hash(i),hash(i+vec2(1,0)),t.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),t.x),t.y);}\n'+
    'void main(){vec3 d=normalize(ray); float h=max(0.,d.y);float sun=max(0.,dot(d,normalize(vec3(24.,97.,67.))));'+
    'vec3 sky=mix(vec3(.87,.88,.88),vec3(.29,.54,.77),pow(smoothstep(0.,.73,h),.57));vec2 u=d.xz/(h+.01)*2.;'+
    'float n=noise(u)*.57+noise(u*2.)*.28+noise(u*4.)*.12+noise(u*9.)*.06;'+
    'sky=mix(sky,vec3(1.,.972,.905),smoothstep(.54,.72,n)*smoothstep(.025,.27,h)*.79);'+
    'sky+=vec3(.26,.18,.12)*pow(sun,7.)+vec3(.8,.77,.67)*pow(sun,500.);gl_FragColor=vec4(sky,1.);}'
  });
  const sky=new T.Mesh(new T.SphereGeometry(570,36,22),mat);sky.frustumCulled=false;sky.renderOrder=-1;return sky;
}
function traffic(model,path,mps,d0){
  const loop=path.slice();
  if(Math.hypot(loop[0][0]-loop.at(-1)[0],loop[0][1]-loop.at(-1)[1])<.1)loop.pop();
  const pts=loop.map(([x,y])=>new T.Vector3(x,.122,-y));
  const lengths=[0];
  pts.forEach((p,i)=>lengths.push(lengths.at(-1)+p.distanceTo(pts[(i+1)%pts.length])));
  const len=lengths.at(-1);
  function at(d){
    d=(d+len)%len;
    let i=1;while(i<lengths.length-1&&lengths[i]<d)i++;
    return pts[i-1].clone().lerp(pts[i%pts.length],(d-lengths[i-1])/(lengths[i]-lengths[i-1]||1));
  }
  const heading=new T.Vector3();
  return {model,update(t){
    let d=t*mps+d0;model.position.copy(at(d));
    heading.subVectors(at(d+2.5),at(d-2.5));model.rotation.y=Math.atan2(-heading.x,-heading.z);
  }};
}
function waypoint(){
  const g=new T.Group();
  const mat=new T.MeshBasicMaterial({color:0xffb125,transparent:true,opacity:.89,side:T.DoubleSide});
  const ring=new T.Mesh(new T.RingGeometry(3.75,4.18,48),mat);ring.rotation.x=-Math.PI/2;g.add(ring);
  const column=new T.Mesh(new T.CylinderGeometry(4.17,4.17,.95,48,1,true),new T.MeshBasicMaterial({color:0xffb120,transparent:true,opacity:.23,side:T.DoubleSide}));
  column.position.y=.49;g.add(column);
  const pin=new T.Mesh(new T.OctahedronGeometry(.96),mat);pin.scale.y=1.7;g.add(pin);
  return [g,pin];
}
export async function init(world){
  const renderer=new T.WebGLRenderer({antialias:true,alpha:false,powerPreference:'high-performance'});
  document.getElementById('stage').append(renderer.domElement);
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
  const scene=new T.Scene(),cam=new T.PerspectiveCamera(57,1,.052,660);
  function fit(){
    renderer.setPixelRatio(Math.min(1.6,devicePixelRatio,2160/innerWidth));
    renderer.setSize(innerWidth,innerHeight);
    cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix();
  }
  addEventListener('resize',fit);fit();
  renderer.setClearColor(0xc7d8e2);
  const sky=skyDome();scene.add(sky);
  scene.fog=new T.FogExp2(0xd3dfe2,.0044);
  const hemi=new T.HemisphereLight(0xe5f2ff,0xc3b5a6,1.29);scene.add(hemi);
  const sun=new T.DirectionalLight(0xffeed5,2.66);
  const reach=54;Object.assign(sun.shadow.camera,{near:1,far:225,top:reach,bottom:-reach,left:-reach,right:reach});
  sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.017;sun.shadow.bias=-.00009;
  scene.add(sun,sun.target);
  const textures={},loader=new T.TextureLoader();
  await Promise.all(Object.entries(world.materials).map(async([key,url])=>{
    const t=await loader.loadAsync(url);t.wrapS=t.wrapT=T.RepeatWrapping;t.colorSpace=T.SRGBColorSpace;t.anisotropy=4;textures[key]=t;
  }));
  const bytes=Uint8Array.from(atob(world.xyz),c=>c.charCodeAt(0));
  const packed=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  const data=new Float32Array(await new Response(packed).arrayBuffer());
  const groundMat=new Set(['dkline','dkroad','dkpave','dkpath','dkwater','dkrail']);
  let pos=0;
  for(const [mat,count] of Object.entries(world.batches)){
    if(!count)continue;
    const verts=new Float32Array(count*3),uv=new Float32Array(count*2);
    for(let i=0;i<count;i++){
      verts[i*3]=data[pos++];verts[i*3+2]=-data[pos++];verts[i*3+1]=data[pos++];
      uv[i*2]=data[pos++];uv[i*2+1]=data[pos++];
    }
    // Dense materials used to submit every window in the district to both
    // the main pass and the tiny shadow camera, even behind the rider.
    const material=streetMaterial(textures[mat],mat,textures.dkroad);
    function batch(points,texcoords){
      const geo=new T.BufferGeometry();
      geo.setAttribute('position',new T.BufferAttribute(points,3));
      geo.setAttribute('uv',new T.BufferAttribute(texcoords,2));
      geo.computeVertexNormals();geo.computeBoundingSphere();
      const m=new T.Mesh(geo,material);
      m.receiveShadow=true;m.castShadow=!groundMat.has(mat);scene.add(m);
    }
    if(count<32000){batch(verts,uv);continue}
    const cells=new Map();
    for(let i=0;i<count;i+=3){
      const key=Math.floor(verts[i*3]/224)-32*Math.floor(verts[i*3+2]/224);
      if(!cells.has(key))cells.set(key,[]);
      cells.get(key).push(i);
    }
    for(const indices of cells.values()){
      const p=new Float32Array(indices.length*9),t=new Float32Array(indices.length*6);
      for(let j=0;j<indices.length;j++){
        const i=indices[j];
        for(let k=0;k<9;k++)p[j*9+k]=verts[3*i+k];
        for(let k=0;k<6;k++)t[j*6+k]=uv[2*i+k];
      }
      batch(p,t);
    }
  }
  const terrain=textures.dkgrass.clone();terrain.repeat.set(550,550);terrain.needsUpdate=true;
  const ground=new T.Mesh(new T.PlaneGeometry(3300,3300),streetMaterial(terrain,'dkgrass'));
  ground.rotation.x=-Math.PI/2;ground.position.set(1120,0,-1120);ground.receiveShadow=true;
  scene.add(ground);
  const street=decorate(scene,world);
  addTracks(scene,world);
  addLitter(scene,world);
  const fleet=addParking(scene,world);
  for(const v of fleet)v.lift=v.model.position.y;
  const pedestrians=sidewalks(scene,world.roads);
  const scooter=makeTact(),patrol=makePatrol();
  scene.add(scooter.root,scooter.walker,patrol);
  const shadowCanvas=document.createElement('canvas');shadowCanvas.width=128;shadowCanvas.height=128;
  const shade=shadowCanvas.getContext('2d'),fade=shade.createRadialGradient(64,64,0,64,64,63);
  fade.addColorStop(0,'#11121add');fade.addColorStop(.53,'#11121a88');fade.addColorStop(1,'#11121a00');
  shade.fillStyle=fade;shade.fillRect(0,0,128,128);
  const shadowMaterial=new T.MeshBasicMaterial({map:new T.CanvasTexture(shadowCanvas),transparent:true,depthWrite:false});
  function contact(root,w,d){
    const m=new T.Mesh(new T.PlaneGeometry(w,d),shadowMaterial);
    m.rotation.x=-Math.PI/2;m.position.y=.018;root.add(m);
  }
  contact(scooter.root,1.14,2.39);contact(scooter.walker,.62,.73);contact(patrol,3.3,6.6);
  const actors=[traffic(makeBus('22А'),world.buses[0],9.4,10),
                traffic(makeBus('22Б'),world.buses[1],10.5,34),
                traffic(makeTram(),world.tram,7.6,1535),
                traffic(makeTram(),world.tram,8.3,3508)];
  actors.forEach((a,id)=>{contact(a.model,3.9,id<2?8.3:17.8);scene.add(a.model)});
  const [marker,pin]=waypoint();scene.add(marker);
  const view=chase();
  function frame(s){
    const {x,y,yaw,speed,time:t,ride,steer,car,mode,goal,vehicle,cop,brake}=s;
    scooter.root.position.set(vehicle.x,.113,-vehicle.y);scooter.root.rotation.y=-vehicle.yaw;
    scooter.walker.position.set(x,.106,-y);scooter.walker.rotation.y=-yaw;

    scooter.animate(ride&&!car,car?0:speed,car?0:steer,!car&&brake,t);
    for(const v of fleet){
      if(v===car)v.lift=.10;
      v.model.position.set(v.x,v.lift,-v.y);
      v.model.rotation.y=-v.yaw;
      v.animate(v===car?speed:0,t,v===car?steer:0);
    }
    actors.forEach(a=>a.update(t));
    pedestrians(s);
    patrol.visible=!!cop;
    if(cop){patrol.position.set(cop.x,.129,-cop.y);patrol.rotation.y=-cop.yaw;patrol.userData.flash(t)}
    marker.visible=!!goal;
    if(goal){marker.position.set(goal[0],.15,-goal[1]);pin.position.y=4.8+.32*Math.sin(3*t);pin.rotation.y=t*1.8}
    const rig=view(s);
    scooter.walker.visible=!ride&&!rig.hide;
    scooter.root.visible=!ride||!!car||!rig.hide;
    for(const v of fleet)v.model.visible=v!==car||!rig.hide;
    cam.position.set(...rig.position);
    cam.lookAt(...rig.target);
    cam.rotateX(rig.tilt);
    cam.updateMatrixWorld();
    const focus=street.userData.focus;
    if(rig.hide)focus.set(0,0,0);
    else focus.set(x,ride?1.08:1.17,-y).applyMatrix4(cam.matrixWorldInverse);
    cam.fov=rig.fov;cam.updateProjectionMatrix();
    s.camera=rig;
    sun.target.position.set(Math.round(x),0,-Math.round(y));
    sun.position.copy(sun.target.position).add(new T.Vector3(24,97,67));
    sky.position.copy(cam.position);renderer.render(scene,cam);
    rig.triangles=renderer.info.render.triangles;
  }
  return {frame,actors,fleet};
}
