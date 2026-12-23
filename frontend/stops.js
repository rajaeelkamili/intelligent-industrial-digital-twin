// The planning screen: each machine is a strip that tears at its estimated end of life.
import { call, can, duration, plant } from "./plant.js";

const $ = (id) => document.getElementById(id);
const TEAR = [0, 0.8, -0.4, 1, 0.2, -0.6, 0.7, -0.2, 0.9, -0.5, 0.4, 0]; // of the edge, in tear widths
const rows = {};
let range = 1; // hours across the strips
let holding = null; // machine whose stop is being dragged

const life = (name) => plant.live[name]?.prediction.remaining_useful_life_hours ?? null;
const safe = (name) => plant.live[name]?.prediction.rul_interval?.[0] ?? null;
const near = (a, b) => Math.abs(plant.stops[a] - plant.stops[b]) < plant.stopHours;

export function build() {
  $("strips").innerHTML = `<div class="days" aria-hidden="true"></div>`;
  for (const name of plant.names) {
    const row = document.createElement("div");
    row.className = "stripRow";
    row.innerHTML = `
      <div class="stripName"><b>${name}</b><span></span></div>
      <div class="track">
        <div class="strip"><i></i></div>
        <div class="stop" role="slider" tabindex="0" aria-label="Stop of ${name}" aria-valuemin="0"></div>
        <button type="button" class="plan">Plan</button>
      </div>
      <button type="button" class="cancel" aria-label="Cancel the stop of ${name}">Cancel</button>`;
    $("strips").append(row);
    const [strip, stop, plan, cancel, text, track] = [".strip", ".stop", ".plan", ".cancel", ".stripName span", ".track"].map((s) => row.querySelector(s));
    rows[name] = { strip, stop, plan, cancel, text };
    plan.addEventListener("click", async () => {
      await save(name, Math.max(0, Math.floor(safe(name) ?? 0)));
      stop.focus();
    });
    cancel.addEventListener("click", async () => {
      if (!(await send(`/api/stops/${name}`, "DELETE"))) return;
      describe(name);
      plan.focus();
    });
    stop.addEventListener("keydown", (event) => {
      const step = event.shiftKey ? 48 : 6;
      const to = { ArrowRight: plant.stops[name] + step, ArrowUp: plant.stops[name] + step, ArrowLeft: plant.stops[name] - step, ArrowDown: plant.stops[name] - step, Home: 0, End: range }[event.key];
      if (event.key === "Delete") cancel.click();
      if (to === undefined || !can("plan")) return;
      event.preventDefault();
      save(name, to);
    });
    stop.addEventListener("pointerdown", (event) => {
      if (!can("plan")) return;
      event.preventDefault();
      stop.focus();
      stop.setPointerCapture(event.pointerId);
      holding = name;
      const from = plant.stops[name];
      const move = (e) => {
        plant.stops[name] = within(from + ((e.clientX - event.clientX) / track.clientWidth) * range);
        draw();
        describe(name);
      };
      const end = () => {
        stop.removeEventListener("pointermove", move);
        stop.removeEventListener("pointerup", end);
        stop.removeEventListener("pointercancel", end);
        holding = null;
        save(name, plant.stops[name]);
      };
      stop.addEventListener("pointermove", move);
      stop.addEventListener("pointerup", end);
      stop.addEventListener("pointercancel", end);
    });
  }
  $("placeAll").addEventListener("click", async () => {
    if (await send("/api/stops/suggest", "POST")) {
      $("stopsSaid").textContent = Object.keys(plant.stops).length
        ? "Stops are as late as possible, one machine at a time, with two days of reserve where there is time."
        : "No life is estimated yet: it takes 30 readings.";
    }
  });
  $("placeAll").hidden = !can("plan");
}

export const isHolding = () => holding;
const within = (hours) => Math.round(Math.min(range, Math.max(0, hours)));

async function send(path, method, body) {
  try {
    plant.stops = (await call(path, method, body)).stops;
    draw();
    return true;
  } catch (error) {
    $("stopsSaid").textContent = error.message;
    return false;
  }
}

