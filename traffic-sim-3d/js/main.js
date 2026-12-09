import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { UrbanEnvironment } from './environment.js';
import { TrafficManager } from './traffic.js';

// --- INITIALISATION SCÈNE, RENDU ET LUMIÈRES ---
const container = document.getElementById('canvas-container');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x87ceeb);
scene.fog = new THREE.FogExp2(0x87ceeb, 0.0045);

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  preserveDrawingBuffer: true
});
renderer.setSize(container.clientWidth, container.clientHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
container.appendChild(renderer.domElement);

// Éclairage naturel urbain
const hemiLight = new THREE.HemisphereLight(0xffffff, 0x334155, 0.85);
scene.add(hemiLight);

const dirLight = new THREE.DirectionalLight(0xfffbeb, 1.35);
dirLight.position.set(45, 75, 35);
dirLight.castShadow = true;
dirLight.shadow.mapSize.set(2048, 2048);
dirLight.shadow.camera.near = 10;
dirLight.shadow.camera.far = 200;
const d = 75;
dirLight.shadow.camera.left = -d;
dirLight.shadow.camera.right = d;
dirLight.shadow.camera.top = d;
dirLight.shadow.camera.bottom = -d;
scene.add(dirLight);

// --- CAMÉRA ET CONTRÔLES ---
const camera = new THREE.PerspectiveCamera(
  48,
  container.clientWidth / container.clientHeight,
  0.5,
  400
);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI / 2 - 0.05;
controls.minDistance = 8;
controls.maxDistance = 160;

const CAMERA_PRESETS = {
  cctv: {
    pos: new THREE.Vector3(17.5, 16.5, 34.0),
    target: new THREE.Vector3(0, 1.0, -4.0),
    locked: true,
    label: 'VUE : CAMÉRA SURVEILLANCE FIXE'
  },
  aerial: {
    pos: new THREE.Vector3(0.01, 78.0, 0.01),
    target: new THREE.Vector3(0, 0, 0),
    locked: true,
    label: 'VUE : AÉRIENNE GLOBALE'
  },
  free: {
    pos: new THREE.Vector3(26, 22, 28),
    target: new THREE.Vector3(0, 1, 0),
    locked: false,
    label: 'VUE : CAMÉRA LIBRE (SOURIS / ZOOM)'
  }
};

function setCameraMode(mode) {
  const preset = CAMERA_PRESETS[mode];
  camera.position.copy(preset.pos);
  controls.target.copy(preset.target);
  controls.enabled = !preset.locked;
  controls.update();

  document.getElementById('camera-mode-label').textContent = preset.label;
  document.querySelectorAll('.btn-cam').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.cam === mode);
  });
}

setCameraMode('cctv');

// --- ENVIRONNEMENT & MOTEUR DE TRAFIC ---
const environment = new UrbanEnvironment(scene);
const traffic = new TrafficManager(scene, environment, handleInfractionDetected);

// --- ÉTAT DE LA SIMULATION ---
let isRunning = false;
let elapsedSimTime = 0;
let lastTimestamp = performance.now();

// --- GESTION DE L'INTERFACE UTILISATEUR ---
const btnStart = document.getElementById('btn-start');
const btnPause = document.getElementById('btn-pause');
const btnReset = document.getElementById('btn-reset');
const recDot = document.getElementById('rec-dot');
const statusLabel = document.getElementById('sim-status-label');

btnStart.addEventListener('click', () => {
  isRunning = true;
  btnStart.disabled = true;
  btnPause.disabled = false;
  recDot.classList.add('live');
  statusLabel.textContent = 'REC • EN DIRECT';
});

btnPause.addEventListener('click', () => {
  isRunning = false;
  btnStart.disabled = false;
  btnPause.disabled = true;
  recDot.classList.remove('live');
  statusLabel.textContent = 'EN PAUSE';
});

btnReset.addEventListener('click', () => {
  isRunning = false;
  elapsedSimTime = 0;
  traffic.reset();
  environment.reset();
  updateUIStats();
  btnStart.disabled = false;
  btnPause.disabled = true;
  recDot.classList.remove('live');
  statusLabel.textContent = 'RÉINITIALISÉ';
});

