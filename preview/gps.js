// Map coordinates in metres, positive Y north. The endpoints are projected
// onto segments, so the route on a long avenue never doubles back to a node.
const sq = n => n * n;
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

function projection(edge, p) {
  return Math.max(0, Math.min(1,
    ((p[0] - edge.a[0]) * edge.dx + (p[1] - edge.a[1]) * edge.dy) / edge.len2));
}

function offset2(edge, p, t) {
  return sq(edge.a[0] + edge.dx * t - p[0]) + sq(edge.a[1] + edge.dy * t - p[1]);
}

// A short access leg from a courtyard to the road should stay on the same
// side of a building. Index walls once rather than scanning every polygon.
function wallTest(world) {
  const cells = new Map();
  function eachCell(a, b, visit) {
    const x0 = Math.floor(Math.min(a[0], b[0]) / 48), x1 = Math.floor(Math.max(a[0], b[0]) / 48);
    const y0 = Math.floor(Math.min(a[1], b[1]) / 48), y1 = Math.floor(Math.max(a[1], b[1]) / 48);
    for (let i = x0; i <= x1; i++) {
      for (let j = y0; j <= y1; j++) if (visit(i * 65536 + j)) return true;
    }
    return false;
  }
  for (const poly of [...(world.buildings || []), ...(world.water || []), ...(world.solids || [])]) {
    for (let i = 0, prev = poly.length - 1; i < poly.length; prev = i++) {
      const a = poly[prev], b = poly[i];
      if (a[0] === b[0] && a[1] === b[1]) continue;
      eachCell(a, b, key => {
        if (!cells.has(key)) cells.set(key, []);
        cells.get(key).push([a, b]);
      });
    }
  }
  function turn(a, b, c) {
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  }
  return (a, b) => eachCell(a, b, key => {
    const walls = cells.get(key);
    if (!walls) return false;
    for (const [c, d] of walls) {
      // OSM sometimes routes through an arch whose endpoints both lie on
      // facade vertices. The preview collision polygons have no such holes.
      if (Math.max(a[0], b[0]) < Math.min(c[0], d[0]) || Math.min(a[0], b[0]) > Math.max(c[0], d[0]) ||
          Math.max(a[1], b[1]) < Math.min(c[1], d[1]) || Math.min(a[1], b[1]) > Math.max(c[1], d[1])) continue;
      if (turn(a, b, c) * turn(a, b, d) <= 0 && turn(c, d, a) * turn(c, d, b) <= 0) return true;
    }
    return false;
  });
}

// Run Dijkstra from both ends of the destination segment. Only rebuild when
// the destination changes. Movement updates require a snap and a parent walk.
function directions(nodes, goal) {
  const cost = new Float64Array(nodes.length).fill(Infinity);
  const next = new Int32Array(nodes.length).fill(-1);
  const heap = [];
  function push(id, value, parent) {
    if (value >= cost[id]) return;
    cost[id] = value;
    next[id] = parent;
    let i = heap.length;
    while (i && heap[(i - 1) >> 1][0] > value) {
      heap[i] = heap[(i - 1) >> 1];
      i = (i - 1) >> 1;
    }
    heap[i] = [value, id];
  }
  push(goal.edge.u, goal.edge.length * goal.t, -1);
  push(goal.edge.v, goal.edge.length * (1 - goal.t), -1);
  while (heap.length) {
    const [value, id] = heap[0], tail = heap.pop();
    if (heap.length) {
      let i = 0;
      while (2 * i + 1 < heap.length) {
        let k = 2 * i + 1;
        if (k + 1 < heap.length && heap[k + 1][0] < heap[k][0]) k++;
        if (heap[k][0] >= tail[0]) break;
        heap[i] = heap[k];
        i = k;
      }
      heap[i] = tail;
    }
    if (cost[id] !== value) continue;
    for (const [peer, length] of nodes[id].links) push(peer, value + length, id);
  }
  return { cost, next };
}

