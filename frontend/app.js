import * as THREE from "three";

// ---------- background particle field ----------
const bg = document.getElementById("bg");
const bctx = bg.getContext("2d");
function resizeBg() { bg.width = window.innerWidth; bg.height = window.innerHeight; }
resizeBg();
window.addEventListener("resize", resizeBg);
const pts = Array.from({ length: 120 }, () => ({
  x: Math.random() * window.innerWidth,
  y: Math.random() * window.innerHeight,
  z: Math.random() * 1 + 0.2,
  vx: (Math.random() - 0.5) * 0.3,
  vy: (Math.random() - 0.5) * 0.3,
}));
function drawBg() {
  bctx.clearRect(0, 0, bg.width, bg.height);
  pts.forEach((p) => {
    p.x += p.vx; p.y += p.vy;
    if (p.x < 0 || p.x > bg.width) p.vx *= -1;
    if (p.y < 0 || p.y > bg.height) p.vy *= -1;
    bctx.fillStyle = `rgba(148,163,184,${0.12 * p.z})`;
    bctx.beginPath();
    bctx.arc(p.x, p.y, p.z * 1.2, 0, Math.PI * 2);
    bctx.fill();
  });
  // connecting lines
  for (let i = 0; i < pts.length; i++) {
    for (let j = i + 1; j < pts.length; j++) {
      const dx = pts[i].x - pts[j].x;
      const dy = pts[i].y - pts[j].y;
      const d = Math.hypot(dx, dy);
      if (d < 110) {
        bctx.strokeStyle = `rgba(148,163,184,${0.05 * (1 - d / 110)})`;
        bctx.lineWidth = 0.5;
        bctx.beginPath();
        bctx.moveTo(pts[i].x, pts[i].y);
        bctx.lineTo(pts[j].x, pts[j].y);
        bctx.stroke();
      }
    }
  }
  requestAnimationFrame(drawBg);
}
drawBg();

const EQUIP = ["Pump-A", "Turbine-B", "Compressor-C", "Generator-D"];
// Harmonised asset palette: four cool tones that stay quiet next to the
// semantic status colours (green/amber/red are reserved for health states).
const COLORS = { "Pump-A": 0x67e8f9, "Turbine-B": 0x93c5fd, "Compressor-C": 0xc4b5fd, "Generator-D": 0xcbd5e1 };
const STATUS_COLOR = { ok: "#34d399", warn: "#fbbf24", danger: "#f87171", neutral: "#92a2b8" };

let latest = {};
let healthIndex = {};
let selectedAsset = "Pump-A";
let lastRecsAt = 0;
let history = { energy: [] };
const energyBuf = { "Pump-A": [], "Turbine-B": [], "Compressor-C": [], "Generator-D": [] };

// ---------- 3D scene ----------
const stageEl = document.getElementById("twinStage");
const sceneEl = document.getElementById("scene");
const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0x0a0e13, 10, 24);
const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
sceneEl.appendChild(renderer.domElement);

// lights: neutral key, cool rim, soft fill
scene.add(new THREE.HemisphereLight(0xdbeafe, 0x0b1220, 0.75));
const keyLight = new THREE.DirectionalLight(0xffffff, 1.55);
keyLight.position.set(6, 10, 7);
scene.add(keyLight);
const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.65);
rimLight.position.set(-7, 4, -6);
scene.add(rimLight);
const fillLight = new THREE.DirectionalLight(0x94a3b8, 0.35);
fillLight.position.set(-4, 2, 8);
scene.add(fillLight);

// floor grid
const grid = new THREE.GridHelper(24, 48, 0x2a3a4d, 0x131c27);
grid.position.y = -0.92;
grid.material.transparent = true;
grid.material.opacity = 0.75;
scene.add(grid);

// machines — compact, recognisable equipment silhouettes built from primitives
const machines = {};
const group = new THREE.Group();
scene.add(group);

const DARK_FINISH = { color: 0x1e2937, metalness: 0.6, roughness: 0.48 };
const STEEL_FINISH = { color: 0x94a3b8, metalness: 0.72, roughness: 0.32 };

const cyl = (rt, rb, h, mat, seg = 24) => new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat);
const box = (w, h, d, mat) => new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
const ringMesh = (r, tube, mat) => new THREE.Mesh(new THREE.TorusGeometry(r, tube, 8, 40), mat);

