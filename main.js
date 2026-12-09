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
import {
  TIME_ZONE,
  VACATION,
  isOff,
  remainingParts,
  vacationInstant,
  verseFor,
  zonedLocalToUtc,
} from "./verses.js";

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
    return { portrait, distance: Math.min(40, Math.max(18, fit)), targetY: -3.0 };
  }
  return { portrait, distance: Math.max(15.6, fit), targetY: -0.2 };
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

    clouds = [];
    for (let i = 1; root.getObjectByName(`Cloud${i}`); i += 1) {
      const obj = root.getObjectByName(`Cloud${i}`);
      clouds.push({
        obj,
        baseY: obj.position.y,
        radius: Math.hypot(obj.position.x, obj.position.z),
        angle: Math.atan2(obj.position.z, obj.position.x),
        orbit: (0.012 + 0.004 * (i % 3)) * (i % 2 ? 1 : -1),
        phase: i * 1.3,
        amount: 0.14 + i * 0.02,
        speed: 0.45 + i * 0.07,
      });
    }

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

window.__getAzimuth = () => controls.getAzimuthalAngle();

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
// The target instant, the verse for each day and the "You're off." state all
// come from verses.js, unchanged.
// ---------------------------------------------------------------------------

const panelEl = document.getElementById("panel");
const statusEl = document.getElementById("status");
const verseEl = document.getElementById("verse");
const verseScrollEl = document.getElementById("verse-scroll");
const referenceEl = document.getElementById("reference");
const spokenEl = document.getElementById("spoken");
const headlineEl = document.getElementById("headline");
const todayEl = document.getElementById("today");
const targetEl = document.getElementById("target");
const candlesEl = document.getElementById("candles");
const progressTextEl = document.getElementById("progress-text");

const countdownEl = document.createElement("div");
countdownEl.className = "units";
countdownEl.setAttribute("aria-hidden", "true");

