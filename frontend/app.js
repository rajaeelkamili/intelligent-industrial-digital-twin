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
    bctx.fillStyle = `rgba(77,243,255,${0.15 * p.z})`;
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
        bctx.strokeStyle = `rgba(77,243,255,${0.06 * (1 - d / 110)})`;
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
const COLORS = { "Pump-A": 0x4df3ff, "Turbine-B": 0xff6ad5, "Compressor-C": 0x5cffb0, "Generator-D": 0xffb347 };

let latest = {};
let healthIndex = {};
let lastRecsAt = 0;
let history = { energy: [] };
const energyBuf = { "Pump-A": [], "Turbine-B": [], "Compressor-C": [], "Generator-D": [] };

// ---------- 3D scene ----------
const sceneEl = document.getElementById("scene");
const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0x060912, 8, 22);
const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 100);
camera.position.set(6, 4, 8);
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
sceneEl.appendChild(renderer.domElement);

// lights
scene.add(new THREE.AmbientLight(0x405080, 0.6));
const dl = new THREE.DirectionalLight(0x4df3ff, 1.2);
dl.position.set(5, 8, 4);
scene.add(dl);
const dl2 = new THREE.DirectionalLight(0xff6ad5, 0.6);
dl2.position.set(-5, 3, -4);
scene.add(dl2);

// floor grid
const grid = new THREE.GridHelper(20, 40, 0x1a2a55, 0x0a1230);
grid.position.y = -1.2;
scene.add(grid);

// machines
const machines = {};
const group = new THREE.Group();
scene.add(group);
EQUIP.forEach((name, i) => {
  const angle = (i / EQUIP.length) * Math.PI * 2;
  const radius = 3.2;
  const x = Math.cos(angle) * radius;
  const z = Math.sin(angle) * radius;

  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.userData.name = name;

  // base
  const base = new THREE.Mesh(new THREE.CylinderGeometry(0.7, 0.9, 0.3, 24), new THREE.MeshStandardMaterial({ color: 0x1a2240, metalness: 0.6, roughness: 0.4 }));
  base.position.y = -0.9;
  g.add(base);

  // body
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 1.6, 24), new THREE.MeshStandardMaterial({ color: COLORS[name], emissive: COLORS[name], emissiveIntensity: 0.15, metalness: 0.5, roughness: 0.3 }));
  body.position.y = 0.0;
  g.add(body);

  // top
  const top = new THREE.Mesh(new THREE.SphereGeometry(0.5, 24, 24), new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: COLORS[name], emissiveIntensity: 0.4, transparent: true, opacity: 0.85 }));
  top.position.y = 1.1;
  g.add(top);

  // ring
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.9, 0.03, 8, 48), new THREE.MeshBasicMaterial({ color: COLORS[name] }));
  ring.rotation.x = Math.PI / 2;
  ring.position.y = -0.75;
  g.add(ring);

  group.add(g);
  machines[name] = { group: g, body, top, ring, pulse: 0 };
});

// orbit camera
let angle = 0;
const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = clock.getDelta();
  angle += dt * 0.15;
  camera.position.x = Math.cos(angle) * 9;
  camera.position.z = Math.sin(angle) * 9;
  camera.position.y = 4 + Math.sin(angle * 0.5) * 0.6;
  camera.lookAt(0, -1.6, 0); // keeps the machines above the bottom panels

  // update machine visuals from latest
  EQUIP.forEach((name) => {
    const m = machines[name];
    const r = latest[name]?.reading;
    const p = latest[name]?.prediction;
    if (!r) return;
    const risk = p?.failure_probability ?? 0;
    const anom = p?.is_anomaly;
    m.top.material.emissiveIntensity = anom ? 1.2 : 0.3 + risk * 0.8;
    m.body.material.emissiveIntensity = 0.1 + risk * 0.6;
    m.ring.rotation.z += dt * (1 + risk * 4);
    const scale = 1 + Math.sin(performance.now() * 0.003 + EQUIP.indexOf(name)) * 0.02;
    m.group.scale.set(scale, scale, scale);
  });

  renderer.render(scene, camera);
}
animate();

