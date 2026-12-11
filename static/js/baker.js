/* A baker who makes the chosen cake while the customer watches.
   Everything about the cake depends only on `t`, the seconds since the start, so any moment can be
   jumped to. Hands, head and camera ease towards wherever that moment wants them. */
import * as THREE from "three";
import { Scene, renderer, rosetteGeometry, still } from "cake3d";

const TOP = 0.86;
const TAU = Math.PI * 2;
const DABS = 16;
// Where on the rim the baker pipes, measured round from the front.
const SPOT = 0.95;

const clamp = (x) => Math.min(1, Math.max(0, x));
const smooth = (x) => ((x = clamp(x)), x * x * (3 - 2 * x));
const pop = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2);
const mix = (a, b, x) => a + (b - a) * x;
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const UP = V(0, 1, 0);

const paint = (color, extra) => new THREE.MeshStandardMaterial({ color, roughness: 0.6, ...extra });
function mesh(geometry, material, x = 0, y = 0, z = 0) {
  const made = new THREE.Mesh(geometry, material);
  made.position.set(x, y, z);
  made.castShadow = made.receiveShadow = true;
  return made;
}
const ball = (r, material, x, y, z) => mesh(new THREE.SphereGeometry(r, 32, 24), material, x, y, z);
const lathe = (points, material, from = 0, length = TAU) =>
  mesh(new THREE.LatheGeometry(points.map(([x, y]) => new THREE.Vector2(x, y)), 64, from, length), material);

