// The chassis is damped once. Mouse input bypasses that spring, so it stays
// one-to-one even while the scooter is turning or leaving a narrow passage.
const delta=x=>Math.atan2(Math.sin(x),Math.cos(x));
const damp=(x,y,k,dt)=>x+(y-x)*(-Math.expm1(-k*dt));
export function chase(){
  let prev=-1,kind,lastX=0,lastY=0,bearing=0,pace=0,clearance=1,zoom=1,lastRear=false,serial=-1;
  return s=>{
    const {x,y,speed,ride,car,mode,rear,time}=s;
    const poi=s.inspect?s.arrival:-1;
    const first=mode===1||poi>=0,top=!first&&mode===2;
    const cut=prev<0||kind!==mode||Math.hypot(x-lastX,y-lastY)>5||lastRear!==rear||serial!==s.cut;
    const dt=cut?10:Math.min(.14,Math.max(0,time-prev));
    prev=time;lastX=x;lastY=y;kind=mode;lastRear=rear;serial=s.cut;
    const offset=s.orbit||0,base=s.eye-offset;
    const rate=(top?8.5:car?10.5:12.5)*(s.follow||1);
    bearing=first||!ride||cut?base:bearing+delta(base-bearing)*(-Math.expm1(-rate*dt));
    pace=damp(pace,Math.min(1,Math.abs(speed)/(car?27:17.4)),3.5,dt);
    zoom=damp(zoom,s.zoom||1,13,dt);
    const eye=bearing+offset+(rear?Math.PI:0)-(rear&&poi===18?.301:0);
    const sn=Math.sin(eye),cs=Math.cos(eye);
    const point=(d,z)=>[x-sn*d,z,-y+cs*d];
    const tilt=s.tilt||0;
    if(first){
      const pitch=({1:.235,15:.033,16:.184,19:.285,20:.425,21:-.023,22:.242,23:.345,24:.213,
        25:.153,26:.266,27:.097,28:.131,29:.161,30:.152,31:.2,
        33:.34,34:.428,35:.28,36:.48,37:.226,38:.33,39:.03,40:.411,41:.345}[poi]??0);
      const height=poi>=0?2.43:car?1.58:ride?1.67:1.73;
      const fov=poi>=0?(poi===20?66:poi===19?67:poi===18?61:poi>=33?69:60):ride?64:66;
      return {position:point(poi>=0?-.25:0,height),target:point(-6,height),
              tilt:Math.max(-1.25,Math.min(1.34,tilt+pitch-(poi>=0?.109:.062))),
              fov:fov*Math.min(1.3,zoom),eye,hide:true};
    }
    if(top)return {position:point(15*zoom,35*zoom),target:point(-4,.6),tilt:0,fov:54,eye};
    // Orbit the rider's chest. A constant framing angle keeps the rider low
    // in the picture, independently of the slope, speed and wheel zoom.
    const anchor=car?1:ride?1.08:1.17;
    const rest=car?8.05:ride?5.68:3.96;
    const arm=(rest+pace*(car?.85:.59))*zoom;
    const elevation=Math.max(-.06,Math.min(1.18,(car?.365:ride?.345:.285)-tilt));
    const distance=arm*Math.cos(elevation);
    const blocked=s.cameraBlock??s.block;
    let limit=distance;
    for(let d=.18;d<distance+.17;d+=.16){
      if(blocked(x-d*sn,y-d*cs,.24)){limit=Math.max(.07,d-.22);break}
    }
    // Retract before the near plane reaches masonry. Release with damping.
    // Only damp the obstruction, never filter the zoom or manual pitch twice.
    clearance=cut?limit/distance:Math.min(limit/distance,damp(clearance,1,4.6,dt));
    const reach=distance*clearance;
    const close=Math.min(1,Math.max(0,1-reach/(car?3.85:2.27)));
    const h=anchor+Math.tan(elevation)*reach+.84*close;
    const down=Math.min(elevation+.42,Math.atan2(h-anchor,reach));
    return {position:point(reach,h),target:point(reach-1,h-Math.tan(down)),
            tilt:(car?.154:.168)+close*.075,eye,
            hide:reach<(car?car.length*.54:ride?1.04:.55),
            fov:(ride?58:61)+pace*2.3};
  };
}