window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ---------- UI rendering ----------
const vitalsEl = document.getElementById("vitals");
const predsEl = document.getElementById("preds");
const recsEl = document.getElementById("recs");
const alertCountEl = document.getElementById("alertcount");
const connEl = document.getElementById("conn");

function renderVitals() {
  vitalsEl.innerHTML = EQUIP.map((name) => {
    const r = latest[name]?.reading;
    if (!r) return "";
    const hi = healthIndex[name];
    const hiValue = hi && hi.health_index != null ? hi.health_index.toFixed(2) : "--";
    const hiColor = !hi || hi.health_index == null
      ? "var(--muted)"
      : hi.status === "healthy" ? "var(--ok)" : hi.status === "watch" ? "var(--warn)" : "var(--danger)";
    return `<div class="vital">
      <div class="name" style="color:${cssColor(COLORS[name])}">${name}</div>
      <div class="row"><span>TEMP</span><b>${r.temperature}°C</b></div>
      <div class="row"><span>VIB</span><b>${r.vibration} mm/s</b></div>
      <div class="row"><span>PRESS</span><b>${r.pressure} bar</b></div>
      <div class="row"><span>ENERGY</span><b>${r.energy} kW</b></div>
      <div class="row"><span>HEALTH</span><b style="color:${hiColor}">${hiValue} ${hi?.status ? hi.status.toUpperCase() : ""}</b></div>
    </div>`;
  }).join("");
}

function renderPreds() {
  predsEl.innerHTML = EQUIP.map((name) => {
    const p = latest[name]?.prediction;
    if (!p) return "";
    const fp = (p.failure_probability * 100).toFixed(1);
    const cls = p.is_anomaly ? "warn" : (p.failure_probability > 0.5 ? "danger" : "ok");
    const label = p.is_anomaly ? "ANOMALY" : (p.failure_probability > 0.5 ? "HIGH RISK" : "NORMAL");
    return `<div class="pred">
      <div class="name" style="color:${cssColor(COLORS[name])}">${name}</div>
      <div class="row"><span>FAILURE PROB</span><b>${fp}%</b></div>
      <div class="bar"><div style="width:${fp}%"></div></div>
      <div class="row"><span>RUL</span><b>${p.remaining_useful_life_hours} h</b></div>
      <div class="row"><span>RUL 90% CI</span><b>[${p.rul_interval ? p.rul_interval[0] : "-"}, ${p.rul_interval ? p.rul_interval[1] : "-"}]</b></div>
      <div class="row"><span>ANOMALY SCORE</span><b>${p.anomaly_score}</b></div>
      <span class="tag ${cls}">${label}</span>
    </div>`;
  }).join("");

  // recommendations for selected? show all aggregated
  const allRecs = [];
  EQUIP.forEach((name) => {
    const r = latest[name]?.reading;
    if (!r) return;
    // fetch via REST is async; instead derive locally minimal
  });
}

function renderDiag() {
  const el = document.getElementById("diag");
  el.innerHTML = EQUIP.map((name) => {
    const d = latest[name]?.diagnosis;
    if (!d || !d.length) return "";
    const top = d[0];
    return `<div class="pred">
      <div class="name" style="color:${cssColor(COLORS[name])}">${name}</div>
      <div class="row"><span>MODE</span><b>${top.failure_mode}</b></div>
      <div class="row"><span>CONF</span><b>${(top.confidence*100).toFixed(0)}%</b></div>
      <div class="row"><span>SUPPORT</span><b>${top.supporting_signals.join(", ") || "-"}</b></div>
      <div style="font-size:11px;color:var(--muted);margin-top:4px">${top.inspection}</div>
    </div>`;
  }).join("");
}

function renderSensorHealth() {
  const el = document.getElementById("shealth");
  let html = "";
  EQUIP.forEach((name) => {
    const sh = latest[name]?.sensor_health;
    if (!sh) return;
    const bad = Object.entries(sh).filter(([, v]) => v !== "good");
    if (!bad.length) return;
    html += `<div class="alert-row"><b style="color:${cssColor(COLORS[name])}">${name}</b>: ${bad.map(([k, v]) => `${k}=${v}`).join(", ")}</div>`;
  });
  el.innerHTML = html || "All sensors healthy.";
}