function buildMachine(name) {
  const g = new THREE.Group();
  g.userData.name = name;
  const accent = COLORS[name];
  const bodyMat = new THREE.MeshStandardMaterial({ color: accent, metalness: 0.5, roughness: 0.4, emissive: accent, emissiveIntensity: 0.06 });
  const darkMat = new THREE.MeshStandardMaterial(DARK_FINISH);
  const steelMat = new THREE.MeshStandardMaterial(STEEL_FINISH);
  const glowMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, metalness: 0.1, roughness: 0.3, emissive: accent, emissiveIntensity: 0.55 });

  const skid = box(2.0, 0.14, 1.1, darkMat);
  skid.position.y = -0.85;
  g.add(skid);

  if (name === "Pump-A") {
    // horizontal motor with cooling fins
    const motor = cyl(0.3, 0.3, 0.85, bodyMat, 28);
    motor.rotation.z = Math.PI / 2;
    motor.position.set(-0.46, -0.35, 0);
    g.add(motor);
    for (let i = -2; i <= 2; i += 1) {
      const fin = ringMesh(0.305, 0.022, steelMat);
      fin.rotation.y = Math.PI / 2;
      fin.position.set(-0.46 + i * 0.14, -0.35, 0);
      g.add(fin);
    }
    const coupling = cyl(0.12, 0.12, 0.24, steelMat, 16);
    coupling.rotation.z = Math.PI / 2;
    coupling.position.set(0.12, -0.35, 0);
    g.add(coupling);
    // volute casing facing the viewer
    const casing = cyl(0.48, 0.48, 0.32, bodyMat, 32);
    casing.rotation.x = Math.PI / 2;
    casing.position.set(0.5, -0.35, 0);
    g.add(casing);
    const casingRing = ringMesh(0.48, 0.04, steelMat);
    casingRing.position.set(0.5, -0.35, 0.17);
    g.add(casingRing);
    // discharge pipe + flange
    const pipe = cyl(0.11, 0.11, 0.62, steelMat, 18);
    pipe.position.set(0.5, 0.22, 0);
    g.add(pipe);
    const flange = cyl(0.19, 0.19, 0.06, steelMat, 20);
    flange.position.set(0.5, 0.54, 0);
    g.add(flange);
    // suction pipe towards the viewer
    const suction = cyl(0.12, 0.12, 0.34, steelMat, 18);
    suction.rotation.x = Math.PI / 2;
    suction.position.set(0.5, -0.35, 0.36);
    g.add(suction);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.075, 16, 16), glowMat);
    lamp.position.set(0.5, 0.64, 0);
    g.add(lamp);
  } else if (name === "Turbine-B") {
    // vertical turbine: pedestal, volute, riser, shaft
    const pedestal = cyl(0.42, 0.52, 0.46, darkMat, 28);
    pedestal.position.set(0.28, -0.55, 0);
    g.add(pedestal);
    const volute = ringMesh(0.4, 0.17, bodyMat);
    volute.rotation.x = Math.PI / 2;
    volute.position.set(0.28, -0.16, 0);
    g.add(volute);
    const riser = cyl(0.2, 0.25, 0.86, bodyMat, 24);
    riser.position.set(0.28, 0.36, 0);
    g.add(riser);
    const topFlange = cyl(0.32, 0.32, 0.1, steelMat, 24);
    topFlange.position.set(0.28, 0.84, 0);
    g.add(topFlange);
    const shaft = cyl(0.05, 0.05, 0.3, steelMat, 12);
    shaft.position.set(0.28, 1.04, 0);
    g.add(shaft);
    // control cabinet on the left
    const cabinet = box(0.42, 0.72, 0.52, darkMat);
    cabinet.position.set(-0.62, -0.46, 0);
    g.add(cabinet);
    const cabinetLed = box(0.16, 0.03, 0.04, glowMat);
    cabinetLed.position.set(-0.62, -0.2, 0.27);
    g.add(cabinetLed);
    // exhaust elbow
    const elbow = cyl(0.13, 0.13, 0.5, steelMat, 16);
    elbow.rotation.z = Math.PI / 2;
    elbow.position.set(-0.18, 0.05, 0);
    g.add(elbow);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.075, 16, 16), glowMat);
    lamp.position.set(0.28, 1.26, 0);
    g.add(lamp);
  } else if (name === "Compressor-C") {
    // twin horizontal drums on a manifold
    [-0.27, 0.27].forEach((z) => {
      const drum = cyl(0.3, 0.3, 1.2, bodyMat, 28);
      drum.rotation.z = Math.PI / 2;
      drum.position.set(-0.02, -0.4, z);
      g.add(drum);
      [-0.42, 0.06, 0.44].forEach((x) => {
        const band = ringMesh(0.305, 0.022, steelMat);
        band.rotation.y = Math.PI / 2;
        band.position.set(x, -0.4, z);
        g.add(band);
      });
    });
    const manifold = box(0.18, 0.62, 0.86, steelMat);
    manifold.position.set(0.63, -0.4, 0);
    g.add(manifold);
    const pipe = cyl(0.09, 0.09, 0.5, steelMat, 16);
    pipe.position.set(0.63, 0.08, 0);
    g.add(pipe);
    const flange = cyl(0.16, 0.16, 0.05, steelMat, 18);
    flange.position.set(0.63, 0.34, 0);
    g.add(flange);
    const panel = box(0.24, 0.68, 0.55, darkMat);
    panel.position.set(-0.86, -0.44, 0);
    g.add(panel);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.075, 16, 16), glowMat);
    lamp.position.set(0.63, 0.43, 0);
    g.add(lamp);
  } else {
    // Generator-D: long finned stator, end bells, exciter, terminal box
    const stator = cyl(0.4, 0.4, 1.3, bodyMat, 32);
    stator.rotation.z = Math.PI / 2;
    stator.position.set(-0.08, -0.36, 0);
    g.add(stator);
    for (let i = -3; i <= 3; i += 1) {
      const fin = ringMesh(0.405, 0.025, steelMat);
      fin.rotation.y = Math.PI / 2;
      fin.position.set(-0.08 + i * 0.17, -0.36, 0);
      g.add(fin);
    }
    [-0.78, 0.62].forEach((x) => {
      const bell = cyl(0.28, 0.41, 0.14, darkMat, 28);
      bell.rotation.z = Math.PI / 2;
      bell.position.set(x, -0.36, 0);
      g.add(bell);
    });
    const exciter = cyl(0.17, 0.17, 0.3, steelMat, 20);
    exciter.rotation.z = Math.PI / 2;
    exciter.position.set(0.86, -0.36, 0);
    g.add(exciter);
    const terminal = box(0.44, 0.2, 0.42, darkMat);
    terminal.position.set(-0.08, 0.12, 0);
    g.add(terminal);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.07, 16, 16), glowMat);
    lamp.position.set(-0.08, 0.28, 0.18);
    g.add(lamp);
  }

  // asset-tinted floor ring
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.12, 0.024, 8, 64),
    new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0.85 })
  );
  ring.rotation.x = Math.PI / 2;
  ring.position.y = -0.88;
  g.add(ring);
  return { group: g, bodyMat, glowMat, ring, pulse: 0 };
}

