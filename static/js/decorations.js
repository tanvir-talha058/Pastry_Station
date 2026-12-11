/* The decorations in the design library that can be shown on the 3D cake.
   Each returns things to stand on the cake, and may change the cake itself:
   `bare` hides the cream dollops, `tall` gives the camera room above, `floor` lifts the writing. */
import * as THREE from "three";

const TOP = 0.86;
const TAU = Math.PI * 2;

function randomiser(seed) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
}

const paint = (colour, extra) => new THREE.MeshStandardMaterial({ color: colour, roughness: 0.5, ...extra });
const gold = () => paint("#f0c975", { metalness: 0.5, roughness: 0.3 });
const tint = (colour, to, how) => "#" + new THREE.Color(colour).lerp(new THREE.Color(to), how).getHexString();

function solid(geometry, material) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}
function group(...parts) {
  const all = new THREE.Group();
  all.add(...parts);
  return all;
}
/* Stand something on the cake at this angle (0 is the front) and distance from the middle. */
function at(thing, a, r, y = TOP) {
  thing.position.set(Math.sin(a) * r, y, Math.cos(a) * r);
  return thing;
}

/* Several shapes as one. Each is [geometry, shade], darker below 1. */
function merge(parts) {
  const position = [];
  const normal = [];
  const colour = [];
  const index = [];
  for (const [geometry, shade] of parts) {
    const base = position.length / 3;
    position.push(...geometry.attributes.position.array);
    normal.push(...geometry.attributes.normal.array);
    for (let i = 0; i < geometry.attributes.position.count; i++) colour.push(shade, shade, shade);
    for (const i of geometry.index.array) index.push(base + i);
    geometry.dispose();
  }
  const whole = new THREE.BufferGeometry();
  whole.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
  whole.setAttribute("normal", new THREE.Float32BufferAttribute(normal, 3));
  whole.setAttribute("color", new THREE.Float32BufferAttribute(colour, 3));
  whole.setIndex(index);
  return whole;
}