async function refreshRecs() {
  let html = "";
  for (const name of EQUIP) {
    try {
      const res = await fetch(`/api/recommendations/${name}`);
      const data = await res.json();
      data.recommendations.forEach((rec) => {
        html += `<div class="rec"><b style="color:${cssColor(COLORS[name])}">${name}</b> — ${rec}</div>`;
      });
    } catch (e) {}
  }
  recsEl.innerHTML = html || "No recommendations yet.";
}

function cssColor(hex) {
  return "#" + hex.toString(16).padStart(6, "0");
}

// ---------- energy chart ----------
const eCanvas = document.getElementById("energyChart");
const eCtx = eCanvas.getContext("2d");
function drawEnergy() {
  const w = eCanvas.width, h = eCanvas.height;
  eCtx.clearRect(0, 0, w, h);
  eCtx.fillStyle = "rgba(6,9,18,0.4)";
  eCtx.fillRect(0, 0, w, h);
  EQUIP.forEach((name) => {
    const buf = energyBuf[name];
    if (buf.length < 2) return;
    eCtx.strokeStyle = cssColor(COLORS[name]);
    eCtx.lineWidth = 1.6;
    eCtx.beginPath();
    buf.forEach((v, i) => {
      const x = (i / (buf.length - 1)) * (w - 10) + 5;
      const y = h - ((v - 5) / 40) * (h - 10) - 5;
      if (i === 0) eCtx.moveTo(x, y); else eCtx.lineTo(x, y);
    });
    eCtx.stroke();
  });
}

// ---------- health index trend ----------
const hiCanvas = document.getElementById("hiChart");
const hiCtx = hiCanvas.getContext("2d");
const hiBuf = {};
EQUIP.forEach((n) => { hiBuf[n] = []; });
const HI_WATCH = 1.15;
const HI_DEGRADE = 1.5;

function drawHealthTrend() {
  const w = hiCanvas.width, h = hiCanvas.height;
  hiCtx.clearRect(0, 0, w, h);
  hiCtx.fillStyle = "rgba(6,9,18,0.4)";
  hiCtx.fillRect(0, 0, w, h);
  const values = Object.values(hiBuf).flat();
  if (values.length < 2) return;
  const lo = Math.min(0.95, ...values) - 0.03;
  const hi = Math.max(1.58, ...values) + 0.03;
  const yOf = (v) => h - ((v - lo) / (hi - lo)) * (h - 8) - 4;
  [[HI_WATCH, "#f5b544"], [HI_DEGRADE, "#ff5d7a"]].forEach(([v, color]) => {
    if (v < lo || v > hi) return;
    hiCtx.strokeStyle = color;
    hiCtx.globalAlpha = 0.45;
    hiCtx.setLineDash([3, 4]);
    hiCtx.lineWidth = 1;
    hiCtx.beginPath();
    hiCtx.moveTo(0, yOf(v));
    hiCtx.lineTo(w, yOf(v));
    hiCtx.stroke();
    hiCtx.setLineDash([]);
    hiCtx.globalAlpha = 1;
  });
  EQUIP.forEach((name) => {
    const buf = hiBuf[name];
    if (buf.length < 2) return;
    hiCtx.strokeStyle = cssColor(COLORS[name]);
    hiCtx.lineWidth = 1.6;
    hiCtx.beginPath();
    buf.forEach((v, i) => {
      const x = (i / (buf.length - 1)) * (w - 10) + 5;
      const y = yOf(v);
      if (i === 0) hiCtx.moveTo(x, y); else hiCtx.lineTo(x, y);
    });
    hiCtx.stroke();
  });
}

