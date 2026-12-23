// Start, connection, navigation between the two screens, and the plant dialog.
import { call, can, load, plant, receive } from "./plant.js";
import * as rotors from "./rotors.js";
import * as stops from "./stops.js";

const $ = (id) => document.getElementById(id);
let started = false;

// ---------- screens ----------
function route() {
  const screen = location.hash === "#stops" ? "stops" : "clearance";
  for (const id of ["clearance", "stops"]) $(id).hidden = id !== screen;
  document.querySelectorAll("nav a").forEach((link) => {
    if (link.hash === `#${screen}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  scrollTo(0, 0);
  if (started) drawScreen();
}
const drawScreen = () => ($("stops").hidden ? rotors.draw() : stops.draw());

// ---------- connection ----------
function connect() {
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws.onopen = () => { $("link").textContent = "Live, 1 second is 1 hour"; };
  ws.onclose = async () => {
    $("link").textContent = "Connection lost, trying again";
    await new Promise((resolve) => setTimeout(resolve, 2000));
    start();
  };
  ws.onmessage = (event) => {
    const mine = plant.stops;
    receive(JSON.parse(event.data));
    const held = stops.isHolding();
    if (held) plant.stops[held] = mine[held]; // the hand wins over the server
    if (plant.trial) rotors.ask();
    drawScreen();
  };
}

async function start() {
  try {
    await load();
  } catch (error) {
    if (error.status === 401) return askForKey();
    $("link").textContent = error.status ? error.message : "The server does not answer, trying again";
    return error.status ? null : setTimeout(start, 2000);
  }
  if (!started) {
    rotors.build();
    stops.build();
    await rotors.wire();
    started = true;
    rotors.animate();
  }
  route();
  connect();
}

function askForKey() {
  $("link").textContent = "Locked";
  if (!$("keyDialog").open) $("keyDialog").showModal();
}
$("keyDialog").addEventListener("cancel", (event) => event.preventDefault());
$("keyDialog").querySelector("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await call("/api/session", "POST", { key: $("key").value });
    location.reload();
  } catch (error) {
    $("keyError").textContent = error.status === 401 ? "This key is not recognised." : "The server does not answer.";
  }
});

// ---------- plant dialog ----------
async function openPlant() {
  const [alerts, quality, storage, faults] = await Promise.all(
    ["/api/alerts", "/api/data-quality", "/api/storage/status", "/api/sim/faults"].map((path) => call(path)),
  );
  const drift = { ok: "none", collecting: "measuring", warning: "possible", drift: "yes" };
  const real = Object.values(storage.sources).filter((source) => source === "mqtt").length;
  const facts = {
    Readings: real ? `${real} machine${real > 1 ? "s" : ""} over MQTT, the others simulated` : "all simulated",
    "Data quality": `${Math.round((quality.overall_score ?? 0) * 100)} %`,
    "Drift from a healthy plant": (drift[plant.drift?.status] || "measuring") +
      (plant.drift?.equipment_id && plant.drift.status !== "ok" ? `, mostly ${plant.drift.equipment_id}` : ""),
    "Your role": plant.role,
  };
  $("plantFacts").replaceChildren(
    ...Object.entries(facts).flatMap(([term, value]) => {
      const [dt, dd] = [document.createElement("dt"), document.createElement("dd")];
      dt.textContent = term;
      dd.textContent = value;
      return [dt, dd];
    }),
  );
  const items = alerts.map((alert) => {
    const item = document.createElement("li");
    const time = document.createElement("time");
    time.textContent = new Date(alert.ts * 1000).toLocaleTimeString();
    item.append(time, alert.message);
    return item;
  });
  if (!items.length) {
    items.push(document.createElement("li"));
    items[0].textContent = "Nothing happened yet.";
  }
  $("journal").replaceChildren(...items);
  $("faults").value = faults.fault_rate;
  $("faultsOut").textContent = `${Math.round(faults.fault_rate * 100)} %`;
  $("faults").disabled = !can("simulate");
  $("reset").hidden = !can("reset");
  $("plant").showModal();
}
$("openPlant").addEventListener("click", () => openPlant().catch((error) => { $("link").textContent = error.message; }));
$("closePlant").addEventListener("click", () => $("plant").close());
$("faults").addEventListener("input", () => { $("faultsOut").textContent = `${Math.round($("faults").value * 100)} %`; });
$("faults").addEventListener("change", () => call("/api/sim/faults", "POST", { rate: Number($("faults").value) }));
$("reset").addEventListener("click", async () => {
  await call("/api/reset", "POST");
  plant.trial = null;
  plant.ago = 0;
  await load();
  $("plant").close();
  drawScreen();
});

// ---------- header ----------
const showFreeze = () => $("freeze").setAttribute("aria-pressed", rotors.isFrozen());
$("freeze").addEventListener("click", () => {
  rotors.freeze(!rotors.isFrozen());
  showFreeze();
});
showFreeze();
$("toStops").addEventListener("click", () => {
  const name = plant.selected;
  plant.trial = null;
  location.hash = "#stops";
  route();
  const row = document.querySelector(`.stop[aria-label="Stop of ${name}"]`);
  (row.hidden ? row.nextElementSibling : row).focus();
});
addEventListener("hashchange", route);
route();
start();