EQUIP.forEach((name, i) => {
  const a = (i / EQUIP.length) * Math.PI * 2 + Math.PI / 4;
  const radius = 2.9;
  const m = buildMachine(name);
  m.group.position.set(Math.cos(a) * radius, 0, Math.sin(a) * radius);
  m.group.rotation.y = -a;
  group.add(m.group);
  machines[name] = m;
});

// camera orbit + drag
let orbitAngle = 0.55;
let orbitHeight = 4.3;
let dragging = false;
let dragMoved = 0;
let lastPointer = { x: 0, y: 0 };
let lastInteraction = 0;
const clock = new THREE.Clock();

stageEl.addEventListener("pointerdown", (ev) => {
  dragging = true;
  dragMoved = 0;
  lastPointer = { x: ev.clientX, y: ev.clientY };
  lastInteraction = performance.now();
  stageEl.setPointerCapture?.(ev.pointerId);
});
stageEl.addEventListener("pointermove", (ev) => {
  if (!dragging) return;
  const dx = ev.clientX - lastPointer.x;
  const dy = ev.clientY - lastPointer.y;
  dragMoved += Math.abs(dx) + Math.abs(dy);
  orbitAngle -= dx * 0.007;
  orbitHeight = Math.min(7.2, Math.max(1.8, orbitHeight + dy * 0.02));
  lastPointer = { x: ev.clientX, y: ev.clientY };
  lastInteraction = performance.now();
});
const endDrag = () => { dragging = false; lastInteraction = performance.now(); };
stageEl.addEventListener("pointerup", endDrag);
stageEl.addEventListener("pointercancel", endDrag);

