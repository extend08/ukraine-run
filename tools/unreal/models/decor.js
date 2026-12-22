import * as THREE from "three";

// One batch of instanced wood and one of foliage per species per block.
// All the branches and leaves below are generated locally at startup.
function treeSurfaces(random) {
  function canvas(w,h) {
    const c=document.createElement("canvas");
    c.width=w;c.height=h;
    return c.getContext("2d");
  }
  function texture(ctx) {
    const t=new THREE.CanvasTexture(ctx.canvas);
    t.colorSpace=THREE.SRGBColorSpace;
    t.anisotropy=2;
    return t;
  }
  const twigs=canvas(512,512), bark=canvas(128,512), ground=canvas(256,256);
  const tau=2*Math.PI;
  function line(ctx,x,y,u,v,width,stroke) {
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);
    ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke();
  }
  // Tufts with gaps between individual sprays allow sunlight to reach the street.
  for(let i=0;i<43;i++) {
    const a=i*2.39996, r=Math.sqrt((i+.5)/43)*(.29+.09*random());
    const cx=256+512*r*Math.cos(a), cy=259+506*r*Math.sin(a);
    line(twigs,250,370,cx,cy,1.6,"#715840");
    const power=.74+random()*.27;
    for(let j=0;j<72;j++) {
      const angle=tau*random(), dist=Math.sqrt(random())*(37+random()*37);
      const x=cx+Math.cos(angle)*dist,y=cy+Math.sin(angle)*dist;
      const q=Math.min(1,Math.hypot(x-256,y-256)/255);
      if(q>.97 || (q>.87 && random()<(q-.87)*7))continue;
      const len=4.4+5.9*random(), width=len*(.38+random()*.39);
      const l=Math.min(255,Math.round((176+96*random()+33*q)*power));
      const warmth=Math.floor(random()*40);
      twigs.save();twigs.translate(x,y);twigs.rotate(angle+.94*random());
      twigs.fillStyle=`rgb(${l},${l-warmth*.41},${l-warmth})`;
      twigs.beginPath();twigs.moveTo(-len,0);
      twigs.quadraticCurveTo(-len*.12,-1.93*width,len,0);
      twigs.quadraticCurveTo(-len*.38,1.48*width,-len,0);
      twigs.fill();
      line(twigs,-len,0,len*.4,-.5,.7,"#fffed259");
      twigs.restore();
    }
  }
  bark.fillStyle="#dbd2c4";bark.fillRect(0,0,128,512);
  for(let i=0;i<1650;i++) {
    const x=random()*128,y=random()*545-25,w=.33+random()**3*3.7;
    const h=2+54*random()**1.7;
    line(bark,x,y,x+(random()-.5)*6,y+h,w,random()<.5?"#45362a59":"#fff3db69");
  }
  const shade=ground.createRadialGradient(128,128,2,128,128,120);
  shade.addColorStop(0,"#221b0de0");shade.addColorStop(.26,"#1817087f");
  shade.addColorStop(1,"#30330f00");
  ground.fillStyle=shade;ground.fillRect(0,0,256,256);
  for(let i=0;i<104;i++) {
    const a=random()*tau,d=random()**.7*117;
    ground.fillStyle=["#ab7125dc","#da9433e8","#e5b842eb","#83602fe8"][i%4];
    ground.beginPath();
    ground.ellipse(128+Math.cos(a)*d,128+Math.sin(a)*d,1+2.4*random(),1.25,random()*tau,0,tau);
    ground.fill();
  }
  const trunk=texture(bark);
  trunk.wrapS=trunk.wrapT=THREE.RepeatWrapping;
  const leaf=new THREE.MeshLambertMaterial({
    map:texture(twigs),alphaTest:.34,side:THREE.DoubleSide,vertexColors:true,
  });
  // The vertex normals describe the whole canopy, independent of card winding.
  leaf.onBeforeCompile=shader=>{
    shader.fragmentShader=shader.fragmentShader.replace("#include <normal_fragment_begin>",
      "#include <normal_fragment_begin>\nnormal *= faceDirection;");
  };
  return {
    leaf, wood:new THREE.MeshLambertMaterial({map:trunk,vertexColors:true}),
    litter:new THREE.MeshBasicMaterial({map:texture(ground),transparent:true,depthWrite:false})
  };
}

