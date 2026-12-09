/**
 * Loads the Dickens Christmas village built in Blender (village.glb): four
 * shopfronts around a big tree on a floating island, a sidewalk, lamps,
 * the chestnut cart and townsfolk. Adds a dusk sky, warm lamp and window
 * light, falling snow and chimney smoke, keeps the slow spin, and draws the
 * countdown plus the day's KJV verse as HTML text over the scene.
 *
 * prefers-reduced-motion stops the spin, the bob, the twinkle, the snowfall
 * and the smoke (the snow and smoke stay on screen, just still).
 */

import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { isOff, remainingParts, vacationInstant, verseFor } from "./verses.js";

// ---------------------------------------------------------------------------
// Renderer, scene, camera
// ---------------------------------------------------------------------------

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  alpha: true,
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
// Deep blue dusk haze, so the far side of the island softens into the sky.
scene.fog = new THREE.Fog(0x232a52, 26, 60);

const camera = new THREE.PerspectiveCamera(
  40,
  window.innerWidth / window.innerHeight,
  0.1,
  140
);

// Dusk lighting: a blue evening sky, a cool moon that casts the shadows,
// and a faint warm bounce from the shop windows.
const hemi = new THREE.HemisphereLight(0x6f7fc0, 0x3a2c34, 1.25);
scene.add(hemi);

const moon = new THREE.DirectionalLight(0xb4c4ff, 1.15);
moon.position.set(-7, 12, 5);
moon.castShadow = true;
moon.shadow.mapSize.set(2048, 2048);
moon.shadow.radius = 3;
moon.shadow.bias = -0.0008;
const shadowSpan = 7.5;
moon.shadow.camera.near = 1;
moon.shadow.camera.far = 34;
moon.shadow.camera.left = -shadowSpan;
moon.shadow.camera.right = shadowSpan;
moon.shadow.camera.top = shadowSpan;
moon.shadow.camera.bottom = -shadowSpan;
scene.add(moon);
scene.add(moon.target);

const warmFill = new THREE.DirectionalLight(0xffc08a, 0.35);
warmFill.position.set(6, 2.5, -4);
scene.add(warmFill);

// ---------------------------------------------------------------------------
// Controls. prefers-reduced-motion stops the spin and the bob.
// ---------------------------------------------------------------------------

const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

function motionReduced() {
  return motionQuery.matches;
}

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.enablePan = false;
controls.minDistance = 7;
controls.maxDistance = 42;
controls.minPolarAngle = Math.PI * 0.12;
controls.maxPolarAngle = Math.PI * 0.56;
controls.autoRotate = !motionReduced();
controls.autoRotateSpeed = 0.45;

// The village is twice the size of the old island, so the camera sits
// farther back. The target sits below the island's middle, which lifts the
// village up the screen and clear of the reading card along the bottom.
// A portrait phone is narrower and its card is taller, so it backs off more.
const HOME_DIR = new THREE.Vector3(4.85, 3.05, 5.1).normalize();
let framedPortrait = null;

function frameSettings() {
  const aspect = window.innerWidth / window.innerHeight;
  const portrait = aspect < 0.9;
  // A tall phone gets a wider lens, then backs off until the whole ring of
  // the island (about 6.4 units from the middle, plus a margin) fits across the screen.
  camera.fov = portrait ? 50 : 40;
  camera.updateProjectionMatrix();
  const halfFov = THREE.MathUtils.degToRad(camera.fov / 2);
  const halfWidth = Math.atan(Math.tan(halfFov) * aspect);
  const fit = (portrait ? 7.0 : 6.4) / Math.tan(halfWidth);
  if (portrait) {
    return { portrait, distance: Math.min(40, Math.max(18, fit)), targetY: -2.4 };
  }
  return { portrait, distance: Math.max(14.6, fit), targetY: -0.35 };
}

function frameDistance() {
  const { portrait, distance, targetY } = frameSettings();
  controls.target.set(0, targetY, 0);
  if (framedPortrait === null) {
    camera.position.copy(controls.target).add(HOME_DIR.clone().multiplyScalar(distance));
    framedPortrait = portrait;
  } else {
    const offset = camera.position.clone().sub(controls.target);
    offset.setLength(distance);
    camera.position.copy(controls.target).add(offset);
    framedPortrait = portrait;
  }
  scene.fog.near = distance * 0.95;
  scene.fog.far = distance * 2.6;
  controls.update();
}

frameDistance();

