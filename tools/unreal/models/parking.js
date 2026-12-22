import * as T from 'three';

// Survey coordinates are stored in the same order as world.roads
// (east, north). Headings run counterclockwise from east. The pull-offs are
// hand-placed outside the carriageways and the pedestrian route centrelines.
const bays = [
  // 6-й Вечірній провулок, front and rear yards of Дунайська, 45.
  [1848.9,326,-1.282,0x5c8194,'square'],
  [1845.4,337,-1.275,0xa34532,'round'],
  [1843.1,344.6,1.855,0xdacba3,'tavria'],
  [1871.1,348.5,-1.28,0x5d816c,'samara'],
  // Yard opposite the entrances on Дунайська, 43.
  [1906.09,373.8,.293,0xb4a28c,'rack'],
  [1981.72,396.62,3.435,0x406481,'samara'],
  // Northern shoulder at Нікопольська, 36.
  [1924,633.2,.218,0x8f9fad,'square'],
  [1929.6,634.4,3.36,0x803429,'round'],
  [1899,665,.29,0x4e657b,'samara'],
  [1869,659,3.432,0xe0daba,'rack'],
  // Street edges by schools and kindergarten, clear of the gates.
  [1837,691.6,.29,0xcfccbf,'tavria'],
  [1865,699,3.42,0x7b756c,'round'],
  [1415,358,.29,0x346565,'samara'],
  [1415,411.2,.29,0xdef0e6,'square'],
  [1422,413.2,3.424,0x923628,'tavria'],
  [1925,602,.29,0x91a398,'tavria'],
  [1940,607,3.428,0x8b3437,'square'],
  // Delivery bay behind the flower gate and the gravel lay-by west of the stalls.
  [1816.7,532.4,3.42,0xe1dcd0,'truck'],
  [1800,552.5,-1.28,0x537578,'rack'],
  // The two cars visible beside the supermarket junction in the reference.
  [1795.96,599.28,1.85,0x305d96,'square',.089],
  [1798.24,586.33,-1.29,0x284939,'round',.086],
  // Watchman's booth and the line of parked cars along the supermarket.
  [1748.44,466.04,-1.285,0xc9c4af,'samara',.09],
  [1746.48,472.76,-1.285,0x678188,'square',.09],
  [1744.32,465.88,-1.285,0x435c4a,'round',.09],
  [1803.59,576.06,-1.287,0xb4aaa0,'samara',.058],
  [1807.30,562.77,-1.287,0x57758a,'tavria',.058],
  // Невська, від майданчика біля хати до майстерні.
  [1660.34,532.79,3.417,0x5170a8,'samara',.103],
  [1723.88,546.96,1.846,0xad4536,'truck',.085],
  // Tram terminus, near the hobby club and the music school.
  [654,874,1.86,0x9f4339,'round'],
  [657,1341,.26,0x5c9b9a,'tavria'],
  [736,1048,1.86,0xe2d7ae,'rack'],
  [755,1039,-1.29,0x924236,'samara'],
  // Соцмісто.
  [472.5,1879,.295,0xd9d1b6,'round'],
  [478,1880.6,3.43,0x3e5966,'square'],
  [482.1,1838,.285,0xa47942,'rack'],
  [481,1867,.29,0xdcded7,'samara'],
];