// Boutons de caméra
document.querySelectorAll('.btn-cam').forEach((btn) => {
  btn.addEventListener('click', () => setCameraMode(btn.dataset.cam));
});

// Affichage boîtes de vérité terrain
document.getElementById('toggle-gt').addEventListener('change', (e) => {
  traffic.setShowGroundTruth(e.target.checked);
});

// Sliders de configuration
bindSlider('slider-density', 'val-density', (v) => {
  traffic.config.density = v / 100;
  return `${v}%`;
});
bindSlider('slider-speed', 'val-speed', (v) => {
  traffic.config.speedMultiplier = parseFloat(v);
  return `${parseFloat(v).toFixed(1)}x`;
});
bindSlider('slider-freq-wrongway', 'val-freq-wrongway', (v) => {
  traffic.config.freqWrongWay = v / 100;
  return `${v}%`;
});
bindSlider('slider-freq-redlight', 'val-freq-redlight', (v) => {
  traffic.config.freqRedLight = v / 100;
  return `${v}%`;
});

function bindSlider(sliderId, labelId, formatter) {
  const slider = document.getElementById(sliderId);
  const label = document.getElementById(labelId);
  slider.addEventListener('input', () => {
    label.textContent = formatter(slider.value);
  });
}

// Flash visuel sur les indicateurs d'infraction
function handleInfractionDetected(event) {
  const cardMap = {
    WRONG_WAY: 'ind-wrongway',
    RED_LIGHT: 'ind-redlight'
  };
  const card = document.getElementById(cardMap[event.type]);
  if (card) {
    card.classList.add('triggered');
    setTimeout(() => card.classList.remove('triggered'), 2200);
  }
  updateUIStats();
}

function updateUIStats() {
  document.getElementById('stat-vehicles').textContent = traffic.vehicles.length;
  document.getElementById('stat-infractions').textContent = traffic.stats.totalInfractions;
  document.getElementById('count-wrongway').textContent = traffic.stats.WRONG_WAY;
  document.getElementById('count-redlight').textContent = traffic.stats.RED_LIGHT;

  const hrs = String(Math.floor(elapsedSimTime / 3600)).padStart(2, '0');
  const mins = String(Math.floor((elapsedSimTime % 3600) / 60)).padStart(2, '0');
  const secs = String(Math.floor(elapsedSimTime % 60)).padStart(2, '0');
  document.getElementById('sim-clock').textContent = `${hrs}:${mins}:${secs}`;
}

// Bouton capture d'image instantanée
document.getElementById('btn-snapshot').addEventListener('click', () => {
  const dataUrl = renderer.domElement.toDataURL('image/jpeg', 0.92);
  const a = document.createElement('a');
  a.href = dataUrl;
  a.download = `cctv_frame_${Date.now()}.jpg`;
  a.click();
});

// --- API PUBLIQUE POUR INTÉGRATION AVEC SYSTÈME EXTERNE D'IA ---
window.TrafficSimAPI = {
  getFrameBase64: (quality = 0.85) => renderer.domElement.toDataURL('image/jpeg', quality),
  getVideoStream: (fps = 30) => renderer.domElement.captureStream(fps),
  getTelemetry: () => ({
    running: isRunning,
    trafficLight: environment.trafficLights.mainRoad,
    stats: { ...traffic.stats },
    vehicles: traffic.vehicles.map((v) => ({
      id: v.id,
      type: v.type,
      x: Number(v.x.toFixed(2)),
      z: Number(v.z.toFixed(2)),
      speed: Number(v.speed.toFixed(2)),
      infraction: v.infractionType
    }))
  })
};

// --- BOUCLE DE RENDU TEMPS RÉEL ---
function animate(now) {
  requestAnimationFrame(animate);

  const dt = Math.min((now - lastTimestamp) / 1000, 0.1);
  lastTimestamp = now;

  if (isRunning) {
    elapsedSimTime += dt * traffic.config.speedMultiplier;
    environment.update(dt * traffic.config.speedMultiplier);
    traffic.update(dt);
    updateUIStats();
  }

  if (controls.enabled) {
    controls.update();
  }

  renderer.render(scene, camera);
}

window.addEventListener('resize', () => {
  camera.aspect = container.clientWidth / container.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(container.clientWidth, container.clientHeight);
});

requestAnimationFrame(animate);