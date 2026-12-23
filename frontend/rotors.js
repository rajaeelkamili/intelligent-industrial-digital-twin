// The main screen: one rotor per machine. The gap to the casing is the margin left.
import { call, can, duration, percent, plant, shown } from "./plant.js";

const $ = (id) => document.getElementById(id);
const CASING = 120; // inner radius of the casing
const HEALTHY = 84; // radius of a healthy rotor

const repeat = (count, draw) => Array.from({ length: count }, (_, i) => draw((i * 360) / count)).join("");
const BLADES = {
  "Pump-A": (r) =>
    repeat(6, (a) => `<path transform="rotate(${a})" d="M0-26C30-34 42-${r - 34} 18-${r - 12}C6-${r - 26}-6-52 0-26Z"/>`),
  "Turbine-B": (r) => repeat(18, (a) => `<path transform="rotate(${a})" d="M-5-34L-9-${r - 8}H7L5-34Z"/>`),
  "Compressor-C": (r) =>
    repeat(3, (a) => `<path transform="rotate(${a})" d="M-24-20C-46-${r - 30}-10-${r - 8} 20-${r - 10}C40-60 30-34 24-20Z"/>`),
  "Generator-D": (r) =>
    repeat(4, (a) =>
      `<path transform="rotate(${a})" d="M-19-24V-${r - 34}H-36V-${r - 12}A${r - 12} ${r - 12} 0 0 1 36-${r - 12}V-${r - 34}H19V-24Z"/>`),
};

// Colours steel takes when it is heated.
const TEMPER = [[0, [139, 150, 156]], [0.35, [201, 166, 74]], [0.58, [168, 101, 58]], [0.78, [123, 63, 120]], [1, [47, 79, 158]]];
function steel(temperature) {
  const k = Math.min(1, Math.max(0, (temperature - 55) / (plant.limits.temperature - 55)));
  const i = Math.max(1, TEMPER.findIndex(([stop]) => k <= stop));
  const [[a, from], [b, to]] = [TEMPER[i - 1], TEMPER[i]];
  return `rgb(${from.map((c, j) => Math.round(c + ((to[j] - c) * (k - a)) / (b - a)))})`;
}

const parts = {};

export function build() {
  const box = $("rotors");
  box.replaceChildren(
    ...plant.names.map((name) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "rotor";
      button.dataset.name = name;
      button.innerHTML = `
        <svg viewBox="-142 -142 284 316" aria-hidden="true">
          <path class="casing" fill-rule="evenodd" d="M-138 0A138 138 0 1 1 138 0A138 138 0 1 1-138 0ZM-120 0A120 120 0 1 0 120 0A120 120 0 1 0-120 0Z"/>
          <path class="casing" d="M-84 118L-112 172H112L84 118Z"/>
          <circle class="ghost" r="0"/>
          <g class="shake"><circle class="edge"/><circle class="rim"/><g class="spin"></g><circle class="hub" r="27"/><circle class="axle" r="9"/></g>
        </svg>
        <span class="rotorName">${name}</span><span class="left"></span><span class="now"></span>`;
      button.addEventListener("click", () => select(name));
      drag(button, name);
      parts[name] = {
        button, phase: 0, radius: HEALTHY,
        ...Object.fromEntries(["ghost", "shake", "edge", "rim", "spin", "left", "now"].map((c) => [c, button.querySelector(`.${c}`)])),
      };
      return button;
    }),
  );
  $("hot").textContent = `${plant.limits.temperature} °C`;
}

export function select(name) {
  if (plant.selected !== name && plant.trial) plant.trial = null;
  plant.selected = name;
  draw();
}

// ---------- what if ----------
const NO_SHIFT = { temperature: 0, vibration: 0, pressure: 0, energy: 0 };
let asking = false;
let askAgain = false;

export function tryShift(name, shift) {
  if (!can("simulate")) return;
  plant.ago = 0;
  plant.selected = name;
  plant.trial = { name, shift: { ...NO_SHIFT, ...shift }, result: plant.trial?.name === name ? plant.trial.result : null };
  draw();
  ask();
}