let resumeRotateAt = 0;
function pauseAutoRotate() {
  controls.autoRotate = false;
  if (!motionReduced()) resumeRotateAt = performance.now() + 1500;
}
controls.addEventListener("start", pauseAutoRotate);
motionQuery.addEventListener("change", () => {
  controls.autoRotate = !motionReduced();
  resumeRotateAt = 0;
});

// ---------------------------------------------------------------------------
// Small textures drawn on a canvas: a soft round flake and a warm halo
// ---------------------------------------------------------------------------

function radialTexture(size, stops) {
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  for (const [at, color] of stops) g.addColorStop(at, color);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const flakeTex = radialTexture(32, [
  [0, "rgba(255,255,255,1)"],
  [0.45, "rgba(255,255,255,0.85)"],
  [1, "rgba(255,255,255,0)"],
]);
const haloTex = radialTexture(64, [
  [0, "rgba(255,214,150,0.9)"],
  [0.25, "rgba(255,180,100,0.35)"],
  [1, "rgba(255,160,80,0)"],
]);

// ---------------------------------------------------------------------------
// The village model
// ---------------------------------------------------------------------------

const startTime = performance.now();
let island = null;
let clouds = [];
const bulbMaterials = [];
const flickers = [];
const smokePuffs = [];

const loader = new GLTFLoader();

function rememberBulb(mat) {
  if (!mat || mat.userData._bulb) return;
  mat.userData._bulb = true;
  mat.userData.base = mat.emissiveIntensity > 0 ? mat.emissiveIntensity : 1;
  mat.userData.phase = bulbMaterials.length * 1.7;
  mat.userData.speed = 2.1 + bulbMaterials.length * 0.35;
  bulbMaterials.push(mat);
}

function addGlow(marker) {
  const name = marker.name;
  const isLamp = name.startsWith("Glow_Lamp");
  const isCart = name === "Glow_Cart";
  const light = new THREE.PointLight(
    isCart ? 0xffa24a : 0xffb867,
    isLamp ? 5.5 : isCart ? 3.2 : 4.2,
    isLamp ? 4.6 : 3.6,
    1.6
  );
  marker.add(light);
  if (isLamp || isCart) {
    const halo = new THREE.Sprite(
      new THREE.SpriteMaterial({
        map: haloTex,
        color: 0xffd08a,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        opacity: isCart ? 0.55 : 0.75,
        fog: false,
      })
    );
    halo.scale.setScalar(isCart ? 0.9 : 1.1);
    marker.add(halo);
    flickers.push({ light, halo, base: light.intensity, phase: marker.position.x * 3.1 + marker.position.z });
  }
}

// Chimney smoke: soft low-poly puffs that rise, swell and fade.
const puffGeo = new THREE.IcosahedronGeometry(1, 0);
const PUFFS_PER_CHIMNEY = 7;

function addSmoke(marker, index) {
  const isCart = marker.name.startsWith("Smoke_Cart");
  for (let i = 0; i < PUFFS_PER_CHIMNEY; i += 1) {
    const mat = new THREE.MeshLambertMaterial({
      color: isCart ? 0xd8d2c8 : 0xc4c8d6,
      emissive: 0x2a2c3c,
      transparent: true,
      opacity: 0.5,
      depthWrite: false,
      flatShading: true,
    });
    const puff = new THREE.Mesh(puffGeo, mat);
    puff.rotation.set(Math.random() * 3, Math.random() * 3, Math.random() * 3);
    marker.parent.add(puff);
    smokePuffs.push({
      puff,
      origin: marker.position.clone(),
      age: i / PUFFS_PER_CHIMNEY,
      speed: isCart ? 0.34 : 0.22 + (index % 3) * 0.02,
      rise: isCart ? 0.8 : 1.7,
      size: isCart ? 0.06 : 0.11,
      spin: 0.3 + Math.random() * 0.4,
      seed: Math.random() * 10,
    });
  }
}

function stepSmoke(dt, t, reduce) {
  for (const s of smokePuffs) {
    if (!reduce) s.age = (s.age + dt * s.speed) % 1;
    const a = s.age;
    const drift = a * a;
    s.puff.position.set(
      s.origin.x + drift * 0.55 + Math.sin(s.seed + a * 5) * 0.06,
      s.origin.y + a * s.rise,
      s.origin.z + drift * 0.25 + Math.cos(s.seed + a * 4) * 0.05
    );
    s.puff.scale.setScalar(s.size * (0.6 + a * 2.2));
    const fadeIn = Math.min(1, a * 6);
    s.puff.material.opacity = 0.55 * fadeIn * (1 - a) ** 1.3;
    if (!reduce) s.puff.rotation.y += dt * s.spin;
  }
}

loader.load(
  "./village.glb",
  (gltf) => {
    const root = gltf.scene;
    const glows = [];
    const smokes = [];
    root.traverse((obj) => {
      if (obj.isMesh) {
        const isCloud = obj.name.startsWith("Cloud");
        const matName = obj.material ? obj.material.name : "";
        const glowing = /^(WindowGlow|Bulb|LampGlass|Coals|Star)/.test(matName);
        obj.castShadow = !glowing && !matName.startsWith("Sign");
        obj.receiveShadow = !isCloud && !glowing;
        if (matName.startsWith("Bulb")) rememberBulb(obj.material);
        if (matName === "Coals") {
          flickers.push({ mat: obj.material, base: obj.material.emissiveIntensity, phase: 0.7 });
        }
        if (isCloud) {
          // Night clouds: lit a little from below by the village.
          obj.material.emissive = new THREE.Color(0x3a3f66);
          obj.material.emissiveIntensity = 0.6;
        }
      }
      if (obj.name.startsWith("Glow_")) glows.push(obj);
      if (obj.name.startsWith("Smoke_")) smokes.push(obj);
    });
    scene.add(root);

    island = root.getObjectByName("Island");
    glows.forEach(addGlow);
    smokes.forEach(addSmoke);

    clouds = ["Cloud1", "Cloud2", "Cloud3", "Cloud4"]
      .map((name) => root.getObjectByName(name))
      .filter(Boolean)
      .map((obj, i) => ({
        obj,
        baseY: obj.position.y,
        phase: i * 1.3,
        amount: 0.14 + i * 0.03,
        speed: 0.45 + i * 0.1,
      }));

    window.__ISLAND_READY__ = true;
    window.__VILLAGE_READY__ = true;
  },
  undefined,
  (error) => {
    console.error("Could not load village.glb:", error);
    window.__ISLAND_ERROR__ = String(error);
  }
);

// ---------------------------------------------------------------------------
// Snowfall: one Points cloud of soft flakes around the island
// ---------------------------------------------------------------------------

const FLAKES = 1600;
const SNOW_RADIUS = 11;
const SNOW_TOP = 11;
const SNOW_BOTTOM = -7;
const snowPositions = new Float32Array(FLAKES * 3);
const snowSpeed = new Float32Array(FLAKES);
const snowPhase = new Float32Array(FLAKES);
for (let i = 0; i < FLAKES; i += 1) {
  const r = SNOW_RADIUS * Math.sqrt(Math.random());
  const a = Math.random() * Math.PI * 2;
  snowPositions[i * 3] = Math.cos(a) * r;
  snowPositions[i * 3 + 1] = SNOW_BOTTOM + Math.random() * (SNOW_TOP - SNOW_BOTTOM);
  snowPositions[i * 3 + 2] = Math.sin(a) * r;
  snowSpeed[i] = 0.45 + Math.random() * 0.55;
  snowPhase[i] = Math.random() * Math.PI * 2;
}
const snowGeo = new THREE.BufferGeometry();
snowGeo.setAttribute("position", new THREE.BufferAttribute(snowPositions, 3));
const snow = new THREE.Points(
  snowGeo,
  new THREE.PointsMaterial({
    map: flakeTex,
    color: 0xf2f6ff,
    size: 0.11,
    sizeAttenuation: true,
    transparent: true,
    opacity: 0.9,
    depthWrite: false,
  })
);
scene.add(snow);

function stepSnow(dt, t) {
  for (let i = 0; i < FLAKES; i += 1) {
    const k = i * 3;
    snowPositions[k + 1] -= snowSpeed[i] * dt;
    snowPositions[k] += Math.sin(t * 0.7 + snowPhase[i]) * 0.12 * dt;
    snowPositions[k + 2] += Math.cos(t * 0.5 + snowPhase[i]) * 0.1 * dt;
    if (snowPositions[k + 1] < SNOW_BOTTOM) snowPositions[k + 1] = SNOW_TOP;
  }
  snowGeo.attributes.position.needsUpdate = true;
}

window.__setAngle = function setAngle(radians) {
  const offset = camera.position.clone().sub(controls.target);
  const radius = Math.hypot(offset.x, offset.z);
  camera.position.set(
    controls.target.x + Math.cos(radians) * radius,
    camera.position.y,
    controls.target.z + Math.sin(radians) * radius
  );
  controls.autoRotate = false;
  controls.update();
};

// ---------------------------------------------------------------------------
// Countdown and verse. HTML text, updated from the Toronto clock.
// ---------------------------------------------------------------------------

const panelEl = document.getElementById("panel");
const statusEl = document.getElementById("status");
const verseEl = document.getElementById("verse");
const referenceEl = document.getElementById("reference");
const spokenEl = document.getElementById("spoken");

const countdownEl = document.createElement("div");
countdownEl.className = "countdown";
countdownEl.setAttribute("aria-hidden", "true");

const unitNodes = {};
for (const [key, singular, plural] of [
  ["days", "day", "days"],
  ["hours", "hour", "hours"],
  ["minutes", "minute", "minutes"],
  ["seconds", "second", "seconds"],
]) {
  const cell = document.createElement("div");
  const num = document.createElement("b");
  const label = document.createElement("span");
  cell.append(num, label);
  countdownEl.append(cell);
  unitNodes[key] = { num, label, singular, plural };
}

const offEl = document.createElement("div");
offEl.hidden = true;
const offTitle = document.createElement("p");
offTitle.className = "off-title";
offTitle.textContent = "You're off.";
const offNote = document.createElement("p");
offNote.className = "off-note";
offNote.textContent = "Vacation started December 17 at 4:30 p.m., Toronto time.";
offEl.append(offTitle, offNote);
statusEl.append(countdownEl, offEl);

let spokenKey = "";

function renderClock() {
  const now = new Date();
  const target = vacationInstant();
  const offNow = isOff(now);
  const parts = remainingParts(target.getTime() - now.getTime());
  const verse = verseFor(now);

  panelEl.dataset.state = offNow ? "off" : "counting";
  countdownEl.hidden = offNow;
  offEl.hidden = !offNow;

  if (!offNow) {
    for (const key of Object.keys(unitNodes)) {
      const node = unitNodes[key];
      node.num.textContent = String(parts[key]).padStart(2, "0");
      node.label.textContent = parts[key] === 1 ? node.singular : node.plural;
    }
  }

  verseEl.textContent = verse.text;
  referenceEl.textContent = verse.reference;

  const key = offNow
    ? `off|${verse.reference}`
    : `${parts.days}|${parts.hours}|${parts.minutes}|${verse.reference}`;
  if (key !== spokenKey) {
    spokenKey = key;
    spokenEl.textContent = offNow
      ? `You're off. ${verse.text} ${verse.reference}.`
      : `${parts.days} days, ${parts.hours} hours, ${parts.minutes} minutes until December 17, 4:30 p.m. Toronto. ${verse.text} ${verse.reference}.`;
  }
}

renderClock();
window.setInterval(renderClock, 1000);

// ---------------------------------------------------------------------------
// Animation
// ---------------------------------------------------------------------------

let lastFrame = performance.now();

function animate() {
  requestAnimationFrame(animate);
  const now = performance.now();
  const dt = Math.min(0.05, (now - lastFrame) / 1000);
  lastFrame = now;
  const t = (now - startTime) / 1000;
  const reduce = motionReduced();

  if (island) {
    island.position.y = reduce ? 0 : Math.sin(t * 0.6) * 0.09;
  }
  for (const cloud of clouds) {
    cloud.obj.position.y = reduce
      ? cloud.baseY
      : cloud.baseY + Math.sin(t * cloud.speed + cloud.phase) * cloud.amount;
  }

  stepSmoke(dt, t, reduce);
  if (!reduce) stepSnow(dt, t);

  if (reduce) {
    controls.autoRotate = false;
    for (const mat of bulbMaterials) mat.emissiveIntensity = mat.userData.base;
    for (const f of flickers) {
      if (f.light) f.light.intensity = f.base;
      if (f.mat) f.mat.emissiveIntensity = f.base;
    }
  } else {
    if (!controls.autoRotate && resumeRotateAt && performance.now() > resumeRotateAt) {
      controls.autoRotate = true;
      resumeRotateAt = 0;
    }
    for (const mat of bulbMaterials) {
      const pulse = 0.55 + 0.45 * Math.sin(t * mat.userData.speed + mat.userData.phase);
      mat.emissiveIntensity = mat.userData.base * pulse;
    }
    for (const f of flickers) {
      const wobble = 0.92 + 0.05 * Math.sin(t * 7.3 + f.phase) + 0.03 * Math.sin(t * 13.1 + f.phase * 2);
      if (f.light) f.light.intensity = f.base * wobble;
      if (f.mat) f.mat.emissiveIntensity = f.base * (0.8 + 0.2 * Math.sin(t * 5 + f.phase));
    }
  }

  controls.update();
  renderer.render(scene, camera);
}

animate();

window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  frameDistance();
});
