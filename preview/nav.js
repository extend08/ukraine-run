const el=id=>document.getElementById(id);
const tau=2*Math.PI;
const sq=(x,y)=>Math.hypot(x,y);

function baseMap(world){
  const canvas=document.createElement('canvas');canvas.width=canvas.height=3584;
  const c=canvas.getContext('2d');c.fillStyle='#223740';c.fillRect(0,0,3584,3584);
  c.scale(1.6,-1.6);c.translate(0,-world.span);
  const line=pts=>{c.beginPath();pts.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y))};
  c.strokeStyle='#2b444c';c.lineWidth=.7;
  for(let i=0;i<2240;i+=140){line([[i,0],[i,2240]]);c.stroke();line([[0,i],[2240,i]]);c.stroke()}
  c.fillStyle='#2c7384';for(const poly of world.water){line(poly);c.fill()}
  c.fillStyle='#42545e';for(const poly of world.buildings){line(poly);c.fill()}
  c.fillStyle='#507e62';line(world.stadium);c.fill();
  c.lineCap=c.lineJoin='round';
  for(let k=0;k<3;k++){
    for(const r of world.roads){
      if((r.kind==='tram'?2:r.width>=5?1:0)!==k)continue;
      c.lineWidth=k===2?1.6:k===1?r.width*1.4:1.5;
      c.strokeStyle=k===2?'#37c6ce':r.width>8?'#bec9cb':r.width>=5?'#81949b':'#536770';
      line(r.pts);c.stroke()
    }
  }
  return canvas;
}
export function makeNav(world,s,actors){
  const base=baseMap(world),places=world.places;
  const list=el('places');
  // Relax dense clusters of landmarks around school 19 and at the market.
  // A pin stays linked to its actual dot by a short leader line.
  const centers=places.map(([x,y])=>[x*.6,(world.span-y)*.6]);
  const spots=centers.map(a=>a.slice());
  for(let pass=0;pass<280;pass++){
    spots.forEach((a,i)=>{
      for(let j=0;j<i;j++){
        const b=spots[j],x=a[0]-b[0],y=a[1]-b[1],d=Math.hypot(x,y)||.01;
        if(d<45){
          const scale=(45-d)*.51/d;
          a[0]+=x*scale;a[1]+=y*scale;b[0]-=x*scale;b[1]-=y*scale;
        }
      }
    });
  }
  const labels=spots.map(([x,y],i)=>[x-centers[i][0],y-centers[i][1]]);
  places.forEach((p,i)=>{
    const b=document.createElement('button');b.innerHTML='<span>'+String(i+1).padStart(2,'0')+'</span>'+p[3];list.appendChild(b);
    b.onclick=()=>select(i);
  });
  function select(i){
    s.selected=i;
    [...list.children].forEach((b,n)=>b.classList.toggle('active',n===i));
    list.children[i].scrollIntoView({block:'nearest'});
    draw(true)
  }
  function nearest(e){
    const b=el('map').getBoundingClientRect(),size=Math.min(b.width,b.height);
    const x=((e.clientX-b.x-b.width/2)/size+.5)*world.span;
    const y=(.5-(e.clientY-b.y-b.height/2)/size)*world.span;
    const d=places.map((p,i)=>sq(x-p[0]-labels[i][0]*world.span/1344,y-p[1]+labels[i][1]*world.span/1344));
    return d.indexOf(Math.min(...d));
  }
  el('map').onclick=e=>select(nearest(e));
  function draw(full=false){
    const cv=el(full?'map':'mini'),c=cv.getContext('2d'),N=cv.width;
    const scale=full?N/world.span:N/(222+Math.abs(s.speed)*4);
    const x=full?1120:s.x, y=full?1120:s.y;
    const a=full?0:(s.camera?.eye??s.eye),si=Math.sin(a),co=Math.cos(a);
    function xy(px,py){
      const u=px-x,v=py-y;
      return [N/2+(u*co-v*si)*scale,N/2-(u*si+v*co)*scale]
    }
    c.fillStyle='#1d2a35';c.fillRect(0,0,N,N);c.save();c.translate(N/2,N/2);c.rotate(-a);c.scale(scale,scale);
    c.drawImage(base,-x,y-2240,2240,2240);
    c.restore();
    const path=full&&s.tour<0?s.gps.route(s.x,s.y,...places[s.selected]):s.path;
    if(path.length>1){
      c.beginPath();c.lineJoin=c.lineCap='round';
      path.forEach((p,i)=>i?c.lineTo(...xy(...p)):c.moveTo(...xy(...p)));
      c.strokeStyle='#473930';c.lineWidth=full?12:14;c.stroke();
      c.strokeStyle='#ffb525';c.lineWidth=full?7:9;c.stroke();
    }
    function dot(x,y,r,color,txt,ink='#13212f'){
      c.fillStyle=color;c.strokeStyle='#172c3b';c.lineWidth=3;c.beginPath();c.arc(x,y,r,0,tau);c.fill();c.stroke();
      if(txt){c.fillStyle=ink;c.textAlign='center';c.font='bold '+Math.round(r*1.12)+'px Arial';c.fillText(txt,x,y+r*.39)}
    }
    if(full){
      for(const [txt,xx,yy] of [['СОЦМІСТО',486,2058],['БАМ',1855,873]]){
        c.font='900 31px Segoe UI';c.textAlign='center';c.fillStyle='#121d25';c.fillText(txt,...xy(xx+2,yy-4));
        c.fillStyle='#f4fcff';c.fillText(txt,...xy(xx,yy))
      }
      c.fillStyle='#8bdde3';c.font='600 20px Segoe UI';c.fillText('ТРАМВАЙ №2',...xy(995,607));
    }
    actors.forEach((actor,i)=>{
      const p=actor.model.position;
      dot(...xy(p.x,-p.z),full?13:12,i<2?'#f0d59c':'#68d7db',['А','Б','2','2'][i]);
    });
    if(s.cop)dot(...xy(s.cop.x,s.cop.y),12,'#fe6b50','!');
    if(!full)for(const car of s.fleet??[])if(car!==s.car)dot(...xy(car.x,car.y),8,"#8dedbf","");
    if(!s.ride||s.car)dot(...xy(s.vehicle.x,s.vehicle.y),13,'#efefef','F');
    function pin(p,i,focus){
      let [u,v]=xy(...p);
      if(full){
        const [dx,dy]=labels[i];c.strokeStyle='#eee9';c.lineWidth=2;c.beginPath();c.moveTo(u,v);c.lineTo(u+dx,v+dy);c.stroke();
        dot(u+dx,v+dy,focus?23:18,focus?'#ffb736':'#e8eaee',String(i+1));
      }else if(focus){
        const r=sq(u-N/2,v-N/2);
        if(r>N/2-23){u=N/2+(u-N/2)*(N/2-23)/r;v=N/2+(v-N/2)*(N/2-23)/r}
        dot(u,v,14,'#ffbd38','');
      }else dot(u,v,7,'#fff6e3','');
    }
    const chosen=full?s.selected:places.indexOf(s.goal);
    places.forEach((p,i)=>{if(i!==chosen)pin(p,i,false)});
    if(chosen>=0)pin(places[chosen],chosen,true);
    if(s.tour>=0&&s.goal){
      if(full)dot(...xy(...s.goal),13,'#ffbb33','');
      else pin(s.goal,0,true);
    }
    c.save();c.translate(...xy(s.x,s.y));c.rotate(s.yaw-a);
    c.beginPath();c.moveTo(0,-24);c.lineTo(17,19);c.lineTo(0,10);c.lineTo(-17,19);c.closePath();
    c.fillStyle='#36c7f5';c.strokeStyle='#fff';c.lineWidth=4;c.fill();c.stroke();c.restore();
    if(!full)dot(N/2-192*si,N/2-192*co,16,'#152936','N','#fff');
  }
  return {draw,select};
}