// One question at a time: while an answer is on its way, only the latest shift is kept.
export async function ask() {
  const { trial } = plant;
  if (!trial) return;
  if (asking) {
    askAgain = true;
    return;
  }
  asking = true;
  try {
    const answer = await call("/api/simulate", "POST", {
      equipment_id: trial.name,
      ...Object.fromEntries(Object.entries(trial.shift).map(([signal, value]) => [`${signal}_delta`, value])),
    });
    if (plant.trial?.name === trial.name) {
      plant.trial.result = answer[trial.name];
      draw();
    }
  } catch (error) {
    $("said").textContent = error.message;
  } finally {
    asking = false;
    if (askAgain) {
      askAgain = false;
      ask();
    }
  }
}

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

// With a mouse or a pen: pull up to shake the rotor, right to heat it. Fingers scroll
// the page, and use the two sliders.
function drag(button, name) {
  button.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "touch" || event.button !== 0 || !can("simulate")) return;
    const from = plant.trial?.name === name ? plant.trial.shift : NO_SHIFT;
    const move = (e) => {
      const [dx, dy] = [e.clientX - event.clientX, e.clientY - event.clientY];
      if (Math.hypot(dx, dy) < 5) return;
      tryShift(name, {
        ...from,
        temperature: clamp(from.temperature + dx / 9, -15, 30),
        vibration: clamp(from.vibration - dy / 60, -2, 5),
      });
    };
    const stop = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", stop);
      window.removeEventListener("pointercancel", stop);
      say();
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", stop);
    window.addEventListener("pointercancel", stop);
  });
}

function say() {
  setTimeout(() => {
    if (plant.trial) $("said").textContent = `${$("facts").textContent} ${$("advice").textContent}`;
  }, 400);
}

export async function wire() {
  const slide = () =>
    tryShift(plant.selected, {
      ...(plant.trial?.shift || NO_SHIFT),
      temperature: Number($("dt").value),
      vibration: Number($("dv").value),
    });
  for (const id of ["dt", "dv"]) {
    $(id).addEventListener("input", slide);
    $(id).addEventListener("change", say);
  }
  $("live").addEventListener("click", () => {
    plant.trial = null;
    plant.ago = 0;
    draw();
    $("toStops").focus();
  });
  $("ago").addEventListener("input", () => {
    plant.trial = null;
    plant.ago = Number($("ago").max) - Number($("ago").value);
    draw();
  });
  $("trial").disabled = !can("simulate");

  const names = { overheat: "Overheating", bearing_wear: "Worn bearing", energy_spike: "Overload", cooling_failure: "Cooling failure" };
  $("scenarios").replaceChildren(
    ...(await call("/api/scenarios")).map(({ name, shift }) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = names[name] || name;
      button.addEventListener("click", () => {
        tryShift(plant.selected, shift);
        say();
      });
      return button;
    }),
  );
}

// ---------- drawing ----------
const signed = (value, unit, digits) => `${value > 0 ? "+" : ""}${value.toFixed(digits)} ${unit}`;

function headline(views) {
  if (plant.ago) return `${plant.ago} h ago`;
  const known = plant.names.filter((name) => views[name]);
  const touching = known.filter((name) => views[name].used >= 1);
  if (touching.length > 1) return `${touching.length} rotors touch their casing`;
  if (touching.length) return `${touching[0]} touches its casing`;
  const estimated = known.filter((name) => views[name].hours != null).sort((a, b) => views[a].hours - views[b].hours);
  if (!estimated.length) return "Measuring, no estimate yet";
  return `${estimated[0]} has the least life left`;
}

export function draw() {
  const views = Object.fromEntries(plant.names.map((name) => [name, shown(name)]));
  $("headline").textContent = headline(views);
  for (const name of plant.names) {
    const view = views[name];
    const part = parts[name];
    part.view = view;
    part.button.setAttribute("aria-pressed", name === plant.selected);
    part.button.classList.toggle("touching", Boolean(view && view.used >= 1));
    part.button.classList.toggle("trying", Boolean(view?.trial));
    part.button.classList.toggle("unknown", !view);
    if (!view) {
      part.left.textContent = "no reading";
      part.now.textContent = "";
      continue;
    }
    part.left.textContent = view.hours == null ? "measuring" : `${duration(view.hours)} left`;
    part.now.textContent = `${view.temperature.toFixed(1)} °C, ${view.vibration.toFixed(1)} mm/s`;
    const colour = steel(view.temperature);
    part.rim.setAttribute("stroke", colour);
    part.spin.setAttribute("fill", colour);
    part.target = HEALTHY + (CASING - 3 - HEALTHY) * Math.min(1, view.used);
    if (view.trial) {
      const { trial } = plant;
      plant.trial = null; // where the real rotor is
      part.ghost.setAttribute("r", HEALTHY + (CASING - 3 - HEALTHY) * Math.min(1, shown(name).used));
      plant.trial = trial;
    }
  }
  bench(views[plant.selected]);
  trace();
}

