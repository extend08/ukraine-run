import * as T from 'three';

const TAU = Math.PI * 2;
const TILE = 256;
const CELL = 96;
// The dust layer in src/garages.py sits above the ordinary road surface.
const laneAngle=Math.atan2(101.91,361.60),csLane=Math.cos(laneAngle),snLane=Math.sin(laneAngle);
const lanePoint=(u,v)=>[1746.88+u*csLane-v*snLane,564.87+u*snLane+v*csLane];
const laneSurface=.096;

// Original graphics: one small atlas for folded print, packaging, glass,
// weeds, pavement wear and contact shade. No external images or requests.
function streetAtlas(random) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = TILE * 4;
  const c = canvas.getContext('2d');
  const rect = (color,x,y,w,h) => { c.fillStyle=color; c.fillRect(x,y,w,h); };
  const text = (s,color,x,y,size) => {
    c.fillStyle=color;c.font='bold '+size+'px Arial, sans-serif';c.fillText(s,x,y);
  };
  function tile(i,draw) {
    c.save();c.translate((i%4)*TILE,Math.floor(i/4)*TILE);
    c.beginPath();c.rect(0,0,TILE,TILE);c.clip();draw();c.restore();
  }
  function speckle(n,color,size) {
    c.fillStyle=color;
    for(let j=0;j<n;j++) c.fillRect(256*random(),256*random(),size*random(),size*random());
  }
  function disc(x,y,r,dark,soft) {
    const g=c.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,dark);g.addColorStop(.51,soft);g.addColorStop(1,'rgba(26,20,14,0)');
    rect(g,x-r,y-r,r*2,r*2);
  }
  function stroke(a,b,x,y,col,width) {
    c.strokeStyle=col;c.lineWidth=width;
    c.beginPath();c.moveTo(a,b);c.lineTo(x,y);c.stroke();
  }
  tile(0,()=>rect('#fff',0,0,256,256));
  tile(1,()=>{
    rect('#ded8bf',0,0,256,256);
    rect('#2b4b58',10,9,236,32);text('ВІСТІ МІСТА','#faf5df',19,36,30);
    rect('#ae4334',11,45,234,3);text('Новини району','#343736',12,65,18);
    rect('#839796',11,72,112,69);
    for(let x=11;x<107;x+=19) {
      const y=79+random()*24;
      rect('#556159',x,y,17,141-y);
      for(let j=y+2;j<138;j+=6)rect('#bec4ac',x+2,j,12,3);
    }
    for(let x=12;x<234;x+=60)for(let y=x<130?149:72;y<243;y+=4)
      rect('#3d3933ac',x,y,35+18*random(),1.6);
    stroke(130,0,124,256,'#6d65572f',4);speckle(4000,'#67574134',2.3);
  });
  for(const [id,color,word] of [[2,'#e3aa28','ХРУМ'],[3,'#247997','ВОДА'],
                                [4,'#b2452a','КВАС'],[12,'#633d83','СМАК']]) {
    tile(id,()=>{
      rect(color,0,0,256,256);
      for(let j=0;j<8;j++) stroke(0,183+j*5,256,101+j*5,'#fff6b7a6',3);
      rect('#fff9de',0,58,256,76);text(word,color,22,117,62);
      for(let x=6;x<256;x+=5) {
        rect('#542a224f',x,0,2,15);rect('#fffcee97',x,235,2,21);
      }
      rect('#fffde7',170,174,64,41);
      for(let x=174;x<228;x+=3)rect('#272a2c',x,179,1+random(),31);
      speckle(1100,'#45230e3f',4);
    });
  }
  tile(5,()=>{
    for(let i=0;i<13;i++) {
      c.save();c.translate(30+random()*196,18+random()*215);c.rotate(random()*TAU);
      rect('#37281c68',1,-2,21,6);rect('#b67832',0,-3,11,5);
      rect('#e1d7bb',11,-3,7,5);rect('#484038',18,-3,3,5);c.restore();
    }
  });
  tile(6,()=>{
    rect('#9dbec054',0,0,256,256);
    for(let i=0;i<8;i++) {
      rect('#f4ffffb2',i*32+4,0,3,256);rect('#18506651',i*32+12,0,4,256);
    }
    rect('#faffff71',0,214,256,9);
  });
  tile(7,()=>{
    rect('#e7e6da',0,0,256,256);text('ЧЕК','#454943',49,34,31);
    for(let y=52;y<194;y+=13) {
      rect('#68655f',14,y,61+61*random(),5);rect('#68655f',164,y,67,6);
    }
    for(let x=23;x<229;x+=7)rect('#3d3c39',x,206,2+random()*3,38);
  });
  tile(8,()=>disc(128,128,126,'#0c0b09f0','#130f0b98'));
  tile(9,()=>{
    for(let i=0;i<60;i++) {
      const a=random()*TAU,d=random()*91;
      disc(128+d*Math.cos(a),128+d*Math.sin(a),11+random()*28,'#2c221539','#29251a19');
    }
    for(let i=0;i<710;i++) {
      const a=random()*TAU,d=random()*120;
      rect(i%3?'#201d177b':'#a8977a66',128+d*Math.cos(a),128+d*Math.sin(a),random()*4,random()*7);
    }
  });
  tile(10,()=>{
    let y=119;
    for(let x=5;x<243;x+=8) {
      const v=y+(random()-.5)*23;
      stroke(x,y+2,x+8,v+2,'#c1ae8459',6);stroke(x,y,x+8,v,'#201c17c8',2+random()*4);
      if(random()<.19) {
        let dx=x,dy=y;
        const sign=random()<.5?1:-1;
        for(let j=0;j<5;j++) {
          const nx=dx+random()*15,ny=dy+sign*random()*23;
          stroke(dx,dy,nx,ny,'#201c17a9',2.5-j*.35);dx=nx;dy=ny;
        }
      }
      y=v;
    }
  });
  tile(11,()=>{
    for(let i=0;i<84;i++) {
      const x=12+232*random(),y=128+(random()+random()-1)*109;
      c.save();c.translate(x,y);c.rotate(random()*TAU);
      const size=1+6*random();
      for(const offset of [1.5,0]) {
        c.fillStyle=offset?'#29241699':['#b37929','#8d6432','#514633','#d49c40','#9a8b3c'][i%5];
        c.beginPath();c.ellipse(0,offset,size*.67,size*1.8,.67,0,TAU);c.fill();
      }
      c.restore();
    }
  });
  // Side views of wild grasses and self-seeded plants. Each blade bends and
  // catches a little sun, even where the plant sits against a shadowed wall.
  for(const id of [13,14,15]) tile(id,()=>{
    for(let i=0;i<(id===15?29:58);i++) {
      const x=128+(random()-.5)*138,y=252;
      const bx=(random()-.5)*125, h=(57+random()*181)*(1-Math.abs(bx)*.006);
      const len=(id===15?10:1.5)+random()*5;
      const tint=id===13?'#b69037':id===14?'#8f9c42':'#8da952';
      const g=c.createLinearGradient(x,y,x+bx,y-h);
      g.addColorStop(0,'#433521');g.addColorStop(.46,id===13?'#997532':'#576e29');
      g.addColorStop(1,tint);
      c.beginPath();c.moveTo(x-len*.35,y);
      c.quadraticCurveTo(x+bx*.2-len,y-h*.87,x+bx,y-h);
      c.quadraticCurveTo(x+bx*.2+len,y-h*.87,x+len*.35,y);
      c.fillStyle=g;c.fill();
      if(id===15)stroke(x,y,x+bx,y-h,'#e7de8951',1.2);
      if(id===13&&i%4===0)stroke(x+bx,y-h,x+bx*1.09,y-h-13,'#ead397',3);
    }
  });
  const atlas=new T.CanvasTexture(canvas);
  atlas.anisotropy=4;atlas.colorSpace=T.SRGBColorSpace;
  return atlas;
}