/* ---- The baker ---- */
class Baker {
  constructor(scene) {
    const skin = paint("#c98a60", { roughness: 0.65 });
    const shirt = paint("#fff7f4", { roughness: 0.8 });
    const pink = paint("#d1386f", { roughness: 0.75 });
    const wine = paint("#6d1230", { roughness: 0.7 });
    const dark = paint("#2c1613", { roughness: 0.45 });
    const white = paint("#ffffff", { roughness: 0.3 });

    this.body = new THREE.Group();
    this.body.position.set(0, 0, -1.8);
    scene.add(this.body);

    const trunk = [[0, -1.5], [0.8, -1.5], [0.78, -0.4], [0.72, 0.4], [0.66, 0.95], [0.5, 1.28], [0.24, 1.44], [0, 1.46]];
    const torso = lathe(trunk, shirt);
    const apron = lathe(trunk.slice(1, 5).map(([x, y]) => [x + 0.03, y]), pink, -1.05, 2.1);
    apron.material.side = THREE.DoubleSide;
    torso.scale.z = apron.scale.z = 0.72;
    this.body.add(torso, apron);
    for (const side of [-1, 1]) {
      const strap = mesh(new THREE.CapsuleGeometry(0.06, 0.42, 6, 12), pink, side * 0.42, 1.12, 0.36);
      strap.rotation.set(-0.5, 0, side * 0.35);
      this.body.add(strap);
    }
    // A heart on the apron, the same as the one on the front page.
    const heart = new THREE.Shape();
    heart.moveTo(0, -0.14).bezierCurveTo(-0.24, 0.04, -0.14, 0.2, 0, 0.08).bezierCurveTo(0.14, 0.2, 0.24, 0.04, 0, -0.14);
    this.body.add(mesh(new THREE.ExtrudeGeometry(heart, { depth: 0.02, bevelSize: 0.012, bevelThickness: 0.012 }), white, 0, 0.72, 0.53));
    const scarf = mesh(new THREE.TorusGeometry(0.27, 0.085, 14, 40), wine, 0, 1.42, 0.02);
    scarf.rotation.x = Math.PI / 2 - 0.15;
    this.body.add(scarf, ball(0.1, wine, 0, 1.38, 0.31));
    this.body.add(mesh(new THREE.CylinderGeometry(0.19, 0.22, 0.4, 24), skin, 0, 1.5, 0));

    this.head = new THREE.Group();
    this.head.position.set(0, 1.62, 0.04);
    this.body.add(this.head);
    const face = new THREE.Group();
    face.position.y = 0.48;
    this.head.add(face);
    const skull = ball(0.54, skin);
    skull.scale.set(1, 0.96, 0.95);
    const hair = ball(0.555, dark, 0, 0.05, -0.1);
    hair.scale.set(1, 1, 0.94);
    face.add(skull, hair, ball(0.075, skin, 0, -0.05, 0.52));
    for (const side of [-1, 1]) {
      face.add(ball(0.11, skin, side * 0.53, -0.04, 0));
      const cheek = ball(0.1, paint("#e0637a", { transparent: true, opacity: 0.55 }), side * 0.29, -0.14, 0.395);
      cheek.scale.z = 0.35;
      cheek.castShadow = false;
      face.add(cheek);
      const brow = mesh(new THREE.CapsuleGeometry(0.022, 0.11, 6, 10), dark, side * 0.19, 0.2, 0.475);
      brow.rotation.z = Math.PI / 2 + side * 0.02;
      face.add(brow);
    }
    this.eyes = [-1, 1].map((side) => {
      const eye = new THREE.Group();
      eye.position.set(side * 0.19, 0.05, 0.463);
      const ink = ball(0.07, dark);
      ink.scale.set(0.85, 1.15, 0.6);
      ink.castShadow = false;
      eye.add(ink, ball(0.022, white, 0.022, 0.032, 0.038));
      face.add(eye);
      return eye;
    });
    this.smile = mesh(new THREE.TorusGeometry(0.15, 0.024, 10, 28, Math.PI * 0.8), dark, 0, -0.13, 0.465);
    this.smile.rotation.set(0.28, 0, Math.PI * 1.1);
    const grin = new THREE.Shape();
    grin.moveTo(-0.17, 0).quadraticCurveTo(0, -0.03, 0.17, 0).bezierCurveTo(0.16, -0.22, -0.16, -0.22, -0.17, 0);
    this.grin = mesh(new THREE.ShapeGeometry(grin, 20), paint("#7d1136", { side: THREE.DoubleSide }), 0, -0.16, 0.512);
    this.grin.rotation.x = 0.3;
    this.grin.castShadow = false;
    face.add(this.smile, this.grin);

    // The hat is a cupcake: a pleated case, a swirl of cream and a cherry.
    this.hat = new THREE.Group();
    this.hat.position.set(0, 0.36, -0.03);
    this.hat.rotation.set(-0.1, 0, -0.09);
    const pleats = new THREE.CylinderGeometry(0.6, 0.5, 0.34, 144, 1, true);
    const at = pleats.attributes.position;
    for (let i = 0; i < at.count; i++) {
      const wave = 1 + 0.035 * Math.cos(24 * Math.atan2(at.getX(i), at.getZ(i)));
      at.setX(i, at.getX(i) * wave);
      at.setZ(i, at.getZ(i) * wave);
    }
    pleats.computeVertexNormals();
    this.hat.add(mesh(pleats, paint("#e8527f", { side: THREE.DoubleSide }), 0, 0.17, 0));
    const swirl = mesh(rosetteGeometry(), paint("#fff4f3", { roughness: 0.5 }), 0, 0.28, 0);
    swirl.scale.set(4.3, 3.5, 4.3);
    this.hat.add(swirl, ball(0.14, paint("#d8124f", { roughness: 0.18 }), 0, 1.0, 0));
    face.add(this.hat);

    // Arms reach from the shoulder to wherever the hand is wanted.
    this.arms = [-1, 1].map((side) => {
      const upper = mesh(new THREE.CapsuleGeometry(0.17, 1, 8, 20), shirt);
      const lower = mesh(new THREE.CapsuleGeometry(0.115, 1, 8, 20), skin);
      const cuff = mesh(new THREE.TorusGeometry(0.15, 0.055, 12, 28), shirt);
      const hand = new THREE.Group();
      const palm = ball(0.17, skin);
      palm.scale.set(0.9, 1.1, 0.8);
      hand.add(palm, ball(0.075, skin, -side * 0.12, 0.06, 0.07));
      for (let i = -1; i <= 1; i++) hand.add(ball(0.07, skin, i * 0.085, -0.02 + (i ? 0 : 0.02), 0.11));
      scene.add(upper, lower, cuff, hand);
      return { side, upper, lower, cuff, hand, shoulder: V(side * 0.56, 1.16, 0), want: V(side * 1.1, 0.4, -1), now: V(side * 1.1, -2, -1) };
    });
    this.turn = { yaw: 0, pitch: 0 };
  }