export function makeGPS(world) {
  const blocked = wallTest(world);
  const byPoint = new Map(), nodes = [], edges = [], named = [];
  function vertex(p) {
    const key = p[0] + ',' + p[1];
    if (!byPoint.has(key)) {
      byPoint.set(key, nodes.length);
      nodes.push({ p, links: [], group: -1 });
    }
    return byPoint.get(key);
  }
  for (const road of world.roads) {
    if (road.width < 5) continue;
    for (let i = 1; i < road.pts.length; i++) {
      const a = road.pts[i - 1], b = road.pts[i];
      const dx = b[0] - a[0], dy = b[1] - a[1], len2 = dx * dx + dy * dy;
      if (len2 < 0.0001 || blocked(a, b)) continue;
      const u = vertex(a), v = vertex(b), length = Math.sqrt(len2);
      const e = { a, b, dx, dy, len2, length, u, v, road };
      edges.push(e);
      if (road.name) named.push(e);
      nodes[u].links.push([v, length]);
      nodes[v].links.push([u, length]);
    }
  }
  // Ignore parking aisle fragments and dead ends cut off by the map bounds.
  let main = -1, largest = 0;
  for (let i = 0; i < nodes.length; i++) {
    if (nodes[i].group !== -1) continue;
    const todo = [i];
    nodes[i].group = i;
    for (let k = 0; k < todo.length; k++) {
      for (const [v] of nodes[todo[k]].links) {
        if (nodes[v].group !== -1) continue;
        nodes[v].group = i;
        todo.push(v);
      }
    }
    if (todo.length > largest) { main = i; largest = todo.length; }
  }
  const connected = edges.filter(e => nodes[e.u].group === main);
  function snap(p) {
    let best = Infinity, result = null;
    // Test the nearest projection first. Only search alternatives behind a wall.
    let nearest;
    for (const edge of connected) {
      const t = projection(edge, p), d2 = offset2(edge, p, t);
      if (d2 < best) { nearest = edge; best = d2; }
    }
    if (!nearest) return null;
    function candidate(edge) {
      const t = projection(edge, p);
      const q = [edge.a[0] + edge.dx * t, edge.a[1] + edge.dy * t];
      return { edge, t, q, clear: !blocked(p, q) };
    }
    const first = candidate(nearest);
    if (first.clear) return first;
    best = 160 * 160;
    for (const edge of connected) {
      const d2 = offset2(edge, p, projection(edge, p));
      if (d2 >= best) continue;
      const hit = candidate(edge);
      if (hit.clear) { result = hit; best = d2; }
    }
    return result || first;
  }

  let cached;
  function route(x, y, tx, ty) {
    const here = [x, y], end = [tx, ty];
    if (distance(here, end) < 12 && !blocked(here, end)) return [here, end];
    const start = snap(here);
    if (!start) return [];
    if (!cached || cached.x !== tx || cached.y !== ty) {
      const goal = snap(end);
      cached = { x: tx, y: ty, goal, ...directions(nodes, goal) };
    }
    const { goal, next, cost } = cached;
    const path = [];
    const add = p => { if (!path.length || distance(path[path.length - 1], p) > 0.01) path.push(p); };
    if (start.clear) add(here);
    add(start.q);
    if (start.edge !== goal.edge) {
      const { u, v, length } = start.edge;
      let node = cost[u] + length * start.t <= cost[v] + length * (1 - start.t) ? u : v;
      while (node >= 0) { add(nodes[node].p); node = next[node]; }
    }
    add(goal.q);
    if (goal.clear) add(end);
    return path;
  }

  function street(x, y) {
    const p = [x, y];
    if (world.start && distance(p, world.start) < 62) return 'Дунайська, 45';
    let primary = null, primaryDist = 20 * 20, close = null, closeDist = 38 * 38;
    for (const edge of named) {
      const d = offset2(edge, p, projection(edge, p));
      if (d < closeDist) { close = edge.road; closeDist = d; }
      if (d < primaryDist && edge.road.width >= 10 && !edge.road.name.includes('провулок')) {
        primary = edge.road;
        primaryDist = d;
      }
    }
    const road = primary || close;
    if (road) {
      if ([27107514,27158204].includes(road.id))return 'Волзька (Андріївська)';
      if (road.id===27158203)return 'Невська (Вечірня)';
      if (road.id===27277581)return 'Подільська (Малофєєва)';
      if (/Чорновола|Уральська/.test(road.name)) return 'Уральська (Чорновола)';
      return road.name.replace(/^вулиця | вулиця$/g, '');
    }
    let nearest = '', limit = 75;
    for (const place of world.places || []) {
      const d = distance(p, place);
      if (d < limit) { limit = d; nearest = place[3].split(' • ')[0]; }
    }
    return nearest || (x > 1400 && y < 1250 ? 'БАМ' : 'Соцмісто');
  }
  return { route, street };
}