// Roads have separate asphalt, kerb and footway heights. Reuse the game map
// segments to seat small props without raycasting against the entire city.
function pavement(world) {
  const grid=new Map(), segments=[];
  const key=(x,y)=>Math.floor(x/32)+256*Math.floor(y/32);
  for(const r of world.roads) {
    if(r.kind==='tram')continue;
    for(let j=1;j<r.pts.length;j++) {
      const [x,y]=r.pts[j-1],[a,b]=r.pts[j];
      const d=Math.hypot(a-x,b-y);
      if(d<.01)continue;
      const road={x,y,dx:(a-x)/d,dy:(b-y)/d,d,w:r.width/2};
      segments.push(road);
      for(let i=Math.floor((Math.min(x,a)-11)/32);i<=Math.floor((Math.max(x,a)+11)/32);i++)
        for(let k=Math.floor((Math.min(y,b)-11)/32);k<=Math.floor((Math.max(y,b)+11)/32);k++) {
          const index=i+k*256;
          if(!grid.has(index))grid.set(index,[]);
          grid.get(index).push(road);
        }
    }
  }
  const squares=[[1829,562,49,64,.282],[537,1860,130,44,.28],
                 [385,1883,64,123,.28],[597,842,33,41,.28],[1938,549,99,108,.28]];
  function height(x,y) {
    if(x<1750&&x>1380&&y>447&&y<567){
      const dx=x-1746.88,dy=y-564.87,u=csLane*dx+snLane*dy,v=csLane*dy-snLane*dx;
      if(u>=-375&&u<=1.25&&v>=-8.01&&v<=.93)return laneSurface;
    }
    let edge=Infinity, ground=0;
    for(const r of grid.get(key(x,y))??[]) {
      const u=x-r.x,v=y-r.y,t=Math.max(0,Math.min(r.d,r.dx*u+r.dy*v));
      const dist=Math.hypot(u-t*r.dx,v-t*r.dy)-r.w;
      if(r.w>=2.5) {
        edge=Math.min(edge,dist);
        if(dist<(r.w>=4?2.15:.55))ground=Math.max(ground,.035);
      } else if(dist<0)ground=.05;
    }
    if(edge<0)return .085;
    if(edge<.185)return .179;
    for(const [a,b,w,d,t] of squares) {
      if(Math.abs(x-a)>w+d||Math.abs(y-b)>w+d)continue;
      const cs=Math.cos(t),sn=Math.sin(t);
      if(Math.abs((x-a)*cs+(y-b)*sn)<w/2&&Math.abs((y-b)*cs-(x-a)*sn)<d/2)return .05;
    }
    return ground;
  }
  return {segments,height};
}