const unitNodes = {};
for (const [key, singular, plural] of [
  ["days", "day", "days"],
  ["hours", "hour", "hours"],
  ["minutes", "minute", "minutes"],
  ["seconds", "second", "seconds"],
]) {
  const cell = document.createElement("div");
  cell.className = "unit";
  const swing = document.createElement("div");
  swing.className = "swing";
  const string = document.createElement("span");
  string.className = "string";
  const ball = document.createElement("div");
  ball.className = "ball";
  const num = document.createElement("span");
  num.className = "num";
  ball.append(num);
  swing.append(string, ball);
  const label = document.createElement("span");
  label.className = "unit-label";
  cell.append(swing, label);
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

// One candle for each day from December 1 to the 17th, and a star at the door.
const CANDLES = VACATION.day;
const candleNodes = [];
for (let i = 0; i < CANDLES; i += 1) {
  const candle = document.createElement("span");
  candle.className = "candle";
  candlesEl.append(candle);
  candleNodes.push(candle);
}
const doorNode = document.createElement("span");
doorNode.className = "door";
doorNode.textContent = "\u2726";
candlesEl.append(doorNode);

const HEADLINES = {
  far: "A long, quiet winter",
  long: "The days stay quiet",
  closing: "The cold is thinning",
  close: "Almost at the door",
  festive: "The merriest day",
};

const dateParts = new Intl.DateTimeFormat("en-US", {
  timeZone: TIME_ZONE,
  weekday: "long",
  month: "long",
  day: "numeric",
  year: "numeric",
});
const shortDate = new Intl.DateTimeFormat("en-US", {
  timeZone: TIME_ZONE,
  weekday: "short",
  month: "short",
  day: "numeric",
});
const ymdParts = new Intl.DateTimeFormat("en-CA", {
  timeZone: TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

function calendarDaysLeft(now) {
  const [y, m, d] = ymdParts.format(now).split("-").map(Number);
  const today = Date.UTC(y, m - 1, d);
  const goal = Date.UTC(VACATION.year, VACATION.month - 1, VACATION.day);
  return Math.round((goal - today) / 86400000);
}

const hour12 = VACATION.hour % 12 || 12;
const meridiem = VACATION.hour >= 12 ? "p.m." : "a.m.";
const minuteText = String(VACATION.minute).padStart(2, "0");
const targetText = `${dateParts.format(vacationInstant())} \u00b7 ${hour12}:${minuteText} ${meridiem} Toronto`;
targetEl.textContent = targetText;

// The candle march starts on December 1 at midnight, Toronto time.
const marchStart = zonedLocalToUtc(VACATION.year, 12, 1, 0, 0, TIME_ZONE).getTime();

let spokenKey = "";
let lastVerseRef = "";
let lastCandles = -1;
let lastProgress = "";

function renderClock() {
  const now = new Date();
  const target = vacationInstant();
  const offNow = isOff(now);
  const parts = remainingParts(target.getTime() - now.getTime());
  const verse = verseFor(now);
  const daysLeft = calendarDaysLeft(now);

  panelEl.dataset.state = offNow ? "off" : "counting";
  countdownEl.hidden = offNow;
  offEl.hidden = !offNow;
  headlineEl.hidden = offNow;
  todayEl.textContent = shortDate.format(now).replace(",", " \u00b7");

  if (!offNow) {
    for (const key of Object.keys(unitNodes)) {
      const node = unitNodes[key];
      node.num.textContent = String(parts[key]).padStart(2, "0");
      node.label.textContent = parts[key] === 1 ? node.singular : node.plural;
    }
    const tone =
      daysLeft <= 0 ? "festive" : daysLeft >= 18 ? "far" : daysLeft >= 11 ? "long" : daysLeft >= 6 ? "closing" : "close";
    headlineEl.textContent = HEADLINES[tone];
  }

  // Progress: candles lit up to today, plus how far along the march we are.
  const lit = offNow ? CANDLES : Math.min(CANDLES, Math.max(1, CANDLES - Math.max(daysLeft, 0)));
  if (lit !== lastCandles) {
    lastCandles = lit;
    candleNodes.forEach((node, i) => node.classList.toggle("lit", i < lit));
    doorNode.classList.toggle("lit", lit >= CANDLES);
  }
  const span = target.getTime() - marchStart;
  const pct = offNow ? 100 : Math.max(0, Math.min(100, Math.floor(((now.getTime() - marchStart) / span) * 100)));
  let progressHtml;
  if (offNow) {
    progressHtml = "Every candle is lit. <b>The door is open.</b>";
  } else if (daysLeft <= 0) {
    progressHtml = `Every candle is lit \u00b7 <b>today is the day</b> \u00b7 ${pct}% of the way`;
  } else {
    const sleeps = daysLeft === 1 ? "1 sleep" : `${daysLeft} sleeps`;
    progressHtml = `Candle <b>${lit}</b> of ${CANDLES} \u00b7 <b>${sleeps}</b> to go \u00b7 ${pct}% of the way`;
  }
  if (progressHtml !== lastProgress) {
    lastProgress = progressHtml;
    progressTextEl.innerHTML = progressHtml;
  }

  if (verse.reference !== lastVerseRef) {
    lastVerseRef = verse.reference;
    verseEl.textContent = verse.text;
    referenceEl.textContent = verse.reference;
    verseEl.classList.toggle("long", verse.text.length > 170);
    verseScrollEl.scrollTop = 0;
  }
  verseScrollEl.classList.toggle("scrolls", verseScrollEl.scrollHeight > verseScrollEl.clientHeight + 1);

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
// Glass reflection. As the island turns, a soft highlight slides across the
// card, glowing in the colour of the shop window that is passing behind it.
// Only four CSS variables change, and only when the angle has moved.
// ---------------------------------------------------------------------------

// Window glow of the shops, in the order the camera meets them as it turns:
// Toys, Books, Baker, Linen (one every quarter turn).
const SHOP_GLOW = [
  [255, 176, 103],
  [255, 215, 161],
  [255, 177, 90],
  [255, 201, 138],
];
const lerp = (a, b, t) => a + (b - a) * t;
let lastSheenAngle = Infinity;

function setSheen(x, warm, rgb) {
  panelEl.style.setProperty("--sheen-x", `${x.toFixed(1)}%`);
  panelEl.style.setProperty("--sheen-warm", warm.toFixed(3));
  panelEl.style.setProperty("--sheen-rgb", rgb.map(Math.round).join(" "));
  // A little clearer over dark streets, a little denser over bright windows.
  panelEl.style.setProperty("--glass-a", (0.7 + 0.08 * warm).toFixed(3));
}

function updateSheen() {
  const az = controls.getAzimuthalAngle();
  if (Math.abs(az - lastSheenAngle) < 0.004) return;
  lastSheenAngle = az;
  // k counts quarter turns from the Toys shop; f is how far off a shop's
  // front we are (0 means a shop window is dead ahead).
  const k = (az - Math.PI / 4) / (Math.PI / 2);
  const near = Math.round(k);
  const f = k - near;
  const idx = ((near % 4) + 4) % 4;
  const next = (((near + (f >= 0 ? 1 : -1)) % 4) + 4) % 4;
  const mix = Math.abs(f) * 2 > 1 ? 1 : Math.abs(f) * 2;
  const rgb = SHOP_GLOW[idx].map((c, i) => lerp(c, SHOP_GLOW[next][i], mix * 0.5));
  const warm = 0.2 + 0.8 * Math.cos(Math.PI * f) ** 2;
  setSheen(-12 + 124 * (f + 0.5), warm, rgb);
}

function staticSheen() {
  lastSheenAngle = Infinity;
  setSheen(38, 0.45, SHOP_GLOW[0]);
}
if (motionReduced()) staticSheen();
motionQuery.addEventListener("change", () => {
  if (motionReduced()) staticSheen();
});

// ---------------------------------------------------------------------------
// Moving the card. Drag it with a mouse, finger or pen; it never turns the
// island (the card is not part of the canvas, and we stop the events anyway).
// It stays inside the window, remembers where you left it, and a double-click
// or double-tap puts it back at the bottom.
// ---------------------------------------------------------------------------

const POS_KEY = "christmas-card-position-v1";
const EDGE = 8;
let placed = null; // { cx, cy }: the card's centre as a fraction of the window

function applyPlacement() {
  if (!placed) return;
  const w = panelEl.offsetWidth;
  const h = panelEl.offsetHeight;
  const maxLeft = Math.max(EDGE, window.innerWidth - w - EDGE);
  const maxTop = Math.max(EDGE, window.innerHeight - h - EDGE);
  const left = Math.min(maxLeft, Math.max(EDGE, placed.cx * window.innerWidth - w / 2));
  const top = Math.min(maxTop, Math.max(EDGE, placed.cy * window.innerHeight - h / 2));
  panelEl.classList.add("placed");
  panelEl.style.left = `${left}px`;
  panelEl.style.top = `${top}px`;
}

function placeAt(left, top) {
  const w = panelEl.offsetWidth;
  const h = panelEl.offsetHeight;
  placed = {
    cx: (left + w / 2) / window.innerWidth,
    cy: (top + h / 2) / window.innerHeight,
  };
  applyPlacement();
}

function resetPlacement() {
  placed = null;
  panelEl.classList.remove("placed");
  panelEl.style.left = "";
  panelEl.style.top = "";
  try {
    localStorage.removeItem(POS_KEY);
  } catch (e) {
    /* storage may be blocked; the card still works */
  }
}

function savePlacement() {
  if (!placed) return;
  try {
    localStorage.setItem(POS_KEY, JSON.stringify(placed));
  } catch (e) {
    /* ignore */
  }
}

try {
  const saved = JSON.parse(localStorage.getItem(POS_KEY) || "null");
  if (saved && Number.isFinite(saved.cx) && Number.isFinite(saved.cy)) {
    placed = { cx: Math.min(1, Math.max(0, saved.cx)), cy: Math.min(1, Math.max(0, saved.cy)) };
    applyPlacement();
  }
} catch (e) {
  /* ignore a bad saved value */
}

let drag = null;
let lastTapAt = 0;

panelEl.addEventListener("pointerdown", (event) => {
  if (event.pointerType === "mouse" && event.button !== 0) return;
  event.stopPropagation();
  const rect = panelEl.getBoundingClientRect();
  drag = {
    id: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    left: rect.left,
    top: rect.top,
    moved: false,
    at: performance.now(),
  };
  panelEl.setPointerCapture(event.pointerId);
});

panelEl.addEventListener("pointermove", (event) => {
  if (!drag || event.pointerId !== drag.id) return;
  event.stopPropagation();
  const dx = event.clientX - drag.startX;
  const dy = event.clientY - drag.startY;
  if (!drag.moved && Math.hypot(dx, dy) < 4) return;
  if (!drag.moved) {
    drag.moved = true;
    panelEl.classList.add("dragging");
  }
  const w = panelEl.offsetWidth;
  const h = panelEl.offsetHeight;
  const left = Math.min(window.innerWidth - w - EDGE, Math.max(EDGE, drag.left + dx));
  const top = Math.min(window.innerHeight - h - EDGE, Math.max(EDGE, drag.top + dy));
  placeAt(left, top);
});

function endDrag(event) {
  if (!drag || event.pointerId !== drag.id) return;
  event.stopPropagation();
  const wasDrag = drag.moved;
  const startedAt = drag.at;
  drag = null;
  panelEl.classList.remove("dragging");
  if (panelEl.hasPointerCapture(event.pointerId)) panelEl.releasePointerCapture(event.pointerId);
  if (wasDrag) {
    savePlacement();
    lastTapAt = 0;
    return;
  }
  // A quick tap. Two in a row put the card back.
  if (event.type === "pointerup") {
    const now = performance.now();
    if (now - lastTapAt < 380 && now - startedAt < 300) {
      resetPlacement();
      lastTapAt = 0;
    } else {
      lastTapAt = now;
    }
  }
}
panelEl.addEventListener("pointerup", endDrag);
panelEl.addEventListener("pointercancel", endDrag);
panelEl.addEventListener("dblclick", (event) => {
  event.stopPropagation();
  resetPlacement();
});
panelEl.addEventListener("wheel", (event) => event.stopPropagation(), { passive: true });

// Keyboard: arrow keys nudge the card, Home or Escape puts it back.
panelEl.addEventListener("keydown", (event) => {
  const step = event.shiftKey ? 60 : 20;
  const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
  if (event.key === "Home" || event.key === "Escape") {
    resetPlacement();
    event.preventDefault();
  } else if (moves[event.key]) {
    const rect = panelEl.getBoundingClientRect();
    const [dx, dy] = moves[event.key];
    placeAt(rect.left + dx, rect.top + dy);
    savePlacement();
    event.preventDefault();
  }
});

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
    if (!reduce) cloud.angle += cloud.orbit * dt;
    cloud.obj.position.x = Math.cos(cloud.angle) * cloud.radius;
    cloud.obj.position.z = Math.sin(cloud.angle) * cloud.radius;
    cloud.obj.position.y = reduce
      ? cloud.baseY
      : cloud.baseY + Math.sin(t * cloud.speed + cloud.phase) * cloud.amount;
  }
  if (!reduce) updateSheen();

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
  applyPlacement();
});