// ---------- websocket ----------
let ws;
function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => { connEl.textContent = "LIVE"; connEl.style.color = "var(--ok)"; };
  ws.onclose = () => { connEl.textContent = "RECONNECTING"; setTimeout(connect, 2000); };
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
      renderVitals();
      renderPreds();
      renderDiag();
      renderSensorHealth();
      drawEnergy();
      // alerts
      const alerts = EQUIP.filter((n) => latest[n]?.prediction?.is_anomaly || (latest[n]?.prediction?.failure_probability ?? 0) > 0.5).length;
      alertCountEl.textContent = `${alerts} ALERTS`;
      if (alerts > 0) alertCountEl.classList.add("warn"); else alertCountEl.classList.remove("warn");
      if (msg.data && msg.drift) {
        const dp = document.getElementById("driftPill");
        dp.textContent = `DATA DRIFT: ${msg.drift.status.toUpperCase()} (PSI ${Number(msg.drift.psi).toFixed(2)})`;
        dp.style.color = msg.drift.status === "ok" ? "var(--ok)" : (msg.drift.status === "warning" ? "var(--warn)" : "var(--danger)");
      }
      if (Date.now() - lastRecsAt > 5000) {
        lastRecsAt = Date.now();
        refreshRecs();
      }
    }
  };
}
connect();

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
      headers: { "Content-Type": "application/json", "X-Role": "engineer" },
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
    html += `<b style="color:${cssColor(COLORS[name])}">${name}</b>: fail=${(r.prediction.failure_probability*100).toFixed(1)}% RUL=${r.prediction.remaining_useful_life_hours}h ${r.prediction.is_anomaly ? "⚠ ANOMALY" : ""}<br>`;
    (r.recommendations || []).forEach((rec) => { html += `&nbsp;&nbsp;→ ${rec}<br>`; });
  });
  document.getElementById("simout").innerHTML = html;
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
  const data = await res.json();
  const el = document.getElementById("alerts");
  el.innerHTML = data.map((a) => {
    const time = new Date(a.ts * 1000).toLocaleTimeString();
    return `<div class="alert-row"><b>${a.type}</b> ${a.equipment_id} <span style="float:right">${time}</span><br>${a.message}</div>`;
  }).join("") || "No alerts.";
}

// ---------- maintenance ----------
async function refreshMaint() {
  const res = await fetch("/api/maintenance");
  const data = await res.json();
  const el = document.getElementById("maint");
  el.innerHTML = data.map((m) => `
    <div class="maint-row">
      <span style="color:${cssColor(COLORS[m.equipment_id])}">${m.equipment_id}</span>
      <span>RUL ${m.remaining_useful_life_hours ?? "-"}h</span>
      <span class="pri ${m.priority}">${m.priority}</span>
    </div>`).join("");
}

// ---------- presets ----------
async function loadPresets() {
  const res = await fetch("/api/scenarios");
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
        html += `<b style="color:${cssColor(COLORS[name])}">${name}</b>: fail=${(rr.prediction.failure_probability*100).toFixed(1)}% RUL=${rr.prediction.remaining_useful_life_hours}h<br>`;
      });
      document.getElementById("simout").innerHTML = html;
      toast(`Scenario "${s.name}" applied`, true);
    };
    el.appendChild(b);
  });
}
loadPresets();

// ---------- modal detail ----------
const modal = document.getElementById("modal");
const modalChart = document.getElementById("modalChart");
const mctx = modalChart.getContext("2d");
document.getElementById("closeModal").onclick = () => modal.classList.add("hidden");

