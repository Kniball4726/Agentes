// @ts-check
/**
 * Escena 3D procedural de Depósito / Warehouse con Three.js local (100% LAN sin CDN).
 * Adaptable automáticamente a tema claro y oscuro, con InstancedMesh, AGV autónomo,
 * barrido láser QR y apagado completo (setAnimationLoop(null)) al ingresar al dashboard.
 */

import * as THREE from "../vendor/three.module.min.js";

/**
 * @typedef {"dark" | "light"} ThemeMode
 */

/**
 * @typedef {{
 *   bg: number,
 *   fogDensity: number,
 *   floor: number,
 *   stripe: number,
 *   rackSteel: number,
 *   beam: number,
 *   ambient: number,
 *   ambientInt: number,
 *   hemiSky: number,
 *   hemiGround: number,
 *   hemiInt: number,
 *   dirColor: number,
 *   dirInt: number,
 *   lampEmissive: number,
 *   exposure: number,
 *   laserOpacity: number,
 * }} WarehousePalette
 */

/** @type {Record<ThemeMode, WarehousePalette>} */
const PALETTES = {
  dark: {
    bg: 0x080b11,
    fogDensity: 0.032,
    floor: 0x111722,
    stripe: 0xdc2626,
    rackSteel: 0x334155,
    beam: 0xb91c1c,
    ambient: 0x94a3b8,
    ambientInt: 0.55,
    hemiSky: 0x64748b,
    hemiGround: 0x0f172a,
    hemiInt: 0.65,
    dirColor: 0xe2e8f0,
    dirInt: 1.05,
    lampEmissive: 0xf8fafc,
    exposure: 1.05,
    laserOpacity: 0.24,
  },
  light: {
    bg: 0xe8eef5,
    fogDensity: 0.022,
    floor: 0xdbe3ee,
    stripe: 0xdc2626,
    rackSteel: 0x475569,
    beam: 0xdc2626,
    ambient: 0xffffff,
    ambientInt: 0.95,
    hemiSky: 0xffffff,
    hemiGround: 0xcbd5e1,
    hemiInt: 1.15,
    dirColor: 0xfff8eb,
    dirInt: 1.35,
    lampEmissive: 0xffffff,
    exposure: 1.15,
    laserOpacity: 0.18,
  },
};

const AISLE_HALF_X = 4.6;
const BAY_COUNT = 9;
const BAY_SPACING = 5.2;
const LEVELS = 4;
const LEVEL_HEIGHT = 1.65;

/**
 * Crea un generador pseudoaleatorio determinista para distribución consistente de cajas.
 * @param {number} seed
 * @returns {() => number}
 */
function createRng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

/**
 * Inicializa y controla la escena procedural del depósito en el canvas `#sa-warehouse-bg`.
 */