function treeShape(tall,random,cut=false) {
  const vec=(x,y,z)=>new THREE.Vector3(x,y,z);
  const wood=[],leaves=[];
  function limb(a,b,base,tip,sides=5) {
    const axis=b.clone().sub(a);
    const geo=new THREE.CylinderGeometry(tip,base,axis.length()*1.046,sides,1,true);
    const mid=a.clone().lerp(b,.5);
    geo.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(vec(0,1,0),axis.normalize()));
    geo.translate(mid.x,mid.y,mid.z);
    const {position:p,normal:n,uv}=geo.attributes;
    for(const i of geo.index.array) {
      const glow=Math.min(1,.49+Math.max(0,p.getY(i))*3.72);
      wood.push(p.getX(i),p.getY(i),p.getZ(i),n.getX(i),n.getY(i),n.getZ(i),
        uv.getX(i),uv.getY(i)*Math.max(.28,a.distanceTo(b)*4.6),glow,glow,glow);
    }
  }
  function spray(center,rx,ry,tone,axis) {
    for(let j=0;j<3;j++) {
      const yaw=axis+Math.PI*j/3;
      const tilt=(j===2?1.1:.48)*(random()>.5?1:-1);
      const right=vec(Math.cos(yaw),0,Math.sin(yaw)).multiplyScalar(rx);
      const up=vec(-Math.sin(yaw)*Math.sin(tilt),Math.cos(tilt),
                   Math.cos(yaw)*Math.sin(tilt)).multiplyScalar(ry);
      for(const [u,v] of [[0,0],[1,0],[0,1],[0,1],[1,0],[1,1]]) {
        const p=center.clone().addScaledVector(right,2*u-1).addScaledVector(up,2*v-1);
        const n=vec(p.x*(tall?1.9:1),.126+(p.y-.67)*.8,p.z*(tall?1.9:1)).normalize();
        const light=tone*(.75+.64*v)*(.77+.64*p.y);
        leaves.push(p.x,p.y,p.z,n.x,n.y,n.z,u,v,light,light*(.96+.079*v),light*.87);
      }
    }
  }
  const x=tall ? .007 : .023;
  const base=vec(0,-.009,0), foot=vec(-.002,.075,.002);
  const fork=vec(x*.51,cut?.43:.314,-.01), top=vec(x,.827,.019);
  limb(base,foot,.033,.021,8);
  limb(foot,fork,.021,.016,8);
  limb(fork,top,.016,cut?.013:.003);
  const count=cut?5:tall?9:7;
  for(let i=0;i<count;i++) {
    const t=i/(count-1), a=2.39996*i;
    const start=fork.clone().lerp(top,t*.78);
    const radius=(tall ? .103 : .211)*(.92+.19*random())*(1-t*.34);
    const elbow=start.clone().add(vec(radius*.6*Math.cos(a),.124,radius*.6*Math.sin(a)));
    const end=elbow.clone().add(vec(radius*.37*Math.cos(a+.37),.107,radius*.37*Math.sin(a+.37)));
    const tip=elbow.clone().add(vec(radius*.69*Math.cos(a-.84),.066,radius*.69*Math.sin(a-.84)));
    limb(start,elbow,.011-t*.005,.006-t*.002);
    limb(elbow,end,.006,.002,4);
    limb(elbow,tip,.005,.0015,4);
    const size=(tall ? .128 : .18)*(.91+.19*random())*(1-.16*t);
    if(!cut||i!==1)spray(end,size*(cut?.82:1),size*(tall?1.39:1.03),1.02+.23*t,a);
    spray(tip,size*.78,size*(tall?1.11:.82),.94+.17*t,a-.91);
  }
  spray(top,tall ? .139 : .18,.209,1.34,1.26);
  function geometry(data) {
    const g=new THREE.BufferGeometry();
    const buf=new THREE.InterleavedBuffer(new Float32Array(data),11);
    for(const [key,w,offset] of [["position",3,0],["normal",3,3],["uv",2,6],["color",3,8]])
      g.setAttribute(key,new THREE.InterleavedBufferAttribute(buf,w,offset));
    return g;
  }
  return [geometry(wood),geometry(leaves)];
}