  bone(limb, from, to, length) {
    const along = to.clone().sub(from);
    limb.position.copy(from).addScaledVector(along, 0.5);
    limb.quaternion.setFromUnitVectors(UP, along.clone().normalize());
    limb.scale.set(1, length, 1);
  }

  move(dt, time, rising) {
    const follow = 1 - Math.exp(-11 * dt);
    this.body.updateMatrixWorld();
    for (const arm of this.arms) {
      arm.now.lerp(arm.want, follow);
      const from = this.body.localToWorld(arm.shoulder.clone());
      const to = arm.now.clone();
      // Hands come up with the baker.
      to.y -= (1 - rising) * 3.4;
      const gap = Math.max(0.05, from.distanceTo(to));
      const length = Math.max(0.92, gap / 2 + 0.002);
      const along = to.clone().sub(from).normalize();
      const out = V(arm.side, -0.75, -0.1);
      out.addScaledVector(along, -out.dot(along)).normalize();
      const elbow = from.clone().lerp(to, 0.5).addScaledVector(out, Math.sqrt(Math.max(0, length ** 2 - (gap / 2) ** 2)));
      this.bone(arm.upper, from, elbow, length);
      this.bone(arm.lower, elbow, to, length);
      arm.cuff.position.copy(elbow).lerp(to, 0.12);
      arm.cuff.quaternion.setFromUnitVectors(V(0, 0, 1), to.clone().sub(elbow).normalize());
      arm.hand.position.copy(to);
    }
    const wink = time % 3.7 < 0.13 ? 0.1 : 1;
    for (const eye of this.eyes) eye.scale.y = still.matches ? 1 : wink;
  }

  look(yaw, pitch, dt) {
    const follow = 1 - Math.exp(-6 * dt);
    this.turn.yaw += (yaw - this.turn.yaw) * follow;
    this.turn.pitch += (pitch - this.turn.pitch) * follow;
    this.head.rotation.set(this.turn.pitch, this.turn.yaw, -this.turn.yaw * 0.15);
  }
}

/* ---- What the baker works with. Each has its working end at the origin. ---- */
function pipingBag() {
  const bag = new THREE.Group();
  const cloth = paint("#fff0f3", { roughness: 0.7 });
  bag.add(mesh(new THREE.CylinderGeometry(0.075, 0.022, 0.16, 20), paint("#cfd2d6", { metalness: 0.8, roughness: 0.25 }), 0, 0.08, 0));
  bag.add(lathe([[0.07, 0.13], [0.2, 0.46], [0.25, 0.68], [0.2, 0.84], [0.05, 0.92], [0.1, 1.02], [0.16, 1.1]], cloth));
  cloth.side = THREE.DoubleSide;
  bag.add(mesh(new THREE.TorusGeometry(0.06, 0.03, 10, 24).rotateX(Math.PI / 2), paint("#d1386f"), 0, 0.92, 0));
  bag.rotation.x = -0.5;
  return bag;
}

function paletteKnife() {
  const knife = new THREE.Group();
  knife.add(mesh(new THREE.BoxGeometry(0.2, 0.8, 0.018), paint("#dfe2e5", { metalness: 0.85, roughness: 0.2 }), 0, 0.4, 0));
  knife.add(mesh(new THREE.CapsuleGeometry(0.055, 0.34, 8, 16), paint("#7d1136", { roughness: 0.4 }), 0, 1.02, 0));
  return knife;
}

