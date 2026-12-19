// EDX-HEALTH journal engine in JavaScript: events in, state out. It follows wiki/Journal-Format.md exactly, like
// src/journal.rbis + src/cycle.rbis and server/edx_health_server.py; tests/test_engine.js holds it to the same
// fixture. The Android app (Full edition) uses it to work with no hub at all.
(function (root) {
  "use strict";

  const ADDITIVE = { steps: "steps", calories: "move_kcal", exercise: "exercise_min", stand: "stand_hrs",
    water: "water_ml", caffeine: "caffeine_mg", protein: "protein_g", food: "calories_in" };
  const SAMPLES = { heart_rate: [25, 250], spo2: [50, 100], weight: [1, 500], sleep: [0, 24], bp_sys: [40, 300],
    bp_dia: [20, 200], temp: [30, 45], mood: [1, 5], hrv: [1, 400] };
  const GOALS = { steps: 10000, move_kcal: 600, exercise_min: 30, stand_hrs: 12, water_ml: 2500, cycle_len: 28 };
  const FLOWS = ["None", "Spotting", "Light", "Medium", "Heavy"];
  const ID_FIELDS = ["name", "blood_type", "allergies", "conditions", "emergency_contact"];
  const MED_KINDS = ["med_add", "med_take", "med_refill", "med_remove"];
  const HR_HISTORY = 24;
  const BLEEDING = ["Light", "Medium", "Heavy"];
  const NEW_PERIOD_GAP = 7, MIN_CYCLE = 15, MAX_CYCLE = 60, CYCLES_AVERAGED = 6, PERIOD_DAYS = 5, LUTEAL_DAYS = 14;
  const has = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);

  function isDay(text) {
    if (typeof text !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
    const d = new Date(text + "T00:00:00Z");
    return !isNaN(d) && d.toISOString().slice(0, 10) === text;
  }
  const dayNumber = (day) => Math.round(Date.parse(day + "T00:00:00Z") / 86400000);
  const isNumber = (v) => typeof v === "number" && isFinite(v);
  const halfUp = (x) => Math.floor(x + 0.5);
  // the same whole number Python's int() and RBIScript's int() give: towards zero
  const trunc = (v) => Math.trunc(v);

  // What's wrong with an event before it's written, or null when it's fine.
  function problem(kind, key, val) {
    if (kind === "metric") {
      if (has(ADDITIVE, key)) return val > 0 && val <= 1000000 ? null : `${key} must be between 0 and 1,000,000`;
      if (has(SAMPLES, key)) {
        const [lo, hi] = SAMPLES[key];
        return lo <= val && val <= hi ? null : `${key} must be between ${lo} and ${hi}`;
      }
      return `unknown metric '${key}'`;
    }
    if (kind === "cycle") return FLOWS.includes(key) ? null : "flow must be one of " + FLOWS.join(", ");
    if (MED_KINDS.includes(kind)) {
      if (!String(key).trim()) return "a medication needs a name";
      if (kind === "med_refill" && val <= 0) return "a refill must add at least one dose";
      return null;
    }
    if (kind === "setting") {
      if (has(GOALS, key)) return val > 0 ? null : `${key} must be more than 0`;
      if (key.startsWith("id.") && ID_FIELDS.includes(key.slice(3))) return null;
      return `unknown setting '${key}'`;
    }
    return `unknown kind '${kind}'`;
  }

  // A parsed journal line as an event, or null for something that isn't one.
  function parseEvent(raw) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
    if (typeof raw.id !== "string" || typeof raw.kind !== "string" || !isDay(raw.day)) return null;
    const t = raw.t === undefined ? 0 : raw.t, val = raw.val === undefined ? 0 : raw.val;
    if (!isNumber(t) || !isNumber(val)) return null;
    const text = (v) => (v === undefined || v === null ? "" : String(v));
    return { id: raw.id, t, day: raw.day, device: text(raw.device), kind: raw.kind, key: text(raw.key), val,
      unit: text(raw.unit), note: text(raw.note) };
  }

  // Every event in the text of one or more journals: each id once, oldest first.
  function parseJournals(text) {
    const seen = new Set(), events = [];
    for (const line of String(text).split(/\r?\n/)) {
      if (!line.trim()) continue;
      let ev = null;
      try { ev = parseEvent(JSON.parse(line)); } catch (e) { ev = null; }
      if (!ev || seen.has(ev.id)) continue;
      seen.add(ev.id);
      events.push(ev);
    }
    return events.sort((a, b) => a.t - b.t || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  }

  function emptyState(today) {
    const totals = {};
    for (const name of Object.values(ADDITIVE)) totals[name] = 0;
    const id = {};
    for (const f of ID_FIELDS) id[f] = "";
    return { version: 1, today, totals, goals: Object.assign({}, GOALS), latest: {}, hr_history: [], medications: [],
      cycle: { entries: [], starts: [], cycle_len: 28, cycle_day: null, phase: "No period logged yet", next_period_in: null },
      medical_id: id, events: 0, devices: [] };
  }

  const findMed = (state, name) => state.medications.find((m) => m.name.toLowerCase() === name.toLowerCase()) || null;

  function applyEvent(state, ev) {
    const { kind, key, val } = ev;
    if (kind === "metric") {
      if (has(ADDITIVE, key)) {
        if (ev.day === state.today) state.totals[ADDITIVE[key]] += val;
      } else if (has(SAMPLES, key)) {
        state.latest[key] = { val, unit: ev.unit, day: ev.day, t: ev.t, device: ev.device };
        if (key === "heart_rate") state.hr_history = state.hr_history.concat(val).slice(-HR_HISTORY);
      }
    } else if (kind === "cycle") {
      if (FLOWS.includes(key)) {
        state.cycle.entries = state.cycle.entries.filter((e) => e.day !== ev.day);
        state.cycle.entries.push({ day: ev.day, flow: key, symptoms: ev.note, mood: ev.unit });
      }
    } else if (kind === "med_add") {
      const name = key.trim();
      if (!name) return;
      const med = findMed(state, name);
      if (!med) {
        state.medications.push({ name, dosage: ev.unit || "1 dose", schedule: ev.note || "Daily",
          stock: trunc(val) > 0 ? trunc(val) : 30, taken_today: false });
      } else {
        if (ev.unit) med.dosage = ev.unit;
        if (ev.note) med.schedule = ev.note;
        if (trunc(val) > 0) med.stock = trunc(val);
      }
    } else if (kind === "med_remove") {
      state.medications = state.medications.filter((m) => m.name.toLowerCase() !== key.trim().toLowerCase());
    } else if (kind === "med_take") {
      const med = findMed(state, key.trim());
      if (!med) return;
      if (val >= 0) {
        if (med.stock > 0) med.stock -= 1;
        if (ev.day === state.today) med.taken_today = true;
      } else {
        med.stock += 1;
        if (ev.day === state.today) med.taken_today = false;
      }
    } else if (kind === "med_refill") {
      const med = findMed(state, key.trim());
      if (med && trunc(val) > 0) med.stock += trunc(val);
    } else if (kind === "setting") {
      if (has(GOALS, key)) { if (val > 0) state.goals[key] = val; } else if (key.startsWith("id.") && ID_FIELDS.includes(key.slice(3))) state.medical_id[key.slice(3)] = ev.note;
    }
  }

  function fold(events, today) {
    const state = emptyState(today);
    const devices = new Set();
    for (const ev of events) {
      applyEvent(state, ev);
      if (ev.device) devices.add(ev.device);
    }
    state.events = events.length;
    state.devices = Array.from(devices).sort();          // by code unit, like the other two
    state.cycle.entries.sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0));
    return state;
  }

  function periodStarts(entries) {
    const starts = [];
    let last = null;
    for (const e of entries.slice().sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0))) {
      if (!BLEEDING.includes(e.flow)) continue;
      const n = dayNumber(e.day);
      if (last === null || n - last > NEW_PERIOD_GAP) starts.push(e.day);
      last = n;
    }
    return starts;
  }

  function averageLength(starts, fallback) {
    const gaps = [];
    for (let i = 1; i < starts.length; i++) {
      const gap = dayNumber(starts[i]) - dayNumber(starts[i - 1]);
      if (gap >= MIN_CYCLE && gap <= MAX_CYCLE) gaps.push(gap);
    }
    if (!gaps.length) return fallback === undefined ? 28 : fallback;
    const recent = gaps.slice(-CYCLES_AVERAGED);
    return halfUp(recent.reduce((a, b) => a + b, 0) / recent.length);
  }

  function phaseName(day, length) {
    const ovulation = length - LUTEAL_DAYS;
    if (day > length) return "Late";
    if (day <= PERIOD_DAYS) return "Menstrual";
    if (day < ovulation - 5) return "Follicular";
    if (day <= ovulation + 1) return "Ovulatory";
    return "Luteal";
  }

  function summarise(state) {
    const c = state.cycle;
    c.starts = periodStarts(c.entries);
    c.cycle_len = averageLength(c.starts, trunc(state.goals.cycle_len));
    c.cycle_day = null; c.next_period_in = null; c.phase = "No period logged yet";
    if (!c.starts.length) return state;
    const day = dayNumber(state.today) - dayNumber(c.starts[c.starts.length - 1]) + 1;
    if (day < 1) return state;
    if (day > MAX_CYCLE * 2) { c.phase = "No recent period logged"; return state; }
    c.cycle_day = day;
    c.phase = phaseName(day, c.cycle_len);
    c.next_period_in = c.cycle_len + 1 - day;
    return state;
  }

  function describeCycle(state) {
    const c = state.cycle;
    if (c.cycle_day === null) return c.phase;
    if (c.phase === "Late") return `Day ${c.cycle_day}: period expected ${-c.next_period_in} day(s) ago (cycle about ${c.cycle_len} days)`;
    return `${c.phase} phase, day ${c.cycle_day} of about ${c.cycle_len} (next period in about ${c.next_period_in} day(s))`;
  }

  // The whole state for `today` from the text of every journal.
  const load = (journalText, today) => summarise(fold(parseJournals(journalText), today));

  const api = { ADDITIVE, SAMPLES, GOALS, FLOWS, ID_FIELDS, isDay, dayNumber, problem, parseEvent, parseJournals, fold,
    periodStarts, averageLength, phaseName, summarise, describeCycle, load };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.EdxEngine = api;
})(typeof self !== "undefined" ? self : this);