function resizeScene() {
  const w = Math.max(1, stageEl.clientWidth);
  const h = Math.max(1, stageEl.clientHeight);
  renderer.setSize(w, h);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
resizeScene();
if (window.ResizeObserver) new ResizeObserver(resizeScene).observe(stageEl);

function animate() {
  requestAnimationFrame(animate);
  const dt = clock.getDelta();
  if (!dragging && performance.now() - lastInteraction > 2500) orbitAngle += dt * 0.09;
  camera.position.set(Math.cos(orbitAngle) * 8.9, orbitHeight, Math.sin(orbitAngle) * 8.9);
  camera.lookAt(0, -0.3, 0);

  EQUIP.forEach((name) => {
    const m = machines[name];
    const r = latest[name]?.reading;
    const p = latest[name]?.prediction;
    if (!r) return;
    const risk = p?.failure_probability ?? 0;
    const anom = p?.is_anomaly;
    const isSelected = name === selectedAsset;
    m.glowMat.emissiveIntensity = anom ? 1.1 : 0.4 + risk * 0.55;
    m.bodyMat.emissiveIntensity = 0.05 + risk * 0.28;
    m.ring.rotation.z += dt * (0.7 + risk * 2.6);
    m.ring.material.opacity = isSelected ? 0.95 : 0.45;
    const target = isSelected ? 1.05 : 0.97;
    const scale = target + Math.sin(performance.now() * 0.0025 + EQUIP.indexOf(name)) * 0.01;
    m.group.scale.set(scale, scale, scale);
  });

  renderer.render(scene, camera);
}
animate();

// ---------- UI rendering ----------
const vitalsEl = document.getElementById("vitals");
const predsEl = document.getElementById("preds");
const recsEl = document.getElementById("recs");
const alertCountEl = document.getElementById("alertcount");
const connEl = document.getElementById("conn");

function statusClass(status) {
  if (status === "healthy") return "ok";
  if (status === "watch") return "warn";
  if (status === "degrading" || status === "critical") return "danger";
  return "neutral";
}

function renderFleet() {
  vitalsEl.innerHTML = EQUIP.map((name) => {
    const p = latest[name]?.prediction || {};
    const hi = healthIndex[name] || {};
    const hiValue = hi.health_index != null ? hi.health_index.toFixed(2) : "--";
    const status = hi.status || "unknown";
    const cls = statusClass(status);
    const risk = p.failure_probability ?? 0;
    const riskCls = risk > 0.5 ? "danger" : risk > 0.2 ? "warn" : "ok";
    const barColor = risk > 0.5 ? "var(--danger)" : risk > 0.2 ? "var(--warn)" : "var(--ok)";
    const rul = p.remaining_useful_life_hours != null ? Math.round(p.remaining_useful_life_hours) : "--";
    return `<button class="fleet-card${name === selectedAsset ? " is-selected" : ""}" data-asset="${name}" style="--asset:${cssColor(COLORS[name])}">
      <div class="fc-top">
        <span class="fc-name"><i class="fc-dot"></i>${name}</span>
        <span class="chip ${cls}">${status}</span>
      </div>
      <div class="fc-metrics">
        <div class="fc-metric"><span>Health</span><b class="${cls}">${hiValue}</b></div>
        <div class="fc-metric"><span>Fail risk</span><b class="${riskCls}">${percent(p.failure_probability, 0)}</b></div>
        <div class="fc-metric"><span>RUL</span><b>${rul} h</b></div>
      </div>
      <div class="fc-bar"><i style="width:${Math.min(100, risk * 100)}%;background:${barColor}"></i></div>
    </button>`;
  }).join("");
}

function renderTwinHead() {
  const name = selectedAsset;
  document.getElementById("twinTitle").textContent = name;
  document.getElementById("detailName").textContent = name;
  const hi = healthIndex[name] || {};
  const p = latest[name]?.prediction || {};
  const status = hi.status || "unknown";
  const cls = statusClass(status);
  const risk = (p.failure_probability ?? 0) * 100;
  const riskCls = risk > 50 ? "danger" : risk > 20 ? "warn" : "ok";
  document.getElementById("twinBadges").innerHTML = `
    <span class="chip ${cls}">${status}</span>
    <span class="chip ${riskCls}">risk ${percent(p.failure_probability, 0)}</span>
    ${p.is_anomaly ? '<span class="chip danger">anomaly</span>' : ""}`;
}

// No estimate yet is not a risk of zero.
function percent(value, digits = 1) {
  return value == null ? "–" : `${(value * 100).toFixed(digits)}%`;
}

function renderCondition() {
  const name = selectedAsset;
  const p = latest[name]?.prediction;
  const r = latest[name]?.reading;
  if (!p || !r) {
    predsEl.innerHTML = '<div class="empty">Waiting for telemetry…</div>';
    return;
  }
  const risk = p.failure_probability ?? 0;
  const riskPct = risk * 100;
  const riskCls = risk > 0.5 ? "danger" : risk > 0.2 ? "warn" : "ok";
  const color = risk > 0.5 ? "var(--danger)" : risk > 0.2 ? "var(--warn)" : "var(--ok)";
  const tag = document.getElementById("conditionTag");
  if (tag) {
    tag.innerHTML = `<span class="chip ${p.is_anomaly ? "warn" : riskCls}">${p.is_anomaly ? "anomaly" : p.limit_exceeded ? "over limit" : risk > 0.5 ? "high risk" : "nominal"}</span>`;
  }
  predsEl.innerHTML = `
    <div class="big-row">
      <div>
        <div class="big-label">Risk of failure within ${p.risk_horizon_hours} h</div>
        <div class="big-value" style="color:${color}">${percent(p.failure_probability)}</div>
      </div>
      <div style="text-align:right">
        <div class="big-label">Anomaly (alert at 1)</div>
        <div class="big-value" style="font-size:16px">${p.anomaly_score ?? "–"}</div>
      </div>
    </div>
    <div class="meter"><i style="width:${Math.min(100, riskPct)}%;background:${color}"></i></div>
    <div class="kv"><span>Remaining useful life</span><b>${p.remaining_useful_life_hours ?? "–"} h</b></div>
    <div class="kv"><span>RUL 90% interval</span><b>${p.rul_interval ? `[${p.rul_interval[0]}, ${p.rul_interval[1]}] h` : "–"}</b></div>
    <div class="reading-grid">
      <div class="reading"><span>Temperature</span><b>${r.temperature} °C</b></div>
      <div class="reading"><span>Vibration</span><b>${r.vibration} mm/s</b></div>
      <div class="reading"><span>Pressure</span><b>${r.pressure} bar</b></div>
      <div class="reading"><span>Energy</span><b>${r.energy} kW</b></div>
    </div>`;
}

function renderDiag() {
  const el = document.getElementById("diag");
  const d = latest[selectedAsset]?.diagnosis;
  if (!d || !d.length) {
    el.innerHTML = '<div class="empty">No fault signature detected.</div>';
    return;
  }
  el.innerHTML = d.slice(0, 2).map((top) => `
    <div class="diag-item">
      <div class="diag-mode"><span>${top.failure_mode}</span><span class="kv-inline">${top.evidence}σ from healthy</span></div>
      <div class="kv"><span>Supporting signals</span><b>${top.supporting_signals.join(", ") || "–"}</b></div>
      <div class="diag-note">${top.inspection}</div>
    </div>`).join("");
}

function renderSensorHealth() {
  const el = document.getElementById("shealth");
  const sh = latest[selectedAsset]?.sensor_health;
  if (!sh) {
    el.innerHTML = '<div class="empty">No sensor data.</div>';
    return;
  }
  el.innerHTML = `<div class="sensor-grid">${Object.entries(sh).map(([key, value]) => {
    const cls = value === "good" ? "" : (value === "bad" || value === "failed" ? "bad" : "warn");
    return `<div class="sensor ${cls}"><span class="sensor-name">${key}</span><span class="sensor-state">${value}</span></div>`;
  }).join("")}</div>`;
}

async function refreshRecs() {
  try {
    const res = await fetch(`/api/recommendations/${selectedAsset}`);
    const data = await res.json();
    const items = data.recommendations || [];
    recsEl.innerHTML = items.map((rec) => `<div class="rec">${rec}</div>`).join("")
      || '<div class="empty">No action required.</div>';
  } catch (e) {
    recsEl.innerHTML = '<div class="empty">Recommendations unavailable.</div>';
  }
}

function selectAsset(name) {
  if (!EQUIP.includes(name)) return;
  selectedAsset = name;
  renderFleet();
  renderTwinHead();
  renderCondition();
  renderDiag();
  renderSensorHealth();
  refreshRecs();
  drawEnergy();
  drawHealthTrend();
  const replaySel = document.getElementById("replayAsset");
  if (replaySel) replaySel.value = name;
}

vitalsEl.addEventListener("click", (ev) => {
  const card = ev.target.closest(".fleet-card");
  if (card) selectAsset(card.dataset.asset);
});

function cssColor(hex) {
  return "#" + hex.toString(16).padStart(6, "0");
}

// ---------- charts ----------
const eCanvas = document.getElementById("energyChart");
const hiCanvas = document.getElementById("hiChart");
const hiBuf = {};
EQUIP.forEach((n) => { hiBuf[n] = []; });
const HI_WATCH = 1.15;
const HI_DEGRADE = 1.5;

function fitCanvas(canvas) {
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const rect = canvas.getBoundingClientRect();
  const w = Math.max(1, rect.width);
  const h = Math.max(1, rect.height);
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return { ctx, w, h };
}

function drawGrid(ctx, w, h) {
  ctx.strokeStyle = "rgba(148,163,184,0.09)";
  ctx.lineWidth = 1;
  for (let i = 1; i < 4; i += 1) {
    const y = (h / 4) * i;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }
}

function drawSeries(ctx, w, h, buf, yOf, color, active) {
  if (buf.length < 2) return;
  ctx.strokeStyle = color;
  ctx.globalAlpha = active ? 0.95 : 0.22;
  ctx.lineWidth = active ? 1.8 : 1.1;
  ctx.lineJoin = "round";
  ctx.beginPath();
  buf.forEach((v, i) => {
    const x = 4 + (i / (buf.length - 1)) * (w - 8);
    const y = yOf(v);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();
  ctx.globalAlpha = 1;
}

function drawEnergy() {
  const { ctx, w, h } = fitCanvas(eCanvas);
  const all = Object.values(energyBuf).flat();
  if (all.length < 2) return;
  drawGrid(ctx, w, h);
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const pad = Math.max(2, (hi - lo) * 0.18);
  const min = lo - pad;
  const max = hi + pad;
  const yOf = (v) => h - 7 - ((v - min) / (max - min)) * (h - 14);
  EQUIP.forEach((name) => drawSeries(ctx, w, h, energyBuf[name], yOf, cssColor(COLORS[name]), name === selectedAsset));
}

function drawHealthTrend() {
  const { ctx, w, h } = fitCanvas(hiCanvas);
  const values = Object.values(hiBuf).flat();
  if (values.length < 2) return;
  const lo = Math.min(0.95, ...values) - 0.03;
  const hi = Math.max(1.62, ...values) + 0.05;
  const yOf = (v) => h - 6 - ((v - lo) / (hi - lo)) * (h - 12);
  // state bands: healthy / watch / degrading
  const band = (top, bottom, fill) => {
    const y1 = yOf(Math.min(hi, top));
    const y2 = yOf(Math.max(lo, bottom));
    ctx.fillStyle = fill;
    ctx.fillRect(0, y1, w, y2 - y1);
  };
  band(hi, HI_DEGRADE, "rgba(248, 113, 113, 0.06)");
  band(HI_DEGRADE, HI_WATCH, "rgba(251, 191, 36, 0.05)");
  band(HI_WATCH, lo, "rgba(52, 211, 153, 0.035)");
  drawGrid(ctx, w, h);
  [[HI_WATCH, STATUS_COLOR.warn], [HI_DEGRADE, STATUS_COLOR.danger]].forEach(([v, color]) => {
    if (v < lo || v > hi) return;
    ctx.strokeStyle = color;
    ctx.globalAlpha = 0.4;
    ctx.setLineDash([3, 4]);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, yOf(v));
    ctx.lineTo(w, yOf(v));
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
  });
  EQUIP.forEach((name) => drawSeries(ctx, w, h, hiBuf[name], yOf, cssColor(COLORS[name]), name === selectedAsset));
}

window.addEventListener("resize", () => { drawEnergy(); drawHealthTrend(); });

// ---------- websocket ----------
// Protected server: trade the access key for a session cookie, then reload.
let asking = false;
async function askForKey() {
  if (asking) return;
  asking = true;
  const status = await fetch("/api/security/status").catch(() => null);
  if (!status || status.ok) { asking = false; return; }
  if (status.status !== 401) {
    toast((await status.json()).detail);
    return;
  }
  const dialog = document.createElement("dialog");
  dialog.className = "key-dialog";
  dialog.innerHTML = `<form method="dialog">
    <label for="accessKey">Access key</label>
    <input id="accessKey" type="password" autocomplete="current-password" required />
    <p role="alert"></p>
    <button class="btn-primary">Open the twin</button></form>`;
  document.body.append(dialog);
  dialog.addEventListener("cancel", (ev) => ev.preventDefault());
  dialog.querySelector("form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const res = await fetch("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: dialog.querySelector("input").value }),
    });
    if (res.ok) location.reload();
    else dialog.querySelector("p").textContent = "This key is not recognised.";
  });
  dialog.showModal();
}

