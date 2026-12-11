/* A 3D cake to turn, cut and write on. A picture from static/img/cakes stands in until it loads,
   and where WebGL is missing:
   const cake = makeCake(element, { flavour: "coconut", drag: true }); cake.set({ message: "Hi" }); */
import * as THREE from "three";
import { RoomEnvironment } from "three-room";
import { decorate } from "cake-decorations";

const FLAVOURS = {
  coconut: { frost: "#fffaf1", drip: null, piping: "#ffffff", sponge: "#f3dfae", cream: "#fffdf7", bits: "#ffffff", kind: "flakes", ink: "#2f5d50" },
  creamy: { frost: "#fff1ee", drip: "#efb3bf", piping: "#fff8f6", sponge: "#f2d59b", cream: "#ffe3e6", bits: "#dd8ba0", kind: "pearls", ink: "#8c4259" },
  pandan: { frost: "#d3e3b6", drip: "#97b57a", piping: "#f5fbe9", sponge: "#b3cc90", cream: "#f5fbe9", bits: "#ffffff", kind: "flakes", ink: "#2f5d50" },
  chocolate: { frost: "#6b3d28", drip: "#26110a", piping: "#8a5439", sponge: "#43210f", cream: "#8a5439", bits: "#35180d", kind: "shards", ink: "#fff0dd" },
  vanilla: { frost: "#fff0c4", drip: "#dfae70", piping: "#fff9e8", sponge: "#f4d487", cream: "#fffaf0", bits: "#f0cf86", kind: "pearls", ink: "#6f5428" },
  redvelvet: { frost: "#fff6ef", drip: "#a84a50", piping: "#fffaf5", sponge: "#a3434a", cream: "#fff6ef", bits: "#b4565c", kind: "flakes", ink: "#8c3a44" },
  mango: { frost: "#ffe9b8", drip: "#f0ae55", piping: "#fff5d9", sponge: "#f7dc97", cream: "#ffd98a", bits: "#f3b761", kind: "pearls", ink: "#7a4a14" },
  strawberry: { frost: "#fad9dc", drip: "#d67f8b", piping: "#fff5f4", sponge: "#f5dfae", cream: "#f6b9c1", bits: "#c96270", kind: "pearls", ink: "#8a3444" },
  blueberry: { frost: "#e0dcf0", drip: "#857db3", piping: "#f8f6fd", sponge: "#efe0bd", cream: "#c6bfe0", bits: "#5f598e", kind: "pearls", ink: "#3f3b66" },
  coffee: { frost: "#dcc4a9", drip: "#7f573d", piping: "#f3e5d2", sponge: "#b08a62", cream: "#ead6bb", bits: "#5f3e2a", kind: "shards", ink: "#54402f" },
};
const HEIGHT = 0.86;
const WEDGE = (Math.PI * 2) / 8;
const ROSETTES = 16;
export const still = matchMedia("(prefers-reduced-motion: reduce)");

/* Always the same scatter, so a cake looks the same each time it is drawn. */
function randomiser(seed) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
}

