/**
 * Loads the low-poly island and the Christmas props built in Blender,
 * keeps the slow spin, and draws the countdown plus the day's KJV verse
 * as HTML text over the scene.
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
renderer.toneMappingExposure = 1.2;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0xc5dff2, 14, 28);

const camera = new THREE.PerspectiveCamera(
  42,
  window.innerWidth / window.innerHeight,
  0.1,
  80
);
// A little higher than the original frame so the island sits above the
// reading card along the bottom of the screen. The real distance is chosen
// once the controls exist, because a portrait screen needs to sit farther back.
camera.position.set(4.85, 3.35, 5.25);

const hemi = new THREE.HemisphereLight(0xc5e0f5, 0xe8eadc, 1.05);
scene.add(hemi);

const sun = new THREE.DirectionalLight(0xfff1d0, 2.05);
sun.position.set(6.5, 9.5, 4.5);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.radius = 3;
sun.shadow.bias = -0.0006;
const shadowSpan = 8;
sun.shadow.camera.near = 1;
sun.shadow.camera.far = 28;
sun.shadow.camera.left = -shadowSpan;
sun.shadow.camera.right = shadowSpan;
sun.shadow.camera.top = shadowSpan;
sun.shadow.camera.bottom = -shadowSpan;
scene.add(sun);
scene.add(sun.target);

const fill = new THREE.DirectionalLight(0xcfe4ff, 0.45);
fill.position.set(-5, 3, -3);
scene.add(fill);

// ---------------------------------------------------------------------------
// Controls. prefers-reduced-motion stops the spin and the bob.
// ---------------------------------------------------------------------------

const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

function motionReduced() {
  return motionQuery.matches;
}

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0.0, 0.05, 0.15);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.enablePan = false;
controls.minDistance = 4;
controls.maxDistance = 18;
controls.minPolarAngle = Math.PI * 0.12;
controls.maxPolarAngle = Math.PI * 0.58;
controls.autoRotate = !motionReduced();
controls.autoRotateSpeed = 0.55;

// Desktop sits in close. A portrait phone is narrower, so the camera starts
// farther back and the whole island still fits above the reading card.
const HOME_OFFSET = new THREE.Vector3(4.85, 3.3, 5.1);
let framedPortrait = null;

function frameDistance() {
  const portrait = window.innerWidth / window.innerHeight < 0.9;
  const distance = portrait ? 12.8 : HOME_OFFSET.length();
  if (framedPortrait === null) {
    camera.position.copy(controls.target).add(HOME_OFFSET.clone().setLength(distance));
    framedPortrait = portrait;
  } else if (framedPortrait !== portrait) {
    const offset = camera.position.clone().sub(controls.target);
    offset.setLength(distance);
    camera.position.copy(controls.target).add(offset);
    framedPortrait = portrait;
  }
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
// Models
// ---------------------------------------------------------------------------

const startTime = performance.now();
let island = null;
let clouds = [];
let christmasGroup = null;
const bulbMaterials = [];

const loader = new GLTFLoader();

function warmWindow(root) {
  const windowMesh = root.getObjectByName("HouseWindow");
  if (!windowMesh || !windowMesh.material) return;
  const mat = windowMesh.material.clone();
  mat.emissive = new THREE.Color(0xffb45c);
  mat.emissiveIntensity = 0.65;
  windowMesh.material = mat;
}

function rememberBulb(mesh) {
  const mat = mesh.material;
  if (!mat || mat.userData._bulb) return;
  mat.userData._bulb = true;
  mat.userData.base = mat.emissiveIntensity > 0 ? mat.emissiveIntensity : 1;
  mat.userData.phase = bulbMaterials.length * 1.15;
  mat.userData.speed = 2.3;
  bulbMaterials.push(mat);
}

function prepareChristmas(group) {
  group.traverse((obj) => {
    if (obj.isMesh) {
      obj.castShadow = true;
      obj.receiveShadow = true;
      if (obj.name.startsWith("Bulb")) rememberBulb(obj);
    }
    if (obj.name.startsWith("Glow")) {
      const light = new THREE.PointLight(0xffc27a, 1.15, 3.5, 2);
      obj.add(light);
    }
  });
}

function attachChristmas() {
  if (!christmasGroup || !island || christmasGroup.parent === island) return;
  island.add(christmasGroup);
  window.__CHRISTMAS_READY__ = true;
}

loader.load(
  "./island.glb",
  (gltf) => {
    const root = gltf.scene;
    root.traverse((obj) => {
      if (obj.isMesh) {
        const isCloud =
          obj.name.startsWith("Cloud") ||
          (obj.parent && obj.parent.name.startsWith("Cloud"));
        obj.castShadow = true;
        obj.receiveShadow = !isCloud;
      }
    });
    warmWindow(root);
    scene.add(root);

    island = root.getObjectByName("Island");
    const cloud1 = root.getObjectByName("Cloud1");
    const cloud2 = root.getObjectByName("Cloud2");
    clouds = [cloud1, cloud2]
      .filter(Boolean)
      .map((obj, i) => ({
        obj,
        baseY: obj.position.y,
        phase: i * 1.3,
        amount: 0.1 + i * 0.03,
        speed: 0.55 + i * 0.12,
      }));

    attachChristmas();
    window.__ISLAND_READY__ = true;
  },
  undefined,
  (error) => {
    console.error("Could not load island.glb:", error);
    window.__ISLAND_ERROR__ = String(error);
  }
);

loader.load(
  "./christmas.glb",
  (gltf) => {
    christmasGroup = gltf.scene.getObjectByName("Christmas") || gltf.scene;
    prepareChristmas(christmasGroup);
    attachChristmas();
  },
  undefined,
  (error) => {
    console.error("Could not load christmas.glb:", error);
    window.__CHRISTMAS_ERROR__ = String(error);
  }
);

window.__setAngle = function setAngle(radians) {
  const radius = camera.position.distanceTo(controls.target);
  const height = camera.position.y;
  camera.position.set(
    controls.target.x + Math.cos(radians) * radius * 0.85,
    height,
    controls.target.z + Math.sin(radians) * radius * 0.85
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

function animate() {
  requestAnimationFrame(animate);
  const t = (performance.now() - startTime) / 1000;
  const reduce = motionReduced();

  if (island) {
    island.position.y = reduce ? 0 : Math.sin(t * 0.6) * 0.07;
  }
  for (const cloud of clouds) {
    cloud.obj.position.y = reduce
      ? cloud.baseY
      : cloud.baseY + Math.sin(t * cloud.speed + cloud.phase) * cloud.amount;
  }

  if (reduce) {
    controls.autoRotate = false;
    for (const mat of bulbMaterials) mat.emissiveIntensity = mat.userData.base;
  } else {
    if (!controls.autoRotate && resumeRotateAt && performance.now() > resumeRotateAt) {
      controls.autoRotate = true;
      resumeRotateAt = 0;
    }
    for (const mat of bulbMaterials) {
      const pulse = 0.62 + 0.38 * Math.sin(t * mat.userData.speed + mat.userData.phase);
      mat.emissiveIntensity = mat.userData.base * pulse;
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