let ws;
function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => { connEl.textContent = "LIVE"; connEl.style.color = "var(--ok)"; };
  ws.onclose = () => { connEl.textContent = "RECONNECTING"; askForKey(); setTimeout(connect, 2000); };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "tick" || msg.type === "snapshot") {
      const d = msg.data;
      EQUIP.forEach((name) => {
        if (d[name]) {
          latest[name] = d[name];
          if (d[name].reading) {
            energyBuf[name].push(d[name].reading.energy);
            if (energyBuf[name].length > 80) energyBuf[name].shift();
          }
        }
      });
      renderFleet();
      renderTwinHead();
      renderCondition();
      renderDiag();
      renderSensorHealth();
      drawEnergy();
      // alerts
      const alerts = EQUIP.filter((n) => latest[n]?.prediction?.is_anomaly || (latest[n]?.prediction?.failure_probability ?? 0) > 0.5).length;
      alertCountEl.textContent = `${alerts}`;
      alertCountEl.style.color = alerts > 0 ? "var(--warn)" : "var(--text)";
      if (msg.data && msg.drift) {
        const dp = document.getElementById("driftPill");
        const d = msg.drift;
        dp.textContent = d.status === "collecting"
          ? `COLLECTING ${d.collected}/${d.window}`
          : `${d.status.toUpperCase()} · PSI ${Number(d.psi).toFixed(2)}`;
        dp.title = d.signal ? `Largest shift: ${d.equipment_id}, ${d.signal}` : "";
        dp.style.color = d.status === "ok" ? "var(--ok)" : (d.status === "warning" || d.status === "collecting" ? "var(--warn)" : "var(--danger)");
      }
      if (Date.now() - lastRecsAt > 5000) {
        lastRecsAt = Date.now();
        refreshRecs();
      }
    }
  };
}
connect();
document.getElementById("statAssets").textContent = String(EQUIP.length);