function canvas(width, height, draw) {
  const el = document.createElement("canvas");
  el.width = width;
  el.height = height;
  draw(el.getContext("2d"), width, height);
  const texture = new THREE.CanvasTexture(el);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

/* The inside of the cake: three sponges and two fillings, full of crumbs. */
function crumb({ sponge, cream }) {
  const random = randomiser(7);
  return canvas(512, 512, (c, w, h) => {
    c.fillStyle = sponge;
    c.fillRect(0, 0, w, h);
    for (let i = 0; i < 5000; i++) {
      c.fillStyle = random() > 0.5 ? "rgb(255 255 255/.16)" : "rgb(60 25 5/.13)";
      c.beginPath();
      c.ellipse(random() * w, random() * h, 1 + random() * 3, 1 + random() * 2, 0, 0, 7);
      c.fill();
    }
    c.fillStyle = cream;
    for (const at of [0.34, 0.66]) {
      c.beginPath();
      c.moveTo(0, h * at);
      for (let x = 0; x <= w; x += 16) c.lineTo(x, h * at + Math.sin(x / 31) * 3);
      for (let x = w; x >= 0; x -= 16) c.lineTo(x, h * (at + 0.045) + Math.sin(x / 23) * 3);
      c.fill();
    }
    c.fillRect(0, 0, w, h * 0.05);
    c.fillRect(w * 0.955, 0, w, h);
  });
}

/* Fine ridges left by the palette knife. */
function ridges() {
  const random = randomiser(3);
  const texture = canvas(512, 512, (c, w, h) => {
    c.fillStyle = "#808080";
    c.fillRect(0, 0, w, h);
    for (let i = 0; i < 420; i++) {
      const tone = 90 + random() * 80;
      c.strokeStyle = `rgb(${tone} ${tone} ${tone}/.35)`;
      c.lineWidth = 1 + random() * 3;
      const y = random() * h;
      const x = random() * w;
      c.beginPath();
      c.moveTo(x, y);
      c.bezierCurveTo(x + 40, y + 2, x + 80, y - 2, x + 60 + random() * 150, y);
      c.stroke();
    }
  });
  texture.colorSpace = THREE.NoColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  return texture;
}

/* Where the icing is thickest it runs further down the side. */
const run = (a) => 0.17 + 0.07 * Math.sin(a * 9) + 0.06 * Math.sin(a * 5 + 1) + 0.04 * Math.sin(a * 14 + 2);

function dripGeometry(from, length) {
  const around = Math.ceil((length / Math.PI) * 120);
  const steps = 14;
  const points = [];
  const faces = [];
  // One extra column at each end, only to shade the cut edges as if the icing went on.
  for (let i = -1; i <= around + 1; i++) {
    const a = from + (length * i) / around;
    for (let j = 0; j <= steps; j++) {
      let r;
      let y;
      const t = j / steps;
      if (t < 0.4) {
        r = 0.7 + 0.24 * (t / 0.4);
        y = HEIGHT + 0.016;
      } else if (t < 0.6) {
        const q = ((t - 0.4) / 0.2) * (Math.PI / 2);
        r = 0.94 + Math.sin(q) * 0.082;
        y = HEIGHT - 0.066 + Math.cos(q) * 0.082;
      } else {
        const q = (t - 0.6) / 0.4;
        r = 1.022 + 0.02 * Math.sin(q * Math.PI) - (q === 1 ? 0.03 : 0);
        y = HEIGHT - 0.066 - q * Math.max(0.03, run(a));
      }
      points.push(Math.sin(a) * r, y, Math.cos(a) * r);
      if (i <= around && j < steps) {
        const p = (i + 1) * (steps + 1) + j;
        faces.push(p, p + 1, p + steps + 1, p + 1, p + steps + 2, p + steps + 1);
      }
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  geometry.setIndex(faces);
  geometry.computeVertexNormals();
  geometry.setIndex(faces.slice(steps * 6, -steps * 6));
  return geometry;
}

/* A dollop of cream from a star nozzle. */
export function rosetteGeometry() {
  const profile = [];
  for (let i = 0; i <= 22; i++) {
    const t = i / 22;
    profile.push(new THREE.Vector2(0.128 * Math.pow(1 - t, 0.72) * (0.86 + 0.14 * Math.cos(t * 13)), t * 0.2));
  }
  const geometry = new THREE.LatheGeometry(profile, 56);
  const at = geometry.attributes.position;
  for (let i = 0; i < at.count; i++) {
    const [x, y, z] = [at.getX(i), at.getY(i), at.getZ(i)];
    const ridge = 1 + 0.15 * Math.cos(7 * (Math.atan2(x, z) + y * 11));
    at.setX(i, x * ridge);
    at.setZ(i, z * ridge);
  }
  geometry.computeVertexNormals();
  return geometry;
}

const PROFILE = [[0, 0], [0.98, 0], [1, 0.02], [1, HEIGHT - 0.07], [0.994, HEIGHT - 0.035], [0.975, HEIGHT - 0.012], [0.94, HEIGHT], [0, HEIGHT]].map(
  ([x, y]) => new THREE.Vector2(x, y),
);

function bitGeometry(kind) {
  if (kind === "pearls") return new THREE.SphereGeometry(0.026, 14, 10);
  if (kind === "shards") return new THREE.BoxGeometry(0.15, 0.012, 0.035);
  return new THREE.TorusGeometry(0.05, 0.011, 5, 9, 1.6);
}

function wrap(text) {
  const lines = [""];
  for (const word of text.trim().split(/\s+/)) {
    const last = lines[lines.length - 1];
    if (last && (last + " " + word).length > 11) lines.push(word);
    else lines[lines.length - 1] = (last + " " + word).trim();
  }
  return lines;
}

export class Scene {
  constructor(renderer) {
    this.renderer = renderer;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    this.scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.62;
    this.camera = new THREE.PerspectiveCamera(26, 1, 0.1, 30);
    const key = new THREE.DirectionalLight("#fff4e2", 1.9);
    key.position.set(-2.4, 4.2, 2.6);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.radius = 9;
    key.shadow.intensity = 0.6;
    key.shadow.normalBias = 0.03;
    Object.assign(key.shadow.camera, { left: -2.4, right: 2.4, top: 2.4, bottom: -2.4, near: 1, far: 10 });
    this.scene.add(key);
    this.build();
  }

  build() {
    const bump = ridges();
    bump.repeat.set(3, 1);
    const icing = (extra) =>
      new THREE.MeshStandardMaterial({ roughness: 0.55, ...extra });
    this.frost = icing({ bumpMap: bump, bumpScale: 1.1 });
    this.drip = icing({ roughness: 0.2, side: THREE.DoubleSide });
    this.piping = icing({ roughness: 0.48 });
    this.bits = icing({ roughness: 0.75 });
    this.inside = new THREE.MeshStandardMaterial({ roughness: 0.95, side: THREE.DoubleSide });
    const china = new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 0.16 });

    this.root = new THREE.Group();
    this.scene.add(this.root);
    const plate = (r) => {
      const rim = [[0, -0.07], [r * 0.7, -0.07], [r * 0.985, -0.03], [r, -0.014], [r, 0.004], [r * 0.985, 0.014], [r * 0.9, -0.012], [0, -0.012]];
      const mesh = new THREE.Mesh(new THREE.LatheGeometry(rim.map(([x, y]) => new THREE.Vector2(x, y)), 96), china);
      mesh.receiveShadow = true;
      return mesh;
    };
    this.root.add(plate(1.36));
    this.plate = plate(0.66);
    this.root.add(this.plate);

    const shadow = canvas(256, 256, (c, w) => {
      const g = c.createRadialGradient(w / 2, w / 2, w * 0.2, w / 2, w / 2, w / 2);
      g.addColorStop(0, "rgb(30 15 5/.5)");
      g.addColorStop(0.55, "rgb(30 15 5/.22)");
      g.addColorStop(1, "rgb(30 15 5/0)");
      c.fillStyle = g;
      c.fillRect(0, 0, w, w);
    });
    const ground = (size, parent) => {
      const mesh = new THREE.Mesh(
        new THREE.PlaneGeometry(size, size),
        new THREE.MeshBasicMaterial({ map: shadow, transparent: true, depthWrite: false }),
      );
      mesh.rotation.x = -Math.PI / 2;
      mesh.position.y = -0.075;
      mesh.renderOrder = -1;
      parent.add(mesh);
    };
    ground(3.2, this.root);
    ground(1.75, this.plate);

    this.slice = new THREE.Group();
    this.rest = new THREE.Group();
    this.root.add(this.rest, this.slice);
    this.dabs = [];
    this.pearls = [];
    this.tall = 0;
    this.drips = [];
    this.part(this.slice, -WEDGE / 2, WEDGE);
    this.part(this.rest, WEDGE / 2, Math.PI * 2 - WEDGE);

    const rosette = rosetteGeometry();
    const pearl = new THREE.SphereGeometry(0.046, 18, 12);
    const around = (count, r, y, geometry, dab) => {
      for (let i = 0; i < count; i++) {
        const a = ((i + 0.5) / count) * Math.PI * 2;
        const mesh = new THREE.Mesh(geometry, this.piping);
        mesh.position.set(Math.sin(a) * r, y, Math.cos(a) * r);
        mesh.rotation.y = a;
        mesh.castShadow = mesh.receiveShadow = true;
        this.home(a).add(mesh);
        (dab ? this.dabs : this.pearls).push(mesh);
      }
    };
    around(ROSETTES, 0.83, HEIGHT + 0.005, rosette, true);
    around(56, 1.015, 0.035, pearl, false);

    this.writing = document.createElement("canvas");
    this.writing.width = this.writing.height = 1024;
    this.ink = new THREE.CanvasTexture(this.writing);
    this.ink.colorSpace = THREE.SRGBColorSpace;
    this.ink.anisotropy = 8;
    this.label = new THREE.Mesh(
      new THREE.CircleGeometry(0.69, 64),
      new THREE.MeshStandardMaterial({ map: this.ink, transparent: true, roughness: 0.4, polygonOffset: true, polygonOffsetFactor: -2 }),
    );
    this.label.rotation.x = -Math.PI / 2;
    this.label.position.y = HEIGHT + 0.022;
    this.root.add(this.label);
  }

  /* Which piece a point at this angle belongs to. */
  home(a) {
    const turn = Math.atan2(Math.sin(a), Math.cos(a));
    return Math.abs(turn) < WEDGE / 2 ? this.slice : this.rest;
  }

  part(group, from, length) {
    const add = (geometry, material) => {
      const mesh = new THREE.Mesh(geometry, material);
      mesh.castShadow = mesh.receiveShadow = true;
      group.add(mesh);
      return mesh;
    };
    add(new THREE.LatheGeometry(PROFILE, Math.ceil((length / Math.PI) * 72), from, length), this.frost);
    this.drips.push(add(dripGeometry(from, length), this.drip));
    const face = new THREE.ShapeGeometry(new THREE.Shape(PROFILE));
    const uv = face.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setY(i, uv.getY(i) / HEIGHT);
    for (const a of [from, from + length]) add(face, this.inside).rotation.y = a - Math.PI / 2;
  }

  scatter({ kind }) {
    for (const mesh of this.bitMeshes || []) {
      mesh.removeFromParent();
      mesh.dispose();
      mesh.geometry.dispose();
    }
    const random = randomiser(11);
    const spots = { slice: [], rest: [] };
    const dummy = new THREE.Object3D();
    const place = (a, r, y, flat) => {
      dummy.position.set(Math.sin(a) * r, y, Math.cos(a) * r);
      if (flat) dummy.rotation.set(Math.PI / 2 + random() - 0.5, random() * 0.6, random() * 6);
      else dummy.rotation.set(random() * 0.8, a + random() - 0.5, random() * 6);
      if (kind === "shards") dummy.rotation.set(random() * 0.5, random() * 6, 0.35 + random() * 0.8);
      dummy.scale.setScalar(0.7 + random() * 0.6);
      dummy.updateMatrix();
      spots[this.home(a) === this.slice ? "slice" : "rest"].push(dummy.matrix.clone());
    };
    const many = kind === "flakes";
    for (let i = 0; i < (many ? 230 : 90); i++) {
      place(random() * 6.283, 0.7 + random() * 0.22, HEIGHT + (kind === "shards" ? 0.06 : 0.03), true);
    }
    if (many) {
      for (let i = 0; i < 260; i++) place(random() * 6.283, 1.008, 0.1 + random() ** 1.7 * 0.5, false);
    }
    this.bitMeshes = ["slice", "rest"].map((name) => {
      const mesh = new THREE.InstancedMesh(bitGeometry(kind), this.bits, spots[name].length);
      spots[name].forEach((matrix, i) => mesh.setMatrixAt(i, matrix));
      mesh.castShadow = mesh.receiveShadow = true;
      this[name].add(mesh);
      return mesh;
    });
  }

  flavour(name) {
    this.look = FLAVOURS[name] || FLAVOURS.coconut;
    const { look } = this;
    this.frost.color.set(look.frost);
    this.piping.color.set(look.piping);
    this.bits.color.set(look.bits);
    for (const mesh of this.drips) mesh.visible = Boolean(look.drip);
    if (look.drip) this.drip.color.set(look.drip);
    if (this.inside.map) this.inside.map.dispose();
    this.inside.map = crumb(look);
    this.inside.needsUpdate = true;
    this.scatter(look);
    this.decorate(this.worn, this.shade);
  }

  /* Dress the cake in a design from the library, or none. */
  decorate(name, shade) {
    this.worn = name;
    this.shade = shade;
    if (this.decor) {
      this.decor.traverse((part) => {
        if (!part.isMesh) return;
        part.geometry.dispose();
        if (part.material !== this.frost) part.material.dispose();
        if (part.isInstancedMesh) part.dispose();
      });
      this.decor.removeFromParent();
    }
    this.decor = null;
    const made = name ? decorate(name, shade, this) : null;
    if (made) {
      this.decor = new THREE.Group();
      this.decor.add(...made.things);
      for (const thing of made.things) thing.userData.size = thing.scale.clone();
      this.root.add(this.decor);
    }
    const { bare = false, tall = 0, floor = HEIGHT, small = made ? 0.84 : 1, forward = made ? 0.16 : 0, gilt = false } = made || {};
    this.tall = tall;
    this.label.position.y = floor + 0.022;
    this.label.position.z = forward;
    this.label.scale.setScalar(small);
    for (const dab of this.dabs) dab.visible = !bare;
    for (const mesh of this.bitMeshes) mesh.visible = !made;
    for (const mesh of this.drips) mesh.visible = gilt || Boolean(this.look.drip);
    this.drip.color.set(gilt ? "#f0c975" : this.look.drip || "#ffffff");
    this.drip.metalness = gilt ? 0.5 : 0;
    this.drip.roughness = gilt ? 0.28 : 0.2;
  }

  write(message) {
    const c = this.writing.getContext("2d");
    const size = this.writing.width;
    c.clearRect(0, 0, size, size);
    if (message.trim()) {
      const lines = wrap(message);
      const font = (px) => `700 ${px}px "Baloo Da 2", "Noto Sans Bengali", sans-serif`;
      c.font = font(100);
      const widest = Math.max(...lines.map((line) => c.measureText(line).width));
      const px = Math.min(230, (720 / widest) * 100, 640 / lines.length);
      c.font = font(px);
      c.textAlign = "center";
      c.textBaseline = "middle";
      c.lineJoin = "round";
      lines.forEach((line, i) => {
        const y = size / 2 + (i - (lines.length - 1) / 2) * px * 1.08;
        c.fillStyle = this.look.ink;
        c.fillText(line, size / 2, y);
      });
    }
    this.ink.needsUpdate = true;
  }

  /* How far the slice is out of the cake, 0 to 1. */
  cut(t) {
    this.slice.position.set(0.1 * t, 0.16 * Math.sin(t * Math.PI), 1.28 * t);
    this.slice.rotation.y = -0.95 * t;
    this.rest.position.z = 0;
    this.plate.position.set(-0.35 * t, 0, 1.72 * t);
    this.plate.scale.setScalar(Math.max(0.001, t));
    this.label.visible = t < 0.02;
    if (this.decor) this.decor.visible = t < 0.02;
  }

  look_at(lift, t, aspect) {
    const distance = (6.6 + 0.8 * t + 1.7 * this.tall) * Math.max(1, 1.12 / aspect);
    const centre = 0.36 - 0.06 * t + 0.42 * this.tall;
    const z = 0.55 * t;
    this.camera.aspect = aspect;
    this.camera.position.set(0, centre + Math.sin(lift) * distance, z + Math.cos(lift) * distance);
    this.camera.lookAt(0, centre, z);
    this.camera.updateProjectionMatrix();
  }

  draw() {
    this.renderer.render(this.scene, this.camera);
  }
}

export function renderer(extra) {
  return new THREE.WebGLRenderer({ antialias: true, alpha: true, ...extra });
}

let studio;
/* Draws the pictures in static/img/cakes. Run it in the console after changing how cakes look. */
export function photograph({ flavour, slice = false, decoration = "", colour = "", size = 520, ground = "" }) {
  if (!studio) {
    const gl = renderer({ preserveDrawingBuffer: true });
    studio = new Scene(gl);
    studio.root.rotation.y = 0.25;
  }
  studio.renderer.setSize(size, size, false);
  studio.scene.background = ground ? new THREE.Color(ground) : null;
  studio.worn = decoration;
  studio.shade = colour;
  studio.flavour(flavour);
  studio.write("");
  studio.camera.zoom = decoration ? 1.16 : 1;
  studio.cut(slice ? 1 : 0);
  studio.look_at(0.5, slice ? 0.8 : 0, 1);
  studio.draw();
  return studio.renderer.domElement.toDataURL("image/webp", 0.88);
}

export async function makeCake(host, options = {}) {
  const gl = renderer();
  let sharpness = Math.min(1.5, devicePixelRatio);
  gl.setPixelRatio(sharpness);
  const el = gl.domElement;
  el.className = "cake3d";
  el.setAttribute("aria-hidden", "true");
  const scene = new Scene(gl);
  scene.flavour(options.flavour || "coconut");
  scene.look_at(0.42, 0, 1);
  // Shaders are slow to build on some machines, so the page stays usable meanwhile.
  await gl.compileAsync(scene.scene, scene.camera);
  host.replaceChildren(el);

  let now = {};
  let aspect = 1;
  let yaw = still.matches ? 0 : -0.9;
  let spin = 0;
  let lift = 0.42;
  let wanted = 0.42;
  let cut = 0;
  let piped = Infinity;
  let bounce = 0;
  let held = null;
  let touched = -1e9;
  let visible = true;
  let last = performance.now();
  let request = 0;
  let moved = last;
  let slow = 0;

  const ease = (from, to, rate, dt) => from + (to - from) * (1 - Math.exp(-rate * dt));
  const pop = (t) => (t <= 0 ? 0 : t >= 1 ? 1 : 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2);

  function frame(time) {
    request = 0;
    const gap = Math.max(0, time - last);
    const dt = Math.min(0.1, gap / 1000);
    // Draw fewer pixels if this machine cannot keep up.
    slow = gap > 45 && gap < 300 ? slow + 1 : Math.max(0, slow - 1);
    if (slow > 8 && sharpness > 0.75) {
      sharpness = sharpness > 1 ? 1 : 0.75;
      slow = 0;
      gl.setPixelRatio(sharpness);
    }
    last = time;
    if (!held) {
      yaw += spin * dt;
      spin *= Math.exp(-2.2 * dt);
      const idle = time - touched > 2200;
      if (idle) {
        // Swing back to the front, then sway.
        const front = Math.round(yaw / (Math.PI * 2)) * Math.PI * 2;
        const sway = still.matches || now.message || now.slice ? 0 : Math.sin(time / 1900) * 0.16;
        yaw = still.matches ? front : ease(yaw, front + sway, 2.4, dt);
        lift = still.matches ? wanted : ease(lift, wanted, 2.4, dt);
      }
    }
    const goal = now.slice ? 1 : 0;
    cut = still.matches ? goal : Math.abs(goal - cut) < 0.002 ? goal : ease(cut, goal, 4.5, dt);
    piped += gap / 1000;
    scene.dabs.forEach((dab, i) => dab.scale.setScalar(Math.max(0.001, pop((piped - i * 0.045) / 0.4))));
    (scene.decor ? scene.decor.children : []).forEach((thing, i) => {
      const grown = Math.max(0.001, pop((piped - 0.1 - Math.min(i, 24) * 0.03) / 0.45));
      thing.scale.copy(thing.userData.size).multiplyScalar(grown);
      const { flutter, flame } = thing.userData;
      if (flutter && !still.matches) {
        const open = 0.75 + Math.sin(time / 260 + i) * 0.3;
        flutter[0].rotation.y = -open;
        flutter[1].rotation.y = open;
      }
      if (flame && !still.matches) flame.scale.set(1, 1 + Math.sin(time / 90 + i * 2) * 0.12, 1);
    });
    bounce = ease(bounce, 0, 5, dt);
    const squash = Math.sin(time / 60) * 0.05 * bounce;
    scene.root.scale.set(1 - squash, 1 + squash, 1 - squash);
    scene.root.rotation.y = yaw;
    scene.cut(cut);
    scene.look_at(lift, cut, aspect);
    scene.draw();
    if (held || time - moved < (still.matches ? 100 : 9000)) wake();
  }
  function stir() {
    moved = performance.now();
    wake();
  }
  function wake() {
    if (!visible || request || document.hidden) return;
    const now = performance.now();
    if (now - last > 500) last = now;
    request = requestAnimationFrame(frame);
  }
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    wake();
  }).observe(host);
  document.addEventListener("visibilitychange", wake);
  addEventListener("pointermove", stir, { passive: true });
  addEventListener("scroll", stir, { passive: true });
  new ResizeObserver(() => {
    const { clientWidth: w, clientHeight: h } = host;
    if (!w || !h) return;
    aspect = w / h;
    gl.setSize(w, h, false);
    scene.look_at(lift, cut, aspect);
    scene.draw();
    stir();
  }).observe(host);

  if (options.drag) {
    el.style.cursor = "grab";
    el.addEventListener("pointerdown", (e) => {
      held = { x: e.clientX, y: e.clientY, at: performance.now() };
      spin = 0;
      el.style.cursor = "grabbing";
      el.setPointerCapture(e.pointerId);
      stir();
    });
    el.addEventListener("pointermove", (e) => {
      if (!held) return;
      const time = performance.now();
      const dx = (e.clientX - held.x) / 130;
      yaw += dx;
      lift = Math.min(1.25, Math.max(0.12, lift + (e.clientY - held.y) / 260));
      spin = dx / Math.max(0.008, (time - held.at) / 1000);
      spin = Math.max(-9, Math.min(9, spin));
      held = { x: e.clientX, y: e.clientY, at: time };
    });
    const release = () => {
      held = null;
      touched = performance.now();
      if (still.matches) spin = 0;
      el.style.cursor = "grab";
      stir();
    };
    el.addEventListener("pointerup", release);
    el.addEventListener("pointercancel", release);
  }

  const api = {
    set(change) {
      const was = now;
      now = { flavour: "coconut", message: "", slice: false, decoration: "", colour: "", ...was, ...change };
      if (was.flavour !== now.flavour) {
        scene.flavour(now.flavour);
        if (!still.matches) {
          piped = 0;
          bounce = 1;
        }
      }
      if (was.decoration !== now.decoration || was.colour !== now.colour) {
        scene.decorate(now.decoration, now.colour);
        if (!still.matches && was.decoration !== now.decoration) {
          piped = 0;
          bounce = 1;
        }
      }
      if (was.message !== now.message || was.flavour !== now.flavour) {
        scene.write(now.message);
        // Tip the cake towards whoever is writing on it.
        wanted = now.message && !now.slice ? 0.86 : 0.42;
        if (now.message) touched = -1e9;
        document.fonts
          .load('700 100px "Baloo Da 2"', now.message || "a")
          .then(() => (scene.write(now.message), stir()));
      }
      if (now.slice) wanted = 0.42;
      stir();
      return api;
    },
  };
  return api.set(options);
}
