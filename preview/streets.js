import * as T from 'three';

// Short pedestrian walks along long sidewalk sections. Keep the actor pool
// local to the camera and instance all body parts in three draw calls.
export function sidewalks(scene,roads){
  const routes=[];
  for (const r of roads) {
    if(r.width<8)continue;
    for(let k=1;k<r.pts.length;k++){
      const [x,y]=r.pts[k-1],[x1,y1]=r.pts[k];
      const dist=Math.hypot(x1-x,y1-y);
      if(dist<39)continue;
      for(let side of [-1,1]){
        const ux=(x1-x)/dist,uy=(y1-y)/dist,d=side*(r.width*.5+.88);
        const m=routes.length;
        routes.push([x+uy*d,y-ux*d,ux,uy,dist,((m*37)%53)/53, m%7]);
      }
    }
  }
  // Short foot traffic on the unmarked forecourt and along the block.
  for(const [x,y,endX,endY,k] of [[1801,581,1791.2,615,6],[1792,593,1825,603,2],
    [1811,605,1840,634,4],[1804,536,1793,579,1],[1865,648,1922,664,5],
    [1883,615,1945,630,2],[1856,310,1841,357,6],[1750,570,1779,578,0]]){
    const len=Math.hypot(endX-x,endY-y);
    routes.push([x,y,(endX-x)/len,(endY-y)/len,len,k*.146,k]);
  }
  // Neighbours talking by the market stalls and on the ATB forecourt.
  const chats=[[1813,544,1813.32,545.18,3,4],[1813.77,603.96,1813.77,605.24,1,2]];
  const coats=[0xb45537,0x314764,0x47807a,0xc69552,0x7d4156,0x4a535e,0xd1b997];
  const hair=[0x422d25,0x352c2a,0x986848,0x715045,0x3a2720,0x807670,0xa77b53];
  const pants=[0x34445b,0x303139,0x475a73,0x3f4145,0x393340,0x62604e,0x354863];
  const mat=new T.MeshLambertMaterial(),limit=42;
  function pool(geometry,max){
    const batch=new T.InstancedMesh(geometry,mat,max*limit);
    batch.frustumCulled=false;batch.castShadow=true;batch.receiveShadow=true;
    batch.instanceMatrix.setUsage(T.DynamicDrawUsage);
    batch.setColorAt(0,new T.Color());batch.instanceColor.setUsage(T.DynamicDrawUsage);
    scene.add(batch);
    return batch;
  }
  const lathe=(profile,n)=>new T.LatheGeometry(profile.map(([x,y])=>new T.Vector2(x,y)),n);
  const ball=pool(new T.SphereGeometry(.5,9,7),24);
  const limb=pool(lathe([[0,-.5],[.39,-.47],[.445,-.37],[.5,.33],[.43,.46],[0,.5]],8),16);
  const coat=pool(lathe([[0,-.5],[.48,-.478],[.455,-.16],[.5,.23],[.465,.395],[.28,.49],[0,.5]],10),4);
  const batches=[ball,limb,coat],obj=new T.Object3D(),root=new T.Matrix4(),matrix=new T.Matrix4();
  const vec=new T.Vector3(),up=new T.Vector3(0,1,0),color=new T.Color();
  function emit(batch,c){
    obj.updateMatrix();
    batch.setMatrixAt(batch.count,matrix.multiplyMatrices(root,obj.matrix));
    batch.setColorAt(batch.count++,color.setHex(c));
  }
  // In a person's local coordinates, f measures forward along -Z.
  function part(batch,c,x,h,f,w,t,d,pitch=0){
    obj.position.set(x,h,-f);obj.scale.set(w,t,d);obj.rotation.set(pitch,0,0);
    emit(batch,c);
  }
  function link(c,x,h,f,X,H,F,w){
    vec.set(x-X,h-H,F-f);obj.scale.set(w,vec.length()+w*.42,w);
    obj.position.set((x+X)/2,(h+H)/2,-(f+F)/2);
    obj.quaternion.setFromUnitVectors(up,vec.normalize());emit(limb,c);
  }
  let count;
  function person(s,x,y,angle,i,seed,cycle,chat=false){
    const d2=(x-s.x)**2+(y-s.y)**2;
    if(d2>145**2||count>=limit)return;
    count++;
    const near=d2<48**2,size=.93+seed*.135;
    root.makeRotationY(-angle).scale(vec.setScalar(size)).setPosition(x,.065,-y);
    const jacket=coats[i],denim=pants[i],skin=i%3===1?0xc28b6c:0xe0ab83;
    const hood=i===0||i===2||i===6,bag=i===3||i===4||i===6;
    const long=i===4||i===6,cap=i===1||i===5;
    const talk=Math.sin(s.time*2+i*4),bob=chat?.005*talk:.014*Math.cos(4*Math.PI*(cycle-.26));
    const hip=.866+bob,head=1.59+bob,face=.041+(chat?.015*talk:0);
    part(coat,denim,0,hip,0,.353,.205,.23);
    part(coat,jacket,0,hip+(long?.233:.288),.015,.43,long?.748:.628,.303,-.052);
    part(limb,skin,0,hip+.582,.033,.122,.16,.127);
    part(ball,skin,0,head,face,.189,.255,.21);
    part(ball,hair[i],0,head+.049,face-.033,.211,.209,.211);
    if(hood)part(ball,jacket,0,hip+.529,-.1,.34,.201,.24);
    if(cap){
      part(ball,i===1?0x282c35:0x5d4739,0,head+.106,face-.005,.224,.139,.251);
      if(near)part(ball,0x272c33,0,head+.071,face+.109,.191,.024,.126);
    }else if(long)part(ball,hair[i],0,head-.024,face-.111,.174,.246,.123);
    if(near){
      part(ball,skin,0,head-.012,face+.098,.039,.056,.042);
      for(const side of [-1,1]){
        part(ball,0x44352d,.038*side,head+.014,face+.096,.015,.013,.01);
        part(ball,skin,.093*side,head,face-.012,.032,.061,.028);
      }
      link(0x494341,0,hip+.034,.155,0,hip+.537,.169,.011);
      part(limb,hood?0x333a48:long?0xb2785a:jacket,0,hip+.557,.036,.244,.112,.219);
      if(i===1||i===2){
        part(coat,0x283844,0,hip+.293,-.167,.318,.447,.188);
        part(coat,0x46545a,0,hip+.227,-.231,.24,.211,.095);
        for(const side of [-1,1])link(0x252e38,.149*side,hip+.511,.132,.137*side,hip+.189,.109,.031);
      }
    }
    for(const side of [-1,1]){
      // The stance foot stays planted. Its return arc drives a two-link knee.
      const p=(cycle+(side<0?.5:0))%1,q=Math.max(0,(p-.56)/.44);
      const f=chat?.066*side:q?-.378+.756*q*q*(3-2*q):.378-p*1.35;
      const ankle=.089+(chat?0:.147*Math.sin(Math.PI*q)),dy=hip-ankle;
      const dist=Math.hypot(dy,f),bone=chat?.393:.405;
      const bend=Math.sqrt(Math.max(0,bone**2-dist**2*.25))/dist;
      const knee=(hip+ankle)*.5+bend*f,kf=f*.5+bend*dy,lx=.099*side;
      link(denim,lx,hip,0,lx,knee,kf,.169);
      link(denim,lx,knee,kf,lx,ankle,f,.139);
      part(ball,0x322e2c,lx,ankle-.016,f+.047,.137,.129,.277);
      if(near)part(ball,i%2?0x22232a:0xbcb5a2,lx,ankle-.059,f+.049,.144,.051,.279);
      const carry=side===1&&bag,gesture=chat&&side===-1;
      const swing=-f*(carry?.24:.64);
      const elbow=hip+.245,ef=swing*.47-.047,hand=gesture?hip+.32+.105*talk:hip+.014+swing*swing*.82;
      const hf=gesture?.27-.037*talk:swing+.072;
      link(jacket,.174*side,hip+.49,.022,.23*side,elbow,ef,.15);
      link(jacket,.23*side,elbow,ef,.249*side,hand,hf,.126);
      part(ball,skin,.249*side,hand-.038,hf+.013,.089,.145,.102);
      if(carry){
        const cloth=i===3?0x778b7a:i===6?0x995643:0xc3ac84;
        part(coat,cloth,.295,hand-.312,hf,.158,.332,.31,.06+swing);
        if(near)for(const d of [-.082,.082])link(0x76533e,.25,hand-.056,hf,.287,hand-.177,hf+d,.019);
      }
    }
  }
  function occupied(s,x,y){
    if(s.block(x,y,.33))return true;
    function touches(car){
      const dx=x-car.x,dy=y-car.y;
      if(dx*dx+dy*dy>24)return false;
      const sn=Math.sin(car.yaw),cs=Math.cos(car.yaw);
      return Math.abs(dx*cs-dy*sn)<(car.width||1.8)*.5+.46&&Math.abs(dx*sn+dy*cs)<(car.length||4.2)*.5+.53;
    }
    return (s.vehicle&&touches(s.vehicle))||(s.cop&&touches(s.cop))||s.fleet?.some(touches);
  }
  // Rotate each nearby parked vehicle's footprint into the path frame.
  // Ease around its nearer side before reaching the bumper.
  function detour(x,y,u,v,vehicles){
    let offset=0;
    for(const car of vehicles){
      const dx=x-car.x,dy=y-car.y;
      if(dx*dx+dy*dy>50)continue;
      const sn=Math.sin(car.yaw),cs=Math.cos(car.yaw);
      const c=Math.abs(sn*u+cs*v),s=Math.abs(sn*v-cs*u);
      const side=dx*v-dy*u,gap=(c*car.width+s*car.length)*.5+.62-Math.abs(side);
      if(gap<=0)continue;
      const end=Math.abs(dx*u+dy*v)-(c*car.length+s*car.width)*.5-.6;
      const t=Math.max(0,Math.min(1,1-end/2.6));
      if(gap*t*t*(3-2*t)>Math.abs(offset))offset=(side<0?-1:1)*gap*t*t*(3-2*t);
    }
    return offset;
  }
  return s=>{
    count=0;
    const vehicles=(s.fleet??[]).filter(car=>(car.x-s.x)**2+(car.y-s.y)**2<153**2);
    if(s.vehicle)vehicles.push(s.vehicle);
    for(const batch of batches)batch.count=0;
    for(const [x,y,X,Y,a,b] of chats){
      if((x-s.x)**2+(y-s.y)**2>145**2||occupied(s,x,y)||occupied(s,X,Y))continue;
      const angle=Math.atan2(X-x,Y-y);
      person(s,x,y,angle,a,.29,0,true);person(s,X,Y,angle+Math.PI,b,.72,0,true);
    }
    for(const [x,y,u,v,len,phase,index] of routes){
      const lap=len-16,travel=phase*2*lap+s.time*(1.06+.07*index),along=travel%(2*lap);
      const a=8+(along>lap?2*lap-along:along);
      const px=x+u*a,py=y+v*a;
      if((px-s.x)**2+(py-s.y)**2>145**2||count>=limit)continue;
      const side=detour(px,py,u,v,vehicles);
      const X=px+v*side,Y=py-u*side;
      if(occupied(s,X,Y))continue;
      const ahead=side?detour(px+u*.18,py+v*.18,u,v,vehicles):0;
      const ang=Math.atan2(u,v)+(along>lap?Math.PI:0)+Math.atan((ahead-side)/.18);
      person(s,X,Y,ang,index,phase,travel/1.35);
    }
    for(const batch of batches){
      batch.instanceMatrix.needsUpdate=true;batch.instanceColor.needsUpdate=true;
    }
  };
}
