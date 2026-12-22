// Run the game controls and physics without a GPU or real-time waits.
// All car dimensions, poses, map coordinates and handlers come from the game.
const fs=require('node:fs'),assert=require('node:assert/strict'),T=require('three');
const read=file=>fs.readFileSync(file,'utf8');
const data=read(process.argv[2]||'build/world.js');
const world=JSON.parse(data.slice(data.indexOf('=')+1,data.lastIndexOf(';')));
const game=read('preview/main.js');
const buttons=new Map(),handlers={};
const noop=()=>{};
const context=new Proxy({createLinearGradient:()=>({addColorStop:noop})},
  {get:(obj,key)=>obj[key]??noop});
function element(){
  return {style:{},classList:{toggle:noop},firstElementChild:{style:{}},lastElementChild:{},
          children:[],appendChild(child){this.children.push(child)},blur:noop,setAttribute:noop,
          getContext:()=>context};
}
const document={
  createElement:element,addEventListener:noop,
  getElementById(id){if(!buttons.has(id))buttons.set(id,element());return buttons.get(id)}
};
const parking=read('preview/parking.js').replace(/^import .*$/m,'').replace('export function addParking','function addParking');
const fleet=new Function('T','document','world',parking+';return addParking(new T.Scene(),world)')(T,document,world);
const makeGPS=new Function(read('preview/gps.js').replace('export function makeGPS','function makeGPS')+';return makeGPS')();
// The garage loop test includes both moving minibuses and both trams, built
// from exactly the paths and spawn phases used by the renderer.
const render=read('preview/render.js');
const models=new Function('T','world','makeBus','makeTram',
  render.slice(render.indexOf('function traffic('),render.indexOf('function waypoint('))+
  render.slice(render.indexOf('const actors=['),render.indexOf('actors.forEach'))+';return actors');
const model=()=>new T.Group();
const moving=models(T,world,model,model),actors=[];
const init=async()=>({fleet,frame:noop,actors});
const makeNav=()=>({draw:noop,select:noop});
const script=game.slice(0,game.indexOf('main(WORLD)')).replace(/^import .*$/gm,'')
  .replace('window.dniproStatus=','window.test={s,keys,drive,mission,hud,relocate,occupied,move,collision};window.dniproStatus=');
const window={location:{hash:'',search:''}};
const boot=new Function('world','document','window','location','init','makeGPS','makeNav','requestAnimationFrame',
  'addEventListener',script+';return main(world)');

