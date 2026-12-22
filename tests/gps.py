"""Check the actual map and JS navigator. Run python tests/gps.py after build.

Uses Node to call the same ES module as the preview. Shapely checks the result
independently against polygon interiors and boundaries, including building arches.
"""

import json
import math
import subprocess
from pathlib import Path

from shapely import LineString, Polygon, STRtree

ROOT = Path(__file__).resolve().parents[1]

NODE_TEST = """
import { readFileSync } from "node:fs";
const source = readFileSync("build/world.js", "utf8");
const world = JSON.parse(source.slice(source.indexOf("=") + 1, source.lastIndexOf(";")));
const gps = readFileSync("preview/gps.js").toString("base64");
const { makeGPS } = await import("data:text/javascript;base64," + gps);
const { route, street } = makeGPS(world);
const paths = [];
for (const [j, [tx, ty]] of world.places.entries()) {
  for (const [i, [x, y]] of world.places.entries()) {
    paths.push([i, j, route(x, y, tx, ty)]);
  }
}
const labels = [street(...world.start), street(400, 1804)];
console.log(JSON.stringify({
  paths, labels, places: world.places,
  obstacles: world.buildings.concat(world.water,world.solids)
}));
"""


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks")
    data = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", NODE_TEST], cwd=ROOT
        )
    )
    assert data["labels"] == ["Дунайська, 45", "Уральська (Чорновола)"]
    places = data["places"]
    assert len(places) >= 15
    polygons = [Polygon(points).buffer(0) for points in data["obstacles"]]
    blockers = STRtree(polygons)
    distances = {}
    for i, j, path in data["paths"]:
        desc = f"{places[i][2]} -> {places[j][2]}"
        assert path and math.dist(path[0], places[i][:2]) < 0.01, desc
        assert math.dist(path[-1], places[j][:2]) < 0.01, desc
        if i == j:
            continue
        line = LineString(path)
        hits = blockers.query(line, predicate="intersects")
        assert not len(hits), f"{desc} crosses obstacle(s) {hits}"
        distances[i, j] = line.length
        if (j, i) in distances:
            assert math.isclose(line.length, distances[j, i], abs_tol=0.01), desc
    assert len(distances) == len(places) * (len(places) - 1)
    print(
        f"PASS {len(data['paths'])} endpoint pairs, {len(distances)} routes clear of buildings, fences and water"
    )


if __name__ == "__main__":
    main()