async function openDetail(name) {
  document.getElementById("modalTitle").textContent = name;
  const r = await fetch(`/api/history/${name}?limit=60`);
  const data = await r.json();
  const p = latest[name]?.prediction || {};
  document.getElementById("modalBody").innerHTML = `
    <div class="row"><span>Temperature</span><b>${latest[name]?.reading?.temperature}°C</b></div>
    <div class="row"><span>Vibration</span><b>${latest[name]?.reading?.vibration} mm/s</b></div>
    <div class="row"><span>Pressure</span><b>${latest[name]?.reading?.pressure} bar</b></div>
    <div class="row"><span>Energy</span><b>${latest[name]?.reading?.energy} kW</b></div>
    <div class="row"><span>Failure prob</span><b>${((p.failure_probability||0)*100).toFixed(1)}%</b></div>
    <div class="row"><span>RUL</span><b>${p.remaining_useful_life_hours ?? "-"} h</b></div>
  `;
  // draw history
  mctx.clearRect(0, 0, modalChart.width, modalChart.height);
  if (data.length) {
    const vals = data.map((d) => d.temperature);
    const min = Math.min(...vals), max = Math.max(...vals);
    mctx.strokeStyle = cssColor(COLORS[name]);
    mctx.lineWidth = 2;
    mctx.beginPath();
    vals.forEach((v, i) => {
      const x = (i / (vals.length - 1)) * (modalChart.width - 10) + 5;
      const y = modalChart.height - ((v - min) / (max - min + 1)) * (modalChart.height - 10) - 5;
      if (i === 0) mctx.moveTo(x, y); else mctx.lineTo(x, y);
    });
    mctx.stroke();
  }
  modal.classList.remove("hidden");
}

// click machine to open detail
const raycaster = new THREE.Raycaster();
const mouse = new THREE.Vector2();
renderer.domElement.addEventListener("click", (ev) => {
  mouse.x = (ev.clientX / window.innerWidth) * 2 - 1;
  mouse.y = -(ev.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(mouse, camera);
  const meshes = Object.values(machines).map((m) => m.group);
  const hits = raycaster.intersectObjects(meshes, true);
  if (hits.length) {
    let obj = hits[0].object;
    while (obj && !obj.userData.name) obj = obj.parent;
    if (obj?.userData?.name) openDetail(obj.userData.name);
  }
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
      qp.textContent = `DATA ${q.status?.toUpperCase() ?? "?"} ${pct}%`;
      qp.style.color = q.status === "ok" ? "var(--ok)" : q.status === "degraded" ? "var(--warn)" : "var(--danger)";
    }
    const hp = document.getElementById("healthPill");
    if (hp && h) {
      healthIndex = h;
      if (Object.keys(latest).length) renderVitals();
      Object.entries(h).forEach(([name, v]) => {
        if (v.health_index == null || !hiBuf[name]) return;
        hiBuf[name].push(v.health_index);
        if (hiBuf[name].length > 120) hiBuf[name].shift();
      });
      drawHealthTrend();
      const entries = Object.entries(h).filter(([, v]) => v.health_index != null);
      if (entries.length) {
        const [worstName, worst] = entries.reduce((a, b) => (b[1].health_index > a[1].health_index ? b : a));
        hp.textContent = `HI ${worstName} ${worst.health_index.toFixed(2)}`;
        hp.style.color =
          worst.status === "healthy" ? "var(--ok)" : worst.status === "watch" ? "var(--warn)" : "var(--danger)";
      }
    }
    const sp = document.getElementById("storagePill");
    if (sp) {
      const backend = (s.store?.backend ?? "memory").split(" ")[0].toUpperCase();
      const bus = (s.event_bus?.backend ?? "memory").toUpperCase();
      sp.textContent = `STORE ${backend} · BUS ${bus}`;
      sp.style.color = backend === "INFLUX" ? "var(--ok)" : "var(--muted, #8aa0b8)";
    }
  } catch (e) {
    // keep the UI alive if the API is briefly unavailable
  }
}
refreshInfra();
setInterval(refreshInfra, 5000);

// ---------- toast on ws alerts ----------
// patch connect message handling by re-wrapping: already in connect; add toast there
const _origConnect = connect;
// We'll monkeypatch by overriding ws.onmessage after connect? Instead modify connect function not possible easily.
// Re-implement: wrap global connect
const originalConnect = window.connect;
// We'll just poll alerts for toasts instead:
let lastAlertTs = 0;
setInterval(async () => {
  const res = await fetch("/api/alerts");
  const data = await res.json();
  if (data.length && data[0].ts > lastAlertTs) {
    toast(`${data[0].type}: ${data[0].message}`);
    lastAlertTs = data[0].ts;
  }
}, 2000);
