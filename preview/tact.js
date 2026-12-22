import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const V = (x,y,z)=>new T.Vector3(x,y,z);
const paint=0x134568, highlight=0x245f83, charcoal=0x212633, rubber=0x141923, silver=0x9babb5, ivory=0xfff0cf;
function shapeKit(group) {
  const parts=[];
  function part(g,color,x,y,z,rx=0,ry=0,rz=0) {
    g.rotateX(rx);g.rotateY(ry);g.rotateZ(rz);g.translate(x,y,z);
    const geo=g.index?g.toNonIndexed():g;
    geo.deleteAttribute('uv');
    const colors=[],c=new T.Color(color);
    for(let i=0;i<geo.attributes.position.count;i++)colors.push(c.r,c.g,c.b);
    geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
    parts.push(geo);
  }
  const box=(c,x,y,z,w,h,d,...a)=>part(new T.BoxGeometry(w,h,d),c,x,y,z,...a);
  const ball=(c,x,y,z,w,h,d,rx=0)=>part(new T.SphereGeometry(1,16,12).scale(w,h,d),c,x,y,z,rx);
  function rod(c,a,b,r,s=r,segments=10) {
    const start=V(...a),to=V(...b),delta=to.clone().sub(start);
    const g=new T.CylinderGeometry(s,r,delta.length(),segments);
    g.applyQuaternion(new T.Quaternion().setFromUnitVectors(V(0,1,0),delta.normalize()));
    part(g,c,...start.lerp(to,.5).toArray());
  }
  // Horizontal rounded sections specified as height, depth centre, half-width, half-depth.
  function shell(c,profiles,px=0) {
    const coords=[],rows=profiles.map(([y,z,w,d])=>Array.from({length:24},(_,i)=>{
      const a=i*Math.PI/12, round=t=>Math.sign(t)*Math.abs(t)**.63;
      return [px+w*round(Math.cos(a)),y,z+d*round(Math.sin(a))];
    }));
    for(let j=1;j<rows.length;j++)for(let i=0;i<24;i++){
      const n=(i+1)%24, a=rows[j-1],b=rows[j];
      coords.push(...a[i],...b[i],...b[n],...a[i],...b[n],...a[n]);
    }
    for(let i=1;i<23;i++)coords.push(...rows[0][0],...rows[0][i],...rows[0][i+1],
      ...rows.at(-1)[0],...rows.at(-1)[i+1],...rows.at(-1)[i]);
    let g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(coords,3));g.computeVertexNormals();
    part(g,c,0,0,0);
  }
  function done() {
    const mesh=new T.Mesh(mergeGeometries(parts),new T.MeshStandardMaterial({vertexColors:true,roughness:.52,metalness:.14}));
    mesh.castShadow=mesh.receiveShadow=true; group.add(mesh);
  }
  return {part,box,ball,rod,shell,done};
}
function plate(parent,text,w,h,pos,rot,ink,paper) {
  const cv=document.createElement('canvas'); cv.width=512;cv.height=128;
  const ctx=cv.getContext('2d'); ctx.fillStyle=paper; ctx.fillRect(0,0,512,128);
  ctx.fillStyle=ink;ctx.font='italic 900 91px Arial';ctx.textAlign='center';ctx.fillText(text,256,95,490);
  const tex=new T.CanvasTexture(cv);tex.colorSpace=T.SRGBColorSpace;
  const p=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map:tex}));
  p.position.set(...pos);p.rotation.set(...rot);parent.add(p);
}
function makeRider(walking=false) {
  const person=new T.Group(), {rod,box,ball,shell,done}=shapeKit(person);
  const jacket=0xe66d28, denim=0x263348, boot=0x372f2a;
  ball(denim,0,.81,.155,.173,.11,.17);
  shell(jacket,[[.81,.16,.16,.123],[.9,.15,.169,.134],[1.1,.1,.19,.14],[1.25,.062,.212,.132],[1.33,.049,.105,.09]]);
  shell(0xb74126,[[.855,.16,.173,.14],[.885,.16,.171,.141]]);
  ball(0xc75423,0,1.275,.125,.203,.078,.146,-.26);
  rod(charcoal,[0,1.27,.044],[0,1.425,.021],.079);
  // Helmet with a rubber lip, stripe and smoked face shield.
  ball(ivory,0,1.50,.014,.152,.178,.168,-.14);
  ball(0x172732,0,1.49,-.061,.155,.102,.149,-.14);
  ball(rubber,0,1.39,.008,.125,.041,.137);
  box(paint,0,1.539,.178,.034,.116,.012,-.23);
  box(0xe07231,0,1.461,.182,.072,.023,.009);
  for(const s of [-1,1]){
    ball(charcoal,s*.147,1.475,.001,.018,.042,.04);
    rod(jacket,[s*.179,1.235,.06],[s*.266,1.06,-.071],.086,.064);
    ball(jacket,s*.266,1.06,-.071,.068,.07,.071);
    const wrist=walking?[s*.243,.881,.021]:[s*.29,.994,-.337];
    rod(jacket,[s*.266,1.06,-.071],wrist,.068,.049);
    ball(charcoal,...wrist,.054,.042,.068);
    rod(0x243540,[s*.141,1.28,.092],[s*.144,.96,.243],.028);
    if(!walking){
      rod(denim,[s*.11,.81,.17],[s*.164,.695,-.155],.088,.075);
      ball(denim,s*.164,.694,-.155,.076,.079,.074);
      rod(denim,[s*.164,.69,-.155],[s*.155,.325,-.075],.071,.051);
      box(boot,s*.155,.295,-.114,.114,.114,.225);
      box(0xd3cabc,s*.155,.252,-.114,.116,.029,.231);
    }
  }
  // A canvas courier pack and reflective tape.
  shell(0x253648,[[.925,.262,.133,.07],[.965,.28,.151,.084],[1.215,.239,.157,.09],[1.258,.226,.13,.079]]);
  box(0x354e5b,0,1.052,.36,.246,.124,.039,-.15);
  box(0xffc04e,0,1.091,.379,.236,.022,.012,-.15);
  box(0xe3c68d,0,1.181,.34,.092,.044,.012,-.15);
  done();
  if(walking){
    person.children[0].position.y=.062;
    for(const s of [-1,1]){
      const leg=new T.Group(),l=shapeKit(leg);
      l.rod(denim,[0,0,0],[0,-.78,0],.086,.054);
      l.box(boot,0,-.806,-.033,.125,.103,.23);
      l.box(0xd3cabc,0,-.85,-.033,.128,.023,.233);
      l.done();leg.position.set(.095*s,.865,.13);person.add(leg);
    }
  }
  return person;
}
export function makeTact(){
  const root=new T.Group(),frame=new T.Group(),steer=new T.Group();
  root.add(frame);frame.add(steer);steer.position.z=-.555;
  const b=shapeKit(frame),f=shapeKit(steer);
  const wheels=[];
  for(const z of [-.555,.583]){
    const hub=new T.Group(),w=shapeKit(hub);
    wheels.push(hub);
    (z<0?steer:frame).add(hub);hub.position.set(0,.218,z<0?0:z);
    w.part(new T.TorusGeometry(.17,.049,12,36),rubber,0,0,0,0,Math.PI/2);
    w.rod(silver,[-.041,0,0],[.041,0,0],.13,.13,28);
    w.rod(charcoal,[-.045,0,0],[.045,0,0],.111,.111,26);
    w.rod(0xb2b6b6,[-.062,0,0],[.062,0,0],.064,.064,20);
    for(let i=0;i<6;i++){
      const a=i*Math.PI/3;
      w.rod(silver,[0,0,0],[0,.127*Math.sin(a),.127*Math.cos(a)],.023);
    }
    w.done();
  }
  b.shell(rubber,[[.156,-.049,.157,.352],[.192,-.041,.209,.371],[.223,-.038,.206,.362]]);
  b.shell(0x716e66,[[.22,-.044,.198,.321],[.237,-.044,.195,.321]]);
  b.shell(0x922f27,[[.237,.18,.158,.128],[.359,.225,.176,.091]]);
  b.shell(0x737578,[[.321,.283,.17,.169],[.667,.319,.192,.256]]);
  b.shell(paint,[[.278,.421,.157,.188],[.405,.462,.211,.289],[.515,.508,.235,.306],[.68,.443,.22,.303],[.728,.392,.184,.272]]);
  b.shell(charcoal,[[.662,.352,.18,.282],[.703,.358,.212,.334],[.761,.35,.202,.308],[.793,.34,.176,.273]]);
  b.shell(0x111622,[[.4,.725,.123,.064],[.473,.697,.164,.099]]);
  b.box(charcoal,0,.347,.762,.19,.272,.037,-.36);
  b.box(0x932420,0,.612,.793,.28,.086,.037,.3);
  const brake=new T.Mesh(new T.BoxGeometry(.231,.065,.024),new T.MeshStandardMaterial({color:0xd52012,emissive:0xff1200,emissiveIntensity:.31}));
  brake.position.set(0,.601,.817);brake.rotation.x=.31;frame.add(brake);
  b.box(0xe7e1ce,0,.404,.778,.181,.078,.019,-.36);
  b.ball(0x373f44,-.08,.266,.485,.086,.109,.247);
  b.rod(0x333841,[.11,.214,.312],[.126,.27,.791],.058,.078);
  b.rod(silver,[.126,.27,.793],[.127,.27,.81],.055);
  b.rod(rubber,[.127,.27,.81],[.127,.27,.831],.035);
  for(const s of [-1,1]){
    b.box(0xf57f22,s*.159,.586,.781,.073,.077,.056,.26,s*.34);
    b.rod(0x969491,[s*.061,.218,.58],[s*.13,.49,.387],.018);
    f.rod(0xaab2b0,[s*.06,.216,0],[s*.069,.532,.097],.019);
    f.rod(0x86382a,[s*.058,.218,0],[s*.065,.37,.05],.027);
    f.rod(charcoal,[s*.18,.993,.138],[s*.351,1.0,.2],.025);
    f.rod(0x59616b,[s*.177,1.002,.141],[s*.274,1.181,.116],.009);
    f.rod(0x59616b,[s*.274,1.181,.116],[s*.344,1.2,.123],.011);
    f.ball(charcoal,s*.344,1.2,.123,.071,.045,.026);
    f.ball(0xb9d1d6,s*.344,1.2,.138,.066,.041,.016);
    plate(frame,'HONDA',.23,.048,[s*.231,.556,.48],[0,s*Math.PI/2,.02],'#ffefde','#164367');
  }
  f.shell(paint,[[.315,-.038,.147,.177],[.392,-.024,.214,.194],[.467,.023,.211,.171],[.684,.117,.161,.098],[.909,.134,.115,.071]]);
  b.shell(charcoal,[[.215,-.317,.164,.064],[.355,-.418,.192,.097],[.526,-.384,.188,.074],[.813,-.361,.131,.054]]);
  f.shell(highlight,[[.906,.145,.103,.074],[.948,.141,.237,.096],[1.033,.142,.238,.097],[1.077,.148,.13,.063]]);
  f.box(0xfff4ce,0,.99,.038,.231,.087,.029,-.07);
  for(const s of [-1,1])f.box(0xffbd55,s*.172,.992,.065,.085,.066,.037,0,s*-.18);
  f.done();b.done();
  plate(frame,'AE 45',.159,.062,[0,.402,.792],[-.36,0,0],'#102532','#edead9');
  const rider=makeRider(),walker=makeRider(true);
  frame.add(rider);
  let wheelTime=0;
  return {root,walker,animate(ride,speed,turn,stopping,time){
    rider.visible=ride;walker.visible=!ride;
    steer.rotation.y=-turn*.35;
    frame.rotation.z=ride?turn*Math.min(.42,Math.abs(speed)*.035):.075;
    rider.rotation.x=-Math.min(.07,Math.abs(speed)*.004);
    rider.position.y=.004*Math.sin(time*19);
    brake.material.emissiveIntensity=stopping?3.4:.24;
    const dt=Math.min(.14,Math.max(0,time-wheelTime));wheelTime=time;
    if(ride)for(const w of wheels)w.rotation.x-=dt*speed/.218;
    if(!ride)for(let i=1;i<=2;i++)walker.children[i].rotation.x=(i===1?1:-1)*Math.min(.58,Math.abs(speed)*.16)*Math.sin(time*9);
  }};
}
