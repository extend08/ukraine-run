// Run with node tests/camera.mjs. Cover the real camera arm used by render.js.
import assert from 'node:assert/strict';
import {chase} from '../preview/chase.js';

function course(hz,car=false){
  const s={x:0,y:0,yaw:0,time:0,eye:0,tilt:0,speed:0,ride:true,car,mode:0,
           block:()=>false,steer:0,rear:false};
  const view=chase(),base=view(s);
  const length=rig=>Math.hypot(s.x-rig.position[0],s.y+rig.position[2]);
  const original=length(base);
  s.speed=car?26:17.4;s.steer=1;
  let a=base;
  for(let t=1;t<=hz;t++){
    s.eye=t/hz;
    s.time=t/hz;
    s.x+=s.speed*Math.sin(s.eye)/hz;
    s.y+=s.speed*Math.cos(s.eye)/hz;
    const b=view(s);
    assert.ok(b.fov>=a.fov&&b.fov-a.fov<.78,'FOV jumps');
    assert.ok(length(b)>original);
    assert.ok(Math.hypot(...b.position.map((n,i)=>n-a.position[i]))<(s.speed+13)/hz);
    a=b;
  }
  const aim=Math.atan2(s.x-a.position[0],s.y+a.position[2]);
  assert.ok(aim<s.eye&&aim>s.eye-.105,'too much rotation delay');
  const full=length(a);
  s.block=(x,y)=>Math.hypot(x-s.x,y-s.y)>2.35;
  s.time+=1/hz;
  const near=view(s);
  assert.ok(length(near)<2.35);
  s.block=()=>false;
  s.time+=1/hz;
  const recovery=view(s);
  assert.ok(length(recovery)>length(near)&&length(recovery)<full*.73);
  s.rear=true;s.time+=1/hz;
  const behind=view(s);
  assert.ok(behind.position[0]>s.x);
  s.mode=1;s.rear=false;s.time+=1/hz;
  assert.ok(view(s).position[1]<2);
  return [full,aim];
}
for(const car of [false,true]){
  const expected=course(120,car);
  for(const hz of [30,60,90]){
    const [full,aim]=course(hz,car);
    assert.ok(Math.abs(full-expected[0])<.01&&Math.abs(aim-expected[1])<.018);
  }
}
console.log('Camera passed at 30, 60, 90 and 120 Hz: turn lag, pullback, FOV, wall, rear, first person.');
const view=chase(),s={x:10,y:11,eye:0,yaw:0,time:0,speed:0,ride:true,mode:0,
  tilt:0,orbit:0,zoom:1,cut:0,block:()=>true,cameraBlock:()=>false};
const start=view(s);
assert(start.position[2]+s.y>5,'low objects retracted the camera');
s.time+=1/60;s.orbit=s.eye=.65;s.tilt=-.3;
const manual=view(s);
assert(Math.abs(manual.eye-.65)<.0001,'manual orbit lagged behind the mouse');
assert(manual.position[1]>start.position[1]+1,'pitch did not lift the camera arm');
s.tilt=0;s.zoom=1.4;s.time+=.1;
const zoomed=view(s);
assert(Math.hypot(zoomed.position[0]-s.x,zoomed.position[2]+s.y)>6.1);
s.time+=.1;s.cameraBlock=()=>true;
assert(view(s).hide,'a wall forced the lens inside the rider');
s.cameraBlock=()=>false;s.eye=Math.PI-.008;s.orbit=0;s.cut++;
view(s);s.time+=.02;s.eye=-Math.PI+.02;
const wrap=view(s);
assert(Math.abs(wrap.eye-Math.PI)<.009,'camera swung around on crossing north/south');
console.log('Passed manual orbit, wheel zoom, short obstacles, close walls and angle wrap.');
