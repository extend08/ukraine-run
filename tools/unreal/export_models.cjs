// Run with node tools/unreal/export_models.cjs from a checkout with npm ci.
// The Three.js constructors in tools/unreal/models build the scooter, buses,
// tram, parked cars and trees. Chrome only draws their texture atlases.
// After this base pass run python -B tools/unreal/car_detail.py to rebuild
// the Unreal fleet's open cabins, paint atlas and independent wheel groups.
// Atlas drawing uses the game's CanvasTexture code, including the Ukrainian
// route signs and car variants. No URL is loaded.
// Then python -B tools/unreal/transit_detail.py replaces bus_a/bus_b/tram_a/tram_b
// and their boards with the detailed LAZ-695N, Ikarus-260 and Tatra T3SU.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
const esbuild = require('esbuild');

const root = path.resolve(__dirname, '../..');
const out = path.join(root, 'Unreal/UkraineRun/Content/DniproData');
const stride = 36;

// Runs in the isolated renderer. All constructor imports come directly from
// tools/unreal/models. No screenshot capture or WebGL readback is necessary.
async function bake() {
  const {T, makeTact, makeBus, makeTram, addParking, decorate} = window.source;
  const fleet = {cars:[], trees:[], masked:['ue_leaves','ue_bus_a','ue_bus_b','ue_tram_a','ue_tram_b']};
  const textures = new Map();
  function atlas(material, label) {
    if (!material.map) return 'white';
    const png = material.map.image.toDataURL('image/png').split(',')[1];
    if (!textures.has(label)) textures.set(label,png);
    if (textures.get(label)!==png) throw new Error('Conflicting atlas '+label);
    return label;
  }
  function asBase64(bytes) {
    const strings=[];
    for(let i=0;i<bytes.length;i+=16384)
      strings.push(String.fromCharCode(...bytes.subarray(i,i+16384)));
    return btoa(strings.join(''));
  }

  // Flatten transforms before changing axes. Three faces -Z, up +Y, right +X.
  // UE faces +X, up +Z, right +Y. The change of handedness also changes
  // winding, so the triangle index order is retained.
  async function model(name, group, label, unitHeight=false) {
    group.updateMatrixWorld(true);
    const parts=new Map();
    const bounds=new T.Box3();
    group.traverseVisible(mesh=>{
      if(!mesh.isMesh || mesh.material.transparent) return; // projected contact shadow
      const geometry=mesh.geometry;
      const tex=atlas(mesh.material,label(mesh));
      const count=geometry.index?.count ?? geometry.attributes.position.count;
      if(!parts.has(tex)) parts.set(tex,{count:0,meshes:[]});
      const part=parts.get(tex);
      part.count+=count;
      part.meshes.push(mesh);
      const p=geometry.attributes.position, v=new T.Vector3();
      for(let i=0;i<p.count;i++) bounds.expandByPoint(v.fromBufferAttribute(p,i).applyMatrix4(mesh.matrixWorld));
    });
    const scale=unitHeight?100/(bounds.max.y-bounds.min.y):100;
    const vertices=[new T.Vector3(),new T.Vector3(),new T.Vector3()];
    const normal=new T.Vector3(), face=new T.Vector3(), edge=new T.Vector3();
    const base=new T.Color(), tint=new T.Color();
    const bytes=new Uint8Array(8+[...parts.values()].reduce((n,p)=>n+36+36*p.count,0));
    const buffer=new DataView(bytes.buffer);
    const encoder=new TextEncoder();
    bytes.set(encoder.encode('DRN1'));
    buffer.setUint32(4,parts.size,true);
    let pos=8;
    function f32(n) { buffer.setFloat32(pos,n,true);pos+=4; }
    const byte=x=>Math.round(T.MathUtils.clamp(x,0,1)*255);
    for(const [mat,part] of parts) {
      bytes.set(encoder.encode(mat),pos);
      const start=pos;
      pos+=36;
      for(const mesh of part.meshes) {
        const g=mesh.geometry, attrs=g.attributes, index=g.index;
        const count=index?.count ?? attrs.position.count;
        const rotation=new T.Matrix3().getNormalMatrix(mesh.matrixWorld);
        base.copy(mesh.material.color);
        for(let i=0;i<count;i+=3) {
          for(let j=0;j<3;j++) {
            const k=index?index.getX(i+j):i+j;
            const p=vertices[j].fromBufferAttribute(attrs.position,k).applyMatrix4(mesh.matrixWorld);
            p.y-=bounds.min.y;
            p.multiplyScalar(scale);
          }
          face.subVectors(vertices[1],vertices[0]).cross(edge.subVectors(vertices[2],vertices[0]));
          if(face.lengthSq()<1e-10)continue;
          face.normalize();
          for(let j=0;j<3;j++) {
            const k=index?index.getX(i+j):i+j, p=vertices[j];
            if(attrs.normal)normal.fromBufferAttribute(attrs.normal,k).applyNormalMatrix(rotation);
            if(!attrs.normal || normal.lengthSq()<1e-8)normal.copy(face);
            f32(-p.z);f32(p.x);f32(p.y);
            f32(-normal.z);f32(normal.x);f32(normal.y);
            f32(attrs.uv?attrs.uv.getX(k):0);f32(attrs.uv?1-attrs.uv.getY(k):0);
            tint.copy(base);
            if(mesh.material.vertexColors && attrs.color) {
              tint.r*=attrs.color.getX(k);
              tint.g*=attrs.color.getY(k);
              tint.b*=attrs.color.getZ(k);
            }
            tint.convertLinearToSRGB();
            bytes[pos++]=byte(tint.r);bytes[pos++]=byte(tint.g);bytes[pos++]=byte(tint.b);bytes[pos++]=255;
          }
        }
      }
      buffer.setUint32(start+32,(pos-start-36)/36,true);
    }
    await window.saveModel(name,asBase64(bytes.subarray(0,pos)));
    return 'Models/'+name+'.dmesh';
  }

  // The rider, parked Tact and pedestrian are separate poses. The steering
  // axis, front/rear wheels, luggage and handset remain at their true offsets.
  const tact=makeTact();
  const plate=mesh=>mesh.position.x===0?'ue_plate':'ue_honda';
  tact.animate(true,0,0,false,0);
  await model('rider',tact.root,plate);
  tact.animate(false,0,0,false,0);
  await model('scooter',tact.root,plate);
  await model('walker',tact.walker,plate);
  for(const [name,vehicle] of [
    ['bus_a',makeBus('22А')],['bus_b',makeBus('22Б')],
    ['tram_a',makeTram(2020)],['tram_b',makeTram(2022)]
  ]) await model(name,vehicle,()=>'ue_'+name);

  const cars=addParking(new T.Scene(),{});
  for(const [i,car] of cars.entries()){
    const {model:body,x,y,yaw,width,length,name}=car;
    const lift=body.position.y;
    body.position.set(0,0,0);
    body.rotation.set(0,0,0);
    const file=await model('car'+String(i).padStart(2,'0'),body,()=>'ue_car');
    fleet.cars.push({file,x,y,yaw,width,length,name,lift});
  }

  // Build one source instance of each shape. Flatten its nonuniform scale
  // into the prototype, then normalise height to 100 cm. The runtime can
  // multiply by the recorded height in metres and supply yaw at placement.
  const specs=[['tree',9,0],['poplar',16,4],['stump',8,7],['bush',1.75,3]];
  const chunks=decorate(new T.Scene(),{
    trees:specs.map(([,height,color],i)=>[i*10,0,height,color]),roads:[],lights:[]
  });
  const groups=specs.map(()=>new T.Group());
  chunks.traverse(obj=>{
    if(!obj.isInstancedMesh || obj.name.startsWith('litter '))return;
    for(let k=0;k<obj.count;k++) {
      const matrix=new T.Matrix4(), color=new T.Color();
      obj.getMatrixAt(k,matrix);obj.getColorAt(k,color);
      const part=new T.Mesh(obj.geometry,obj.material.clone());
      part.material.color.copy(color);
      matrix.decompose(part.position,part.quaternion,part.scale);
      const i=Math.round(part.position.x/10);
      part.position.x=part.position.z=0;
      groups[i].add(part);
    }
  });
  for(const [i,[name]] of specs.entries()){
    const file=await model(name,groups[i],m=>m.material.alphaTest?'ue_leaves':'ue_bark',true);
    fleet.trees.push({name,file});
  }
  for(const [name,data] of textures)await window.saveTexture(name,data);
  return fleet;
}