function petal(r, h, wide, open) {
  const points = [];
  const faces = [];
  const [across, up] = [8, 8];
  for (let i = 0; i <= across; i++) {
    const u = (i / across) * 2 - 1;
    for (let j = 0; j <= up; j++) {
      const v = j / up;
      const lip = Math.max(0, v - 0.72);
      const angle = u * wide * (0.55 + 0.45 * Math.sin(v * 2.2));
      const away = r * (0.22 + 0.78 * Math.pow(v, 0.6)) + open * v * v + lip * r * 0.9;
      const y = h * v * (1 - 0.2 * u * u * v) - lip * h * 0.75;
      points.push(Math.sin(angle) * away, y, Math.cos(angle) * away);
      if (i < across && j < up) {
        const p = i * (up + 1) + j;
        faces.push(p, p + up + 1, p + 1, p + 1, p + up + 1, p + up + 2);
      }
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  geometry.setIndex(faces);
  geometry.computeVertexNormals();
  return geometry;
}

function roseGeometry() {
  const parts = [];
  const layers = [[0.03, 0.15, 2.4, 0, 2, 0.9], [0.062, 0.155, 1.25, 0.005, 3, 0.96], [0.1, 0.14, 0.95, 0.018, 4, 1.02], [0.14, 0.115, 0.82, 0.03, 5, 1.1], [0.165, 0.085, 0.74, 0.045, 6, 1.16]];
  layers.forEach(([r, h, wide, open, count, shade], layer) => {
    for (let i = 0; i < count; i++) {
      parts.push([petal(r, h, wide, open).rotateY((i / count) * TAU + layer * 0.7), shade]);
    }
  });
  return merge(parts).scale(1.12, 1.55, 1.12);
}

function leafGeometry() {
  const geometry = new THREE.PlaneGeometry(0.3, 0.16, 10, 6);
  const place = geometry.attributes.position;
  for (let i = 0; i < place.count; i++) {
    const t = place.getX(i) / 0.15;
    const s = place.getY(i) / 0.08;
    const width = 0.075 * Math.pow(Math.max(0, 1 - t * t), 0.75) * (1 - 0.25 * t);
    place.setXYZ(i, t * 0.15, 0.03 * Math.abs(s) - 0.035 * t * t, s * width);
  }
  geometry.computeVertexNormals();
  return geometry;
}

function rosesAndLeaves(colour, spots, leaves) {
  const shape = roseGeometry();
  const random = randomiser(5);
  const materials = [colour, tint(colour, "#ffffff", 0.4), tint(colour, "#5c1030", 0.08)].map((c) =>
    paint(c, { vertexColors: true, side: THREE.DoubleSide, roughness: 0.62 }),
  );
  const things = spots.map(([a, r, size, y = TOP], i) => {
    const rose = at(solid(shape, materials[i % 3]), a, r, y);
    rose.rotation.set((random() - 0.5) * 0.35, random() * 6, (random() - 0.5) * 0.35);
    rose.scale.setScalar(size);
    return rose;
  });
  const leaf = leafGeometry();
  const green = ["#7f9f76", "#9cb58c"].map((c) => paint(c, { side: THREE.DoubleSide, roughness: 0.7 }));
  leaves.forEach(([a, r, turn, y = TOP], i) => {
    const one = at(solid(leaf, green[i % 2]), a, r, y + 0.06);
    one.rotation.set(0.25, a - Math.PI / 2 + turn, 0.25);
    things.push(one);
  });
  return things;
}

/* A flat outline given some thickness. */
function cutout(points, depth = 0.05, round = 0.012) {
  const geometry = new THREE.ExtrudeGeometry(points, { depth, bevelEnabled: true, bevelSize: round, bevelThickness: round, bevelSegments: 3, curveSegments: 20 });
  geometry.center();
  return geometry;
}
function star(size) {
  const shape = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? size * 0.45 : size;
    const a = (i / 10) * TAU;
    shape[i ? "lineTo" : "moveTo"](Math.sin(a) * r, Math.cos(a) * r);
  }
  shape.closePath();
  return shape;
}
function heart(s) {
  const shape = new THREE.Shape();
  shape.moveTo(0, -s);
  shape.bezierCurveTo(-s * 0.35, -s * 0.55, -s * 1.1, -s * 0.2, -s * 1.1, s * 0.35);
  shape.bezierCurveTo(-s * 1.1, s * 0.95, -s * 0.25, s * 1.05, 0, s * 0.45);
  shape.bezierCurveTo(s * 0.25, s * 1.05, s * 1.1, s * 0.95, s * 1.1, s * 0.35);
  shape.bezierCurveTo(s * 1.1, -s * 0.2, s * 0.35, -s * 0.55, 0, -s);
  return shape;
}
function crescent(s) {
  const shape = new THREE.Shape();
  shape.absarc(0, 0, s, 0.75, TAU - 0.75, false);
  shape.absarc(s * 0.46, 0, s * 0.74, TAU - 1.16, 1.16, true);
  return shape;
}
/* A topper: something held up on a stick. */
function topper(geometry, material, height, stick) {
  const face = solid(geometry, material);
  face.position.y = height;
  const rod = solid(new THREE.CylinderGeometry(0.008, 0.008, height, 8), stick || paint("#f7efe2"));
  rod.position.y = height / 2;
  return group(face, rod);
}

function many(geometry, colours, count, place) {
  const mesh = new THREE.InstancedMesh(geometry, paint("#ffffff", { roughness: 0.4 }), count);
  const dummy = new THREE.Object3D();
  for (let i = 0; i < count; i++) {
    dummy.rotation.set(0, 0, 0);
    dummy.scale.setScalar(1);
    place(dummy, i);
    dummy.updateMatrix();
    mesh.setMatrixAt(i, dummy.matrix);
    mesh.setColorAt(i, new THREE.Color(colours[i % colours.length]));
  }
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}
function beads(colour, count, r, y, size) {
  return many(new THREE.SphereGeometry(size, 14, 10), [colour], count, (d, i) => {
    const a = (i / count) * TAU;
    d.position.set(Math.sin(a) * r, y, Math.cos(a) * r);
  });
}
/* Spots along the back of the cake, so the front stays clear for writing. */
function arc(count, from, to, put) {
  return Array.from({ length: count }, (_, i) => put(from + ((to - from) * i) / (count - 1), i));
}

function strawberry() {
  const profile = [[0, 0], [0.028, 0.012], [0.06, 0.05], [0.084, 0.1], [0.088, 0.135], [0.07, 0.168], [0.035, 0.182], [0, 0.185]];
  const curve = new THREE.SplineCurve(profile.map(([x, y]) => new THREE.Vector2(x, y)));
  const points = curve.getPoints(20).map((p) => new THREE.Vector2(Math.max(0, p.x), p.y));
  const skin = new THREE.LatheGeometry(points, 24);
  const seeds = many(new THREE.SphereGeometry(0.006, 6, 5), ["#f3d58a"], 34, (d, i) => {
    const t = 0.16 + 0.62 * ((i * 0.618) % 1);
    const p = curve.getPoint(t);
    const a = i * 2.4;
    d.position.set(Math.sin(a) * p.x, p.y, Math.cos(a) * p.x);
  });
  return (colour) => {
    const berry = group(solid(skin, paint(colour, { roughness: 0.28 })), seeds.clone());
    const calyx = new THREE.ConeGeometry(0.02, 0.085, 5);
    const green = paint("#789a62", { roughness: 0.7 });
    for (let i = 0; i < 6; i++) {
      const tip = new THREE.Mesh(calyx, green);
      tip.position.set(Math.sin(i * 1.05) * 0.035, 0.187, Math.cos(i * 1.05) * 0.035);
      tip.rotation.set(1.45 * Math.cos(i * 1.05), 0, -1.45 * Math.sin(i * 1.05));
      berry.add(tip);
    }
    return berry;
  };
}

function macaron() {
  const shell = new THREE.LatheGeometry([[0, 0.075], [0.05, 0.073], [0.1, 0.06], [0.128, 0.036], [0.13, 0.026], [0.12, 0.024], [0.132, 0.018], [0.126, 0.012], [0, 0.012]].map(([x, y]) => new THREE.Vector2(x, y)), 36);
  const lower = shell.clone().rotateX(Math.PI);
  const filling = new THREE.CylinderGeometry(0.114, 0.114, 0.03, 32);
  return (colour) => {
    const outside = paint(colour, { roughness: 0.7, side: THREE.DoubleSide });
    return group(solid(shell, outside), solid(lower, outside), solid(filling, paint(tint(colour, "#fffaf0", 0.72))));
  };
}

function butterfly(colour, size) {
  const wing = new THREE.Shape();
  wing.moveTo(0, -0.02);
  wing.bezierCurveTo(0.05, 0.16, 0.2, 0.24, 0.23, 0.14);
  wing.bezierCurveTo(0.25, 0.05, 0.16, 0.01, 0.1, 0);
  wing.bezierCurveTo(0.2, -0.04, 0.17, -0.17, 0.1, -0.17);
  wing.bezierCurveTo(0.05, -0.17, 0.01, -0.08, 0, -0.02);
  const shape = new THREE.ExtrudeGeometry(wing, { depth: 0.006, bevelEnabled: false, curveSegments: 12 });
  const skin = paint(colour, { side: THREE.DoubleSide, roughness: 0.45 });
  const right = new THREE.Group();
  right.add(solid(shape, skin));
  right.rotation.y = -0.75;
  const left = new THREE.Group();
  left.add(solid(shape, skin));
  left.scale.x = -1;
  left.rotation.y = 0.75;
  const body = solid(new THREE.CapsuleGeometry(0.011, 0.16, 4, 8), gold());
  const all = group(right, left, body);
  all.scale.setScalar(size);
  all.userData.flutter = [right, left];
  return all;
}

const LOOKS = {
  roses(colour) {
    const spots = [[2.1, 0.74, 0.78], [2.5, 0.7, 1.08], [2.98, 0.68, 1.3], [3.5, 0.7, 1.15], [3.98, 0.72, 0.95], [4.38, 0.76, 0.72], [2.75, 0.55, 0.62], [3.28, 0.55, 0.68], [0.62, 0.8, 0.62], [0.28, 0.86, 0.46]];
    const leaves = [[1.82, 0.8, 1.4], [2.3, 0.94, 0.2], [2.75, 0.96, -0.2], [3.25, 0.97, 0.2], [3.75, 0.95, -0.2], [4.2, 0.92, 0.2], [4.65, 0.8, -1.4], [0.9, 0.82, 1.3], [0.05, 0.86, -1.3]];
    const things = rosesAndLeaves(colour, spots, leaves);
    things.push(
      ...arc(9, 1.7, 4.8, (a, i) => at(solid(new THREE.SphereGeometry(0.032, 14, 10), paint("#fffaf2", { roughness: 0.25 })), a, 0.62 + (i % 2) * 0.1, TOP + 0.03)),
    );
    return { things, bare: true, tall: 0.12 };
  },

  berries(colour) {
    const berry = strawberry();
    const blue = new THREE.SphereGeometry(0.062, 18, 14);
    const crown = new THREE.TorusGeometry(0.022, 0.008, 6, 10);
    const inks = [paint("#4c587e", { roughness: 0.55 }), paint("#5f6b93", { roughness: 0.55 })];
    const cream = paint("#fffaf2", { roughness: 0.5 });
    const random = randomiser(9);
    const things = arc(13, 1.75, 4.6, (a, i) => {
      const one = at(berry(i % 3 ? colour : tint(colour, "#ffffff", 0.12)), a, i % 2 ? 0.56 : 0.78, TOP + 0.045);
      one.rotation.set((random() - 0.5) * 1.6, random() * 6, (random() - 0.5) * 1.6);
      one.scale.setScalar(0.95 + random() * 0.4);
      return one;
    });
    things.push(
      ...arc(22, 1.6, 4.75, (a, i) => {
        const ring = new THREE.Mesh(crown, inks[0]);
        ring.position.y = 0.058;
        ring.rotation.x = Math.PI / 2;
        const one = at(group(solid(blue, inks[i % 2]), ring), a, 0.43 + random() * 0.46, TOP + 0.05 + random() * 0.05);
        one.rotation.set(random() - 0.5, 0, random() - 0.5);
        return one;
      }),
    );
    const leaf = leafGeometry();
    const green = paint("#86a679", { side: THREE.DoubleSide });
    for (const a of [1.6, 2.2, 3.1, 3.9, 4.7]) {
      const one = at(solid(leaf, green), a, 0.82, TOP + 0.13);
      one.rotation.set(0.5, a - Math.PI / 2, 0.5);
      one.scale.setScalar(0.75);
      things.push(one);
    }
    const drop = new THREE.SphereGeometry(0.05, 16, 12).scale(1, 0.85, 1);
    things.push(...arc(9, -1.35, 1.35, (a) => at(solid(drop, cream), a, 0.83, TOP + 0.03)));
    return { things, bare: true, tall: 0.12 };
  },

  macarons(colour) {
    const make = macaron();
    const set = [colour, tint(colour, "#ffffff", 0.45), "#f6dfb0", "#cfe0c9", tint(colour, "#e9d4f0", 0.6)];
    const things = arc(9, 1.45, 4.85, (a, i) => {
      const one = make(set[i % set.length]);
      one.rotation.set(Math.PI / 2 - 0.35, 0, 0);
      const stand = at(group(one), a, 0.77, TOP + 0.12);
      stand.rotation.y = a + Math.PI;
      return stand;
    });
    [[0.75, 0.83, 0.07], [0.42, 0.88, 0.07], [0.6, 0.85, 0.215], [-0.8, 0.86, 0.07]].forEach(([a, r, y], i) => {
      const one = at(make(set[(i + 1) % set.length]), a, r, TOP + y);
      one.rotation.set((i % 2) * 0.12, 0, 0.08);
      things.push(one);
    });
    const roses = rosesAndLeaves(tint(colour, "#ffffff", 0.55), [[2.85, 0.58, 0.6], [3.45, 0.58, 0.66], [-0.5, 0.86, 0.5]], [[2.5, 0.56, 0.9], [3.8, 0.56, -0.9], [-0.28, 0.84, -1]]);
    things.push(...roses, beads("#fffaf2", 40, 1.02, 0.42, 0.016));
    return { things, bare: true, tall: 0.15 };
  },

  gilded(colour) {
    const metal = gold();
    const random = randomiser(21);
    const ball = new THREE.SphereGeometry(1, 26, 18);
    const plain = paint(colour, { roughness: 0.3 });
    const pale = paint(tint(colour, "#ffffff", 0.55), { roughness: 0.3 });
    const things = arc(16, 1.5, 4.8, (a, i) => {
      const size = 0.062 + random() * 0.07;
      const one = at(solid(ball, [plain, metal, pale][i % 3]), a, 0.6 + (i % 2) * 0.2 + random() * 0.06, TOP + size * 0.9);
      one.scale.setScalar(size);
      return one;
    });
    [[0.5, 0.1], [0.72, 0.062], [0.34, 0.05], [-0.62, 0.07]].forEach(([a, size], i) => {
      const one = at(solid(ball, [metal, plain, pale][i % 3]), a, 0.84, TOP + size);
      one.scale.setScalar(size);
      things.push(one);
    });
    const sail = new THREE.Shape();
    sail.moveTo(-0.17, 0);
    sail.bezierCurveTo(-0.22, 0.22, -0.1, 0.46, 0.14, 0.62);
    sail.bezierCurveTo(0.08, 0.4, 0.2, 0.2, 0.15, 0);
    [[2.85, 0.62, 1], [3.35, 0.66, 1.2], [3.75, 0.62, 0.82]].forEach(([a, r, size], i) => {
      const one = at(solid(cutout(sail, 0.012, 0.006), i === 1 ? metal : pale), a, r, TOP + 0.28 * size);
      one.scale.setScalar(size);
      one.rotation.set(-0.15, a + Math.PI + (i - 1) * 0.35, (i - 1) * 0.2);
      things.push(one);
    });
    things.push(
      many(new THREE.OctahedronGeometry(0.02), ["#dcae55", "#f0d18c"], 70, (d) => {
        const a = random() * TAU;
        d.position.set(Math.sin(a) * 1.005, 0.1 + random() * 0.55, Math.cos(a) * 1.005);
        d.rotation.set(0, a, random() * 6);
        d.scale.set(0.5 + random() * 0.9, 0.5 + random(), 0.2);
      }),
    );
    return { things, bare: true, gilt: true, tall: 0.3 };
  },

  party(colour) {
    const random = randomiser(31);
    const bright = [colour, "#f3cf7a", "#9fc9b8", "#b9b4dd", "#f2b8a2"];
    const pill = new THREE.CapsuleGeometry(0.011, 0.04, 3, 8);
    const things = [
      many(pill, bright, 260, (d) => {
        const a = random() * TAU;
        const r = 0.7 + random() * 0.24;
        d.position.set(Math.sin(a) * r, TOP + 0.02, Math.cos(a) * r);
        d.rotation.set(Math.PI / 2, 0, random() * 6);
      }),
      many(pill, bright, 330, (d) => {
        const a = random() * TAU;
        d.position.set(Math.sin(a) * 1.008, 0.08 + random() ** 2 * 0.42, Math.cos(a) * 1.008);
        d.rotation.set(0, a, random() * 6);
      }),
    ];
    const wax = new THREE.CylinderGeometry(0.024, 0.024, 0.36, 16);
    const flame = new THREE.SphereGeometry(0.03, 12, 10).scale(0.75, 1.7, 0.75);
    const fire = new THREE.MeshBasicMaterial({ color: "#ffc861" });
    const wick = new THREE.CylinderGeometry(0.004, 0.004, 0.04, 6);
    const dark = paint("#4d3a30");
    things.push(
      ...arc(9, 1.6, 4.68, (a, i) => {
        const stick = solid(wax, paint(bright[i % 5], { roughness: 0.35 }));
        stick.position.y = 0.18;
        const thread = new THREE.Mesh(wick, dark);
        thread.position.y = 0.38;
        const light = new THREE.Mesh(flame, fire);
        light.position.y = 0.435;
        const candle = at(group(stick, thread, light), a, 0.64);
        candle.userData.flame = light;
        return candle;
      }),
    );
    return { things, tall: 0.3 };
  },

  tiered(colour, cake) {
    const [r, h] = [0.62, 0.62];
    const floor = TOP + h;
    const profile = [[0, 0], [r, 0], [r, h - 0.06], [r - 0.008, h - 0.03], [r - 0.03, h - 0.008], [r - 0.06, h], [0, h]];
    const tier = solid(new THREE.LatheGeometry(profile.map(([x, y]) => new THREE.Vector2(x, y)), 96), cake.frost);
    tier.position.y = TOP;
    const pearl = tint(colour, "#fffdf8", 0.8);
    const things = [tier, beads(pearl, 64, r + 0.012, TOP + 0.03, 0.03), beads(pearl, 92, 0.965, TOP + 0.008, 0.024), beads(pearl, 64, r - 0.02, floor - 0.005, 0.018)];
    for (const [ring, y, deep, size, loops] of [[1.012, 0.62, 0.16, 0.014, 8], [r + 0.008, floor - 0.16, 0.11, 0.012, 6]]) {
      things.push(
        many(new THREE.SphereGeometry(size, 10, 8), [pearl], loops * 22, (d, i) => {
          const t = (i % 22) / 22;
          const a = ((Math.floor(i / 22) + t) / loops) * TAU;
          d.position.set(Math.sin(a) * ring, y - Math.sin(t * Math.PI) * deep, Math.cos(a) * ring);
        }),
      );
    }
    const spots = [[0.62, 0.82, 0.95], [0.95, 0.8, 0.78], [0.32, 0.85, 0.7], [1.2, 0.84, 0.55], [-2.5, 0.82, 0.9], [-2.15, 0.8, 0.7], [-2.85, 0.82, 0.66], [3.35, 0.3, 0.8, floor], [2.7, 0.36, 0.95, floor], [2.15, 0.36, 0.7, floor]];
    const leaves = [[0.08, 0.86, -1.2], [1.42, 0.86, 1.2], [0.75, 0.95, 0], [-1.9, 0.84, 1.2], [-3.1, 0.86, -1.2], [1.8, 0.42, 1.2, floor], [3.7, 0.36, -1.2, floor], [2.6, 0.52, 0, floor]];
    things.push(...rosesAndLeaves(colour, spots, leaves));
    return { things, bare: true, tall: 0.75, floor, small: 0.6, forward: 0.06 };
  },

  crescent(colour) {
    const metal = gold();
    const random = randomiser(41);
    const moon = topper(cutout(crescent(0.31), 0.05), metal, 0.6, metal);
    moon.children[0].rotation.z = 0.5;
    const things = [at(moon, Math.PI, 0.32)];
    [[2.2, 0.55, 0.42, 0.075], [2.6, 0.7, 0.7, 0.06], [3.75, 0.66, 0.78, 0.07], [4.1, 0.55, 0.5, 0.085], [4.5, 0.66, 0.3, 0.06], [1.8, 0.68, 0.28, 0.055]].forEach(([a, r, h, size], i) => {
      things.push(at(topper(cutout(star(size), 0.025, 0.006), i % 2 ? paint(tint(colour, "#ffffff", 0.35)) : metal, h, metal), a, r));
    });
    const flat = cutout(star(0.055), 0.015, 0.006);
    const skins = [metal, paint(colour), paint(tint(colour, "#ffffff", 0.5))];
    for (let i = 0; i < 34; i++) {
      const a = i * 2.4;
      const one = at(solid(flat, skins[i % 3]), a, 1.018, 0.16 + random() * 0.5);
      one.rotation.set(0, a, random() * 6);
      one.scale.setScalar(0.55 + random() * 0.65);
      things.push(one);
    }
    things.push(beads("#e0b762", 96, 0.955, TOP + 0.01, 0.02));
    return { things, tall: 0.6 };
  },

  butterflies(colour) {
    const set = [colour, tint(colour, "#ffffff", 0.45), tint(colour, "#b9a6dd", 0.5)];
    const spots = [[2.3, 0.7, TOP + 0.2, 1.05, 0.2], [2.95, 0.5, TOP + 0.42, 1.25, -0.2], [3.7, 0.66, TOP + 0.26, 1.1, 0.3], [4.25, 0.8, TOP + 0.13, 0.8, -0.3], [0.75, 0.9, TOP + 0.08, 0.72, 0.4], [0.5, 1.07, 0.56, 0.75, -0.4], [0.2, 1.07, 0.36, 0.6, 0.3], [-0.95, 1.07, 0.5, 0.65, 0.4]];
    const things = spots.map(([a, r, y, size, tilt], i) => {
      const one = butterfly(set[i % 3], size);
      const onSide = r > 1;
      one.rotation.set(onSide ? 0 : -0.9, 0, tilt);
      const stand = at(group(one), a, r, y);
      stand.rotation.y = onSide ? a : (a - Math.PI) * 0.5;
      stand.userData.flutter = one.userData.flutter;
      return stand;
    });
    const wire = gold();
    for (const [a, r, y] of spots.slice(0, 3)) {
      const rod = solid(new THREE.CylinderGeometry(0.006, 0.006, y - TOP, 6), wire);
      things.push(at(rod, a, r, TOP + (y - TOP) / 2));
    }
    things.push(...rosesAndLeaves(tint(colour, "#ffffff", 0.5), [[3.3, 0.74, 0.7], [2.75, 0.76, 0.6], [4.0, 0.78, 0.5]], [[2.5, 0.8, 1], [3.0, 0.88, 0], [3.6, 0.88, 0], [4.25, 0.8, -1]]));
    things.push(beads("#fffaf2", 96, 0.955, TOP + 0.01, 0.02));
    return { things, bare: true, tall: 0.35 };
  },

  hearts(colour) {
    const skins = [paint(colour, { roughness: 0.22 }), paint(tint(colour, "#ffffff", 0.45), { roughness: 0.22 })];
    const little = cutout(heart(0.088), 0.06, 0.02);
    const things = arc(14, 0, TAU * (13 / 14), (a, i) => {
      const one = solid(little, skins[i % 2]);
      one.rotation.x = -0.95;
      const stand = at(group(one), a + 0.22, 0.83, TOP + 0.075);
      stand.rotation.y = a + 0.22;
      return stand;
    });
    const metal = gold();
    const pair = [[-0.15, 0.46, 0.2, 0.22], [0.2, 0.36, 0.15, -0.22]].map(([x, h, size, lean], i) => {
      const one = topper(cutout(heart(size), 0.05, 0.02), i ? metal : skins[0], h, metal);
      one.position.set(x, TOP, -0.34 + i * 0.06);
      one.children[0].rotation.z = lean;
      return one;
    });
    const band = cutout(heart(0.05), 0.02, 0.01);
    const sides = arc(20, 0, TAU * 0.95, (a, i) => {
      const one = at(solid(band, skins[i % 2]), a, 1.025, 0.42 + (i % 2) * 0.12);
      one.rotation.y = a;
      return one;
    });
    return { things: [...things, ...pair, ...sides], bare: true, tall: 0.32 };
  },

  rainbow(colour) {
    const bows = [colour, "#f5c9a0", "#f6e3a3", "#bcdcc4", "#b7cbe6"].map((c, i) => {
      const bow = solid(new THREE.TorusGeometry(0.46 - i * 0.066, 0.035, 14, 48, Math.PI), paint(c, { roughness: 0.55 }));
      return bow;
    });
    const arch = group(...bows);
    arch.position.set(0, TOP + 0.02, -0.36);
    const puff = new THREE.SphereGeometry(1, 22, 16);
    const white = paint("#ffffff", { roughness: 0.75 });
    const cloud = (x, z, s) => {
      const all = group(
        ...[[0, 0.08, 0, 0.12], [-0.12, 0.06, 0.02, 0.085], [0.12, 0.06, 0.02, 0.09], [0.04, 0.07, 0.08, 0.08], [-0.06, 0.14, 0.01, 0.08]].map(([px, py, pz, r]) => {
          const ball = solid(puff, white);
          ball.position.set(px, py, pz);
          ball.scale.setScalar(r);
          return ball;
        }),
      );
      all.position.set(x, TOP, z);
      all.scale.setScalar(s);
      return all;
    };
    const set = [colour, "#f6e3a3", "#b7cbe6", "#bcdcc4"].map((c) => paint(c));
    const flat = cutout(star(0.06), 0.02, 0.008);
    const stars = arc(18, 0, TAU * 0.945, (a, i) => {
      const one = at(solid(flat, set[i % 4]), a, 1.02, 0.38 + (i % 3) * 0.13);
      one.rotation.set(0, a, i);
      return one;
    });
    const drops = arc(22, 0, TAU * (21 / 22), (a, i) => {
      const ball = at(solid(puff, i % 2 ? white : set[(i / 2) % 4]), a, 0.87, TOP + 0.045);
      ball.scale.setScalar(0.06);
      return ball;
    });
    return { things: [arch, cloud(-0.38, -0.28, 1.05), cloud(0.38, -0.28, 1.15), ...stars, ...drops], bare: true, tall: 0.42 };
  },
};

export function decorate(name, colour, cake) {
  const make = LOOKS[name];
  return make ? make(colour || "#d98fa3", cake) : null;
}
