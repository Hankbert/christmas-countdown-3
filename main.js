/**
 * A small Three.js scene that loads island.glb (the model exported from
 * Blender) and lets you orbit around it.
 *
 * Three.js is the library that draws 3D graphics in the browser.
 * GLTFLoader reads the .glb file. OrbitControls handle the mouse / trackpad.
 */

import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

// ---------------------------------------------------------------------------
// Renderer, scene, camera
// ---------------------------------------------------------------------------

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  alpha: true, // leave the background transparent so the CSS sky shows through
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

// A faint haze that softens the horizon and ties the model to the sky.
scene.fog = new THREE.Fog(0xc5dff2, 14, 28);

const camera = new THREE.PerspectiveCamera(
  42, // field of view, in degrees (smaller = more "zoomed in")
  window.innerWidth / window.innerHeight,
  0.1,
  80
);
// A three-quarter view, a little above the island, so you can see the
// grassy top, the house, the trees, and the rocky underside.
camera.position.set(4.7, 2.95, 5.1);

// ---------------------------------------------------------------------------
// Lights: a warm sun, a soft sky fill, and a faint bounce from the opposite side
// ---------------------------------------------------------------------------

// Hemisphere light: sky colour from above, a warmer ground colour from below.
const hemi = new THREE.HemisphereLight(0xc5e0f5, 0xe8eadc, 1.05);
scene.add(hemi);

const sun = new THREE.DirectionalLight(0xfff1d0, 2.05);
sun.position.set(6.5, 9.5, 4.5);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.radius = 3;
sun.shadow.bias = -0.0006;
// The shadow camera is an invisible box that must enclose the island.
const shadowSpan = 8;
sun.shadow.camera.near = 1;
sun.shadow.camera.far = 28;
sun.shadow.camera.left = -shadowSpan;
sun.shadow.camera.right = shadowSpan;
sun.shadow.camera.top = shadowSpan;
sun.shadow.camera.bottom = -shadowSpan;
scene.add(sun);
scene.add(sun.target);

// A gentle fill so the shaded side of the island doesn't go too dark.
const fill = new THREE.DirectionalLight(0xcfe4ff, 0.45);
fill.position.set(-5, 3, -3);
scene.add(fill);

// ---------------------------------------------------------------------------
// Controls: drag to rotate, scroll to zoom, inertia ("damping")
// ---------------------------------------------------------------------------

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 0.35, 0); // look at a point a bit above the grass
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.enablePan = false;
controls.minDistance = 4;
controls.maxDistance = 14;
controls.minPolarAngle = Math.PI * 0.12; // don't go all the way over the top
controls.maxPolarAngle = Math.PI * 0.58; // but do let you peek under the island
controls.autoRotate = true;
controls.autoRotateSpeed = 0.55; // slow, gentle spin
controls.update();

// OrbitControls already pauses auto-rotate while you drag. We also pause it
// briefly after you let go, so the island stays put while you look around.
let resumeRotateAt = 0;
function pauseAutoRotate() {
  controls.autoRotate = false;
  resumeRotateAt = performance.now() + 1500;
}
controls.addEventListener("start", pauseAutoRotate);

// ---------------------------------------------------------------------------
// Load the island model
// ---------------------------------------------------------------------------

const startTime = performance.now();
let island = null;
let clouds = [];

const loader = new GLTFLoader();
loader.load(
  "./island.glb",
  (gltf) => {
    const root = gltf.scene;

    // Shadows: most meshes both cast and receive. Clouds only cast —
    // they are made of overlapping shapes, and receiving shadows makes
    // their undersides look muddy.
    root.traverse((obj) => {
      if (obj.isMesh) {
        const isCloud = obj.name.startsWith("Cloud") || (obj.parent && obj.parent.name.startsWith("Cloud"));
        obj.castShadow = true;
        obj.receiveShadow = !isCloud;
      }
    });

    scene.add(root);

    // These names come from the Blender script (the "Island" empty, and
    // the two cloud objects). If you rename them in Blender, update here.
    island = root.getObjectByName("Island");
    const cloud1 = root.getObjectByName("Cloud1");
    const cloud2 = root.getObjectByName("Cloud2");
    clouds = [cloud1, cloud2]
      .filter(Boolean)
      .map((obj, i) => ({
        obj,
        baseY: obj.position.y,
        phase: i * 1.3,
        amount: 0.10 + i * 0.03,
        speed: 0.55 + i * 0.12,
      }));

    window.__ISLAND_READY__ = true;
  },
  undefined,
  (error) => {
    console.error("Could not load island.glb:", error);
    window.__ISLAND_ERROR__ = String(error);
  }
);

// Used by the screenshot script to rotate to a second viewpoint.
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
// Animation loop
// ---------------------------------------------------------------------------

function animate() {
  requestAnimationFrame(animate);

  const t = (performance.now() - startTime) / 1000;

  // A very small bob, as if the island is floating on air.
  if (island) {
    island.position.y = Math.sin(t * 0.6) * 0.07;
  }
  for (const cloud of clouds) {
    cloud.obj.position.y =
      cloud.baseY + Math.sin(t * cloud.speed + cloud.phase) * cloud.amount;
  }

  if (!controls.autoRotate && resumeRotateAt && performance.now() > resumeRotateAt) {
    controls.autoRotate = true;
    resumeRotateAt = 0;
  }

  controls.update();
  renderer.render(scene, camera);
}

animate();

// ---------------------------------------------------------------------------
// Keep the picture filling the window if you resize it
// ---------------------------------------------------------------------------

window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});