function checkModel(name,binary) {
  assert.equal(binary.toString('ascii',0,4),'DRN1');
  const sections=binary.readUInt32LE(4);
  assert(sections>=1 && sections<=3);
  let pos=8, triangles=0;
  const materials=new Set(), bounds=[[Infinity,Infinity,Infinity],[-Infinity,-Infinity,-Infinity]];
  for(let i=0;i<sections;i++){
    const mat=binary.toString('ascii',pos,pos+32).replace(/\0+$/,'');
    assert(/^(white|ue_[a-z_]+)$/.test(mat) && !materials.has(mat));
    materials.add(mat);
    const count=binary.readUInt32LE(pos+32);
    pos+=36;
    assert(count>0 && count%3===0 && pos+count*stride<=binary.length);
    triangles+=count/3;
    for(let n=0;n<count;n++,pos+=stride){
      let mag=0;
      for(let k=0;k<8;k++){
        const value=binary.readFloatLE(pos+k*4);
        assert(Number.isFinite(value));
        if(k<3){
          bounds[0][k]=Math.min(bounds[0][k],value);
          bounds[1][k]=Math.max(bounds[1][k],value);
        }else if(k<6)mag+=value*value;
      }
      assert(Math.abs(mag-1)<1e-4 && binary[pos+35]===255);
    }
  }
  assert.equal(pos,binary.length);
  assert(Math.abs(bounds[0][2])<.001);
  const size=bounds[1].map((v,i)=>v-bounds[0][i]);
  assert(size.every(v=>v>10 && v<1600),name+' outside expected size: '+size);
  if(/^(tree|poplar|stump|bush)$/.test(name))assert(Math.abs(size[2]-100)<.001);
  if(name.startsWith('car'))assert(size[0]>size[1]*1.5);
  return {materials,triangles,size};
}