// The same neutral atlas can be multiplied by faded paint colours, and
// contains the glazing, headlamps and folded canvas of the delivery truck.
function finish() {
  let state=48019;
  const random=()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296);
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=1024;
  const ctx=canvas.getContext('2d');
  const fill=(color,x=0,y=0,w=256,h=256)=>{ctx.fillStyle=color;ctx.fillRect(x,y,w,h);};
  const line=(x,y,X,Y,color,w=1)=>{
    ctx.strokeStyle=color;ctx.lineWidth=w;ctx.beginPath();ctx.moveTo(x,y);
    ctx.lineTo(X,Y);ctx.stroke();
  };
  function slot(i,fn) {
    ctx.save();ctx.translate((i%4)*256,Math.floor(i/4)*256);
    ctx.beginPath();ctx.rect(0,0,256,256);ctx.clip();fn();ctx.restore();
  }
  function fade(colors) {
    const g=ctx.createLinearGradient(0,0,0,256);
    colors.forEach((value,i)=>g.addColorStop(i/(colors.length-1),value));
    fill(g);
  }
  const dirt=(count,alpha)=>{
    for(let j=0;j<count;j++) {
      const v=random(),w=random()*2;
      fill(j%2?'rgba(74,54,35,'+alpha+')':'rgba(255,255,241,'+alpha+')',
           random()*256,256*(1-v*v),w,1+random()*2.6);
    }
  };
  slot(0,()=>fill('#fff'));
  slot(1,()=>{
    fade(['#eae8df','#fffffe','#dfdcd3','#bbb6a8']);
    for(let i=0;i<300;i++) {
      const x=random()*256,y=245-random()**3*41;
      line(x,y,x+random()*4,y+random()*18,'#64432d47',.35+random()*1.9);
    }
    for(let i=0;i<22;i++) {
      const x=random()*256,y=54+random()*151;
      line(x,y,x+random()*15,y-2,'#4a3a373e',.72);
    }
    dirt(2800,.15);
  });
  for(let i=2;i<5;i++)slot(i,()=>{
    fade(['#69838e','#445e6d','#273942','#1c272c','#253137']);
    // Faint reflections of the apartments and trees behind the viewer.
    for(let j=0;j<13;j++) {
      const x=24*j-16,y=36+random()*75;
      fill('#101e2b51',x,y,24,126);
      for(let k=0;k<5;k++)fill('#b9d4db25',x+5,y+5+k*21,12,14);
    }
    for(let j=0;j<2;j++) {
      const x=j*122+38;
      fill('#0b141b96',x,141,63,82);fill('#141c22a6',x+9,93,44,43);
      fill('#0d151b87',x+13,136,4,6);fill('#0d151b87',x+45,136,4,6);
    }
    if(i===3)for(let j=0;j<11;j++)fill('#a18c7466',0,38+j*17,256,1.1);
    if(i===2) {
      line(43,235,134,199,'#13181c',3);line(137,231,229,199,'#13181c',3);
    }
    ctx.fillStyle='#b0d5dd26';
    ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(228,0);ctx.lineTo(0,128);ctx.fill();
    dirt(1550,.085);
  });
  slot(5,()=>{
    fade(['#90918b','#787b75','#858780','#6b6d6a']);
    for(let i=0;i<120;i++) {
      const x=random()*256;
      line(x,0,x+16*random(),256,'#2025210c',1+random()*7);
    }
    // Stitched sections under tension at their lashing points.
    for(let x=0;x<=256;x+=64) {
      line(x,0,x,250,'#b2b1a9a6',2.5);line(x+1,0,x+1,250,'#3c4442c2',1.2);
      for(let j=0;j<5;j++) {
        const end=x+(random()-.5)*71;
        line(x,239,end,108+random()*93,'#282e313a',1.5+random()*1.7);
        line(x+3,240,end+4,113+random()*81,'#c9c9c638',2);
      }
    }
    fill('#3f44405e',0,232,256,4);dirt(4100,.16);
  });
  slot(6,()=>{
    fade(['#44444b','#14181e','#292c36']);
    for(let i=6;i<252;i+=13)fill('#b5b5ae',0,i,256,2.2);
    for(let i=11;i<250;i+=33)fill('#14171b96',i,0,1.2,256);
  });
  slot(7,()=>{
    fade(['#fff5d4','#bcbfba','#e5e3ca']);
    for(let x=0;x<256;x+=8)fill('#716f623d',x,0,3,256);
    for(let y=8;y<256;y+=34)fill('#514d4858',0,y,256,3);
  });
  // Fictional yard plates, only for this scene.
  for(let n=0;n<8;n++)slot(8+n,()=>{
    fill('#191b1c');fill('#e5e3d8',6,10,244,236);
    fill('#2059a4',9,15,21,113);fill('#e4bf31',9,128,21,111);
    ctx.save();ctx.scale(1,3.2);ctx.font='bold 53px monospace';
    ctx.fillStyle='#1c2529';ctx.fillText('DR '+String(105+n*73)+' K',36,60,201);ctx.restore();
    dirt(1100,.18);
  });
  const tex=new T.CanvasTexture(canvas);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=4;
  return new T.MeshStandardMaterial({map:tex,vertexColors:true,roughness:.57,
                                     metalness:.13,side:T.DoubleSide});
}