// ---------- clock ----------
setInterval(() => {
  const d = new Date();
  document.getElementById("clock").textContent = d.toLocaleTimeString();
}, 1000);

// ---------- controls ----------
const targetSel = document.getElementById("simTarget");
EQUIP.forEach((e) => { const o = document.createElement("option"); o.value = e; o.textContent = e; targetSel.appendChild(o); });

function bindSlider(id, valId) {
  const el = document.getElementById(id);
  const v = document.getElementById(valId);
  el.addEventListener("input", () => { v.textContent = el.value; });
}
bindSlider("dT", "dTv"); bindSlider("dV", "dVv"); bindSlider("dP", "dPv"); bindSlider("dD", "dDv");
bindSlider("faultRate", "faultRateV");

const faultEl = document.getElementById("faultRate");
faultEl.addEventListener("change", async () => {
  const rate = parseFloat(faultEl.value);
  try {
    const res = await fetch("/api/sim/faults", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rate }),
    });
    const data = await res.json();
    toast(`Sensor fault rate ${Math.round((data.fault_rate ?? rate) * 100)}%`, true);
  } catch (e) {
    toast("Could not set fault rate", true);
  }
});
fetch("/api/sim/faults")
  .then((r) => r.json())
  .then((d) => {
    if (typeof d.fault_rate === "number") {
      faultEl.value = d.fault_rate;
      document.getElementById("faultRateV").textContent = d.fault_rate;
    }
  })
  .catch(() => {});