export function addLitter(scene,world) {
  let seed=23101992;
  function random() {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    return seed/4294967296;
  }
  const pick=a=>a[Math.floor(random()*a.length)];
  const map=streetAtlas(random);
  const solid=new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide,alphaTest:.45});
  const haze=new T.MeshBasicMaterial({map,vertexColors:true,transparent:true,depthWrite:false,
                                     side:T.DoubleSide,forceSinglePass:true});
  const {segments,height}=pavement(world);
  const cells=new Map(), tint=new T.Color();
  // Batches store XYZ, UV and RGB interleaved. Far cells disappear in a
  // single LOD change, with no per-piece updates or per-object draws.
  function local(x,y,a=0,h=height(x,y)) {
    const cx=(Math.floor(x/CELL)+.5)*CELL,cy=(Math.floor(y/CELL)+.5)*CELL;
    const k=cx+cy*4096;
    if(!cells.has(k))cells.set(k,{cx,cy,parts:[],decals:[]});
    const cell=cells.get(k),sn=Math.sin(a),cs=Math.cos(a);
    return function face(id,points,color=0xffffff,soft=false) {
      const buffer=soft?cell.decals:cell.parts;
      tint.setHex(color);
      const start=(id%4)*TILE,top=Math.floor(id/4)*TILE;
      function corner(i) {
        const [u,v,z,s=i===1||i===2?1:0,t=i<2?0:1]=points[i];
        buffer.push(x-cx+cs*u-sn*v,h+z,cy-y-sn*u-cs*v,
                    (start+5+s*246)/1024,1-(top+251-t*246)/1024,tint.r,tint.g,tint.b);
      }
      for(let i=2;i<points.length;i++) {corner(0);corner(i-1);corner(i);}
    };
  }
  function flat(face,id,w,d,z=.004) {
    const a=w/2,b=d/2;
    face(id,[[-a,-b,z],[a,-b,z],[a,b,z],[-a,b,z]],0xffffff,true);
  }
  function weed(x,y,size=.26) {
    const ground=height(x,y);
    if(ground>=.05&&ground!==laneSurface)return;
    flat(local(x,y,0,ground),8,size*.88,size*.68,.003);
    const id=pick([13,14,14,15]),angle=random()*TAU;
    for(let i=0;i<3;i++) {
      const face=local(x,y,angle+i*Math.PI/3,ground);
      const width=size*(.48+random()*.37),top=size*(.74+.41*random());
      face(id,[[-width,0,-.008],[width,0,-.008],[width,.06,top],[-width,.05,top]],
           pick([0xffe2b2,0xffffff,0xe2e7d5]));
    }
  }
  function paper(x,y,id) {
    const a=random()*TAU,face=local(x,y,a);
    const w=(id===1 ? .4 : id===7 ? .079 : .166)*(.85+random()*.37);
    const d=w*(id===1 ? .77 : id===7 ? 2.22 : .67);
    const columns=id===1?4:3,rows=3,grid=[];
    flat(face,8,w*1.68,d*1.67);
    for(let j=0;j<=rows;j++) {
      const strip=[];
      for(let i=0;i<=columns;i++) {
        const u=i/columns,v=j/rows;
        const fold=(i===columns&&j===0) ? Math.min(w,d)*(.13+.10*Math.cos(a)) : 0;
        const z=.006+(.008+.024*random())*(id===1 ? 1 : .64)+fold;
        strip.push([w*(u-.5)+w*(random()-.5)*.093-fold*.6,
                    d*(v-.5)+d*(random()-.5)*.096+fold*.36,z,u,v]);
        if(i>0&&j>0)face(id,[grid[j-1][i-1],grid[j-1][i],strip[i],strip[i-1]]);
      }
      grid.push(strip);
    }
  }
  function drink(x,y,plastic) {
    const face=local(x,y,random()*TAU);
    const r=plastic ? .044 : .034,base=r+.004;
    const rings=plastic?
      [[-.146,.037,0],[-.133,r,6],[-.046,r,6],[.026,r,3],[.082,.043,6],
       [.116,.017,6],[.128,.017,6],[.145,.018,0]]:
      [[-.063,.029,0],[-.055,r,0],[-.013,.028,4],[.054,r,4],[.063,.03,0]];
    const cap=plastic?pick([0x235381,0x147b7b,0x97c7ce]):0xc6c2b9;
    flat(face,8,plastic ? .425 : .215,r*3.89);
    let prev;
    for(let j=0;j<rings.length;j++) {
      const [u,rad,id]=rings[j],ring=[];
      for(let i=0;i<=8;i++) {
        const a=i*Math.PI/4;
        const radius=rad*(j===2 ? .79+.2*Math.cos(3*a) : 1);
        ring.push([u,radius*Math.cos(a),base+radius*Math.sin(a)]);
        if(i&&prev) {
          const p=i/8,q=p-.125;
          const v0=(!plastic&&j===3) ? .5 : 0,v1=(!plastic&&j===2) ? .5 : 1;
          face(id,[[...prev[i-1],q,v0],[...prev[i],p,v0],[...ring[i],p,v1],[...ring[i-1],q,v1]],
               id?0xffffff:plastic?cap:0xbebbb2,id===6);
        }
      }
      if(!j)face(0,ring.slice(0,-1).reverse(),plastic?0x8db0b4:0x989ba0,plastic);
      prev=ring;
    }
    face(0,prev.slice(0,-1),cap);
  }
  function scrap(x,y,kind) {
    const ground=height(x,y);
    if(ground===.179)return;
    if(kind==='bottle'||kind==='can')drink(x,y,kind==='bottle');
    else if(kind==='butts')flat(local(x,y,random()*TAU),5,.45,.47,.006);
    else paper(x,y,kind==='news'?1:kind==='till'?7:pick([2,12]));
  }
  function scatter(x,y,theta,size=1) {
    const face=local(x,y,theta);
    flat(face,9,1.77*size,.66*size);
    flat(face,11,1.58*size,.46*size,.006);
  }
  // A spare row of leaves settles on the asphalt side of the raised kerb.
  function gutter(x,y,a) {
    if(height(x,y)!==.085)return;
    scatter(x,y,a,.65+.66*random());
    if(random()<.58)flat(local(x,y,a+random()*.72-.36),10,.85+.74*random(),.6,.005);
    if(random()<.33)scrap(x,y,pick(['till','wrapper','butts','can','wrapper']));
  }
  for(const {x,y,dx,dy,w,d} of segments) {
    if(w<2.5||d<9)continue;
    for(let t=4+random()*26;t<d-3;t+=27+random()*48) {
      const side=random()<.5?-1:1, a=Math.atan2(dy,dx);
      const X=x+t*dx,Y=y+t*dy,offset=w-.21-random()*.14;
      gutter(X+dy*side*offset,Y-dx*side*offset,a);
      if(random()<.41) {
        const e=w+(w>=4?2.24:.62);
        weed(X+dy*side*e,Y-dx*side*e,.16+random()*.27);
      }
    }
  }
  // Seed weeds along outward-facing wall normals. Skip tiny sheds.
  for(const poly of world.buildings) {
    if(random()>.51)continue;
    let longest=0,edge;
    for(let j=1;j<poly.length;j++) {
      const [x,y]=poly[j-1],dx=poly[j][0]-x,dy=poly[j][1]-y,d=Math.hypot(dx,dy);
      if(d>longest) {longest=d;edge=[x,y,dx/d,dy/d];}
    }
    if(longest<8)continue;
    const [x,y,dx,dy]=edge,t=1+random()*(longest-3);
    for(let i=0;i<3;i++) {
      const k=t+random()*1.52;
      weed(x+dx*k+dy*.19,y+dy*k-dx*.19,.14+.37*random());
    }
  }
  // Local concentrations around benches, market kiosks, yards and bus shelters.
  const spots=[
    [1853.94,320.65],[1851,332],[1844.4,355.3],[1845.6,350.1],[1812.4,465],
    [1856.4,683.8],[1897.7,546.3],[1876.6,567],[1915.6,622],[1909,619.9],
    [1438.6,359.8],[1435,359.7],[1889.7,315.1],[1888.4,319.9],
    [1804,538.65],[1809.5,542.62],[1812.2,539.6],[1813,546],[1813,558],
    [1793,517],[626,886],[1422,365],[399,1815],[621,849],[478,1822],
    [451.3,1875.7],[744,1033],[648,1339],[1846,695],[1791,594.1],[1794,598.9],[1807,590.2],[1814,604.2],[1817,598.7],[1827,598],[1781,585],[1780,592.3],[1809.4,592]
  ];
  for(const [x,y] of spots) {
    const angle=random()*TAU;
    scatter(x,y,angle);
    for(let i=0;i<4;i++) {
      const t=random()*2.73-1.36;
      scrap(x+t*Math.cos(angle),y+t*Math.sin(angle)+(random()-.5)*.74,
            pick(['till','wrapper','can','till','news','bottle','butts']));
    }
    for(let i=0;i<5;i++)weed(x+random()-.5,y+random()-.5,.165+random()*.26);
  }
  // Dunaiska 45. Use the actual bend in the street so the larger folds
  // land on the asphalt, not on top of the kerbstone.
  for(const [x,y,a] of [[1847.64,315.82,1.88],[1846.45,319.52,1.88],
                         [1844.81,324.36,1.858],[1843.34,329.4,1.858]]) {
    scatter(x,y,a);
    flat(local(x-.19,y,a-.04),10,1.27,.77,.006);
  }
  for(const [x,y,type] of [
    [1847.64,315.92,'till'],[1847.86,315.21,'bottle'],[1847.69,315.65,'butts'],
    [1846.42,319.15,'news'],[1846.36,319.64,'wrapper'],[1845.14,323.45,'can'],
    [1843.44,328.65,'till'],[1854.13,319.65,'can'],[1805.46,538.14,'news'],
    [1803.75,537.3,'wrapper'],[1888.42,316.1,'bottle'],[1911.7,619.3,'news'],
    [1803.06,540.1,'news'],[1803.33,540.55,'can'],[1806.19,534.86,'bottle'],
    [1890.72,565.05,'wrapper'],[1890.07,564.58,'till'],[1430.17,341.12,'bottle']
  ])scrap(x,y,type);
  for(const t of [1.8,2.2,3.8,9.2,10.4,15.3,18.9]) {
    for(let j=0;j<5;j++) {
      const u=t+random()*.76;
      weed(1850.34-.294*u+random()*.64,315.75+u,.084+random()*.23);
    }
  }
  // Dust, seeds and leaves accumulate at the foot of long perimeter walls.
  for(const [x,y,dx,dy,length] of [[1861,626.8,.959,.283,154],[1878,311,-.283,.959,22],
              [1899.3,283.2,-.281,.959,65],[1890.77,565,-.03,.99,9],[1816,535.4,-.282,.96,7]]) {
    for(let k=.8;k<length-1;k+=1.1+random()*2.7) {
      const a=x+dx*k,b=y+dy*k;
      scatter(a,b,Math.atan2(dy,dx),.66+.41*random());
      for(let n=0;n<4;n++) {
        const s=random()*.53,off=random()*.29;
        weed(a+dx*s-dy*off,b+dy*s+dx*off,.17+.39*random());
      }
    }
  }
  // Broken edges by the garage doors, oil stains at the thresholds and
  // occasional cracks running across the unmarked lane.
  for(let bay=1;bay<103;bay++){
    const u=-375.69*bay/103;
    const [x,y]=lanePoint(u,-.16-random()*.19);
    flat(local(x,y,laneAngle),9,1.2+random()*2.4,.5+random()*.65);
    if(random()>.25){
      for(let i=0;i<5;i++)weed(...lanePoint(u+random()*.51-.25,-.16-random()*.25),.12+random()*.37);
    }
    if(random()<.24)scrap(...lanePoint(u-.16,-.45-random()*.53),pick(['can','butts','till','wrapper','bottle']));
    if(random()<.42)flat(local(...lanePoint(u-1.7,-1-random()),laneAngle+random()),9,1.15+random(),.75);
    if(random()<.58)flat(local(...lanePoint(u,-2-random()*4),random()*Math.PI),10,1+random()*2.7,.62+random());
    const [a,b]=lanePoint(u,-7.71+random()*.22);
    flat(local(a,b,laneAngle),9,3.9,.38+random()*.76);
    if(random()<.48)flat(local(a,b,laneAngle),11,1.8,.43);
  }
  // Worn edges of the stair paths and small objects caught along the
  // sheltered side of each flower bed. The two rows face opposite directions.
  for(const [angle,entrances] of [
    [.287,[[1871.36,641.28],[1895.61,648.43],[1920.56,655.8],[1945.21,663.07],[1969.72,670.31],[1995.35,677.87]]],
    [Math.PI+.293,[[1897.95,384.69],[1919.87,391.31],[1941.68,397.88],[1965.51,405.07],[1988.17,411.91],[2009.49,418.35]]]
  ])for(const [x,y] of entrances){
    const sn=Math.sin(angle),cs=Math.cos(angle);
    const at=(u,v)=>[x+cs*u-sn*v,y+sn*u+cs*v];
    for(const side of [-1,1]){
      for(let i=0;i<18;i++)weed(...at(side*(1.59+random()*.84),2.56+random()*2.94),.12+random()*.21);
      scatter(...at(side*1.18,4.18),angle+Math.PI/2,.72);
      scrap(...at(side*1.31,3.91+random()),pick(['till','wrapper','butts','can']));
    }
    for(let i=0;i<4;i++)flat(local(...at(random()*2-1,2.91+random()*2.45),angle+random()),10,.67+random()*.84,.75,.007);
  }
  const group=new T.Group();group.name='Дрібні деталі дворів та узбіч';
  for(const {cx,cy,parts,decals} of cells.values()) {
    const lod=new T.LOD(),near=new T.Group();
    lod.position.set(cx,0,-cy);
    for(const [values,material] of [[parts,solid],[decals,haze]]) {
      if(!values.length)continue;
      const geo=new T.BufferGeometry(), buf=new T.InterleavedBuffer(new Float32Array(values),8);
      for(const [key,size,offset] of [['position',3,0],['uv',2,3],['color',3,5]])
        geo.setAttribute(key,new T.InterleavedBufferAttribute(buf,size,offset));
      if(material===solid)geo.computeVertexNormals();
      const mesh=new T.Mesh(geo,material);
      mesh.receiveShadow=material===solid;
      near.add(mesh);
    }
    lod.addLevel(near,0);
    lod.addLevel(new T.Object3D(),141,.075);
    group.add(lod);
  }
  scene.add(group);
  return group;
}