function car(paint,variant,index,material) {
  const van=variant==='truck', plate=8+index%8;
  const hatch=variant==='tavria'||variant==='samara', small=variant==='tavria';
  const rubber=0x1e2025, iron=0x43464b, trim=0xabb0af, white=0xffffff, amber=0xe38924;
  const vert=[],uv=[],rgb=[],tint=new T.Color(),wheels=[];
  const vehicle=new T.Group();
  function batch(x=0,y=0,z=0) {
    const geo=new T.BufferGeometry();
    geo.setAttribute('position',new T.Float32BufferAttribute(vert,3));
    geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3));
    geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
    geo.translate(-x,-y,-z);
    geo.computeVertexNormals();
    const mesh=new T.Mesh(geo,material);
    mesh.castShadow=mesh.receiveShadow=true;
    mesh.position.set(x,y,z);vehicle.add(mesh);
    vert.length=rgb.length=uv.length=0;
    return mesh;
  }
  function face(color,points,slot=0) {
    const u=(slot%4)*256,v=Math.floor(slot/4)*256;
    tint.setHex(color);
    function vertex(i) {
      const p=points[i];vert.push(...p);
      uv.push((u+6+244*Number(i===1||i===2))/1024,1-(v+6+244*Number(i<=1))/1024);
      rgb.push(tint.r,tint.g,tint.b);
    }
    for(let i=2;i<points.length;i++) {vertex(0);vertex(i-1);vertex(i);}
  }
  // All shells consist of bevelled horizontal profiles around the local -Z axis.
  function shell(color,rows,texture=1) {
    let prev;
    for(const [h,w,a,b,r] of rows) {
      const ring=[[-w+r,h,a],[w-r,h,a],[w,h,a+r],[w,h,b-r],[w-r,h,b],
                  [-w+r,h,b],[-w,h,b-r],[-w,h,a+r]];
      if(prev)for(let i=0;i<8;i++)face(color,[prev[i],prev[(i+1)%8],ring[(i+1)%8],ring[i]],texture);
      prev=ring;
    }
    face(texture===5 ? 0x96968d : color,prev.reverse());
  }
  function box(color,x,y,z,w,h,d,texture=0) {
    const a=x-w/2,b=x+w/2,c=y-h/2,e=y+h/2,f=z-d/2,g=z+d/2;
    const corners=[[a,c,f],[b,c,f],[b,c,g],[a,c,g],[a,e,f],[b,e,f],[b,e,g],[a,e,g]];
    for(const ids of [[1,0,4,5],[3,2,6,7],[2,1,5,6],[0,3,7,4],[4,7,6,5],[0,1,2,3]])
      face(color,ids.map(i=>corners[i]),texture);
  }
  function pipe(color,a,b,r,count=7,texture=0) {
    const start=new T.Vector3(...a),end=new T.Vector3(...b);
    const n=end.clone().sub(start).normalize();
    const u=new T.Vector3(Math.abs(n.x)>.8?0:1,Math.abs(n.x)>.8?1:0,0);
    const v=new T.Vector3().crossVectors(n,u).normalize();
    u.crossVectors(v,n).normalize();
    const lo=[],hi=[];
    for(let i=0;i<count;i++) {
      const t=Math.PI*2*i/count;
      const offset=u.clone().multiplyScalar(r*Math.cos(t)).addScaledVector(v,r*Math.sin(t));
      lo.push(start.clone().add(offset).toArray());hi.push(end.clone().add(offset).toArray());
    }
    for(let i=0;i<count;i++)face(color,[lo[(i+1)%count],hi[(i+1)%count],hi[i],lo[i]],texture);
    face(color,hi,texture);face(color,lo.reverse(),texture);
  }
  const radius=van ? .357 : small ? .28 : .305,half=van ? .862 : .775;
  function tyre(z,s) {
    function disc(color,from,to,r,n=18) {
      pipe(color,[s*(half+from),radius,z],[s*(half+to),radius,z],r,n);
    }
    disc(rubber,-.138,.05,radius);
    disc(iron,.049,.061,radius*.72);
    disc(0xa1a19b,.061,.074,radius*.615);
    disc(0x626662,.075,.081,radius*.463);
    disc(van?iron:trim,.08,.096,radius*.29,10);
    for(let j=0;j<8;j++) {
      const t=Math.PI*j/4;
      const y=radius+radius*.421*Math.sin(t),Z=z+radius*.421*Math.cos(t);
      pipe(rubber,[s*(half+.076),y,Z],[s*(half+.086),y,Z],radius*.074,5);
    }
    wheels.push(batch(s*half,radius,z));
  }
  function windowPanel(a,b,c,d,slot) {
    face(white,[a,b,c,d],slot);
    for(const [p,q] of [[a,b],[b,c],[c,d],[d,a]])pipe(rubber,p,q,.022,5);
  }
  if(hatch) {
    // Sloping three- and five-door hatchbacks. The shorter body has one
    // long front door per side and a fixed rear quarter window.
    box(iron,0,.31,0,1.434,.216,3.71);
    shell(paint,[[.35,.77,-1.922,1.864,.106],[.602,.834,-1.969,1.939,.076],
                 [.805,.801,-1.935,1.944,.069]]);
    shell(paint,[[.803,.797,-1.949,1.945,.067],[.915,.74,-1.17,1.848,.034]]);
    shell(paint,[[.911,.704,-1.155,1.829,.031],[1.371,.613,-.46,1.282,.043]]);
    shell(paint,[[1.37,.646,-.463,1.323,.043],[1.415,.611,-.387,1.269,.073],
                 [1.437,.498,-.272,1.16,.082]]);
    windowPanel([.683,.929,-1.165],[-.683,.929,-1.165],[-.582,1.362,-.492],[.582,1.362,-.492],2);
    windowPanel([-.62,.969,1.805],[.62,.969,1.805],[.55,1.342,1.349],[-.55,1.342,1.349],3);
    pipe(rubber,[0,.961,1.846],[.391,1.082,1.722],.017);
    pipe(rubber,[-.335,.947,1.836],[.335,.947,1.836],.015);
    box(iron,0,.844,1.945,.251,.049,.023);
    box(rubber,0,.699,-1.96,.851,.191,.042,6);
    box(trim,0,.702,-1.991,.091,.061,.024);
    box(rubber,0,.417,-1.965,1.649,.178,.162);
    box(rubber,0,.433,1.946,1.616,.167,.152);
    box(white,0,.425,-2.052,.449,.109,.017,plate);
    box(white,0,.66,1.971,.456,.115,.019,plate);
    box(rubber,0,.817,1.949,1.551,.032,.053);
    for(const s of [-1,1]) {
      const split=small ? .443 : .172;
      windowPanel([s*.717,.934,-1.021],[s*.717,.934,split],
                  [s*.633,1.343,split-.037],[s*.633,1.342,-.408],4);
      windowPanel([s*.716,.937,split+.083],[s*.717,.937,1.575],
                  [s*.629,1.344,1.165],[s*.634,1.343,split+.058],4);
      box(rubber,s*.824,.591,.006,.037,.073,3.75);
      box(rubber,s*.815,.763,split-.138,.032,.044,.168);
      if(!small)box(rubber,s*.814,.763,1.001,.033,.044,.153);
      for(const z of [-1.02,split+.01]) {
        pipe(iron,[s*.805,.81,z],[s*.837,.602,z],.006,4);
        pipe(iron,[s*.837,.602,z],[s*.776,.346,z],.006,4);
      }
      box(rubber,s*.804,1.012,-.879,.243,.11,.088);
      box(trim,s*.852,1.011,-.827,.136,.09,.017);
      box(white,s*.584,.699,-1.958,.308,.174,.067,7);
      box(amber,s*.747,.697,-1.925,.082,.175,.076);
      box(0x982f21,s*.572,.681,1.959,.392,.181,.044);
      box(amber,s*.689,.706,1.987,.115,.079,.021);
      box(white,s*.527,.707,1.986,.149,.055,.018,7);
      box(iron,s*.78,.356,.002,.05,.048,1.794);
    }
    if(small)vehicle.scale.set(.926,.98,.906);
  } else if(!van) {
    // Distinct boot, slight rake to the bonnet, separate sills and inset glass.
    box(rubber,0,.361,0,1.52,.302,3.79);
    shell(paint,[[.367,.755,-2,1.978,.114],[.706,.828,-2.041,2.04,.079],
                 [.881,.805,-2.021,2.005,.071]]);
    shell(paint,[[.883,.79,-2.025,1.996,.094],[.924,.748,-1.87,1.912,.064]]);
    shell(paint,[[.923,.693,-1.113,1.399,.02],[1.407,.591,-.639,1.026,.048]]);
    shell(paint,[[1.397,.634,-.661,1.076,.079],[1.45,.606,-.609,1.043,.086],
                 [1.471,.527,-.527,.959,.097]]);
    windowPanel([.663,.941,-1.118],[-.663,.941,-1.118],[-.561,1.391,-.661],[.561,1.391,-.661],2);
    windowPanel([-.659,.949,1.402],[.659,.949,1.402],[.549,1.391,1.06],[-.549,1.391,1.06],3);
    box(trim,0,.701,-2.055,1.514,.265,.038);
    box(white,0,.7,-2.078,.843,.215,.027,6);
    box(0xae4830,0,.71,-2.103,.071,.098,.013);
    for(let i=0;i<8;i++) {
      box(iron,-.442+i*.043,.927,-1.262,.018,.013,.118);
      box(iron,.154+i*.043,.927,-1.262,.018,.013,.118);
    }
    box(trim,0,.83,2.038,1.337,.02,.017);
    box(iron,0,.694,2.041,.053,.053,.019);
    pipe(iron,[-.534,.228,1.685],[-.538,.196,2.112],.033,9);
    for(const s of [-1,1]) {
      windowPanel([s*.712,.946,-1.045],[s*.712,.946,.079],
                  [s*.617,1.383,.074],[s*.617,1.383,-.565],4);
      windowPanel([s*.712,.946,.173],[s*.712,.946,1.333],
                  [s*.617,1.383,.967],[s*.617,1.383,.163],4);
      pipe(trim,[s*.704,.926,-1.142],[s*.704,.926,1.419],.013);
      pipe(iron,[s*.676,.95,-.776],[s*.604,1.378,-.518],.013);
      box(rubber,s*.82,.661,0,.022,.031,3.931);
      box(trim,s*.831,.671,0,.011,.011,3.91);
      box(iron,s*.786,.37,0,.03,.068,1.906);
      for(const z of [-.099,.962])box(trim,s*.827,.774,z,.021,.043,.152);
      for(const z of [-.97,.136,1.071]) {
        pipe(iron,[s*.806,.882,z],[s*.831,.703,z],.006,4);
        pipe(iron,[s*.831,.703,z],[s*.764,.378,z],.006,4);
      }
      pipe(trim,[s*.647,.935,-1.074],[s*.647,.935,-1.739],.008,4);
      for(const z of [-1.246,1.212]) {
        let prev;
        for(let k=0;k<=10;k++) {
          const angle=k*Math.PI/10;
          const pt=[s*.833,.325+.346*Math.sin(angle),z+.36*Math.cos(angle)];
          if(prev)pipe(iron,prev,pt,.021,4);
          prev=pt;
        }
      }
      if(s===1)for(const z of [-2.067,2.058]) {
        box(trim,0,.449,z,1.667,.116,.128);
        box(rubber,0,.457,z+Math.sign(z)*.069,1.576,.046,.025);
        box(white,0,.519,z+Math.sign(z)*.085,.465,.106,.012,plate);
      }
      box(rubber,s*.569,.709,-2.085,.277,.209,.032);
      if(variant==='square') {
        box(white,s*.569,.709,-2.107,.245,.172,.022,7);
      } else for(const x of [.502,.637]) {
        pipe(trim,[s*x,.713,-2.102],[s*x,.713,-2.121],.071,14);
        pipe(white,[s*x,.713,-2.121],[s*x,.713,-2.127],.061,14,7);
      }
      box(amber,s*.738,.71,-2.086,.064,.172,.041);
      box(iron,s*.54,.701,2.039,.383,.174,.048);
      box(0xbb3925,s*.495,.707,2.07,.25,.127,.02);
      box(amber,s*.675,.707,2.071,.083,.131,.021);
      box(0xe0d6c7,s*.41,.689,2.084,.053,.047,.009);
      pipe(iron,[s*.711,.942,-.877],[s*.866,1.009,-.919],.024);
      box(iron,s*.918,1.029,-.916,.163,.11,.071);
      box(trim,s*.918,1.029,-.875,.142,.088,.015);
      if(variant==='rack') {
        for(const y of [1.529,1.648])pipe(iron,[s*.599,y,-.456],[s*.599,y,.888],.012);
        for(const z of [-.41,.211,.854])pipe(iron,[s*.599,1.449,z],[s*.599,1.647,z],.018);
      }
    }
    if(variant==='rack')for(let i=0;i<6;i++)pipe(trim,[-.599,1.518,-.44+i*.266],[.599,1.518,-.44+i*.266],.013);
  } else {
    // Short white cab, exposed steel bed rails and a grey fabric canopy.
    box(rubber,0,.485,.014,1.46,.329,4.979);
    shell(paint,[[.414,.874,-2.531,-.464,.12],[1.058,.928,-2.561,-.449,.098],
                 [1.22,.908,-2.19,-.439,.099]]);
    shell(paint,[[1.213,.875,-2.136,-.454,.043],[1.926,.809,-1.68,-.48,.062]]);
    shell(paint,[[1.919,.843,-1.721,-.455,.094],[1.995,.811,-1.63,-.55,.108]]);
    windowPanel([.838,1.243,-2.158],[-.838,1.243,-2.158],[-.768,1.88,-1.742],[.768,1.88,-1.742],2);
    box(rubber,0,.537,-2.528,1.88,.16,.18);
    box(white,0,.854,-2.561,.846,.282,.054,6);
    box(white,0,.528,-2.624,.48,.11,.011,plate);
    box(iron,0,.826,1.122,2.053,.118,3.029);
    box(0x969890,0,1.05,1.122,2.018,.383,3.017,1);
    shell(white,[[1.153,1.032,-.387,2.654,.013],[2.271,1.019,-.377,2.618,.028],
                 [2.421,.912,-.348,2.598,.075]],5);
    for(const s of [-1,1]) {
      windowPanel([s*.884,1.24,-2.053],[s*.884,1.24,-.644],
                  [s*.829,1.871,-.655],[s*.829,1.871,-1.606],4);
      box(iron,s*.935,1.077,-.779,.037,.056,.184);
      box(white,s*.634,.85,-2.558,.307,.177,.048,7);
      box(amber,s*.815,.857,-2.551,.064,.171,.05);
      pipe(iron,[s*.865,1.26,-1.866],[s*1.052,1.401,-1.946],.028);
      box(rubber,s*1.085,1.459,-1.941,.131,.228,.084);
      for(let j=0;j<6;j++) {
        const z=-.348+j*.586;
        box(iron,s*1.012,1.043,z,.054,.379,.044);
        pipe(rubber,[s*1.037,.886,z],[s*1.046,1.363,z],.013,5);
      }
      box(0xbb3925,s*.72,.698,2.628,.312,.12,.049);
    }
    box(white,0,.74,2.665,.458,.107,.018,plate);
    for(let j=0;j<=4;j++) {
      const x=-.952+.476*j;
      pipe(iron,[x,.866,2.643],[x,1.238,2.681],.018,5);
      pipe(rubber,[x,1.228,2.681],[x,1.485,2.662],.011,5);
    }
  }
  batch();
  for(const z of van?[-1.723,1.635]:[-1.246,1.212])for(const side of [-1,1])tyre(z,side);
  let lastTime=null;
  const animate=(speed,time,steer=0)=>{
    if(!Number.isFinite(time))return;
    const dt=lastTime===null?0:Math.min(.09,Math.max(0,time-lastTime));
    lastTime=time;
    for(const wheel of wheels) {
      wheel.rotation.order='YXZ';
      wheel.rotation.x-=dt*speed/radius;
      wheel.rotation.y=wheel.position.z<0?-steer*.32:0;
    }
  };
  return {vehicle,animate};
}