document.getElementById("runSim").addEventListener("click", async () => {
  const body = {
    equipment_id: targetSel.value || null,
    temperature_delta: parseFloat(document.getElementById("dT").value),
    vibration_delta: parseFloat(document.getElementById("dV").value),
    pressure_delta: parseFloat(document.getElementById("dP").value),
    degradation_delta: parseFloat(document.getElementById("dD").value),
  };
  const res = await fetch("/api/simulate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  let html = "";
  Object.entries(data).forEach(([name, r]) => {
    html += `<div class="sim-line"><b style="color:${cssColor(COLORS[name])}">${name}</b> · risk 72 h ${percent(r.prediction.failure_probability)} · RUL ${r.prediction.remaining_useful_life_hours ?? "–"} h${r.prediction.is_anomaly ? " · anomaly" : ""}</div>`;
    (r.recommendations || []).forEach((rec) => { html += `<div class="rec">${rec}</div>`; });
  });
  document.getElementById("simout").innerHTML = html || '<div class="empty">No impact.</div>';
});

// replay asset options
const replayAsset = document.getElementById("replayAsset");
EQUIP.forEach((e) => { const o = document.createElement("option"); o.value = e; o.textContent = e; replayAsset.appendChild(o); });

document.getElementById("replayLoad").addEventListener("click", async () => {
  await fetch(`/api/replay/load/${replayAsset.value}`, { method: "POST" });
  document.getElementById("replayProgress").textContent = "Loaded.";
});
document.getElementById("replayStep").addEventListener("click", async () => {
  const res = await fetch("/api/replay/step", { method: "POST" });
  const data = await res.json();
  if (data.done) { document.getElementById("replayProgress").textContent = "End of replay."; return; }
  document.getElementById("replayProgress").textContent = `cursor ${data.progress.cursor}/${data.progress.total}`;
  toast(`Replay: ${data.reading.equipment_id} T=${data.reading.temperature}`, true);
});
document.getElementById("replayReset").addEventListener("click", async () => {
  await fetch("/api/replay/reset", { method: "POST" });
  document.getElementById("replayProgress").textContent = "Reset.";
});

document.getElementById("resetBtn").addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" });
  EQUIP.forEach((e) => { energyBuf[e] = []; hiBuf[e] = []; });
  drawEnergy();
  drawHealthTrend();
  faultEl.value = 0;
  document.getElementById("faultRateV").textContent = "0";
  document.getElementById("simout").textContent = "Plant reset.";
});

// ---------- toasts ----------
const toastsEl = document.getElementById("toasts");
function toast(msg, info = false) {
  const t = document.createElement("div");
  t.className = "toast" + (info ? " info" : "");
  t.textContent = msg;
  toastsEl.appendChild(t);
  setTimeout(() => { t.style.opacity = "0"; t.style.transition = "opacity .4s"; setTimeout(() => t.remove(), 400); }, 4500);
}

// ---------- alerts list ----------
async function refreshAlerts() {
  const res = await fetch("/api/alerts");
  if (!res.ok) return;
  const data = await res.json();
  const el = document.getElementById("alerts");
  el.innerHTML = data.slice(0, 12).map((a) => {
    const time = new Date(a.ts * 1000).toLocaleTimeString();
    return `<div class="alert-row">
      <div class="alert-top"><span class="alert-type">${a.type} · ${a.equipment_id}</span><span class="alert-time">${time}</span></div>
      <div class="alert-msg">${a.message}</div>
    </div>`;
  }).join("") || '<div class="empty">No alerts.</div>';
}

// ---------- maintenance ----------
async function refreshMaint() {
  const res = await fetch("/api/maintenance");
  if (!res.ok) return;
  const data = await res.json();
  const el = document.getElementById("maint");
  el.innerHTML = data.map((m) => `
    <div class="maint-row">
      <span class="maint-name"><i class="fc-dot" style="--asset:${cssColor(COLORS[m.equipment_id])}"></i>${m.equipment_id}</span>
      <span class="maint-rul">RUL ${m.remaining_useful_life_hours ?? "–"} h</span>
      <span class="pri ${m.priority}">${m.priority}</span>
    </div>`).join("") || '<div class="empty">Queue empty.</div>';
}

// ---------- presets ----------
async function loadPresets() {
  const res = await fetch("/api/scenarios");
  if (!res.ok) return; // no key yet: the page reloads once it is given
  const data = await res.json();
  const el = document.getElementById("presets");
  el.innerHTML = "";
  data.forEach((s) => {
    const b = document.createElement("button");
    b.className = "preset-btn";
    b.textContent = s.name;
    b.onclick = async () => {
      const r = await fetch(`/api/scenarios/${s.name}/run`, { method: "POST" });
      const out = await r.json();
      let html = "";
      Object.entries(out).forEach(([name, rr]) => {
        html += `<div class="sim-line"><b style="color:${cssColor(COLORS[name])}">${name}</b> · risk 72 h ${percent(rr.prediction.failure_probability)} · RUL ${rr.prediction.remaining_useful_life_hours ?? "–"} h</div>`;
      });
      document.getElementById("simout").innerHTML = html || '<div class="empty">No impact.</div>';
      toast(`Scenario "${s.name}" applied`, true);
    };
    el.appendChild(b);
  });
}
loadPresets();

// ---------- modal detail ----------
const modal = document.getElementById("modal");
const modalChart = document.getElementById("modalChart");
document.getElementById("closeModal").onclick = () => modal.classList.add("hidden");