async function save(name, hours) {
  plant.stops[name] = within(hours);
  draw();
  if (await send(`/api/stops/${name}`, "PUT", { in_hours: plant.stops[name] })) describe(name);
}

function verdict(name) {
  const [stop, end, low] = [plant.stops[name], life(name), safe(name)];
  if (stop == null || end == null) return null;
  return stop > end ? "late" : stop > low ? "risky" : "safe";
}

function describe(name) {
  if (plant.stops[name] == null) {
    $("stopsSaid").textContent = `${name} has no planned stop.`;
    return;
  }
  const clash = plant.names.filter((other) => other !== name && plant.stops[other] != null && near(name, other));
  $("stopsSaid").textContent = [
    `${name} stops in ${duration(plant.stops[name])}.`,
    {
      safe: "That is before the earliest likely failure.",
      risky: "The failure may come first: this is inside the margin of error.",
      late: "The failure is expected before this stop.",
    }[verdict(name)] || "Its life is not estimated yet.",
    clash.length ? `The crew is already on ${clash.join(" and ")} at that time.` : "",
  ].join(" ");
}

function summary() {
  const planned = plant.names.filter((name) => plant.stops[name] != null);
  const count = (kind) => planned.filter((name) => verdict(name) === kind).length;
  if (!planned.length) return "No stop is planned";
  if (count("late")) return `${count("late")} ${count("late") > 1 ? "stops come" : "stop comes"} too late`;
  if (planned.some((a) => planned.some((b) => a < b && near(a, b)))) return "Two stops, one crew";
  if (count("risky")) return `${count("risky")} ${count("risky") > 1 ? "stops may come" : "stop may come"} too late`;
  const missing = plant.names.length - planned.length;
  return missing ? `${missing} ${missing > 1 ? "machines have" : "machine has"} no stop` : "Every stop comes in time";
}

export function draw() {
  if (!holding) {
    const longest = Math.max(240, ...plant.names.map((name) => Math.max(life(name) ?? 0, plant.stops[name] ?? 0)));
    const wanted = Math.ceil((longest * 1.06) / 240) * 240;
    if (wanted > range || wanted < range * 0.7) range = wanted; // steady scale while time passes
  }
  const at = (hours) => `${(hours / range) * 100}%`;
  const wide = document.querySelector(".days").clientWidth || 600;
  const every = [1, 2, 5, 10, 20, 30].find((days) => (days * 24 * wide) / range > 60) ?? 60;
  document.querySelector(".days").innerHTML = Array.from({ length: Math.floor((range * 0.94) / 24 / every) + 1 }, (_, i) =>
    `<span style="left:${at(i * every * 24)}">${i ? `${i * every} d` : "now"}</span>`).join("");
  $("stopsHeadline").textContent = summary();

  for (const name of plant.names) {
    const { strip, stop, plan, cancel, text } = rows[name];
    const [end, planned] = [life(name), plant.stops[name]];
    text.textContent = end == null ? "measuring" : `${duration(end)} left`;
    strip.hidden = end == null;
    if (end != null) {
      strip.style.width = `max(${at(end)}, 6px)`;
      const teeth = TEAR.map((d, i) => `calc(100% - ${(1 - d) * 9}px) ${(i / (TEAR.length - 1)) * 100}%`);
      strip.style.clipPath = `polygon(0 0, ${teeth.join(",")}, 0 100%)`;
      strip.firstElementChild.style.left = end ? `${(safe(name) / end) * 100}%` : "0";
    }
    const has = planned != null;
    stop.hidden = !has;
    cancel.style.visibility = has && can("plan") ? "visible" : "hidden";
    plan.hidden = has || !can("plan");
    if (!has) continue;
    stop.style.left = at(planned);
    stop.style.width = `max(${at(plant.stopHours)}, 14px)`;
    stop.className = `stop ${verdict(name) || ""}`;
    stop.setAttribute("aria-valuemax", range);
    stop.setAttribute("aria-valuenow", planned);
    stop.setAttribute("aria-valuetext", `in ${duration(planned)}${{ safe: ", in time", risky: ", may be too late", late: ", too late" }[verdict(name)] || ""}`);
    stop.setAttribute("aria-disabled", !can("plan"));
  }
}