async function run(){
  await boot(world,document,window,window.location,init,makeGPS,makeNav,noop,(event,fn)=>handlers[event]=fn);
  const {s,drive,mission,keys,hud,relocate,move,occupied,collision}=window.test;
  const press=code=>{handlers.keydown({code,preventDefault:noop});handlers.keyup({code})};
  function step(n,...held){
    keys.clear();held.forEach(k=>keys.add(k));
    for(let i=0;i<n;i++){s.time+=1/90;drive(1/90);mission(1/90)}
    keys.clear();
  }
  assert(fleet.length>=20);
  const poses=()=>fleet.map(({x,y,yaw})=>[x,y,yaw]);
  const initial=poses();
  const scooter={...s.vehicle};
  assert.equal(s.car,null);assert(s.ride);
  press('KeyV');assert(s.rear);press('KeyE');
  assert.equal(s.car?.name,'ВАЗ 2105');assert.equal(s.rear,false);
  assert.strictEqual(s.car,fleet[0]);assert.equal(window.dniproStatus().car,s.car.name);
  const startYaw=s.yaw;
  assert(!move(fleet[1].x,fleet[1].y,startYaw),'drove through another parked car');
  step(45,'KeyD');assert(Math.abs(s.yaw-startYaw)<1e-8,'car turns at rest');
  step(90,'KeyW');assert(s.speed>4,'car acceleration');
  press('KeyF');assert(s.car,'exited a moving car');
  step(65,'Space');assert.equal(s.speed,0);
  step(57,'KeyS','KeyD');assert(s.speed<0&&s.yaw<startYaw,'reverse steering');
  step(54,'Space');assert.equal(Math.abs(s.speed),0);
  assert.deepEqual(s.vehicle,scooter,'boarding a car moved the scooter');
  const parked={x:s.x,y:s.y};
  press('KeyF');assert(!s.ride&&s.car===null);
  assert(occupied(parked.x,parked.y,.28,null),'parked car not solid');
  assert(!move(parked.x,parked.y,s.yaw),'walked inside a car');
  press('KeyF');assert.strictEqual(s.car,fleet[0]);
  press('KeyV');assert(s.rear);
  assert(relocate(...world.places[1].slice(0,2),24));
  assert(!s.rear&&s.ride&&!s.car,'travel did not remount the scooter');
  assert.deepEqual({x:fleet[0].x,y:fleet[0].y},parked);
  press('KeyR');assert.deepEqual(poses(),initial);assert.deepEqual(s.vehicle,scooter);
  const forward=s.yaw;
  step(5,'KeyD','KeyW');
  assert(s.steer>0&&s.steer<.45&&Math.abs(forward-s.yaw)<.035,'abrupt initial steering');
  assert(s.speed>0&&s.speed<.1,'abrupt initial acceleration');
  press('KeyR');
  step(80,'KeyD');
  assert.equal(s.yaw,forward,'scooter spun without travelling');
  step(11);assert.equal(s.steer,0,'handlebars failed to centre');
  step(104,'KeyW');
  step(5,'KeyW','KeyA');
  const off=s.yaw;
  step(10,'KeyW');
  assert.equal(s.steer,0);
  assert(Math.abs(off-s.yaw)<.01&&Math.abs(forward-s.yaw)<.025,'short tap turned too far');
  for(let i=0;i<130&&s.speed>0;i++)step(1,'KeyS');
  assert.equal(s.speed,0,'S should stop before reversing');
  step(15,'KeyS');
  assert.equal(s.speed,0,'unintended reverse while braking');
  const stopped=s.yaw;step(38,'KeyS','KeyD');
  assert(s.speed<0&&s.yaw<stopped,'scooter reverse steering');
  press('KeyR');press('KeyC');
  for(const pin of [2,16,17,34,35,36,37,38,39,40,41,42]){
    s.selected=pin-1;buttons.get('travel').onclick();
    const [x,y]=world.places[pin-1];assert.equal(s.x,x);assert.equal(s.y,y);
    assert(s.inspect);
    step(220,'KeyW');
    assert.equal(s.mode,1);assert(!s.inspect);assert(Math.abs(s.yaw-s.eye)<1e-5);
    assert(Math.hypot(s.x-x,s.y-y)>11,'departure blocked at '+pin);
  }
  console.log('Passed scooter steering, braking, gear delay, and 12 departures with camera preference');
  press('KeyR');
  press('KeyF');assert(!s.ride);
  press('KeyF');assert(s.ride&&!s.car,'F did not select the closest vehicle');
  press('KeyF');press('KeyE');assert.strictEqual(s.car,fleet[0]);
  press('KeyR');
  for(const [x,y] of world.places){
    assert(relocate(x,y,0));assert.equal(s.x,x);assert.equal(s.y,y);
  }
  // Check real car placements against the current built asset geometry,
  // including the two parked cars at the junction and the yard fences.
  for(const car of fleet){
    Object.assign(s,{car,ride:true,x:car.x,y:car.y,yaw:car.yaw});
    const label=car.name+' at '+car.x+', '+car.y;
    assert(move(s.x,s.y,s.yaw),'blocked starting pose: '+label);
    press('KeyF');assert(!s.ride,'cannot get out: '+label);
    press('KeyF');assert.strictEqual(s.car,car,'cannot get back in: '+label);
  }
  press('KeyR');hud();
  // Run straight through the actual portal on Dunaiska in both directions.
  for(const [x,y,a] of [[1851.6,287.45,16],[1890.62,298.64,196]]){
    assert(relocate(x,y,a));
    step(390,'KeyW');
    assert(Math.hypot(x-s.x,y-s.y)>34,'blocked portal');
  }
  press('KeyR');press('KeyF');
  const eye=s.eye,x=s.x,y=s.y;
  step(40,'KeyA');
  assert(Math.abs(s.eye-eye)<.001&&Math.hypot(s.x-x,s.y-y)>.5,'on-foot camera-relative movement');
  press('KeyR');
  const wall=collision({buildings:[],water:[],span:60,solids:[[[10,10],[20,10],[20,20],[10,20]]]});
  assert(wall(9.82,15,.3)&&wall(15,15,.3)&&!wall(9,15,.3));
  console.log('Passed parking, F/E boarding, braking, reverse, V, travel, reset and obstacles');

  // The third stop is now at the school entrance. Turn off the avenue on
  // the east side, then come back out by the same street.
  // Follow the same unassisted sight-seeing markers as the HUD. Use the
  // actual throttle and steering, without changing the rider's coordinates.
  actors.push(...moving);
  const startTime=s.time;
  press('KeyG');
  let stage=-1,visits=0,metres=0;
  for(let t=0;t<90*220&&s.tour>=0;t++){
    const {x,y,yaw,speed,steer,goal}=s;
    if(s.tour!==stage){
      assert.equal(s.tour,++stage);visits++;hud();
      assert(s.path.length>=2&&s.left<245);
    }
    const desired=Math.atan2(goal[0]-x,goal[1]-y)-yaw;
    const angle=Math.atan2(Math.sin(desired),Math.cos(desired))-.15*steer;
    const k=Math.abs(angle)>.62?2.7:Math.min(14,Math.sqrt(5*Math.hypot(goal[0]-x,goal[1]-y)));
    const input=[];
    if(Math.abs(angle)>.02)input.push(angle>0?'KeyD':'KeyA');
    if(speed<k)input.push('KeyW');else if(speed>k+.45)input.push('Space');
    for(const actor of actors)actor.update(s.time-startTime);
    step(1,...input);metres+=Math.hypot(x-s.x,y-s.y);
  }
  assert.equal(s.tour,-1,'Tour blocked near '+[s.x,s.y]);
  assert.equal(visits,17);
  console.log('Completed garage loop',visits,'checkpoints,',Math.round(metres),'m driven');
  actors.length=0;
  assert(relocate(1452.41,478.85,286));
  step(390,'KeyW');
  assert(s.y<447,'school rear gateway is blocked');
  console.log('Rear school gate pass');
  press('KeyR');
  const places=world.places;
  const waypoints=[
    [[1800,463],[1794,510],places[0]],
    [[1807,541],[1793,591],[1806,595],[1850,610],places[1]],
    [[1850,610],[1767,583],[1800,464],[1467,364],places[2]],
    [[1467,364],[1800,464],places[3]]
  ];
  for(const car of [false,true]){
    press('KeyR');
    if(car)press('KeyE');
    assert.equal(Boolean(s.car),car);
    press('KeyJ');
    let prev=-1,i=0;
    const begin=s.time,balance=s.cash;
    for(let t=0;t<190*90&&s.job>=0;t++){
      if(prev!==s.job){prev=s.job;i=0;}
      const leg=waypoints[s.job],p=leg[i],d=Math.hypot(p[0]-s.x,p[1]-s.y);
      if(d<4.5&&i+1<leg.length){i++;continue}
      const a=Math.atan2(p[0]-s.x,p[1]-s.y)-s.yaw;
      const turn=Math.atan2(Math.sin(a),Math.cos(a))-.16*s.steer;
      // Both vehicles require forward travel to turn.
      const k=car?(Math.abs(turn)>.60?3:Math.min(15.5,Math.sqrt(7*d)))
                 :(Math.abs(turn)>.65?2.7:Math.min(16,Math.sqrt(10*d)));
      const input=[];
      if(Math.abs(turn)>.025)input.push(turn>0?'KeyD':'KeyA');
      if(s.speed<k)input.push('KeyW');else if(s.speed>k+.6)input.push('Space');
      step(1,...input);
    }
    assert.equal(s.cash-balance,500,`Failed leg ${prev+1}, waypoint ${i}, ${buttons.get('alert').textContent}`);
    console.log(s.car?.name||'Honda Tact','completed 4 stops in',(s.time-begin).toFixed(1),'s, +500 UAH');
  }
}
run().catch(error=>{console.error(error);process.exitCode=1});