// Projected map metres are east/north, with Three.js +Y pointing skyward.
// Group instances spatially so only the blocks in view have to be drawn.
export function decorate(scene, world) {
  const cells = new Map();
  const chunks = new THREE.Group();
  chunks.name = "Дерева, освітлення та контактна мережа";
  const foliage = [0x688641, 0x658148, 0x7b8b48, 0x879744, 0x45703b, 0x526c32, 0x8f983e];
  const metal = 0x546067, concrete = 0x9e9b8b, dark = 0x34393a;
  const v = new THREE.Vector3(), unitY = new THREE.Vector3(0, 1, 0);
  const cursor = new THREE.Object3D();
  const palette = new THREE.Color();
  let seed = 4229;
  function rand() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }

  const [trunk,crown]=treeShape(false,rand);
  const [poplar,spire]=treeShape(true,rand);
  const [stump,sprouts]=treeShape(true,rand,true);
  const {leaf,wood,litter}=treeSurfaces(rand);
  const geometry = {
    trunk,crown,poplar,spire,stump,sprouts,litter:new THREE.PlaneGeometry(1,1).rotateX(-Math.PI/2),
    chalk:trunk,chalkTall:poplar,
    pole: new THREE.CylinderGeometry(.59, 1, 1, 6, 1, true),
    arm: new THREE.CylinderGeometry(.78, 1, 1, 4, 1, true),
    fixture: new THREE.BoxGeometry(1, 1, 1),
  };
  const plain = new THREE.MeshLambertMaterial();
  // Paint the bark itself. Preserving its grain, taper and irregular foot
  // avoids a visible seam between a white cylinder and the actual trunk.
  const lime=wood.clone();
  lime.onBeforeCompile=shader=>{
    shader.vertexShader='varying float barkHeight;\n'+shader.vertexShader.replace('#include <begin_vertex>',
       '#include <begin_vertex>\nbarkHeight=(instanceMatrix*vec4(position,1.)).y;');
    shader.fragmentShader='varying float barkHeight;\n'+shader.fragmentShader.replace('#include <color_fragment>',
       '#include <color_fragment>\nfloat grit=texture2D(map,vMapUv).r; float stroke=1.-smoothstep(.69,.71,barkHeight-grit*.31); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.31+grit*.58),stroke);');
  };
  const materials={trunk:wood,poplar:wood,stump:lime,chalk:lime,chalkTall:lime,crown:leaf,spire:leaf,sprouts:leaf,litter};
  // Cut a soft sight line through foliage and lamp posts between the lens
  // and the player. Leave shadows and everything beyond the player intact.
  const focus={value:new THREE.Vector3()};
  chunks.userData.focus=focus.value;
  for(const mat of [wood,lime,leaf,plain]){
    const compile=mat.onBeforeCompile,program=mat.customProgramCacheKey();
    mat.customProgramCacheKey=()=>program+'-sight';
    mat.onBeforeCompile=(shader,renderer)=>{
      compile.call(mat,shader,renderer);
      shader.uniforms.playerView=focus;
      shader.fragmentShader='uniform vec3 playerView;\n'+shader.fragmentShader.replace('#include <clipping_planes_fragment>',`
        #include <clipping_planes_fragment>
        vec3 pt=-vViewPosition;
        float along=dot(pt,playerView)/max(dot(playerView,playerView),0.001);
        if(along>0. && along<1. && playerView.z < -0.45){
          float r=length(pt-playerView*along);
          float alpha=smoothstep(.63,1.34,r);
          float noise=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00583))));
          if(alpha<noise)discard;
        }
      `);
    };
  }

  function put(kind, color) {
    const key = Math.floor(cursor.position.x / 280) + ":" + Math.floor(-cursor.position.z / 280);
    let group = cells.get(key);
    if (!group) cells.set(key, group = {});
    cursor.updateMatrix();
    (group[kind] ??= []).push(cursor.matrix.clone(), color);
  }

  function tube(kind, color, x, y, h, X, Y, H, radius) {
    v.set(X-x, H-h, y-Y);
    const length = v.length();
    if (length < .0001) return;
    cursor.position.set((x+X)/2, (h+H)/2, -(y+Y)/2);
    cursor.scale.set(radius, length, radius);
    cursor.quaternion.setFromUnitVectors(unitY, v.normalize());
    put(kind, color);
  }

  function box(color, x, y, h, length, height, width, a) {
    cursor.position.set(x, h, -y);
    cursor.rotation.set(0, a, 0);
    cursor.scale.set(length, height, width);
    put("fixture", color);
  }

  for (const [x, y, h, c] of world.trees) {
    const bush=h<3.25,cut=c===7;
    const tall = !bush && (c === 4 || c === 1) && (h>=16 || rand()<.39);
    const color = foliage[c] ?? foliage[1];
    const bark = rand() > .13 ? 0x8c7968 : 0xc3b7a3;
    cursor.position.set(x,0,-y);
    cursor.rotation.set(0,rand()*6.283,0);
    cursor.scale.set(h*(1.04+.28*rand()),h*(tall?1.23:1),h*(1.05+.31*rand()));
    if(bush){
      cursor.position.y=-h*.57;
      cursor.scale.multiply(new THREE.Vector3(1.73,1.52,1.74));
    }else{
      const school=x>1318&&x<1479&&y>332&&y<489;
      put(cut?"stump":school?(tall?"chalkTall":"chalk"):tall?"poplar":"trunk",cut?0x6a5c4f:bark);
    }
    const tone=palette.setHex(color).offsetHSL((rand()-.5)*.036,0,(rand()-.5)*.063);
    put(cut?"sprouts":tall?"spire":"crown",tone.getHex());
    cursor.position.y=.014;
    cursor.scale.set(h*(bush?1.2:.61),1,h*(bush?1.2:.6));
    put("litter",0xffffff);
  }

  // A lamp proposed at an intersection can land in a cross street. Ignore
  // these and choose the outside edge of paired tracks for catenary masts.
  const streets = new Map();
  const cellId = (x, y) => Math.floor(x/24) + 256*Math.floor(y/24);
  const tracks = [];
  for (const road of world.roads) {
    const rail = road.kind === "tram";
    if (!rail && road.width < 5) continue;
    const margin = rail ? 1.54 : road.width * .5 + .47;
    for (let i = 1; i < road.pts.length; i++) {
      const [x, y] = road.pts[i-1], [X, Y] = road.pts[i];
      const dx = X-x, dy = Y-y, d2 = dx*dx + dy*dy;
      if (d2 < .0001) continue;
      if (rail) tracks.push([x,y,X,Y,Math.sqrt(d2)]);
      const line = [x, y, dx, dy, d2, margin];
      for (let a = Math.floor((Math.min(x,X)-margin)/24); a <= (Math.max(x,X)+margin)/24; a++) {
        for (let b = Math.floor((Math.min(y,Y)-margin)/24); b <= (Math.max(y,Y)+margin)/24; b++) {
          const key = a + 256*b;
          if (!streets.has(key)) streets.set(key, []);
          streets.get(key).push(line);
        }
      }
    }
  }
  function clear(x,y) {
    for (const [u,v,dx,dy,d2,m] of streets.get(cellId(x,y)) ?? []) {
      const f = Math.max(0, Math.min(1, ((x-u)*dx + (y-v)*dy)/d2));
      if ((x-u-f*dx)**2 + (y-v-f*dy)**2 < m*m) return false;
    }
    return true;
  }

  for (const [x,y,a,kind] of world.lights) {
    const left = a + Math.PI*.5;
    const dx = Math.cos(left), dy = Math.sin(left);
    if (kind === "rail") {
      const span = [2.88,-2.88,4.22,-4.22,5.6,-5.6].find(t => clear(x+dx*t,y+dy*t));
      if (!span) continue;
      const X = x + span*dx, Y = y + span*dy;
      tube("pole", concrete, X,Y,-.1, X,Y,7.4, .146);
      tube("arm", metal, X,Y,6.37, x,y,6.37, .062);
      tube("arm", dark, X,Y,7.27, x,y,6.38, .03);
      tube("arm", dark, x,y,6.38, x,y,5.63, .035);
      tube("arm", 0x875f3e, x,y,6.24, x,y,6.04, .084);
    } else if (clear(x,y)) {
      tube("pole", concrete, x,y,-.05, x,y,6.36, .139);
      for(let k=0;k<7;k++){
        const a=k*Math.PI/14,b=(k+1)*Math.PI/14;
        const l=2.37*(1-Math.cos(a)),r=2.37*(1-Math.cos(b));
        tube("arm",metal,x+dx*l,y+dy*l,6.1+2.02*Math.sin(a),x+dx*r,y+dy*r,6.1+2.02*Math.sin(b),.048);
      }
      box(metal, x+dx*2.51,y+dy*2.51,8.12, 1.09,.21,.445,left);
      box(0xffefc1, x+dx*2.51,y+dy*2.51,7.989, .919,.081,.382,left);
      tube("arm", 0xf0e6cf, x,y,.01, x,y,1.19, .162);
    }
  }
  // Keep the contact strip level with the pantograph even on tight curves.
  for (const [x,y,X,Y,d] of tracks) {
    tube("arm", dark, x,y,5.62, X,Y,5.62, .028);
    const count = Math.ceil(d/36);
    for (let k = 0; k < count; k++) {
      const u = x + (X-x)*k/count, v = y + (Y-y)*k/count;
      const du = (X-x)/count, dv = (Y-y)/count;
      tube("arm", metal, u,v,6.35, u+du/2,v+dv/2,6.10, .019);
      tube("arm", metal, u+du/2,v+dv/2,6.10, u+du,v+dv,6.35, .019);
      if (d > 8) tube("arm", dark, u+du/2,v+dv/2,6.10, u+du/2,v+dv/2,5.62, .016);
    }
  }

  for (const [key, group] of cells) {
    for (const [kind, entries] of Object.entries(group)) {
      const mesh = new THREE.InstancedMesh(geometry[kind],
        materials[kind] ?? plain, entries.length/2);
      mesh.name = kind + " " + key;
      for (let i = 0; i < mesh.count; i++) {
        mesh.setMatrixAt(i, entries[i*2]);
        mesh.setColorAt(i, palette.setHex(entries[i*2+1]));
      }
      mesh.castShadow = mesh.receiveShadow = kind !== "litter";
      mesh.computeBoundingSphere();
      chunks.add(mesh);
    }
  }
  scene.add(chunks);
  return chunks;
}
