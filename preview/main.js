import {init} from './render.js';
import {makeGPS} from './gps.js';
import {makeNav} from './nav.js';
const el=id=>document.getElementById(id);
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const angle=a=>Math.atan2(Math.sin(a),Math.cos(a));
const between=(x,y,x2,y2)=>Math.hypot(x-x2,y-y2);

function collision(world,buildingsOnly=false){
  const cells=new Map(),step=45,span=world.span;
  const extra=buildingsOnly?world.cameraWalls??[]:[...world.water,...(world.solids??[])];
  for(const pts of [...world.buildings,...extra]){
    if(!pts.length)continue;
    const xs=pts.map(p=>Math.floor(p[0]/step)),ys=pts.map(p=>Math.floor(p[1]/step));
    for(let j=Math.min(...ys)-1;j<=Math.max(...ys)+1;j++)for(let i=Math.min(...xs)-1;i<=Math.max(...xs)+1;i++){
      const k=j*100+i;if(!cells.has(k))cells.set(k,[]);cells.get(k).push(pts);
    }
  }
  return function blocked(x,y,r=.54){
    const margin=2+r;
    if(x<margin||y<margin||x>span-margin||y>span-margin)return true;
    const ps=cells.get(Math.floor(y/step)*100+Math.floor(x/step));if(!ps)return false;
    for(const poly of ps){
      let inside=false;
      for(let i=0,j=poly.length-1;i<poly.length;j=i++){
        const a=poly[j],b=poly[i];
        const dx=b[0]-a[0],dy=b[1]-a[1];
        const u=x-a[0],v=y-a[1];
        if((a[1]>y)!==(b[1]>y)&&u<dx*v/dy)inside=!inside;
        const t=clamp((dx*u+dy*v)/(dx*dx+dy*dy||1),0,1);
        if((u-dx*t)**2+(v-dy*t)**2<r*r)return true;
      }
      if(inside)return true;
    }
    return false;
  }
}

// The parked vehicles are movable. Keep them outside the static spatial index
// and rotate the query into the current vehicle-local frame.
function touches(car,x,y,r){
  const dx=x-car.x,dy=y-car.y;
  if(Math.abs(dx)>car.length+r||Math.abs(dy)>car.length+r)return false;
  const sn=Math.sin(car.yaw),cs=Math.cos(car.yaw);
  const u=Math.max(0,Math.abs(cs*dx-sn*dy)-car.width*.5);
  const v=Math.max(0,Math.abs(sn*dx+cs*dy)-car.length*.5);
  return u*u+v*v<r*r;
}

// Speeds in metres per second, accelerations in metres per second squared.
// Each row describes an arcade handling profile for the corresponding body.
const profiles={
  'ВАЗ 2105':{top:27.5,accel:5.3,turn:.6,brake:10},
  'ВАЗ 2106':{top:28.8,accel:5.6,turn:.58,brake:10.2},
  'ВАЗ 2109':{top:31,accel:6.25,turn:.62,brake:11},
  'ЗАЗ Таврія':{top:25.5,accel:5.1,turn:.66,brake:10.7},
  'Фургон':{top:21.8,accel:3.8,turn:.55,brake:8.7},
};
const profile=car=>profiles[car.name]??profiles['ВАЗ 2105'];

// Synthetic engine and tyre noise only. The audio device is opened by a user gesture.
function motor(){
  let ac,buzz,noise,filter,gain,road,enabled=true;
  function start(){
    if(!enabled||!window.AudioContext)return;
    if(ac){if(ac.state==='suspended')ac.resume().catch(()=>{});return}
    ac=new AudioContext();gain=ac.createGain();gain.gain.value=0;
    buzz=ac.createOscillator();buzz.type='sawtooth';buzz.frequency.value=57;
    filter=ac.createBiquadFilter();filter.type='lowpass';filter.frequency.value=290;
    buzz.connect(filter).connect(gain).connect(ac.destination);buzz.start();
    const buf=ac.createBuffer(1,ac.sampleRate*2,ac.sampleRate),samples=buf.getChannelData(0);
    let v=0;for(let i=0;i<samples.length;i++){v=.77*v+.23*(Math.random()*2-1);samples[i]=v}
    noise=ac.createBufferSource();noise.buffer=buf;noise.loop=true;
    road=ac.createGain();road.gain.value=0;noise.connect(road).connect(ac.destination);noise.start();
  }
  el('sound').onclick=()=>{enabled=!enabled;el('sound').classList.toggle('muted',!enabled);if(enabled)start()};
  return {start,update(s,off=false){
    if(!ac)return;
    const at=ac.currentTime,pace=Math.abs(s.speed);
    const rpm=s.car ? (.26+.74*(pace%8)/8) : Math.min(1,pace/16);
    const on=enabled&&s.ride&&!off;
    gain.gain.setTargetAtTime(on?.031+.012*rpm:0,at,.05);
    buzz.frequency.setTargetAtTime((s.car?26+62*rpm:42+99*rpm)+Math.sin(s.time*17)*1.2,at,.08);
    filter.frequency.setTargetAtTime(210+440*rpm,at,.1);
    road.gain.setTargetAtTime(on?.089*rpm:0,at,.08);
  }};
}