async function run() {
  const source=esbuild.buildSync({
    stdin:{resolveDir:root,contents:[
      "import * as T from 'three'",
      "import {makeTact} from './tools/unreal/models/tact.js'",
      "import {makeBus} from './tools/unreal/models/bus.js'",
      "import {makeTram} from './tools/unreal/models/tram.js'",
      "import {addParking} from './tools/unreal/models/parking.js'",
      "import {decorate} from './tools/unreal/models/decor.js'",
      'window.source={T,makeTact,makeBus,makeTram,addParking,decorate}'
    ].join(';\n')},
    bundle:true,write:false,format:'iife',platform:'browser',target:'es2022'
  }).outputFiles[0].text;
  const models=new Map(), textures=new Map();
  const browser=await chromium.launch({channel:'chrome',headless:true});
  let fleet;
  try {
    const page=await browser.newPage();
    await page.route('**/*',route=>route.abort());
    await page.exposeFunction('saveModel',(name,data)=>{
      assert(/^[a-z0-9_]+$/.test(name) && !models.has(name));
      models.set(name,Buffer.from(data,'base64'));
    });
    await page.exposeFunction('saveTexture',(name,data)=>{
      assert(/^ue_[a-z_]+$/.test(name) && !textures.has(name));
      const png=Buffer.from(data,'base64');
      assert.equal(png.readUInt32BE(0),0x89504e47);
      textures.set(name,png);
    });
    await page.addScriptTag({content:source});
    fleet=await page.evaluate(bake);
  } finally {
    await browser.close();
  }
  let total=0;
  assert.equal(models.size,7+fleet.cars.length+fleet.trees.length);
  for(const [name,binary] of models){
    const {materials,triangles,size}=checkModel(name,binary);
    for(const m of materials)assert(m==='white'||textures.has(m),'Missing '+m);
    total+=triangles;
    if(!name.startsWith('car') || name==='car00')
      console.log(name,triangles,'faces, cm',size.map(v=>v.toFixed(1)).join(' x '),[...materials].join(', '));
  }
  for(const {file,x,y,yaw,length,width,lift} of fleet.cars){
    assert(models.has(path.parse(file).name));
    assert([x,y,yaw,length,width,lift].every(Number.isFinite));
  }
  for(const key of fleet.masked)assert(textures.has(key));
  for(const folder of ['Models','Textures'])fs.mkdirSync(path.join(out,folder),{recursive:true});
  for(const [key,data] of textures)fs.writeFileSync(path.join(out,'Textures',key+'.png'),data);
  for(const [key,data] of models)fs.writeFileSync(path.join(out,'Models',key+'.dmesh'),data);
  fs.writeFileSync(path.join(out,'fleet.json'),JSON.stringify(fleet,null,2)+'\n','utf8');
  console.log(models.size,'models,',total,'triangles,',textures.size,'textures,',fleet.cars.length,'cars');
}
run().catch(e=>{console.error(e);process.exitCode=1});