export async function openKitchen(host, { onStep = () => {}, onDone = () => {} } = {}) {
  const gl = renderer();
  gl.localClippingEnabled = true;
  let sharpness = Math.min(1.5, devicePixelRatio);
  gl.setPixelRatio(sharpness);
  const el = gl.domElement;
  el.className = "cake3d";
  el.setAttribute("aria-hidden", "true");

  const cake = new Scene(gl);
  const { scene, camera, root } = cake;
  const sun = scene.children.find((thing) => thing.isDirectionalLight);
  Object.assign(sun.shadow.camera, { left: -4, right: 4, top: 4.5, bottom: -3, far: 14 });
  sun.shadow.mapSize.set(2048, 2048);

  // The counter and the turntable take the place of the cake's own shadow on the ground.
  root.traverse((part) => {
    if (part.isMesh && part.geometry.type === "PlaneGeometry") part.visible = false;
  });
  const marble = paint("#fff5f3", { roughness: 0.28 });
  scene.add(mesh(new THREE.BoxGeometry(16, 0.16, 3.1), marble, 0, -0.63, 0.05));
  scene.add(mesh(new THREE.BoxGeometry(15.8, 3, 2.9), paint("#e27b9b", { roughness: 0.8 }), 0, -2.2, 0.05));
  const steel = paint("#f3c4d2", { roughness: 0.3 });
  root.add(mesh(new THREE.CylinderGeometry(1.2, 1.2, 0.07, 72), steel, 0, -0.115, 0));
  scene.add(mesh(new THREE.CylinderGeometry(0.16, 0.5, 0.42, 48), steel, 0, -0.34, 0));
  // A bowl of cream and some strawberries, so the counter is in use.
  const bowl = lathe([[0, 0], [0.28, 0], [0.5, 0.22], [0.58, 0.46], [0.54, 0.46], [0.46, 0.24], [0, 0.1]], paint("#be1250", { roughness: 0.25, side: THREE.DoubleSide }));
  bowl.position.set(-2.1, -0.55, 0.1);
  const cream = ball(0.5, paint("#fff6ef", { roughness: 0.5 }), -2.1, -0.16, 0.1);
  cream.scale.y = 0.35;
  scene.add(bowl, cream);
  const red = paint("#d41f3a", { roughness: 0.3 });
  const leaf = paint("#5d9a3f");
  const seeds = paint("#ffd98a");
  for (const [x, z, s, r] of [[1.95, 0.5, 1, 0.3], [2.3, 0.2, 0.9, 1.4], [2.15, 0.85, 0.85, -0.8]]) {
    const berry = lathe([[0, -0.2], [0.09, -0.13], [0.17, 0], [0.18, 0.08], [0.1, 0.15], [0, 0.16]], red);
    const tuft = mesh(new THREE.ConeGeometry(0.13, 0.07, 6), leaf, 0, 0.17, 0);
    berry.add(tuft);
    for (let i = 0; i < 26; i++) {
      const a = i * 2.4;
      const h = -0.14 + (i / 26) * 0.24;
      const wide = h < 0 ? 0.172 + h * 0.6 : 0.172 + h * 0.06;
      const seed = ball(0.012, seeds, Math.sin(a) * wide, h, Math.cos(a) * wide);
      seed.castShadow = false;
      berry.add(seed);
    }
    berry.position.set(x, -0.35, z);
    berry.rotation.set(0.15, r, r > 1 ? 0.5 : -0.25);
    berry.scale.setScalar(s * 1.25);
    scene.add(berry);
  }

  const baker = new Baker(scene);
  const [left, right] = baker.arms;
  const bag = pipingBag();
  const knife = paletteKnife();
  scene.add(bag, knife);

  // Sponge, cream, sponge, cream, sponge.
  const layers = [];
  for (let i = 0, y = 0; i < 5; i++) {
    const tall = i % 2 ? 0.075 : 0.225;
    const r = i % 2 ? 0.955 : 0.94;
    const disc = lathe([[0, 0], [r - 0.03, 0], [r, 0.02], [r, tall - 0.02], [r - 0.03, tall], [0, tall]], paint("#fff", { roughness: 0.9 }));
    disc.userData = { y, cream: Boolean(i % 2) };
    layers.push(disc);
    root.add(disc);
    y += tall;
  }

  const bits = new THREE.InstancedMesh(new THREE.CapsuleGeometry(0.028, 0.11, 4, 8), paint("#ffffff", { roughness: 0.4 }), 110);
  const colours = ["#d8124f", "#f7a1ba", "#ffd27a", "#ffffff", "#8fcf9a", "#9d93de"].map((c) => new THREE.Color(c));
  const flight = Array.from({ length: bits.count }, (_, i) => {
    bits.setColorAt(i, colours[i % colours.length]);
    const a = Math.random() * TAU;
    const out = 0.5 + Math.random() * 1.7;
    return { x: Math.cos(a) * out, y: 3 + Math.random() * 2.6, z: Math.sin(a) * out * 0.7 + 0.4, spin: V(Math.random() * 9, Math.random() * 9, Math.random() * 9) };
  });
  bits.frustumCulled = false;
  scene.add(bits);

  // Icing rises from the plate, drips run down from the top, and writing goes left to right.
  const rise = new THREE.Plane(V(0, -1, 0), 9);
  const run = new THREE.Plane(V(0, 1, 0), 9);
  const hand = new THREE.Plane(V(-1, 0, 0), 9);
  cake.frost.clippingPlanes = cake.inside.clippingPlanes = [rise];
  cake.drip.clippingPlanes = [run];
  cake.label.material.clippingPlanes = [hand];

  let wish = { flavour: "strawberry", decoration: "", colour: "", message: "" };
  let steps = [];
  let total = 0;
  let t = 0;
  let playing = false;
  let shown = "";
  let homes = [];

  function plan() {
    const made = cake.decor;
    const bare = cake.dabs.every((dab) => !dab.visible);
    const list = [["enter", 1.2], ["stack", 2.7], ["ice", 2.6], ["drip", 1.1]];
    if (!bare) list.push(["pipe", 3.2]);
    if (made) list.push(["design", 2.6]);
    if (wish.message.trim()) list.push(["write", Math.min(3, 1.2 + wish.message.trim().length * 0.07)]);
    let from = 0;
    steps = list.map(([name, length]) => ({ name, from: (from += length) - length, length }));
    total = from;
    homes = (made ? made.children : []).map((thing) => thing.position.y);
  }
  const part = (name) => {
    const step = steps.find((s) => s.name === name);
    return step ? clamp((t - step.from) / step.length) : t >= total ? 1 : 0;
  };
  const start = (name) => steps.find((s) => s.name === name)?.from ?? total;
  const current = () => (t >= total ? "done" : steps.findLast((s) => t >= s.from).name);

  const pointer = { x: 0, y: 0 };
  let turned = 0;
  let held = null;
  let touched = -1e9;
  let bent = 0.24;
  let zoom = 1;
  let aspect = 1;
  let visible = false;
  let request = 0;
  let last = performance.now();
  let moved = last;
  let slow = 0;
  const dummy = new THREE.Object3D();
  const toolAt = V(1, 1.2, 0);
  const toolWant = V();

  function dressCake(time, dt) {
    const stack = part("stack");
    const ice = part("ice");
    const drip = part("drip");
    const pipe = part("pipe");
    const design = part("design");
    const step = current();

    let landed = 9;
    layers.forEach((layer, i) => {
      const q = stack * 2.7 - i * 0.5;
      const p = clamp(q / 0.5);
      layer.visible = q > 0 && ice < 1;
      const { y, cream: soft } = layer.userData;
      if (soft) {
        layer.position.set(0, y, 0);
        layer.scale.set(pop(p) || 0.001, smooth(p) || 0.001, pop(p) || 0.001);
      } else {
        const e = smooth(p);
        layer.position.set(Math.sin(e * Math.PI) * 0.1, mix(y + 1.25, y, e * e), 0);
        layer.scale.setScalar(Math.max(0.001, pop(p * 2.5)));
      }
      if (p >= 1) landed = Math.min(landed, q - 0.5);
    });
    const squash = still.matches ? 0 : 0.05 * Math.exp(-7 * landed) * Math.cos(landed * 24);
    const cheer = t - total;
    const jump = cheer > 0 && cheer < 0.7 && !still.matches ? Math.sin((cheer / 0.7) * Math.PI) : 0;
    root.scale.set(1 + squash - jump * 0.03, 1 - squash + jump * 0.05, 1 + squash - jump * 0.03);

    cake.rest.visible = cake.slice.visible = ice > 0;
    rise.constant = ice >= 1 ? 9 : mix(-0.02, TOP + 0.06, smooth(ice * 1.1));
    run.constant = drip >= 1 ? 9 : -mix(TOP + 0.06, TOP - 0.42, smooth(drip));
    cake.pearls.forEach((pearl, i) => pearl.scale.setScalar(Math.max(0.001, pop((ice * 1.6 - 0.95 - i * 0.006) / 0.25))));
    for (const scatter of cake.bitMeshes) {
      scatter.visible = !cake.decor && drip > 0.3;
      scatter.position.y = (1 - smooth((drip - 0.3) / 0.7)) * 0.9;
    }
    cake.dabs.forEach((dab, i) => dab.scale.setScalar(Math.max(0.001, pop((pipe * (DABS + 0.6) - i) / 0.85))));
    const things = cake.decor ? cake.decor.children : [];
    things.forEach((thing, i) => {
      const p = (design * 1.35 - (i / things.length)) / 0.35;
      thing.scale.copy(thing.userData.size).multiplyScalar(Math.max(0.001, pop(p)));
      thing.position.y = homes[i] + (1 - smooth(p)) * 0.7;
      const { flutter, flame } = thing.userData;
      if (flutter && !still.matches) {
        const open = 0.75 + Math.sin(time * 3.8 + i) * 0.3;
        flutter[0].rotation.y = -open;
        flutter[1].rotation.y = open;
      }
      if (flame && !still.matches) flame.scale.set(1, 1 + Math.sin(time * 11 + i * 2) * 0.12, 1);
    });
    const write = part("write");
    hand.constant = write >= 1 ? 9 : mix(-0.72, 0.72, write);

    // The turntable.
    let yaw = 0;
    if (step === "ice") yaw = smooth(ice) * TAU * 2;
    else if (step === "drip") yaw = smooth(drip) * (SPOT - TAU / DABS / 2);
    else if (step === "pipe") yaw = SPOT - (Math.min(DABS - 1, pipe * DABS - 0.5) + 0.5) * (TAU / DABS);
    else if (step === "design") yaw = -smooth(design) * TAU;
    else if (step === "done" && !still.matches) yaw = Math.sin((t - total) * 0.55) * 0.22;
    if (!held && time * 1000 - touched > 1800) turned *= Math.exp(-2.5 * dt);
    const goal = yaw + turned;
    // Take the short way round when one step ends and the next begins.
    const off = Math.atan2(Math.sin(goal - root.rotation.y), Math.cos(goal - root.rotation.y));
    root.rotation.y = still.matches ? goal : root.rotation.y + off * (1 - Math.exp(-14 * dt));
  }

  function moveBaker(time, dt) {
    const step = current();
    const rising = pop(part("enter"));
    const busy = !["enter", "done"].includes(step);
    const cheer = t - total;
    const sway = still.matches ? 0 : Math.sin(time * 2.1) * 0.018;
    const jump = cheer > 0 && cheer < 0.9 && !still.matches ? Math.abs(Math.sin((cheer / 0.45) * Math.PI)) * 0.16 : 0;
    baker.body.position.y = (1 - rising) * -3.6 + sway + jump;
    baker.body.rotation.x += ((busy ? 0.1 : 0) - baker.body.rotation.x) * (1 - Math.exp(-5 * dt));
    baker.hat.rotation.z = -0.09 + (still.matches ? 0 : Math.sin(time * 2.1 + 0.6) * 0.025 + jump * 0.4);

    const spin = Math.sin(time * 5) * 0.1;
    let tool = null;
    left.want.set(-1.28, 0.05 + spin * 0.4, -0.35);
    right.want.set(1.3, 0.02, -0.5);
    if (step === "enter" || step === "done") {
      right.want.set(1.2 + (still.matches ? 0 : Math.sin(time * 8) * 0.22), 2.25, -1.25);
      left.want.set(-1.2, -0.38, -0.75);
      if (step === "done") {
        // Wave, then show off the cake.
        if (cheer > 2.6) right.want.set(1.45, 0.42 + sway * 4, -0.1);
        if (cheer > 2.6) left.want.set(-1.45, 0.42 + sway * 4, -0.1);
      }
    } else if (step === "stack") {
      const layer = layers.findLast((l) => l.visible && !l.userData.cream) || layers[0];
      const y = layer.position.y + 0.14;
      left.want.set(-1.02, y, 0.05);
      right.want.set(1.02, y, 0.05);
    } else if (step === "ice" || step === "drip") {
      const h = smooth(part("ice") * 1.1);
      tool = knife;
      toolWant.set(Math.sin(SPOT) * 1.06, mix(0.02, 0.2, h), Math.cos(SPOT) * 1.06);
      knife.rotation.set(0, SPOT, 0);
      if (step === "drip") {
        // Smooth the top.
        toolWant.set(0.35 + spin * 2.4, TOP + 0.1, 0.1);
        knife.rotation.set(-1.15, 0.5, 0);
      }
    } else if (step === "pipe") {
      tool = bag;
      const q = (part("pipe") * DABS) % 1;
      toolWant.set(Math.sin(SPOT) * 0.83, TOP + 0.06 + Math.sin(q * Math.PI) * 0.17, Math.cos(SPOT) * 0.83);
    } else if (step === "design") {
      const q = Math.sin(time * 7);
      right.want.set(0.5 + Math.sin(time * 2.3) * 0.25, 1.75 + cake.tall * 0.5 + q * 0.16, -0.05);
    } else if (step === "write") {
      tool = bag;
      const p = part("write");
      const { position } = cake.label;
      toolWant.set(mix(-0.55, 0.55, p) * cake.label.scale.x, position.y + 0.03, position.z + 0.04 + Math.sin(time * 15) * 0.07);
    }
    bag.visible = tool === bag;
    knife.visible = tool === knife;
    if (tool) {
      if (!tool.userData.out) toolAt.copy(toolWant).add(V(0.5, 0.6, -0.4));
      toolAt.lerp(toolWant, 1 - Math.exp(-20 * dt));
      tool.position.copy(toolAt);
      tool.updateMatrixWorld();
      right.want.copy(tool.localToWorld(V(0, tool === bag ? 0.66 : 1.02, 0)));
      right.now.copy(right.now.distanceTo(right.want) < 0.5 ? right.want : right.now);
      if (tool === bag) bag.scale.set(1 + Math.sin(time * 9) * 0.035, 1, 1 + Math.sin(time * 9) * 0.035);
    }
    bag.userData.out = tool === bag;
    knife.userData.out = tool === knife;

    if (busy) baker.look(step === "stack" ? 0 : 0.2 + spin * 0.4, 0.4, dt);
    else baker.look(pointer.x * 0.5, 0.04 + pointer.y * 0.28, dt);
    baker.grin.visible = !busy;
    baker.smile.visible = busy;
    baker.move(dt, time, rising);
  }

  function throwBits() {
    const age = t - total;
    bits.visible = age > 0 && age < 2.4 && !still.matches;
    if (!bits.visible) return;
    flight.forEach((f, i) => {
      dummy.position.set(f.x * age, TOP + f.y * age - 3.1 * age * age, f.z * age);
      dummy.rotation.set(f.spin.x * age, f.spin.y * age, f.spin.z * age);
      dummy.scale.setScalar(Math.max(0.001, dummy.position.y < -0.5 ? 0 : 1 - clamp((age - 1.7) / 0.7)));
      dummy.updateMatrix();
      bits.setMatrixAt(i, dummy.matrix);
    });
    bits.instanceMatrix.needsUpdate = true;
  }

  function placeCamera(dt) {
    const step = current();
    const near = wish.message.trim() && (step === "write" || (step === "done" && t - total < 2.2));
    const follow = still.matches ? 1 : 1 - Math.exp(-2.6 * dt);
    bent += ((near ? 0.52 : 0.24) - bent) * follow;
    zoom += ((near ? 0.93 : 1) - zoom) * follow;
    const distance = 11.8 * zoom * Math.max(1, 1.02 / aspect);
    const y = near ? 1.42 : 1.38;
    camera.userData.y = mix(camera.userData.y ?? y, y, follow);
    const drift = still.matches ? 0 : pointer.x * 0.35;
    camera.aspect = aspect;
    camera.position.set(drift, camera.userData.y + Math.sin(bent) * distance, -0.3 + Math.cos(bent) * distance);
    camera.lookAt(0, camera.userData.y, -0.3);
    camera.updateProjectionMatrix();
  }

  function draw(now, dt) {
    const time = now / 1000;
    dressCake(time, dt);
    moveBaker(time, dt);
    throwBits();
    placeCamera(dt);
    const step = current();
    if (step !== shown) {
      shown = step;
      onStep(step, steps.map((s) => s.name));
      if (step === "done") onDone();
    }
    gl.render(scene, camera);
  }

  function frame(now) {
    request = 0;
    const gap = Math.max(0, now - last);
    const dt = Math.min(0.1, gap / 1000);
    slow = gap > 45 && gap < 300 ? slow + 1 : Math.max(0, slow - 1);
    if (slow > 8 && sharpness > 0.75) {
      sharpness = sharpness > 1 ? 1 : 0.75;
      slow = 0;
      gl.setPixelRatio(sharpness);
    }
    last = now;
    if (playing) t += dt;
    draw(now, dt);
    // Rest once the cake is done and nobody is around. While paused, hold still.
    const busy = playing && t < total + 4;
    if (busy || held || (playing && now - moved < 9000)) wake();
  }
  function wake() {
    if (!visible || request || document.hidden) return;
    const now = performance.now();
    if (now - last > 400) last = now;
    request = requestAnimationFrame(frame);
  }
  function stir() {
    moved = performance.now();
    wake();
  }
  function once() {
    draw(performance.now(), 0.05);
  }

  function dress() {
    cake.worn = wish.decoration;
    cake.shade = wish.colour;
    cake.flavour(wish.flavour);
    cake.write(wish.message);
    cake.cut(0);
    for (const layer of layers) layer.material.color.set(layer.userData.cream ? cake.look.cream : cake.look.sponge);
    plan();
  }
  function go(to) {
    t = to;
    shown = "";
    if (still.matches) {
      t = total + 5;
      once();
    } else {
      playing = true;
      stir();
    }
  }

  dress();
  t = still.matches ? total + 5 : 0;
  camera.aspect = 1;
  placeCamera(1);
  await gl.compileAsync(scene, camera);
  await document.fonts.load('700 100px "Baloo Da 2"').catch(() => {});
  host.replaceChildren(el);

  new ResizeObserver(() => {
    const { clientWidth: w, clientHeight: h } = host;
    if (!w || !h) return;
    aspect = w / h;
    gl.setSize(w, h, false);
    once();
    stir();
  }).observe(host);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    // Wait until there is something to see before starting.
    if (visible) wake();
  }).observe(host);
  document.addEventListener("visibilitychange", wake);
  addEventListener("scroll", stir, { passive: true });
  addEventListener("pointermove", (e) => {
    const box = host.getBoundingClientRect();
    pointer.x = Math.max(-1, Math.min(1, (e.clientX - box.left - box.width / 2) / (innerWidth / 2)));
    pointer.y = Math.max(-1, Math.min(1, (e.clientY - box.top - box.height * 0.3) / (innerHeight / 2)));
    stir();
  }, { passive: true });

  // The finished cake can be turned.
  el.addEventListener("pointerdown", (e) => {
    if (t < total || !playing) return;
    held = e.clientX;
    el.setPointerCapture(e.pointerId);
  });
  el.addEventListener("pointermove", (e) => {
    if (held === null) return;
    turned += (e.clientX - held) / 110;
    held = e.clientX;
  });
  const release = () => {
    held = null;
    touched = performance.now();
  };
  el.addEventListener("pointerup", release);
  el.addEventListener("pointercancel", release);

  return {
    get playing() {
      return playing;
    },
    /* Change the cake, and go back only as far as the change needs. */
    set(change) {
      const was = wish;
      wish = { ...wish, ...change };
      dress();
      if (was.flavour !== wish.flavour) go(start("stack"));
      else if (was.decoration !== wish.decoration || was.colour !== wish.colour) go(Math.min(start("pipe"), start("design")));
      else if (was.message !== wish.message) go(start("write"));
    },
    jump(name) {
      go(start(name));
    },
    start() {
      go(0);
    },
    again() {
      go(start("stack"));
    },
    skip() {
      go(total);
    },
    play(on) {
      playing = on;
      last = performance.now();
      stir();
    },
  };
}