async function main(world){
  const {frame,actors,fleet=[]}=await init(world);
  const places=world.places,keys=new Set(),audio=motor(),gps=makeGPS(world);
  const homes=fleet.map(({x,y,yaw,model})=>({x,y,yaw,height:model.position.y}));
  const s={x:0,y:0,yaw:0,speed:0,ride:true,mode:0,eye:0,time:0,steer:0,
           vehicle:{width:.68,length:1.68},car:null,fleet,rear:false,brake:false,cop:null,goal:places[0],
           path:[],tour:-1,job:-1,cash:0,seconds:0,gps,selected:0,block:collision(world),cameraBlock:collision(world,true),map:false,
           cut:0,orbit:0,tilt:0,zoom:1,follow:1,steering:1,sensitivity:1,auto:true,inspect:false};
  const nav=makeNav(world,s,actors);
  let messageEnd=0,lastNav=-1,drag=false,dragX=0,dragY=0,dragged=0,hold=0;
  let pedal=0,stopping=0,reverseWait=0,walkEye=0,walkX=0,walkY=0,preferred=0;
  let behind=[],caught=0;
  function note(txt,duration=2.65){el('alert').textContent=txt;messageEnd=s.time+duration}
  function stopJob(){s.tour=-1;s.job=-1;s.cop=null;s.seconds=0;behind=[];caught=0}
  function occupied(x,y,r,exclude){
    if(s.block(x,y,r))return true;
    if(exclude!==s.vehicle&&touches(s.vehicle,x,y,r))return true;
    for(const car of fleet)if(car!==exclude&&touches(car,x,y,r))return true;
    return false;
  }
  function nearest(carsOnly=false){
    const max=carsOnly?14:4;
    let target=null,best=max;
    for(const item of carsOnly?fleet:[s.vehicle,...fleet]){
      const d=between(s.x,s.y,item.x,item.y);
      if(d>best||item===s.car)continue;
      // A car in the next courtyard cannot be boarded through a wall.
      let clear=true;
      for(let k=.35;k<d;k+=.38){
        if(s.block(s.x+(item.x-s.x)*k/d,s.y+(item.y-s.y)*k/d,.18)){clear=false;break}
      }
      if(clear){best=d;target=item}
    }
    return target;
  }
  function rideLabel(){
    el('ride').lastElementChild.textContent=s.car?'Вийти':s.ride?'Злізти':'Сісти';
    if(el('swap')){
      const next=s.car?null:nearest(true);
      el('swap').hidden=!!s.car;
      el('swap').lastElementChild.textContent=next?next.name+' · '+Math.ceil(between(s.x,s.y,next.x,next.y))+' м':'До авто';
    }
    if(el('rear'))el('rear').setAttribute('aria-pressed',String(s.rear));
  }
  function straighten(){
    s.inspect=false;s.rear=false;s.orbit=0;s.tilt=0;hold=0;
    walkEye=s.eye=s.yaw;s.cut++;
  }
  function centerView(){
    s.speed=0;s.steer=0;s.brake=false;s.mode=preferred;
    pedal=stopping=reverseWait=0;walkEye=s.yaw;walkX=walkY=0;drag=false;
    straighten();lastNav=-1;rideLabel();
  }
  function relocate(x,y,bearing){
    // Arrive beside a car if the player previously parked on the travel point.
    if(occupied(x,y,.59,s.vehicle)){
      let found=false;
      for(let d=1;d<=6&&!found;d++)for(let k=0;k<12;k++){
        const u=x+d*Math.cos(k*Math.PI/6),v=y+d*Math.sin(k*Math.PI/6);
        if(!occupied(u,v,.74,s.vehicle)){x=u;y=v;found=true;break}
      }
      if(!found){note('Тут немає місця для скутера');return false}
    }
    stopJob();s.x=x;s.y=y;s.viewX=x;s.viewY=y;s.arrival=-1;s.yaw=Math.PI*.5-bearing*Math.PI/180;
    s.car=null;s.ride=true;
    Object.assign(s.vehicle,{x,y,yaw:s.yaw});centerView();
    keys.clear();return true;
  }
  function reset(){
    fleet.forEach((car,i)=>{
      const {x,y,yaw,height}=homes[i];
      Object.assign(car,{x,y,yaw,lift:height});car.model.position.set(x,height,-y);
      car.model.rotation.y=-yaw;car.animate?.(0,s.time,0);
    });
    preferred=0;s.zoom=1;relocate(...world.start);s.goal=places[0];s.selected=0;note('БАМ  /  Дунайська, 45');
  }
  relocate(...world.start);
  function board(target){
    s.car=target===s.vehicle?null:target;s.ride=true;
    s.x=target.x;s.y=target.y;s.yaw=target.yaw;centerView();
    note(s.car?s.car.name+' • F — вийти':'Honda Tact AF24');
  }
  function quickSwap(){
    if(s.car)return note('F — вийти з авто');
    if(s.ride&&Math.abs(s.speed)>1.1)return note('Зупини скутер, щоб пересісти');
    const target=nearest(true);
    if(!target)return note('Підійди ближче до припаркованого авто');
    board(target);
  }
  function toggleRide(){
    if(s.ride){
      if(Math.abs(s.speed)>1.1)return note(s.car?'Спершу зупини авто':'Спершу зупини скутер');
      const parked=s.car||s.vehicle;
      for(const a of [-Math.PI/2,Math.PI/2,Math.PI,0]){
        const d=(Math.abs(a)===Math.PI/2?parked.width:parked.length)*.5+.68;
        const x=s.x+Math.sin(s.yaw+a)*d,y=s.y+Math.cos(s.yaw+a)*d;
        if(occupied(x,y,.33,null)||traffic(x,y,.33))continue;
        s.car?.animate?.(0,s.time,0);
        s.x=x;s.y=y;s.car=null;s.ride=false;centerView();
        return note('Пішки  /  F біля транспорту, щоб сісти');
      }
      note('Потрібно більше місця для виходу');
    }else{
      const target=nearest();
      if(target)board(target);else note('Підійди до скутера або авто');
    }
  }
  // Ride the long way from the junction, down Nevska past the rear gates
  // and around the outside of School 19. No timer and no mandatory detour.
  const loop=[
    [1767.1,583.4,'Поверни ліворуч на Дунайську',5.4],
    [1770.16,571.76,'Праворуч до гаражів',5.3],
    [1746.6,563.41,'Прямо вздовж гаражів',7],
    [1676.6,542.2,'Майстерня праворуч',8],
    [1564.22,509.57,'Невською до школи',11],
    [1477.72,485.63,'Повз 2-й Невський',9],
    [1452.41,478.85,'Школа №19 зліва • прямо',8],
    [1411,466.7,'Уздовж заднього корпусу',10],
    [1328.58,444.78,'Ліворуч на Подільську',8],
    [1359.95,334.33,'Ліворуч на Волзьку',8],
    [1435.23,354.13,'Фасад школи №19',10],
    [1583.68,397.71,'Повз храм святої Ольги',11],
    [1731,440.3,'Прямо до 14-поверхівки',10],
    [1799.94,464.4,'Ліворуч за колією',8],
    [1770.16,571.76,'Прямо повз ринок',8],
    [1766.85,583.46,'Праворуч до АТБ',5],
    [1785.48,589.73,'Фініш на п’ятачку',6]
  ].map(([x,y,label,r])=>[x,y,'',label,r]);
  function nextTurn(){
    lastNav=-1;
    s.goal=loop[++s.tour];
    if(!s.goal){
      s.tour=-1;s.goal=null;s.path=[];
      note('Коло завершено • Знову на БАМі',4);
    }else if(s.tour===7)note('Задні ворота зліва • Продовжуй прямо до Подільської',4);
  }
  function tour(){
    if(s.job>=0)return note('Спочатку заверши доставку або скасуй її клавішею J');
    if(s.tour>=0){s.tour=-1;s.goal=null;s.path=[];return note('Маршрут вимкнено')}
    if(!relocate(1785.48,589.73,197))return;
    s.selected=18;
    nextTurn();note('АТБ → гаражі → школа №19 → АТБ',3.1);
  }
  function job(){
    if(s.tour>=0){s.tour=-1;s.path=[];s.goal=null}
    if(s.job>=0){stopJob();note('Доставку скасовано');return}
    if(!s.ride)return note('Сядь на скутер або в авто');
    s.job=0;s.seconds=75;s.goal=places[0];lastNav=-1;
    note('Забери замовлення біля «Соняха»');
  }
  function openMap(show=!s.map){
    if(show&&document.pointerLockElement)document.exitPointerLock();
    drag=false;s.map=show;el('mapOverlay').hidden=!show;keys.clear();
    audio.update(s,show);
    if(show){nav.select(s.goal?Math.max(0,places.indexOf(s.goal)):s.selected);el('travel').disabled=s.job>=0;
      el('travel').style.display=s.job>=0?'none':'block';el('go').textContent=s.job>=0?'До доставки':'Прокласти маршрут'}
  }
  el('go').onclick=()=>{
    if(s.job<0){s.tour=-1;s.goal=places[s.selected];lastNav=-1;note('Ціль • '+s.goal[3])}
    openMap(false);
  };
  el('travel').onclick=()=>{
    if(s.job>=0)return;
    const p=places[s.selected],angles=[7,24,181,106.3,286.9,121,0,20,137,22,10,180,16,28,74,277,286,195.5,16.6,16,354,195,138,100,22,94,94,280,262,247,15,106,153,42,113.5,176,147,197,60,228,126,326];
    // Scenic bearings face the landmark. Park parallel to the street so W
    // always starts down the lane, even when inspecting a doorway.
    const road={1:12.3,8:106,15:199.7,16:16,20:106,22:16,23:16,24:16,25:106,
      26:106,27:196,28:196,29:196,30:106,31:16,32:195,33:17,34:17,35:197,36:211,37:200,38:106,
      39:196,40:196,41:15};
    const look=angles[s.selected];
    if(!relocate(p[0],p[1],road[s.selected]??look))return;
    s.goal=null;s.arrival=s.selected;
    if(s.selected>=15&&s.selected!==17||[1,8].includes(s.selected)){
      s.inspect=true;
      s.orbit=angle(Math.PI*.5-look*Math.PI/180-s.yaw);s.eye=s.yaw+s.orbit;
    }
    openMap(false);note(p[3]);
  };
  function camera(){
    preferred=s.inspect?0:(s.mode+1)%3;s.mode=preferred;
    straighten();note(['Вид ззаду','Вид від першої особи','Вид згори'][s.mode],1.4);
  }
  function rear(){
    s.rear=!s.rear;
    if(!s.inspect){s.orbit=0;hold=0;s.eye=s.ride?s.yaw:walkEye;s.tilt=0}
    note(s.rear?'Погляд назад • V — повернутися':'Погляд уперед',1.5);
  }
  const actions={KeyG:tour,KeyF:toggleRide,KeyE:quickSwap,KeyR:reset,KeyJ:job,KeyC:camera,KeyV:rear,KeyX:straighten};
  for(const [id,fn]of Object.entries({tour,camera,ride:toggleRide,swap:quickSwap,rear,job,reset,close:()=>openMap(false),mapButton:()=>openMap(),radarBtn:()=>openMap()})){
    if(el(id))el(id).onclick=()=>{audio.start();fn();el(id).blur()};
  }
  addEventListener('keydown',e=>{
    if(e.ctrlKey||e.metaKey||e.altKey)return;
    if(!s.settings&&(e.code==='Space'||e.code.startsWith('Arrow')))e.preventDefault();
    if(e.repeat)return;
    audio.start();
    if(e.code==='Escape'&&document.pointerLockElement){document.exitPointerLock();return}
    if(e.code==='KeyP'||(s.settings&&e.code==='Escape')){settings(!s.settings);return}
    if(s.settings)return;
    if(e.code==='KeyM'||e.code==='Escape'){openMap();return}
    if(s.map)return;
    if(e.code==='KeyH'){document.body.classList.toggle('clear');return}
    keys.add(e.code);actions[e.code]?.();
  });
  addEventListener('keyup',e=>keys.delete(e.code));
  addEventListener('blur',()=>{keys.clear();drag=false;audio.update(s,true)});
  document.addEventListener('visibilitychange',()=>{if(document.hidden){keys.clear();audio.update(s,true)}});
  const stage=el('stage');
  function look(dx,dy){
    if(s.map||s.settings||(!dx&&!dy))return;
    const factor=s.sensitivity*.003;
    if(!s.ride)walkEye=angle(walkEye+dx*factor);
    else s.orbit=angle(s.orbit+dx*factor);
    const first=s.mode===1||s.inspect;
    s.tilt=clamp(s.tilt-dy*factor*.86,first?-1.16:-.835,first?1.38:.405);
    s.eye=(s.ride?s.yaw:walkEye)+s.orbit;
    hold=s.time+1.12;
  }
  stage.onpointerdown=e=>{
    if(e.button===1){e.preventDefault();straighten();return}
    if(document.pointerLockElement||e.button!==0)return;
    stage.setPointerCapture(e.pointerId);drag=true;dragged=0;
    dragX=e.clientX;dragY=e.clientY;audio.start();
  };
  stage.onpointermove=e=>{
    if(drag&&!document.pointerLockElement){
      const dx=e.clientX-dragX,dy=e.clientY-dragY;
      dragged+=Math.abs(dx)+Math.abs(dy);look(dx,dy);
      dragX=e.clientX;dragY=e.clientY;
    }
  };
  document.addEventListener('mousemove',e=>{
    if(document.pointerLockElement===stage)look(e.movementX,e.movementY);
  });
  document.addEventListener('pointerlockerror',()=>note('Затисни ліву кнопку миші для огляду'));
  stage.onpointerup=e=>{
    const lock=drag&&e.pointerType==='mouse'&&dragged<4&&stage.requestPointerLock;
    drag=false;
    if(lock)stage.requestPointerLock()?.catch(()=>{});
  };
  stage.onlostpointercapture=stage.onpointercancel=()=>drag=false;
  stage.onwheel=e=>{
    if(e.ctrlKey||s.map||s.settings)return;
    e.preventDefault();
    s.zoom=clamp(s.zoom*Math.exp(clamp(e.deltaY*(e.deltaMode?16:1),-160,160)*.0012),.66,1.72);
  };
  function settings(show){
    if(s.map)return;
    if(show&&document.pointerLockElement)document.exitPointerLock();
    s.settings=show;el('options').hidden=!show;keys.clear();drag=false;audio.update(s,show);
  }
  el('tune').onclick=()=>settings(true);
  el('done').onclick=()=>settings(false);
  const prefs=['steering','sensitivity','follow','auto'];
  function loadPrefs(saved){
    for(const id of prefs){
      const input=el(id),check=id==='auto';
      if(check)input.checked=saved[id]!==false;
      else input.value=clamp(Number(saved[id])*100||100,50,160);
      const apply=()=>{
        s[id]=check?input.checked:Number(input.value)/100;
        if(!check)el(id+'Val').textContent=input.value+'%';
      };
      input.oninput=()=>{apply();try{window.localStorage.setItem('dnipro.controls',JSON.stringify(
        Object.fromEntries(prefs.map(key=>[key,s[key]]))))}catch{}};
      apply();
    }
  }
  let saved={};
  try{saved=JSON.parse(window.localStorage.getItem('dnipro.controls'))||{}}catch{}
  loadPrefs(saved);
  el('defaults').onclick=()=>{loadPrefs({});s.zoom=1;try{window.localStorage.removeItem('dnipro.controls')}catch{}};
  const down=(a,b)=>keys.has(a)||keys.has(b);
  function traffic(x,y,r){
    for(let i=0;i<actors.length;i++){
      const m=actors[i].model,dx=x-m.position.x,dy=y+m.position.z;
      if(Math.abs(dx)>9||Math.abs(dy)>9)continue;
      const t=-m.rotation.y,nx=Math.sin(t),ny=Math.cos(t);
      const side=dx*ny-dy*nx,along=dx*nx+dy*ny;
      if(Math.abs(side)<1.07+r&&Math.abs(along)<(i<2?3.25:7)+r)
        return {nx,ny,side,along};
    }
    return null;
  }
  function move(x,y,yaw){
    const active=s.car||(s.ride?s.vehicle:null);
    const r=s.car ? s.car.width*.5 : s.ride ? .59 : .29;
    const reach=s.car?s.car.length*.5-r*.81:0;
    const sn=Math.sin(yaw),cs=Math.cos(yaw);
    let hit;
    // Overlapping circles cover the bumpers as well as the centre. Small
    // fixed physics steps keep the nose on the correct side of thin walls.
    for(let i=reach?-2:0;i<=(reach?2:0);i++){
      const u=x+sn*i*reach*.5,v=y+cs*i*reach*.5;
      if(occupied(u,v,r,active))return false;
      hit??=traffic(u,v,r);
    }
    if(hit){
      // Let moving public transport clear a stopped player to the nearer
      // side only if the resulting pose is clear of other objects.
      const {nx,ny,side}=hit;
      const shift=(side>0?1:-1)*(1.18+r+Math.abs(sn*ny-cs*nx)*reach)-side;
      const px=x+ny*shift,py=y-nx*shift;
      for(const t of [-reach,0,reach])if(occupied(px+t*sn,py+t*cs,r,active))return false;
      x=px;y=py;s.brake=true;s.speed*=.24;
    }
    s.x=x;s.y=y;s.yaw=yaw;
    return true;
  }
  function drive(dt){
    const throttle=Number(down('KeyW','ArrowUp'))-Number(down('KeyS','ArrowDown'));
    const wish=Number(down('KeyD','ArrowRight'))-Number(down('KeyA','ArrowLeft'));
    if(s.inspect&&(throttle||wish))straighten();
    const speed=Math.abs(s.speed),rolling=Math.min(1,speed/18);
    const ease=rate=>1-Math.exp(-dt*rate);
    if(!s.ride){
      // On foot the camera is independent of the body. WASD always moves
      // relative to the screen, including diagonals and changes of direction.
      const stride=(keys.has('Space')?0:down('ShiftLeft','ShiftRight')?5.7:3.35)/Math.max(1,Math.hypot(wish,throttle));
      const dir=s.eye+(s.rear?Math.PI:0),si=Math.sin(dir),co=Math.cos(dir);
      const g=ease(wish||throttle?9:13);
      walkX+=((wish*co+throttle*si)*stride-walkX)*g;
      walkY+=((throttle*co-wish*si)*stride-walkY)*g;
      s.speed=Math.hypot(walkX,walkY);
      if(s.speed>.07){
        const target=Math.atan2(walkX,walkY);
        s.yaw=angle(s.yaw+angle(target-s.yaw)*ease(12));
        const dx=walkX*dt,dy=walkY*dt;
        if(!move(s.x+dx,s.y+dy,s.yaw)){
          if(!move(s.x+dx,s.y,s.yaw))walkX=0;
          if(!move(s.x,s.y+dy,s.yaw))walkY=0;
        }
      }
      s.eye=walkEye;
      return;
    }
    // Rate-limited wheel travel. Reverse lock first releases the old turn.
    // Short taps only use the gentle part of the steering curve.
    const returning=s.steer*wish<0||!wish;
    const rate=returning?(wish?16:10.8):s.steering/((s.car?.238:.207)+.102*rolling);
    s.steer+=clamp(wish-s.steer,-rate*dt,rate*dt);
    const steering=s.steer*(.49+.51*Math.abs(s.steer));
    const stop=keys.has('Space');
    // Holding S while rolling first stops at zero, then selects reverse.
    // Releasing S or leaning on the independent brake cancels that shift.
    if(stop||throttle>=0)reverseWait=0;
    else if(s.speed>0)reverseWait=.24;
    else reverseWait=Math.max(0,reverseWait-dt);
    s.brake=stop||throttle*s.speed<0||reverseWait>0;
    pedal+=((s.brake?0:throttle)-pedal)*ease(throttle&&!s.brake?7.4:17);
    stopping+=(Number(s.brake)-stopping)*ease(stop?23:16);
    if(Math.abs(pedal)<.002)pedal=0;
    let turn;
    if(s.car){
      const p=profile(s.car);
      if(s.brake){
        const decel=(stop?p.brake*1.36:p.brake)*stopping;
        s.speed=Math.sign(s.speed)*Math.max(0,speed-decel*dt);
        if(!s.speed)pedal=0;
      }else{
        const power=pedal>0?p.accel*(1-.55*(speed/p.top)**2):3.85;
        const loss=(1-Math.abs(pedal))*(.88+.0042*speed*speed);
        const v=s.speed+dt*pedal*power;
        s.speed=clamp(Math.sign(v)*Math.max(0,Math.abs(v)-loss*dt),-6.6,p.top);
      }
      // Bicycle steering. Reverse travel inverts the yaw rate, and a car
      // at rest can turn its front wheels but cannot spin on the spot.
      const wheel=steering*p.turn/(1+.007*speed*speed);
      const rate=s.speed*Math.tan(wheel)/(s.car.length*.59);
      const grip=Math.min(1.46,13.8/Math.max(1,speed));
      turn=grip*Math.tanh(rate/grip)*dt;
    }else{
      if(!s.brake)s.speed+=dt*pedal*(pedal>0?5.45:3.4);
      const loss=s.brake?stopping*(stop?14.6:9.5):(1-Math.abs(pedal))*1.47+.016*s.speed**2;
      s.speed=Math.sign(s.speed)*Math.max(0,Math.abs(s.speed)-dt*loss);
      s.speed=clamp(s.speed,-3.1,17.4);
      if(s.brake&&!s.speed)pedal=0;
      // The front tyre traces a circle, with a grip limit at road speed.
      // At walking pace the minimum radius is about 1.7 m.
      const yawRate=Math.tanh(s.speed/2.82)*1.71/(1+.00345*speed*speed);
      turn=steering*dt*yawRate;
    }
    const heading=turn?angle(s.yaw+turn):s.yaw,d=s.speed*dt;
    const dx=d*Math.sin(heading),dy=d*Math.cos(heading);
    if(!move(s.x+dx,s.y+dy,heading)){
      // Feel along an oblique wall at grazing angles. Every candidate must
      // clear the full vehicle hull. A head-on contact comes to a stop.
      let slide=false;
      for(const deflection of [.105,.26,.49,.76]){
        for(const sign of [1,-1]){
          const a=heading+sign*deflection,step=d*Math.cos(deflection);
          if(move(s.x+step*Math.sin(a),s.y+step*Math.cos(a),heading)){
            s.speed*=Math.exp(-dt*deflection*4.4);slide=true;break;
          }
        }
        if(slide)break;
      }
      if(!slide){s.speed=0;s.brake=true;pedal=0}
      if(Math.min(s.x,s.y,world.span-s.x,world.span-s.y)<5)note('Межа району • розвернись',1);
    }
    Object.assign(s.car||s.vehicle,{x:s.x,y:s.y,yaw:s.yaw});
    if(s.auto&&!drag&&s.time>hold&&Math.abs(s.speed)>.65){
      s.orbit*=Math.exp(-dt*5.15);s.tilt*=Math.exp(-dt*4.1);
    }
    s.eye=s.yaw+s.orbit;
  }
  function mission(dt){
    if(s.job>=0){
      s.seconds-=dt;
      if(s.seconds<=0){stopJob();return note('Час вийшов. Натисни J для повтору')}
    }
    if(s.cop){
      const last=behind.at(-1),c=s.cop;
      if(!last||between(s.x,s.y,last.x,last.y)>1.3)behind.push({x:s.x,y:s.y});
      const next=behind[0]||s,d=between(next.x,next.y,c.x,c.y);
      if(d<1){if(behind.length)behind.shift()}
      else{
        const pace=Math.min(9.3+Math.max(0,behind.length-22)*.18,14)*dt;
        c.yaw=Math.atan2(next.x-c.x,next.y-c.y);
        c.x+=Math.sin(c.yaw)*pace;c.y+=Math.cos(c.yaw)*pace;
      }
      if(between(c.x,c.y,s.x,s.y)<4.5)caught+=dt;else caught=0;
      if(caught>3.5){stopJob();return note('Патруль зупинив доставку. J — повторити')}
    }
    if(!s.goal||between(s.x,s.y,...s.goal)>s.goal[4])return;
    if(s.tour>=0){nextTurn();return}
    if(s.job<0){note('На місці • '+s.goal[3]);s.goal=null;s.path=[];return}
    if(!s.ride)return;
    if(++s.job===4){s.cash+=500;stopJob();s.goal=null;s.path=[];return note('Доставлено! +500 ₴',4)}
    s.goal=places[s.job];s.seconds+=42;lastNav=-1;
    note('Далі • '+s.goal[3]);
    if(s.job===2){
      const p=gps.route(s.x,s.y,...places[0]);let i=1;
      while(i<p.length-1&&between(s.x,s.y,...p[i])<38)i++;
      const q=p[i]||places[0];behind=p.slice(0,i).reverse().map(([x,y])=>({x,y}));
      s.cop={x:q[0],y:q[1],yaw:s.yaw};
      note('Патруль позаду • прямуй до школи №19');
    }
  }
  for(let i=0;i<20;i++)el('meter').appendChild(document.createElement('b'));
  function hud(){
    rideLabel();
    if(s.time-lastNav>.3||lastNav<0){
      s.path=s.goal?gps.route(s.x,s.y,...s.goal):[];
      if(s.tour>=0){
        s.left=0;
        for(let i=1;i<s.path.length;i++)s.left+=between(...s.path[i-1],...s.path[i]);
        for(let i=s.tour+1;i<loop.length;i++)s.path.push(loop[i].slice(0,2));
      }
      el('district').textContent=s.x>1170&&s.y<1250?'БАМ':'СОЦМІСТО';
      el('street').textContent=gps.street(s.x,s.y);lastNav=s.time;
    }
    let meters=0;
    for(let i=1;i<s.path.length;i++)meters+=between(...s.path[i-1],...s.path[i]);
    if(s.tour>=0)meters=s.left;
    el('time').textContent=s.tour>=0?(s.tour+1)+' / '+loop.length:s.job>=0?Math.ceil(s.seconds)+' с':'';
    el('range').textContent=s.goal?(meters>=1000?(meters/1000).toFixed(1).replace('.',',')+' км':Math.round(meters)+' м')+' до цілі':'M  /  Обери наступну точку';
    el('target').textContent=s.goal?s.goal[3]:'Куди далі?';
    el('money').textContent=s.cash+' ₴';
    el('mode').textContent=s.tour>=0?'КОЛО ЧЕРЕЗ ГАРАЖІ':s.job<0?(s.ride?'ВІЛЬНА ЇЗДА':'ПІШКИ'):(s.cop?'ПОГОНЯ':'ДОСТАВКА')+'  '+(s.job+1)+'/4';
    el('job').lastElementChild.textContent=s.job<0?'Взяти доставку':'Скасувати доставку';
    el('tour').hidden=s.job>=0;
    el('job').hidden=s.tour>=0;
    el('tour').lastElementChild.textContent=s.tour>=0?'Завершити маршрут':'АТБ → гаражі → №19';
    el('speed').textContent=Math.round(Math.abs(s.speed)*3.6);
    const limit=s.car?profile(s.car).top:s.ride?17.4:5.7;
    [...el('meter').children].forEach((b,i)=>b.classList.toggle('lit',i<Math.max(1,20*Math.abs(s.speed)/limit)));
    const reverse=s.speed<-.1&&s.ride?'<em>R</em> ':'';
    const machine=s.car?s.car.name.toUpperCase():s.ride?'HONDA TACT <em>AF24</em>':'<em>ПІШКИ</em>';
    el('machine').innerHTML=reverse+machine;
    el('alert').style.opacity=s.time<messageEnd?'1':'0';
    el('direction').hidden=!s.goal;
    if(s.goal){
      const next=s.path.find(p=>between(s.x,s.y,...p)>9)||s.goal;
      const dir=Math.atan2(next[0]-s.x,next[1]-s.y)-(s.camera?.eye??s.eye);
      el('direction').firstElementChild.style.transform='rotate('+dir+'rad)';
    }
    nav.draw();
  }
  let prev=performance.now(),redraw=-1;
  function tick(now){
    const dt=Math.min(.12,Math.max(0,(now-prev)/1000));prev=now;
    if(!s.map&&!s.settings&&!document.hidden){
      const steps=Math.ceil(dt*75)||1;
      for(let i=0;i<steps;i++){s.time+=dt/steps;drive(dt/steps);mission(dt/steps)}
      frame(s);audio.update(s,!document.hasFocus());
      if(s.time-redraw>.045){hud();redraw=s.time}
    }
    requestAnimationFrame(tick);
  }
  function visit(){
    const codes={atb:19,arch:20,garages:22,towers:21,school:23,church:24,market:28,gate:29,stadium:16,yard:17,parapet:9,d43:34,nik36:37};
    const key=location.hash.slice(1);
    if(key==='tour'){tour();return}
    const i=Number(codes[key]??key)-1;
    if(Number.isInteger(i)&&places[i]&&s.job<0){s.selected=i;el('travel').onclick()}
  }
  visit();addEventListener('hashchange',visit);
  hud();frame(s);el('loading').hidden=true;requestAnimationFrame(tick);
  // Read-only diagnostics for offline browser smoke tests.
  window.dniproStatus=()=>({x:s.x,y:s.y,yaw:s.yaw,ride:s.ride,speed:s.speed,mode:s.mode,job:s.job,
    tour:s.tour,steer:s.steer,inspect:s.inspect,orbit:s.orbit,settings:s.settings,zoom:s.zoom,camera:s.camera,car:s.car?.name??null,rear:s.rear,fleet:fleet.map(({name,x,y,yaw})=>({name,x,y,yaw})),
    scooter:{x:s.vehicle.x,y:s.vehicle.y,yaw:s.vehicle.yaw},
    target:s.goal?.[3],map:s.map,cash:s.cash,traffic:actors.map(a=>a.model.position.toArray())});
}
main(WORLD).catch(e=>{console.error(e);el('loadText').textContent='Не вдалося запустити 3D. Перевір WebGL 2 у Chrome чи Edge. '+e.message});
