import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// Local coordinates in metres. One merged body and one merged set of route
// boards per vehicle, so adding another line does not add a draw per window.
const fleet = new Map();

// The buses and trams share one atlas layout. Everything, including the
// glimpses into the cabin through the tinted glass, is drawn at startup.
export function transitDetails(group, line, number) {
  const tram = line === '2';
  const c = document.createElement('canvas');
  c.width = c.height = 1024;
  const ctx = c.getContext('2d'), faces = [], tiles = {};
  let seed = Number(number) || 37;
  const rand = () => ((seed = (Math.imul(seed,1664525)+1013904223) >>> 0) / 4294967296);
  function tile(name,x,y,w,h,draw) {
    tiles[name] = [x,y,w,h];
    ctx.save();ctx.translate(x,y);ctx.beginPath();ctx.rect(0,0,w,h);ctx.clip();
    draw(w,h);ctx.restore();
  }
  function rect(color,x,y,w,h) {
    ctx.fillStyle=color;ctx.fillRect(x,y,w,h);
  }
  function label(text,size,color,x,y,w) {
    ctx.textBaseline='middle';ctx.textAlign='center';
    ctx.font='900 '+size+'px Arial, sans-serif';
    ctx.fillStyle=color;ctx.fillText(text,x,y,w);
  }
  function silhouette(x,y,s,jacket) {
    ctx.save();ctx.translate(x,y);ctx.scale(s,s);
    ctx.fillStyle=jacket;
    ctx.beginPath();ctx.ellipse(0,55,40,34,0,0,6.29);ctx.fill();
    rect('#664b3f',-9,9,18,24);
    ctx.fillStyle='#976c50';
    ctx.beginPath();ctx.ellipse(0,0,19,25,-.18,0,6.29);ctx.fill();
    ctx.fillStyle='#262526';
    ctx.beginPath();ctx.ellipse(0,-10,21,19,.14,Math.PI*.9,Math.PI*2.08);ctx.fill();
    ctx.restore();
  }
  function pane(w,h,i) {
    const glass=ctx.createLinearGradient(0,0,0,h);
    glass.addColorStop(0,'#496375');glass.addColorStop(.48,'#21333b');glass.addColorStop(1,'#13202a');
    rect(glass,0,0,w,h);
    for(let x=10;x<w;x+=100) {
      rect('#435452',x,56,89,128);rect('#1f3238',x,142,89,46);
      rect('#102026',x-1,97,90,5);
    }
    rect('#987e46',0,50,w,3);rect('#877e59',w*.2,46,4,h);
    for(let x=31;x<w;x+=87) {
      rect('#252c2d',x,52,3,17);ctx.strokeStyle='#b5b5a3';ctx.lineWidth=2;
      ctx.beginPath();ctx.arc(x+1,76,7,0,Math.PI*2);ctx.stroke();
    }
    for(let x=20;x<w;x+=91) rect('#22323b',x,164,76,96);
    if(i===4) {
      silhouette(369,146,1.47,'#232734');
      rect('#192a31',338,153,25,4);rect('#192a31',365,153,24,4);
      rect('#14212a',0,206,w,66);
      if(number===2022) {
        for(const x of [0,467]) for(let k=0;k<7;k++)
          rect(k%2?'#9c625e':'#bd8170',x+k*7,0,8,196+Math.cos(k)*9);
      }
    } else if(i!==3) {
      silhouette(70+34*i,137+i*17,.92,['#2a2329','#78462b','#33595a'][i]);
      if(i===0) silhouette(185,165,.89,'#252d35');
    }
    const sky=ctx.createLinearGradient(0,0,w*.17,h);
    sky.addColorStop(0,'#c6e4efbb');sky.addColorStop(.47,'#6d8f9a5d');sky.addColorStop(1,'#4465794a');
    rect(sky,0,0,w,h);
    for(let n=0;n<196;n++) {
      ctx.fillStyle='rgba(30,60,46,.087)';ctx.beginPath();
      ctx.arc(rand()*w,rand()*48+9,rand()*14+3,0,6.29);ctx.fill();
    }
    ctx.fillStyle='#afc6ca27';
    ctx.beginPath();ctx.moveTo(w*.48,0);ctx.lineTo(w*.84,0);
    ctx.lineTo(w*.36,h);ctx.lineTo(w*.22,h);ctx.fill();
    for(let j=0;j<40;j++) rect('#daedeb15',rand()*w,rand()*h,1,rand()*35);
  }
  for(let i=0;i<4;i++) tile('glass'+i,i*256,0,256,256,(w,h)=>pane(w,h,i));
  tile('cab',0,256,512,256,(w,h)=>pane(w,h,4));
  tile('number',512,256,340,124,(w,h)=>label(String(number),103,'#fff1ce',w/2,h/2+6,320));
  tile('plate',512,382,500,112,(w,h)=>{
    rect('#e6ded1',0,0,w,h);rect('#165396',0,0,50,h);rect('#fcd638',6,40,38,13);
    label('UA',21,'#fff',25,81,38);label('АЕ '+number+' АВ',76,'#1b2532',270,62,410);
  });
  tile('front',0,512,768,160,(w,h)=>{
    rect('#11181d',0,0,w,h);
    const l=tram?148:256;
    rect('#fff3cc',7,7,l,146);
    label(line,tram?140:112,'#24211a',7+l/2,88,l-15);
    const center=(l+w)/2;
    label('ДМК',70,'#fff3c3',center,47,w-l-40);
    label('вул. Дунайська',69,'#ffdc75',center,117,w-l-40);
  });
  tile('side',0,681,768,167,(w,h)=>{
    rect('#fff3cf',0,0,w,h);
    rect('#a3221c',0,0,237,h);
    label(line,116,'#ffefc7',117,90,211);
    label('БАМ — ДМК',81,'#222222',500,58,469);
    label('СОЦМІСТО   •   ЦЕНТР',39,'#33302c',500,126,465);
  });
  tile('mark',778,524,232,125,(w,h)=>{
    rect('#10538c',0,0,w,h*.5);rect('#f7ca36',0,h*.5,w,h*.5);
  });
  tile('wear',0,855,1024,165,(w,h)=>{
    for(let j=0;j<1670;j++) {
      const y=h - rand()**2*h;
      rect(j%3?'#77462ed9':'#ad8b5edb',rand()*w,y,rand()*4+1,rand()*5+2);
    }
    for(let i=0;i<26;i++) {
      const x=rand()*w;
      rect('#513627bb',x,139,1.4,22);rect('#59351ca6',x,129+rand()*11,5,4);
    }
  });
  function place(kind,x,y,z,w,h,yaw,pitch=0) {
    const [u,v,du,dv]=tiles[kind];
    const g=new THREE.PlaneGeometry(w,h);
    const uv=g.attributes.uv;
    for(let i=0;i<4;i++) uv.setXY(i,(u+3+uv.getX(i)*(du-6))/1024,
      1-(v+3+(1-uv.getY(i))*(dv-6))/1024);
    g.rotateX(pitch).rotateY(yaw).translate(x,y,z);
    faces.push(g);
  }
  function finish() {
    const map=new THREE.CanvasTexture(c);
    map.colorSpace=THREE.SRGBColorSpace; map.anisotropy=4;
    const m=new THREE.MeshBasicMaterial({map,alphaTest:.5,toneMapped:false});
    group.add(new THREE.Mesh(mergeGeometries(faces),m));
    faces.forEach(g=>g.dispose());
  }
  return {place,finish};
}