function shadeMaterial() {
  const canvas=document.createElement('canvas');canvas.width=128;canvas.height=256;
  const ctx=canvas.getContext('2d');
  ctx.filter='blur(6px)';
  ctx.fillStyle='#180f0bbc';ctx.fillRect(18,18,92,220);
  ctx.fillStyle='#07080688';ctx.fillRect(34,40,60,176);
  const map=new T.CanvasTexture(canvas);
  return new T.MeshBasicMaterial({map,transparent:true,depthWrite:false});
}

export function addParking(scene,world) {
  const lot=[],material=finish(),contact=shadeMaterial();
  for(const [i,[x,y,heading,paint,variant,lift]] of bays.entries()) {
    const truck=variant==='truck';
    const l=truck?2.66:variant==='tavria'?1.859:variant==='samara'?2.054:2.117;
    const w=truck?1.054:variant==='tavria' ? .805 : .865;
    const lod=new T.LOD(),model=new T.Group(),visible=new T.Group();
    const shade=new T.Mesh(new T.PlaneGeometry(2*w+.78,2*l+.83),contact);
    shade.rotation.x=-Math.PI/2;shade.position.y=.012;
    const {vehicle,animate}=car(paint,variant,i,material);
    visible.add(vehicle,shade);
    const yaw=Math.PI/2-heading;
    lod.addLevel(visible,0);lod.addLevel(new T.Object3D(),205,.077);
    model.add(lod);
    model.name=truck?'Фургон':variant==='square'?'ВАЗ 2105':variant==='tavria'?'ЗАЗ Таврія':
               variant==='samara'?'ВАЗ 2109':'ВАЗ 2106';
    model.position.set(x,lift ?? (truck ? .051 : .004),-y);
    model.rotation.y=-yaw;
    scene.add(model);
    lot.push({model,name:model.name,width:2*w,length:2*l,x,y,yaw,animate});
  }
  return lot;
}