async function openDetail(name) {
  document.getElementById("modalTitle").textContent = name;
  const r = await fetch(`/api/history/${name}?limit=60`);
  const data = await r.json();
  const p = latest[name]?.prediction || {};
  document.getElementById("modalBody").innerHTML = `
    <div class="kv"><span>Temperature</span><b>${latest[name]?.reading?.temperature} °C</b></div>
    <div class="kv"><span>Vibration</span><b>${latest[name]?.reading?.vibration} mm/s</b></div>
    <div class="kv"><span>Pressure</span><b>${latest[name]?.reading?.pressure} bar</b></div>
    <div class="kv"><span>Energy</span><b>${latest[name]?.reading?.energy} kW</b></div>
    <div class="kv"><span>Risk within ${p.risk_horizon_hours ?? 72} h</span><b>${percent(p.failure_probability)}</b></div>
    <div class="kv"><span>Remaining useful life</span><b>${p.remaining_useful_life_hours ?? "–"} h</b></div>
    <div class="kv"><span>Health index</span><b>${healthIndex[name]?.health_index?.toFixed(2) ?? "–"}</b></div>
  `;
  // draw history
  const { ctx, w, h } = fitCanvas(modalChart);
  if (data.length) {
    drawGrid(ctx, w, h);
    const vals = data.map((d) => d.temperature);
    const min = Math.min(...vals), max = Math.max(...vals);
    const yOf = (v) => h - 10 - ((v - min) / (max - min + 1)) * (h - 20);
    drawSeries(ctx, w, h, vals, yOf, cssColor(COLORS[name]), true);
  }
  modal.classList.remove("hidden");
}

// click a machine to select it, double-click to open its history
const raycaster = new THREE.Raycaster();
const mouse = new THREE.Vector2();
function pickMachine(ev) {
  mouse.x = (ev.clientX / window.innerWidth) * 2 - 1;
  mouse.y = -(ev.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(mouse, camera);
  const meshes = Object.values(machines).map((m) => m.group);
  const hits = raycaster.intersectObjects(meshes, true);
  if (!hits.length) return null;
  let obj = hits[0].object;
  while (obj && !obj.userData.name) obj = obj.parent;
  return obj?.userData?.name || null;
}
renderer.domElement.addEventListener("click", (ev) => {
  if (dragMoved > 6) return;
  const name = pickMachine(ev);
  if (name) selectAsset(name);
});
renderer.domElement.addEventListener("dblclick", (ev) => {
  const name = pickMachine(ev);
  if (name) openDetail(name);
});
vitalsEl.addEventListener("dblclick", (ev) => {
  const card = ev.target.closest(".fleet-card");
  if (card) openDetail(card.dataset.asset);
});

// ---------- periodic refresh ----------
setInterval(() => { refreshAlerts(); refreshMaint(); }, 3000);

// ---------- infrastructure pills ----------
async function refreshInfra() {
  try {
    const [q, s, h] = await Promise.all([
      fetch("/api/data-quality").then((r) => r.json()),
      fetch("/api/storage/status").then((r) => r.json()),
      fetch("/api/health-index").then((r) => r.json()),
    ]);
    const qp = document.getElementById("qualityPill");
    if (qp) {
      const pct = Math.round((q.overall_score ?? 0) * 100);
      qp.textContent = `${q.status?.toUpperCase() ?? "?"} · ${pct}%`;
      qp.style.color = q.status === "ok" ? "var(--ok)" : q.status === "degraded" ? "var(--warn)" : "var(--danger)";
    }
    const hp = document.getElementById("healthPill");
    if (hp && h) {
      healthIndex = h;
      if (Object.keys(latest).length) renderFleet();
      Object.entries(h).forEach(([name, v]) => {
        if (v.health_index == null || !hiBuf[name]) return;
        hiBuf[name].push(v.health_index);
        if (hiBuf[name].length > 120) hiBuf[name].shift();
      });
      drawHealthTrend();
      const entries = Object.entries(h).filter(([, v]) => v.health_index != null);
      if (entries.length) {
        const [worstName, worst] = entries.reduce((a, b) => (b[1].health_index > a[1].health_index ? b : a));
        hp.textContent = `${worstName} · ${worst.health_index.toFixed(2)}`;
        hp.style.color =
          worst.status === "healthy" ? "var(--ok)" : worst.status === "watch" ? "var(--warn)" : "var(--danger)";
        const healthy = entries.filter(([, v]) => v.status === "healthy").length;
        const healthyStat = document.getElementById("statHealthy");
        healthyStat.textContent = `${healthy}/${entries.length}`;
        healthyStat.style.color = healthy === entries.length ? "var(--ok)" : (healthy > 0 ? "var(--warn)" : "var(--danger)");
        const worstStat = document.getElementById("statWorst");
        worstStat.textContent = worstName;
        worstStat.style.color =
          worst.status === "healthy" ? "var(--ok)" : worst.status === "watch" ? "var(--warn)" : "var(--danger)";
        if (Object.keys(latest).length) renderTwinHead();
      }
    }
    const sp = document.getElementById("storagePill");
    if (sp) {
      const backend = (s.store?.backend ?? "memory").split(" ")[0].toUpperCase();
      const bus = (s.event_bus?.backend ?? "memory").toUpperCase();
      sp.textContent = `${backend} / ${bus}`;
      sp.style.color = backend === "INFLUX" ? "var(--ok)" : "var(--muted)";
    }
  } catch (e) {
    // keep the UI alive if the API is briefly unavailable
  }
}
selectAsset(selectedAsset);
refreshInfra();
setInterval(refreshInfra, 5000);

// ---------- toasts for new alerts ----------
let lastAlertTs = 0;
setInterval(async () => {
  const res = await fetch("/api/alerts");
  if (!res.ok) return;
  const data = await res.json();
  if (data.length && data[0].ts > lastAlertTs) {
    toast(`${data[0].type}: ${data[0].message}`);
    lastAlertTs = data[0].ts;
  }
}, 2000);