function createBus(line) {
  const group = new THREE.Group();
  group.name = 'Маршрутка ' + line;
  const blue = line === '22Б';
  const paint = blue ? 0xf3eedc : 0xf9c332;
  const accent = blue ? 0x1a6ca4 : 0x234c62;
  const {place,finish} = transitDetails(group,line,blue ? 2986 : 2241);
  const rubber = 0x181e28, frame = 0x252e38, trim = 0x9baab0;
  const glass = 0x263f56, ivory = 0xfff1cd;
  const body = [];
  function add(geometry, color, x, y, z, rx = 0, ry = 0, rz = 0) {
    const geo = geometry.index ? geometry.toNonIndexed() : geometry;
    geo.rotateX(rx).rotateY(ry).rotateZ(rz).translate(x,y,z);
    if (geo !== geometry) geometry.dispose();
    const tint = new THREE.Color(color);
    const colors = new Float32Array(geo.attributes.position.count * 3);
    for (let i = 0; i < colors.length; i += 3) tint.toArray(colors, i);
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    body.push(geo);
  }
  function box(color, x, y, z, w, h, d, r = 0, rx = 0, ry = 0, rz = 0) {
    const geo = r ? new RoundedBoxGeometry(w,h,d,1,r) : new THREE.BoxGeometry(w,h,d);
    add(geo, color,x,y,z,rx,ry,rz);
  }
  function wheel(x,y,z,width,radius,color) {
    add(new THREE.CylinderGeometry(radius,radius,width,16),color,x,y,z,0,0,Math.PI/2);
  }
  // Long flat-floor cabin, inset rear bumper and slightly raised front nose.
  box(rubber,0,.41,0,1.8,.29,5.87,.08);
  box(paint,0,1.455,0,2.13,2.27,6.34,.14);
  box(blue?accent:paint,0,.88,-3.115,2.117,1.07,.253,.11);
  box(blue?accent:paint,0,2.555,0,2.047,.19,6.195,.09);
  box(ivory,0,2.656,-.13,1.711,.042,5.38,.019);
  if(blue) {
    box(ivory,0,2.73,.43,1.53,.22,2.004,.109);
    for(const dz of [-.438,.438]) {
      add(new THREE.CylinderGeometry(.339,.339,.028,18),frame,0,2.848,.43+dz);
      for(let k=0;k<6;k++) box(trim,0,2.864,.43+dz,.63,.009,.016,0,0,k*Math.PI/6);
    }
  } else {
    for (const z of [-1.26,1.38]) {
      box(trim,0,2.694,z,.92,.074,.66,.032);
      for (let i=-3; i<=3; ++i) box(frame,0,2.734,z+.069*i,.79,.012,.025);
    }
  }
  // Windshield, wipers, destination box, two mirrors and grille.
  box(rubber,0,1.782,-3.181,1.992,1.107,.096,.043);
  box(glass,0,1.774,-3.228,1.91,1.011,.028,.013);
  box(frame,0,2.407,-3.156,1.931,.446,.191,.058);
  place('cab',0,1.739,-3.253,1.90,.966,Math.PI);
  place('front',0,2.407,-3.258,1.87,.39,Math.PI);
  place('mark',-.777,1.39,-3.264,.244,.122,Math.PI);
  box(frame,0,.527,-3.225,2.12,.216,.11,.044);
  box(rubber,0,.854,-3.244,blue?2.045:1.17,.246,.045);
  box(blue?accent:paint,0,1.116,-3.181,2.101,.175,.133);
  if(blue) {
    box(trim,0,.799,-3.27,1.16,.019,.015);
    box(frame,0,1.769,-3.265,.043,.986,.021);
    box(ivory,0,1.117,-3.251,1.95,.092,.012);
  } else {
    for (const y of [.792,.849,.906]) box(trim,0,y,-3.27,1.087,.018,.015);
  }
  for (const s of [-1,1]) {
    const x = s*1.065;
    box(frame,x*1.06,2.122,-3.028,.33,.045,.06,0,0,0,-s*.14);
    box(rubber,x*1.19,1.957,-3.061,.166,.378,.143,.036);
    box(trim,x*1.19,1.959,-2.984,.124,.296,.016);
    box(rubber,s*.467+.104,1.418,-3.27,.481,.023,.019,0,0,0,-.53);
    box(rubber,s*.467+.022,1.515,-3.277,.73,.019,.014,0,0,0,.124);
    box(rubber,s*.467+.31,1.307,-3.271,.072,.028,.028);
    box(rubber,s*.801,.86,-3.235,.39,.267,.066,.029);
    box(0xfff7c9,s*.758,.86,-3.273,.251,.168,.021);
    box(0xf37823,s*.951,.868,-3.273,.083,.158,.021);
    // Rear lamps and side mouldings.
    box(rubber,s*.912,.93,3.169,.176,.476,.039);
    box(0xce221c,s*.912,.889,3.199,.146,.293,.028);
    box(0xff8a18,s*.912,1.093,3.199,.146,.098,.028);
    if(blue) {
      box(accent,x,.768,0,.024,.723,6.112);
      box(accent,x,2.434,0,.017,.183,6.126);
    }
    box(accent,x,1.102,0,.039,.105,6.092);
    box(ivory,x,1.009,0,.042,.032,6.05);
    box(frame,x,.56,0,.038,.069,6.04);
    // Rear engine grilles, window pillars, broad stripe of reflected sky.
    if(s<0) for (let i=0; i<5; i++) box(frame,x+s*.016,.648+.062*i,2.731,.031,.024,.591);
    for (let i=0; i<6; i++) {
      const z = -2.51+i*1.004;
      if (s===1 && (i===0 || i===5)) {
        box(rubber,x+s*.027,1.389,z,.059,1.914,.948);
        for (const d of [-.218,.218]) {
          box(blue?accent:paint,x+s*.067,1.392,z+d,.026,1.852,.389);
          box(glass,x+s*.083,1.676,z+d,.018,1.184,.313);
          box(frame,x+s*.091,.82,z+d,.016,.326,.272);
          box(trim,x+s*.112,1.331,z+d+.143,.04,.405,.023);
        }
        box(trim,x+s*.083,.47,z,.051,.047,.847);
      } else {
        box(rubber,x,1.769,z,.044,1.132,.997);
        box(glass,x+s*.026,1.77,z,.017,1.036,.914);
        place('glass'+(i%4),x+s*.04,1.765,z,.904,1.016,s*Math.PI/2);
        box(frame,x+s*.056,1.975,z,.017,.03,.92);
        box(frame,x+s*.055,2.131,z,.017,.306,.018);
        if(i===2 || i===3) box(frame,x+s*.024,.823,z-.49,.011,.318,.011);
      }
    }
    place('side',x+s*.067,1.542,-.499,1.69,.366,s*Math.PI/2);
    place('wear',x+s*.023,.793,0,3.20,.373,s*Math.PI/2);
    box(0xe6992d,x+s*.048,.677,0,.024,.048,.167);
    for (const z of [-1.568,1.568]) {
      wheel(s*1.024,.416,z,.242,.416,rubber);
      wheel(s*1.152,.416,z,.028,.268,trim);
      wheel(s*1.174,.416,z,.043,.179,frame);
      wheel(s*1.198,.416,z,.04,.097,trim);
      box(rubber,.997*s,.271,z+.459,.28,.361,.043);
      for (let i=0;i<6;i++) {
        const a = i*Math.PI/3;
        wheel(s*1.174,.416+.215*Math.sin(a),z+.215*Math.cos(a),.018,.022,rubber);
      }
    }
  }
  box(frame,0,1.742,3.168,1.872,1.106,.073,.033);
  box(glass,0,1.736,3.21,1.797,1.019,.021);
  if(blue) box(accent,0,.873,3.17,1.888,.535,.031);
  place('side',0,2.002,3.23,1.683,.357,0);
  for (let i=0;i<5;i++) box(frame,0,.776+i*.058,3.201,1.166,.025,.027);
  box(rubber,0,.469,3.152,2.073,.176,.162,.066);
  place('plate',0,.531,-3.29,.547,.129,Math.PI);
  place('plate',0,.499,3.245,.547,.129,0);
  const shell = new THREE.Mesh(mergeGeometries(body),new THREE.MeshStandardMaterial({
    vertexColors: true, roughness: .56, metalness: .08,
  }));
  shell.castShadow = shell.receiveShadow = true;
  group.add(shell);
  body.forEach(g=>g.dispose());
  finish();
  // The moving group uses the same game-space origin as the raised rails.
  for(const part of group.children) part.position.y-=.037;
  return group;
}

export function makeBus(line) {
  const route = /[БBb]/.test(line) ? '22Б' : '22А';
  if (!fleet.has(route)) fleet.set(route,createBus(route));
  return fleet.get(route).clone();
}
