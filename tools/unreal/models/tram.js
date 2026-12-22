import * as THREE from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { transitDetails } from "./bus.js";

let sequence = 0;
// Ground is Y=0. The driver's cab faces -Z, the boarding side faces +X.
export function makeTram(number = (++sequence % 2 ? 2020 : 2022)) {
  const tram = new THREE.Group();
  tram.name = 'Трамвай №2 · вагон ' + number;
  const {place,finish} = transitDetails(tram,'2',number);
  const red = number===2020 ? 0xb42220 : 0xba2e28;
  const vermilion = number===2020 ? 0xd1352c : 0xde4332, cream = 0xf8edd7;
  const trim = 0x262d30, steel = 0x677378, silver = 0xc2c7be;
  const glass = 0x25465a, sky = 0x7395a1, amber = 0xff931c;
  const body = [], lamps = [];
  const up = new THREE.Vector3(0, 1, 0);

  function paint(geometry, color, batch = body) {
    const g = geometry.index ? geometry.toNonIndexed() : geometry;
    if (g !== geometry) geometry.dispose();
    g.deleteAttribute("uv");
    const rgb = new THREE.Color(color);
    const n = g.getAttribute("position").count;
    const colors = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) rgb.toArray(colors, 3 * i);
    g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    batch.push(g);
  }

  function box(color, x, y, z, width, height, depth, batch) {
    paint(new THREE.BoxGeometry(width, height, depth).translate(x, y, z), color, batch);
  }

  function pipe(color, a, b, radius, sides = 8, batch) {
    const start = new THREE.Vector3(...a), end = new THREE.Vector3(...b);
    const axis = end.clone().sub(start);
    const g = new THREE.CylinderGeometry(radius, radius, axis.length(), sides);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(up, axis.normalize()));
    const midpoint = start.lerp(end, .5);
    paint(g.translate(midpoint.x, midpoint.y, midpoint.z), color, batch);
  }

  function quad(color, a, b, c, d) {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute([a, b, c, a, c, d].flat(), 3));
    g.computeVertexNormals();
    paint(g, color);
  }

  // The cut corners and raked cab keep the angular silhouette of the local
  // T6A5 cars. Roof and skirt taper separately from the window band.
  function ring(y, x, z, bevel) {
    const quarter = [[x - bevel,y,z], [x,y,z-bevel*1.34]];
    const side = [...quarter, ...quarter.slice().reverse().map(([u,v,w]) => [u,v,-w])];
    return [...side, ...side.slice().reverse().map(([u,v,w]) => [-u,v,w])];
  }

  function band(color, base, top) {
    const low = ring(...base), high = ring(...top);
    low.forEach((p, i) => {
      const j = (i + 1) % low.length;
      quad(color, p, low[j], high[j], high[i]);
    });
  }

  const skirt = [.53, 1.185, 6.67, .32], bow = [.96, 1.23, 6.88, .31];
  const belt = [1.46, 1.24, 6.90, .32], sill = [1.55, 1.235, 6.87, .32];
  const rail = [2.66, 1.215, 6.55, .29], roof = [2.96, 1.18, 6.44, .30];
  const crown = [3.13, 1.025, 6.24, .31];
  const rim=[.663,1.201,6.735,.314];
  band(0x565559, skirt, rim);
  band(red, rim, bow);
  band(vermilion, bow, belt);
  band(cream, belt, sill);
  band(cream, sill, rail);
  band(red, rail, roof);
  band(steel, roof, crown);
  const cap = new THREE.BufferGeometry();
  const perimeter = ring(...crown);
  cap.setAttribute("position", new THREE.Float32BufferAttribute(perimeter.flatMap((p, i) =>
    [0, crown[0], 0, ...p, ...perimeter[(i + 1) % perimeter.length]]), 3));
  cap.computeVertexNormals();
  paint(cap, 0x899497);
  box(trim, 0, .55, 0, 2.22, .38, 12.25);
  box(steel, 0, .30, 0, 1.58, .38, 4.4);

  // The front and rear windscreens lie on angled planes. Leave the gasket
  // exposed around the edge of the interior and around the rear window.
  for (const end of [-1, 1]) {
    const nose = end < 0;
    const zAt = y => end * (6.884 - (y - 1.55) * .288);
    function cabPane(color, x1, x2, floor, ceil, offset) {
      const bottom = zAt(floor) + end * offset, top = zAt(ceil) + end * offset;
      quad(color, [x1, floor, bottom], [x2, floor, bottom], [x2, ceil, top], [x1, ceil, top]);
    }
    cabPane(trim,-.916,.916,1.56,2.656,.014);
    place(nose?'cab':'glass3',0,2.107,6.758*end,1.77,1.035,nose?Math.PI:0,-.28);
    for (const s of [-1, 1]) {
      if (nose) {
        pipe(trim, [.46*s-.156, 1.594, -6.925], [.46*s+.013, 2.047, -6.8], .015);
        pipe(trim, [.46*s-.174, 1.768, -6.886], [.46*s+.218, 2.337, -6.704], .019);
      }
      const x = s*.683;
      box(trim,x,1.081,6.883*end,.408,.237,.074);
      box(silver,x,1.08,6.927*end,.37,.184,.028);
      box(nose?0xffe387:0xed3322,s*.634,1.08,6.952*end,.236,.137,.025,lamps);
      box(amber,s*.831,1.08,6.952*end,.067,.137,.025,lamps);
      box(cream,.884*s,2.806,6.51*end,.061,.052,.064,lamps);
    }
    box(trim, 0, .757, 6.799*end, 1.93, .156, .24);
    box(silver, 0, .775, 6.93*end, 1.808, .035, .027);
    box(trim, 0, .423, 6.678*end, .254, .15, .44);
    box(0x625c52, 0,.452,6.935*end,.375,.17,.115);
    box(trim,0,.452,7.002*end,.193,.079,.036);
    for(const s of [-1,1]) {
      pipe(steel,[s*.31,.667,6.712*end],[s*.129,.481,6.91*end],.032);
      pipe(trim,[s*.568,.656,6.745*end],[s*.361,.372,6.767*end],.033);
    }
    box(trim, 0, 2.794, 6.553*end, 1.57, .363, .124);
    place('front',0,2.794,6.623*end,1.497,.318,nose?Math.PI:0);
    place('number',0,1.218,6.914*end,.684,.224,nose?Math.PI:0);
    if(nose) place('mark',.702,1.737,-6.882,.214,.109,Math.PI,-.28);
  }

  for (const side of [-1, 1]) {
    box(cream, 1.212*side, .79, 0, .031, .061, 12.60);
    box(trim, 1.238*side, 1.5, 0, .042, .037, 12.82);
    box(silver, 1.186*side, 2.941, 0, .043, .044, 12.12);
    place('number',side*1.252,1.226,1.146,.709,.233,side*Math.PI/2);
    place('side',side*1.289,1.91,-4.58,.92,.204,side*Math.PI/2);
    for (let i = -5; i <= 5; i++) {
      const z = i * 1.145;
      if (side === 1 && i % 5 === 0) {
        box(trim, 1.245, 1.542, z, .049, 2.25, 1.112);
        for (const pane of [-1.5, -.5, .5, 1.5]) {
          const at = z + pane * .265;
          box(cream, 1.28, 1.565, at, .035, 2.096, .238);
          box(red, 1.303, .94, at, .016, .706, .207);
          box(glass, 1.303, 1.948, at, .016, 1.10, .177);
          box(sky, 1.316, 2.39, at, .012, .18, .177);
          box(trim,1.317,1.207,at,.024,.063,.102);
        }
        box(steel, 1.269, .421, z, .14, .059, 1.1);
        box(amber, 1.234, 2.762, z, .062, .07, .102, lamps);
      } else {
        box(trim, side*1.228, 2.118, z, .049, 1.036, 1.038);
        box(glass, side*1.255, 2.115, z, .013, .951, .959);
        place('glass'+((i+5)%4),side*1.265,2.108,z,.956,.938,side*Math.PI/2);
        box(trim, side*1.279, 2.323, z, .012, .028, .96);
        box(trim, side*1.279, 2.455, z, .012, .263, .028);
        box(0xa12923, side*1.233, 1.122, z+.559,.013,.549,.014);
        place('wear',side*1.244,.98,z,1.124,.31,side*Math.PI/2);
        if (i % 3 === 1) {
          for (let k = 0; k < 6; k++) {
            box(0x903126, side*1.233, 1.014 + k*.047, z, .024, .021, .59);
          }
        }
      }
    }
    for (const bogie of [-3.76, 3.76]) {
      box(trim, .861*side, .466, bogie, .17, .271, 2.29);
      for (const dz of [-.786, .786]) {
        const z = bogie + dz;
        pipe(0x353b3f,[.694*side,.371,z],[.826*side,.371,z],.376,24);
        pipe(steel,[.826*side,.371,z],[.865*side,.371,z],.314,18);
        pipe(trim,[.865*side,.371,z],[.945*side,.371,z],.243,16);
        pipe(0x776654,[.93*side,.371,z],[1.02*side,.371,z],.165,8);
        pipe(silver,[1.02*side,.371,z],[1.073*side,.371,z],.077,10);
        pipe(0x6a635e,[.71*side,.371,z],[0,.371,z],.095);
      }
      box(0x554c46, side*.97, .341, bogie, .079, .141, 1.38);
      box(steel,side*.796,.168,bogie,.129,.103,.723);
      for(const d of [-.38,.38]) for(let k=0;k<4;k++) {
        const y=.396+.041*k;
        pipe(k%2?0x766656:0x403f3e,[1.01*side,y,bogie+d],[1.01*side,y+.04,bogie+d],.116,8);
      }
    }
    pipe(trim, [1.18*side, 2.58, -6.05], [1.465*side, 2.515, -6.53], .024);
    box(trim, 1.46*side, 2.40, -6.532, .147, .266, .081);
    box(silver, 1.46*side, 2.4, -6.484, .116, .222, .015);
  }

  // The track heads and traffic origin share +.122 m. The contact strip
  // meets the lower edge of the 5.62 m wire, with horns on both ends.
  for (const z of [-4.71, -.95, 1.35, 3.37, 5.11]) {
    box(steel, 0, 3.196, z, 1.028, .14, .78);
    box(silver, 0, 3.274, z, 1.061, .042, .807);
    for(let i=-3;i<=3;i++) box(0x4f5753,0,3.305,z+i*.089,.939,.029,.027);
  }
  const base = -2.81;
  box(trim, 0, 3.226, base, 1.25, .21, 1.03);
  for (const x of [-.427, .427]) {
    for (const arm of [-1, 1]) {
      const joint = [x, 4.371, base + arm*1.46];
      pipe(trim, [x, 3.33, base + arm*.41], joint, .045);
      pipe(steel, joint, [.71*x, 5.411, base + arm*.088], .034);
      pipe(0x514539,[x,3.26,base+arm*.41],[x,3.452,base+arm*.41],.081);
      pipe(silver,[x,3.435,base+arm*.512],[x,3.616,base+arm*.709],.066);
    }
  }
  for (const sign of [-1, 1]) {
    pipe(trim, [-.427, 4.371, base+sign*1.46], [.427, 4.371, base+sign*1.46], .033);
    pipe(trim, [-.79, 5.443, base+sign*.093], [.79, 5.443, base+sign*.093], .032);
    pipe(steel, [sign*.78, 5.443, base-.093], [sign*.78, 5.443, base+.093], .031);
    pipe(steel, [sign*.78, 5.443, base], [sign*1.03, 5.293, base], .029);
    pipe(trim,[-.427,3.348,base+sign*.41],[.427,4.371,base+sign*1.46],.016);
  }

  for (const [parts, material] of [
    [body, new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide,
      roughness: .74, metalness: .076 })],
    [lamps, new THREE.MeshBasicMaterial({ vertexColors: true })]
  ]) {
    const mesh = new THREE.Mesh(mergeGeometries(parts), material);
    mesh.castShadow = mesh.receiveShadow = parts === body;
    tram.add(mesh);
    for (const part of parts) part.dispose();
  }

  finish();
  return tram;
}