function bench(view) {
  const name = plant.selected;
  const { trial } = plant;
  $("machine").textContent = plant.ago ? `${name}, ${plant.ago} h ago` : trial ? `${name}, what if` : name;
  $("live").hidden = !plant.ago && !trial;
  $("dt").value = trial?.shift.temperature ?? 0;
  $("dv").value = trial?.shift.vibration ?? 0;
  $("dtOut").textContent = signed(trial?.shift.temperature ?? 0, "°C", 1);
  $("dvOut").textContent = signed(trial?.shift.vibration ?? 0, "mm/s", 2);
  $("toStops").textContent = plant.stops[name] == null ? "Plan its stop" : `Stop in ${duration(plant.stops[name])}`;
  if (!view) {
    $("facts").textContent = "No reading yet.";
    $("advice").textContent = "";
    return;
  }
  const margin = plant.machines[name].margin_hours;
  $("facts").textContent =
    (view.hours == null
      ? "Not enough readings to estimate the life left."
      : `About ${Math.round(view.hours)} h left, give or take ${margin} h. Risk of failure within 72 h: ${percent(view.risk)}.`) +
    ` Pressure ${view.pressure.toFixed(1)} bar, power ${view.energy.toFixed(1)} kW.`;
  const state = trial ? trial.result : plant.live[name];
  $("advice").textContent = plant.ago ? "" : (state?.recommendations || []).join(" ");
}

function trace() {
  const rows = plant.trace[plant.selected] || [];
  const { healthy } = plant.machines[plant.selected];
  const { limits } = plant;
  const last = Math.max(rows.length - 1, 1);
  $("ago").max = last;
  $("ago").value = last - plant.ago;
  $("ago").setAttribute("aria-valuetext", plant.ago ? `${plant.ago} hours ago` : "now");
  $("pastTitle").textContent = `Last ${rows.length} hours`;
  // both signals on one scale: 0 is the healthy level, 1 the limit
  const y = (share) => 128 - Math.min(1.35, Math.max(-0.15, share)) * 85;
  const x = (i) => (i / last) * 600;
  const line = (index, signal) =>
    rows.map((row, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y((row[index] - healthy[signal]) / (limits[signal] - healthy[signal])).toFixed(1)}`).join("");
  $("trace").innerHTML = `
    <path class="limit" d="M0 ${y(1)}H600"/><path class="healthy" d="M0 ${y(0)}H600"/>
    <path class="t" d="${line(0, "temperature")}"/><path class="v" d="${line(1, "vibration")}"/>
    <path class="cursor" d="M${x(last - plant.ago)} 0V150"/>`;
}

// ---------- motion ----------
let frozen = matchMedia("(prefers-reduced-motion: reduce)").matches;
export const isFrozen = () => frozen;
export const freeze = (value) => { frozen = value; };

export function animate(time = 0) {
  if (!$("clearance").hidden) {
    for (const [index, part] of Object.values(parts).entries()) {
      if (part.target == null) continue;
      const step = frozen ? 1 : 0.18;
      if (Math.abs(part.target - part.radius) > 0.05 || !part.drawn) {
        part.radius += (part.target - part.radius) * step;
        part.drawn = true;
        part.rim.setAttribute("r", part.radius - 5);
        part.edge.setAttribute("r", part.radius);
        part.spin.innerHTML = (BLADES[part.button.dataset.name] || BLADES["Turbine-B"])(part.radius);
      }
      if (frozen) {
        part.shake.removeAttribute("transform");
        continue;
      }
      part.phase += 1.1 + index * 0.25;
      // the shaking stays inside the gap: only a real limit makes the rotor touch
      const reach = Math.min((part.view?.vibration ?? 0) * 0.9, CASING - 2 - part.radius);
      part.spin.setAttribute("transform", `rotate(${part.phase % 360})`);
      part.shake.setAttribute("transform", `translate(${Math.sin(time / 23 + index) * reach} ${Math.cos(time / 19 + index) * reach})`);
    }
  }
  requestAnimationFrame(animate);
}