function bootstrapWarehouseBackground() {
  const canvasEl = document.getElementById("sa-warehouse-bg");
  if (!(canvasEl instanceof HTMLCanvasElement)) {
    return;
  }
  const canvas = canvasEl;

  /** @type {THREE.WebGLRenderer | null} */
  let renderer = null;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: "low-power",
    });
  } catch (_err) {
    canvas.style.display = "none";
    return;
  }

  const glRenderer = renderer;
  glRenderer.outputColorSpace = THREE.SRGBColorSpace;
  glRenderer.toneMapping = THREE.ACESFilmicToneMapping;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(56, window.innerWidth / Math.max(1, window.innerHeight), 0.1, 110);
  camera.position.set(0, 2.35, 11.5);

  const fog = new THREE.FogExp2(PALETTES.dark.bg, PALETTES.dark.fogDensity);
  scene.fog = fog;
  scene.background = new THREE.Color(PALETTES.dark.bg);

  // Luces principales (actualizables por tema)
  const ambientLight = new THREE.AmbientLight(PALETTES.dark.ambient, PALETTES.dark.ambientInt);
  const hemiLight = new THREE.HemisphereLight(PALETTES.dark.hemiSky, PALETTES.dark.hemiGround, PALETTES.dark.hemiInt);
  const dirLight = new THREE.DirectionalLight(PALETTES.dark.dirColor, PALETTES.dark.dirInt);
  dirLight.position.set(6, 14, 10);
  scene.add(ambientLight, hemiLight, dirLight);

  // Piso de hormigón y líneas de seguridad del pasillo
  const floorMat = new THREE.MeshStandardMaterial({
    color: PALETTES.dark.floor,
    roughness: 0.78,
    metalness: 0.12,
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(34, 96), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(0, 0, -18);
  scene.add(floor);

  const stripeMat = new THREE.MeshBasicMaterial({ color: PALETTES.dark.stripe, transparent: true, opacity: 0.75 });
  const stripeGeo = new THREE.PlaneGeometry(0.14, 82);
  for (const sx of [-2.75, 2.75]) {
    const stripe = new THREE.Mesh(stripeGeo, stripeMat);
    stripe.rotation.x = -Math.PI / 2;
    stripe.position.set(sx, 0.015, -18);
    scene.add(stripe);
  }

  // Racks metálicos, vigas, pallets y cajas usando InstancedMesh (mínimos draw calls)
  const dummy = new THREE.Object3D();
  const rand = createRng(20261208);

  const postMat = new THREE.MeshStandardMaterial({ color: PALETTES.dark.rackSteel, roughness: 0.55, metalness: 0.55 });
  const beamMat = new THREE.MeshStandardMaterial({ color: PALETTES.dark.beam, roughness: 0.48, metalness: 0.35 });
  const palletMat = new THREE.MeshStandardMaterial({ color: 0xb08452, roughness: 0.88, metalness: 0.05 });
  const boxMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.82, metalness: 0.04 });
  const lampMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    emissive: PALETTES.dark.lampEmissive,
    emissiveIntensity: 1.4,
    roughness: 0.3,
  });

  const postCount = 2 * (BAY_COUNT + 1) * 2;
  const beamCount = 2 * BAY_COUNT * LEVELS * 2;
  const maxSlots = 2 * BAY_COUNT * LEVELS * 2;

  const postMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(0.14, LEVELS * LEVEL_HEIGHT + 0.6, 0.14), postMat, postCount);
  const beamMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(0.1, 0.12, BAY_SPACING - 0.12), beamMat, beamCount);
  const palletMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1.35, 0.14, 1.85), palletMat, maxSlots);
  const boxMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1.15, 0.95, 1.55), boxMat, maxSlots);
  const lampMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(2.4, 0.12, 0.45), lampMat, BAY_COUNT);

  let postIdx = 0;
  let beamIdx = 0;
  let slotIdx = 0;

  const boxColors = [
    new THREE.Color(0xc99c68),
    new THREE.Color(0xb88b58),
    new THREE.Color(0xd6ae7b),
    new THREE.Color(0x9a7349),
    new THREE.Color(0x334155),
    new THREE.Color(0xb91c1c),
  ];

  const startZ = 8;
  for (const side of [-1, 1]) {
    const rackFrontX = side * AISLE_HALF_X;
    const rackBackX = side * (AISLE_HALF_X + 1.55);

    for (let b = 0; b <= BAY_COUNT; b++) {
      const z = startZ - b * BAY_SPACING;
      for (const px of [rackFrontX, rackBackX]) {
        dummy.position.set(px, (LEVELS * LEVEL_HEIGHT + 0.6) / 2, z);
        dummy.rotation.set(0, 0, 0);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();
        postMesh.setMatrixAt(postIdx++, dummy.matrix);
      }
    }

    for (let b = 0; b < BAY_COUNT; b++) {
      const zCenter = startZ - b * BAY_SPACING - BAY_SPACING / 2;
      for (let lvl = 0; lvl < LEVELS; lvl++) {
        const yBeam = 0.25 + lvl * LEVEL_HEIGHT;
        for (const px of [rackFrontX, rackBackX]) {
          dummy.position.set(px, yBeam, zCenter);
          dummy.rotation.set(0, 0, 0);
          dummy.scale.set(1, 1, 1);
          dummy.updateMatrix();
          beamMesh.setMatrixAt(beamIdx++, dummy.matrix);
        }

        const midX = (rackFrontX + rackBackX) / 2;
        for (const dz of [-1.2, 1.2]) {
          if (rand() < 0.14) {
            continue;
          }
          dummy.position.set(midX, yBeam + 0.12, zCenter + dz);
          dummy.rotation.set(0, (rand() - 0.5) * 0.05, 0);
          dummy.scale.set(1, 1, 1);
          dummy.updateMatrix();
          palletMesh.setMatrixAt(slotIdx, dummy.matrix);

          const hScale = 0.68 + rand() * 0.48;
          const wScale = 0.84 + rand() * 0.18;
          dummy.position.set(midX, yBeam + 0.19 + (0.95 * hScale) / 2, zCenter + dz);
          dummy.scale.set(wScale, hScale, 0.88 + rand() * 0.16);
          dummy.updateMatrix();
          boxMesh.setMatrixAt(slotIdx, dummy.matrix);

          const colorPick = rand() < 0.12 ? boxColors[5] : boxColors[Math.floor(rand() * 5)];
          boxMesh.setColorAt(slotIdx, colorPick);
          slotIdx++;
        }
      }
    }
  }

  for (let b = 0; b < BAY_COUNT; b++) {
    const zLamp = startZ - b * BAY_SPACING - BAY_SPACING / 2;
    dummy.position.set(0, 8.6, zLamp);
    dummy.rotation.set(0, 0, 0);
    dummy.scale.set(1, 1, 1);
    dummy.updateMatrix();
    lampMesh.setMatrixAt(b, dummy.matrix);
  }

  // Ocultar instancias no usadas
  for (let k = slotIdx; k < maxSlots; k++) {
    dummy.position.set(0, -100, 0);
    dummy.scale.set(0.001, 0.001, 0.001);
    dummy.updateMatrix();
    palletMesh.setMatrixAt(k, dummy.matrix);
    boxMesh.setMatrixAt(k, dummy.matrix);
  }

  postMesh.instanceMatrix.needsUpdate = true;
  beamMesh.instanceMatrix.needsUpdate = true;
  palletMesh.instanceMatrix.needsUpdate = true;
  boxMesh.instanceMatrix.needsUpdate = true;
  if (boxMesh.instanceColor) {
    boxMesh.instanceColor.needsUpdate = true;
  }
  lampMesh.instanceMatrix.needsUpdate = true;

  scene.add(postMesh, beamMesh, palletMesh, boxMesh, lampMesh);

  // AGV / Autoelevador autónomo recorriendo el pasillo central
  const agvGroup = new THREE.Group();
  const agvChassis = new THREE.Mesh(
    new THREE.BoxGeometry(1.55, 0.42, 2.2),
    new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.42, metalness: 0.55 })
  );
  agvChassis.position.set(0, 0.24, 0);

  const agvAccent = new THREE.Mesh(
    new THREE.BoxGeometry(1.6, 0.1, 2.24),
    new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.4, metalness: 0.3 })
  );
  agvAccent.position.set(0, 0.34, 0);

  const agvPallet = new THREE.Mesh(new THREE.BoxGeometry(1.25, 0.12, 1.5), palletMat);
  agvPallet.position.set(0, 0.52, -0.1);

  const agvCargo = new THREE.Mesh(
    new THREE.BoxGeometry(1.1, 0.92, 1.32),
    new THREE.MeshStandardMaterial({ color: 0xc99c68, roughness: 0.85 })
  );
  agvCargo.position.set(0, 1.04, -0.1);

  const beaconMat = new THREE.MeshStandardMaterial({
    color: 0xf59e0b,
    emissive: 0xf59e0b,
    emissiveIntensity: 1.6,
    roughness: 0.2,
  });
  const beaconMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.13, 0.18, 12), beaconMat);
  beaconMesh.position.set(0, 0.54, 0.88);

  const beaconLight = new THREE.PointLight(0xf59e0b, 2.4, 9, 1.8);
  beaconLight.position.set(0, 0.95, 0.88);

  const headlightMat = new THREE.MeshBasicMaterial({ color: 0xfef3c7 });
  for (const hx of [-0.48, 0.48]) {
    const hl = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.1, 0.06), headlightMat);
    hl.position.set(hx, 0.26, 1.12);
    agvGroup.add(hl);
  }

  agvGroup.add(agvChassis, agvAccent, agvPallet, agvCargo, beaconMesh, beaconLight);
  agvGroup.position.set(0, 0, -24);
  scene.add(agvGroup);

  // Barrido láser rojo sutil sobre estanterías (guiño al escaneo QR)
  const laserMat = new THREE.MeshBasicMaterial({
    color: 0xef4444,
    transparent: true,
    opacity: PALETTES.dark.laserOpacity,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  });
  const laserPlane = new THREE.Mesh(new THREE.PlaneGeometry(AISLE_HALF_X * 2.15, 0.06), laserMat);
  laserPlane.rotation.x = Math.PI / 2;
  laserPlane.position.set(0, 2.8, -6);
  scene.add(laserPlane);

  const laserLight = new THREE.PointLight(0xdc2626, 1.8, 11, 1.6);
  laserLight.position.set(0, 2.8, -6);
  scene.add(laserLight);

  /** @type {ThemeMode} */
  let currentTheme = "dark";
  let isActive = false;
  let isPaused = false;
  let pointerTargetX = 0;
  let pointerTargetY = 0;
  let pointerX = 0;
  let pointerY = 0;

  const timer = new THREE.Timer();
  timer.connect(document);

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

  function shouldAnimate() {
    return isActive && !isPaused && !reducedMotionQuery.matches;
  }

  function syncAnimationLoop() {
    if (!isActive) {
      glRenderer.setAnimationLoop(null);
      return;
    }
    if (shouldAnimate()) {
      glRenderer.setAnimationLoop(renderFrame);
    } else {
      glRenderer.setAnimationLoop(null);
      glRenderer.render(scene, camera);
    }
  }

  /**
   * Aplica la paleta de colores claro/oscuro a todos los materiales y luces de la escena.
   * @param {ThemeMode} theme
   */
  function applyTheme(theme) {
    currentTheme = theme === "light" ? "light" : "dark";
    const p = PALETTES[currentTheme];
    scene.background = new THREE.Color(p.bg);
    fog.color.set(p.bg);
    fog.density = p.fogDensity;
    if (floorMat.color) floorMat.color.set(p.floor);
    if (stripeMat.color) stripeMat.color.set(p.stripe);
    if (postMat.color) postMat.color.set(p.rackSteel);
    if (beamMat.color) beamMat.color.set(p.beam);
    ambientLight.color.set(p.ambient);
    ambientLight.intensity = p.ambientInt;
    hemiLight.color.set(p.hemiSky);
    hemiLight.groundColor.set(p.hemiGround);
    hemiLight.intensity = p.hemiInt;
    dirLight.color.set(p.dirColor);
    dirLight.intensity = p.dirInt;
    if (lampMat.emissive) lampMat.emissive.set(p.lampEmissive);
    glRenderer.toneMappingExposure = p.exposure;
    laserMat.opacity = p.laserOpacity;
    if (isActive && !shouldAnimate()) {
      glRenderer.render(scene, camera);
    }
  }

  function handleResize() {
    const w = Math.max(1, window.innerWidth);
    const h = Math.max(1, window.innerHeight);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    glRenderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    glRenderer.setSize(w, h, false);
    if (isActive) {
      glRenderer.render(scene, camera);
    }
  }

  /**
   * @param {PointerEvent} ev
   */
  function handlePointerMove(ev) {
    if (!isActive) return;
    const nx = (ev.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
    const ny = (ev.clientY / Math.max(1, window.innerHeight)) * 2 - 1;
    pointerTargetX = Math.max(-1, Math.min(1, nx));
    pointerTargetY = Math.max(-1, Math.min(1, ny));
  }

  function renderFrame() {
    timer.update();
    const delta = Math.min(timer.getDelta(), 0.05);
    const elapsed = timer.getElapsed();

    // Suavizado de parallax con mouse
    const lerp = Math.min(1, delta * 3.0);
    pointerX += (pointerTargetX - pointerX) * lerp;
    pointerY += (pointerTargetY - pointerY) * lerp;

    // Movimiento lento y elegante de cámara por el pasillo
    const zDrift = Math.sin(elapsed * 0.16) * 4.2;
    camera.position.set(
      pointerX * 0.55 + Math.sin(elapsed * 0.22) * 0.22,
      2.35 - pointerY * 0.25 + Math.cos(elapsed * 0.28) * 0.08,
      10.2 + zDrift
    );
    camera.lookAt(pointerX * 0.35, 2.05 - pointerY * 0.15, -18.0);

    // Recorrido cíclico del AGV autónomo por el pasillo
    const cycleSpan = 46;
    const rawPos = (elapsed * 2.15) % (cycleSpan * 2);
    const goingForward = rawPos < cycleSpan;
    const agvZ = goingForward ? -34 + rawPos : 12 - (rawPos - cycleSpan);
    agvGroup.position.set(goingForward ? 0.55 : -0.55, 0, agvZ);
    agvGroup.rotation.y = goingForward ? 0 : Math.PI;

    // Baliza ámbar pulsante
    const pulse = 0.55 + 0.45 * Math.sin(elapsed * 7.5);
    beaconMat.emissiveIntensity = 0.8 + pulse * 1.9;
    beaconLight.intensity = 1.2 + pulse * 2.2;

    // Barrido láser rojo sutil sobre racks
    const scanY = 1.0 + ((Math.sin(elapsed * 0.85) + 1) * 0.5) * 4.6;
    const scanZ = -4 - ((elapsed * 2.6) % 24);
    laserPlane.position.set(0, scanY, scanZ);
    laserLight.position.set(0, scanY, scanZ);

    glRenderer.render(scene, camera);
  }

  /**
   * Enciende, pausa o apaga completamente el render loop 3D.
   * @param {boolean} active
   * @param {ThemeMode} [theme]
   * @param {boolean} [paused]
   */
  function setState(active, theme, paused) {
    if (theme) {
      applyTheme(theme);
    }
    if (typeof paused === "boolean") {
      isPaused = paused;
    }
    if (active) {
      if (!isActive) {
        isActive = true;
        canvas.style.display = "block";
        handleResize();
        requestAnimationFrame(() => {
          canvas.style.opacity = "1";
        });
      }
      syncAnimationLoop();
    } else {
      isActive = false;
      isPaused = false;
      glRenderer.setAnimationLoop(null);
      canvas.style.opacity = "0";
      setTimeout(() => {
        if (!isActive) {
          canvas.style.display = "none";
        }
      }, 420);
    }
  }

  /**
   * @param {boolean} paused
   */
  function setPaused(paused) {
    isPaused = Boolean(paused);
    syncAnimationLoop();
  }

  if (typeof reducedMotionQuery.addEventListener === "function") {
    reducedMotionQuery.addEventListener("change", syncAnimationLoop);
  }
  window.addEventListener("resize", handleResize, { passive: true });
  window.addEventListener("pointermove", handlePointerMove, { passive: true });

  window.__saWarehouseBg = {
    setState,
    setTheme: applyTheme,
    setPaused,
    stop: () => setState(false),
    isActive: () => isActive,
  };

  if (window.__saPendingBgState) {
    const pending = window.__saPendingBgState;
    window.__saPendingBgState = null;
    setState(pending.active, pending.theme, pending.paused);
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", bootstrapWarehouseBackground, { once: true });
} else {
  bootstrapWarehouseBackground();
}
