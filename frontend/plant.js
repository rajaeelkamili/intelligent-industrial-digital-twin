// The state of the plant in the browser, and every exchange with the server.

export const plant = {
  names: [],
  machines: {}, // healthy levels and model margins
  limits: { temperature: 78, vibration: 4 },
  live: {}, // latest state sent by the server
  trace: {}, // recent rows: temperature, vibration, pressure, energy, hours left, risk
  stops: {},
  stopHours: 24,
  drift: null,
  role: null,
  selected: null,
  ago: 0, // hours back in time, 0 = now
  trial: null, // { name, shift, result }: a what-if on one machine
};

export async function call(path, method = "GET", body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body && JSON.stringify(body),
  });
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    throw Object.assign(new Error(typeof detail === "string" ? detail : "The server refused this."), {
      status: response.status,
    });
  }
  return response.json();
}

export async function load() {
  const [security, machines, trace, stops] = await Promise.all(
    ["/api/security/status", "/api/machines", "/api/trace", "/api/stops"].map((path) => call(path)),
  );
  plant.role = security.role;
  plant.limits = machines.limits;
  plant.machines = machines.machines;
  plant.names = Object.keys(machines.machines);
  plant.trace = trace;
  plant.stops = stops.stops;
  plant.stopHours = stops.stop_hours;
  plant.selected ??= plant.names[0];
}

export function receive(message) {
  if (message.drift) plant.drift = message.drift;
  if (message.stops) plant.stops = message.stops;
  if (plant.ago && message.type === "tick") plant.ago += 1; // stay on the same moment
  for (const [name, state] of Object.entries(message.data)) {
    plant.live[name] = state;
    if (!state || message.type !== "tick") continue;
    const { reading, prediction } = state;
    const rows = plant.trace[name];
    rows.push([
      reading.temperature, reading.vibration, reading.pressure, reading.energy,
      prediction.remaining_useful_life_hours, prediction.failure_probability,
    ]);
    // the server forgets the past of a machine after a repair, and so do we
    rows.splice(0, rows.length - state.recent_hours);
  }
  plant.ago = Math.min(plant.ago, Math.max((plant.trace[plant.selected]?.length ?? 1) - 1, 0));
}

// What the screen shows for a machine: now, in the past, or under a what-if.
export function shown(name) {
  const rows = plant.trace[name] || [];
  const row = rows[rows.length - 1 - plant.ago];
  if (!row) return null;
  let [temperature, vibration, pressure, energy, hours, risk] = row;
  const trial = plant.trial?.name === name ? plant.trial : null;
  if (trial) {
    temperature += trial.shift.temperature;
    vibration += trial.shift.vibration;
    pressure += trial.shift.pressure;
    energy += trial.shift.energy;
    hours = trial.result?.prediction.remaining_useful_life_hours ?? hours;
    risk = trial.result?.prediction.failure_probability ?? risk;
  }
  const { healthy } = plant.machines[name];
  const { limits } = plant;
  // share of the way from the healthy level to the limit, for the signal closest to it
  const used = Math.max(
    0,
    (temperature - healthy.temperature) / (limits.temperature - healthy.temperature),
    (vibration - healthy.vibration) / (limits.vibration - healthy.vibration),
  );
  return { temperature, vibration, pressure, energy, hours, risk, used, trial: Boolean(trial) };
}

export const can = (action) =>
  ({ simulate: ["engineer", "admin"], plan: ["engineer", "admin"], reset: ["admin"] })[action].includes(plant.role);

export const percent = (value) => (value > 0.99 ? "over 99 %" : value < 0.01 ? "under 1 %" : `${Math.round(value * 100)} %`);

export function duration(hours) {
  if (hours < 48) return `${Math.round(hours)} h`;
  const days = Math.round(hours / 24);
  return `${days} days`;
}
