// EDX-HEALTH phone app. Every tap becomes an event with its own id, kept in this browser's storage until the hub
// has taken it, so nothing is lost when the hub can't be reached and nothing is counted twice when it can.
"use strict";

const QUEUE_KEY = "edx_hq";
const STATE_KEY = "edx_state";
const DEVICE_KEY = "edx_device";

const ADDITIVE = { steps: "steps", calories: "move_kcal", exercise: "exercise_min", stand: "stand_hrs",
  water: "water_ml", caffeine: "caffeine_mg", protein: "protein_g", food: "calories_in" };
const UNITS = { steps: "steps", calories: "kcal", exercise: "min", stand: "hr", water: "ml", caffeine: "mg", protein: "g",
  food: "kcal", heart_rate: "bpm", spo2: "%", weight: "kg", sleep: "hr", bp_sys: "mmHg", bp_dia: "mmHg", temp: "°C",
  mood: "/5", hrv: "ms" };
const READINGS = [["heart_rate", "Heart rate (bpm)"], ["weight", "Weight (kg)"], ["sleep", "Sleep (hours)"],
  ["bp_sys", "Blood pressure, top number"], ["bp_dia", "Blood pressure, bottom number"], ["spo2", "Blood oxygen (%)"],
  ["temp", "Temperature (°C)"], ["mood", "Mood (1 to 5)"], ["hrv", "Heart rate variability (ms)"],
  ["steps", "Steps to add"], ["calories", "Active kcal to add"], ["exercise", "Exercise minutes to add"],
  ["water", "Water to add (ml)"], ["caffeine", "Caffeine to add (mg)"], ["protein", "Protein to add (g)"],
  ["food", "Food to add (kcal)"]];
const RINGS = [["steps", "Steps", ""], ["move_kcal", "Move", " kcal"], ["exercise_min", "Exercise", " min"],
  ["stand_hrs", "Stand", " hr"], ["water_ml", "Water", " ml"]];
const VITALS = [["spo2", "Blood oxygen"], ["bp_sys", "Blood pressure"], ["weight", "Weight"], ["sleep", "Sleep"],
  ["temp", "Temperature"], ["mood", "Mood"], ["hrv", "HRV"]];
const ID_LABELS = { name: "Name", blood_type: "Blood type", allergies: "Allergies", conditions: "Conditions",
  emergency_contact: "Emergency contact" };
const FLOWS = ["None", "Spotting", "Light", "Medium", "Heavy"];

const $ = (id) => document.getElementById(id);

function el(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === "class") node.className = v;
    else if (k === "onclick") node.addEventListener("click", v);
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v);
  }
  for (const child of children) node.append(child);
  return node;
}

function store(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* storage full or off: carry on in memory */ }
}
function stored(key, fallback) {
  try { const v = JSON.parse(localStorage.getItem(key)); return v === null ? fallback : v; } catch (e) { return fallback; }
}

let queue = stored(QUEUE_KEY, []);
let state = stored(STATE_KEY, null);
let cycleText = "";
let online = true;
let device = stored(DEVICE_KEY, "") || "Phone";

function localDay(d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function say(text, isError) {
  const m = $("message");
  m.textContent = text;
  m.hidden = !text;
  m.classList.toggle("error", !!isError);
  if (text) { clearTimeout(say.timer); say.timer = setTimeout(() => { m.hidden = true; }, 6000); }
}

// ---- the queue ---------------------------------------------------------------------------------------------------------

let lastT = 0;
function send(kind, key, val = 0, unit = "", note = "", day = "") {
  const t = lastT = Math.max(Date.now(), lastT + 1);     // never the same twice, so taps keep their order
  const rand = Math.random().toString(36).slice(2, 8).padEnd(6, "0");
  const safeKey = String(key).replace(/[^A-Za-z0-9_-]/g, "_");
  queue.push({ id: `${t}_${device}_${safeKey}_${rand}`, t, day: day || localDay(), device, kind, key, val,
    unit: unit || UNITS[key] || "", note });
  store(QUEUE_KEY, queue);
  applyLocally(queue[queue.length - 1]);
  render();
  flush();
}

// Shows a tap straight away, before the hub has answered. The hub's answer replaces this guess.
function applyLocally(ev) {
  if (!state || ev.day !== state.today) return;
  if (ev.kind === "metric" && ADDITIVE[ev.key]) state.totals[ADDITIVE[ev.key]] += ev.val;
  else if (ev.kind === "metric") {
    state.latest[ev.key] = { val: ev.val, unit: ev.unit, day: ev.day, t: ev.t, device: ev.device };
    if (ev.key === "heart_rate") state.hr_history = state.hr_history.concat(ev.val).slice(-24);
  } else if (ev.kind === "med_take") {
    const med = state.medications.find((m) => m.name.toLowerCase() === ev.key.toLowerCase());
    if (med) { med.taken_today = ev.val >= 0; med.stock = Math.max(0, med.stock + (ev.val >= 0 ? -1 : 1)); }
  }
  store(STATE_KEY, state);
}

let flushing = false;
let flushAgain = false;
async function flush() {
  if (flushing) { flushAgain = true; return; }    // something was tapped mid-sync: go round once more afterwards
  flushing = true;
  flushAgain = false;
  const waiting = queue.length;
  let refused = false;
  try {
    if (queue.length) {
      const sending = queue.slice(0, 500);
      const res = await fetch("api/batch", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ events: sending }) });
      if (res.status === 401) { refused = true; say("This hub needs its token. Open the address from “edx-health url” again.", true); return; }
      if (!res.ok) throw new Error("hub said " + res.status);
      const answer = await res.json();
      const sent = new Set(sending.map((e) => e.id));
      queue = queue.filter((e) => !sent.has(e.id));
      store(QUEUE_KEY, queue);
      if (answer.refused && answer.refused.length) say("Not saved: " + answer.refused[0], true);
    }
    const res = await fetch("api/state");
    if (res.status === 401) { refused = true; say("This hub needs its token. Open the address from “edx-health url” again.", true); return; }
    if (!res.ok) throw new Error("hub said " + res.status);
    const data = await res.json();
    state = data.state;
    cycleText = data.cycle_text || "";
    store(STATE_KEY, state);
    for (const ev of queue) applyLocally(ev);
    online = true;
  } catch (e) {
    online = false;
  } finally {
    flushing = false;
    render();
    // go again for a tap made during this sync, or when more than one batch was waiting
    if (online && !refused && queue.length && (flushAgain || queue.length < waiting)) flush();
  }
}

// ---- drawing -----------------------------------------------------------------------------------------------------------

function fmt(n) { return Number(n).toLocaleString(undefined, { maximumFractionDigits: 1 }); }

function reading(key) {
  const r = state.latest[key];
  return r ? `${fmt(r.val)} ${r.unit}` : "–";
}

function quick(label, kind, key, val) {
  return el("button", { type: "button", onclick: () => send(kind, key, val) }, label);
}

function render() {
  const badge = $("badge");
  badge.className = "badge" + (online ? (queue.length ? " queued" : "") : " offline");
  badge.textContent = online ? (queue.length ? `Syncing ${queue.length}` : "Synced") : (queue.length ? `Offline · ${queue.length} queued` : "Offline");
  if (!state) return;

  $("today-date").textContent = state.today;
  $("rings").replaceChildren(...RINGS.map(([name, label, unit]) => {
    const now = state.totals[name], goal = state.goals[name];
    const bar = el("progress", { max: goal, value: Math.min(now, goal), "aria-label": label, class: now >= goal ? "done" : null });
    return el("div", {}, el("div", { class: "ring-label" }, el("span", {}, label), el("b", {}, `${fmt(now)} / ${fmt(goal)}${unit}`)), bar);
  }));
  const t = state.totals;
  $("nutrition").textContent = `Caffeine ${fmt(t.caffeine_mg)} mg · protein ${fmt(t.protein_g)} g · food ${fmt(t.calories_in)} kcal`;

  const hr = state.latest.heart_rate;
  $("bpm").textContent = hr ? `${fmt(hr.val)} bpm` : "No heart rate yet";
  $("bpm-source").textContent = hr ? `${hr.device}, ${hr.day}` : "";
  drawSpark(state.hr_history);
  $("vitals").replaceChildren(...VITALS.flatMap(([key, label]) => {
    let text = reading(key);
    if (key === "bp_sys" && state.latest.bp_sys && state.latest.bp_dia) text = `${fmt(state.latest.bp_sys.val)} / ${fmt(state.latest.bp_dia.val)} mmHg`;
    return [el("dt", {}, label), el("dd", {}, text)];
  }));

  const c = state.cycle;
  $("cycle-text").textContent = cycleText || c.phase;
  $("cycle-recent").replaceChildren(...c.entries.slice(-5).reverse().map((e) =>
    el("li", {}, `${e.day}  ${e.flow}${e.symptoms ? " · " + e.symptoms : ""}${e.mood ? " · " + e.mood : ""}`)));

  $("meds").replaceChildren(...state.medications.map(renderMed));
  if (!state.medications.length) $("meds").append(el("li", {}, "None added yet."));

  $("id-view").replaceChildren(...Object.entries(ID_LABELS).filter(([f]) => state.medical_id[f]).flatMap(([f, label]) =>
    [el("dt", {}, label), el("dd", {}, state.medical_id[f])]));
  if (!$("id-view").children.length) $("id-view").append(el("dd", {}, "Nothing saved yet."));
  $("devices").textContent = `${fmt(state.events)} events from: ${state.devices.join(", ") || "no devices yet"}`;

  // forms keep what's being typed: only fill the ones that aren't being used
  for (const input of document.querySelectorAll("[data-id]")) if (document.activeElement !== input && !input.dataset.dirty) input.value = state.medical_id[input.dataset.id] || "";
  for (const input of document.querySelectorAll("[data-goal]")) if (document.activeElement !== input && !input.dataset.dirty) input.value = state.goals[input.dataset.goal];
}

function renderMed(m) {
  const low = m.stock <= 3;
  const info = el("div", {}, el("span", { class: "name" }, m.name),
    el("span", { class: "sub" }, `${m.dosage} · ${m.schedule} · `, el("span", { class: low ? "low" : "" }, `${m.stock} left`)));
  const take = el("button", { type: "button", class: m.taken_today ? "taken" : "", "aria-pressed": String(m.taken_today),
    onclick: () => send("med_take", m.name, m.taken_today ? -1 : 1) }, m.taken_today ? "✓ Taken" : "Take");
  const tools = el("div", { class: "tools" },
    el("button", { type: "button", class: "quiet small", onclick: () => send("med_refill", m.name, 30) }, "Refill +30"),
    el("button", { type: "button", class: "quiet small", onclick: () => { if (confirm(`Remove ${m.name}?`)) send("med_remove", m.name); } }, "Remove"));
  return el("li", {}, info, take, tools);
}

function drawSpark(values) {
  const svg = $("spark");
  svg.replaceChildren();
  if (!values || values.length < 2) return;
  const lo = Math.min(...values) - 5, hi = Math.max(...values) + 5;
  const points = values.map((v, i) => `${(i * 300 / (values.length - 1)).toFixed(1)},${(55 - (v - lo) / (hi - lo) * 50).toFixed(1)}`).join(" ");
  const line = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
  line.setAttribute("points", points);
  svg.append(line);
}

// ---- forms ---------------------------------------------------------------------------------------------------------------

function setUp() {
  $("quick-activity").append(quick("+1,000 steps", "metric", "steps", 1000), quick("+250 ml water", "metric", "water", 250),
    quick("+15 min exercise", "metric", "exercise", 15), quick("+1 hr stood", "metric", "stand", 1));
  $("quick-nutrition").append(quick("+80 mg caffeine", "metric", "caffeine", 80), quick("+25 g protein", "metric", "protein", 25),
    quick("+400 kcal meal", "metric", "food", 400));
  $("reading-key").append(...READINGS.map(([key, label]) => el("option", { value: key }, label)));
  $("cycle-day").value = localDay();
  $("cycle-day").max = localDay();
  $("flow-buttons").append(...FLOWS.map((flow) => el("button", { type: "button", onclick: () => {
    send("cycle", flow, 0, $("cycle-mood").value, $("cycle-symptoms").value.trim(), $("cycle-day").value || localDay());
    $("cycle-symptoms").value = "";
    say(`Logged ${flow.toLowerCase()} for ${$("cycle-day").value || "today"}.`);
  } }, flow)));
  $("device-name").value = device;
  $("badge").addEventListener("click", flush);

  $("reading-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const val = Number($("reading-value").value);
    if (!Number.isFinite(val)) return;
    send("metric", $("reading-key").value, val);
    $("reading-value").value = "";
  });
  $("cycle-form").addEventListener("submit", (e) => e.preventDefault());
  $("med-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const name = $("med-name").value.trim();
    if (!name) return;
    send("med_add", name, Number($("med-stock").value) || 30, $("med-dose").value.trim(), $("med-time").value);
    e.target.reset();
    say(`Added ${name}.`);
  });
  $("id-form").addEventListener("submit", (e) => {
    e.preventDefault();
    for (const input of e.target.querySelectorAll("[data-id]")) {
      if (input.value.trim() !== (state ? state.medical_id[input.dataset.id] : "")) send("setting", "id." + input.dataset.id, 0, "", input.value.trim());
      delete input.dataset.dirty;
    }
    say("Medical ID saved.");
  });
  $("goal-form").addEventListener("submit", (e) => {
    e.preventDefault();
    for (const input of e.target.querySelectorAll("[data-goal]")) {
      const val = Number(input.value);
      if (val > 0 && (!state || val !== state.goals[input.dataset.goal])) send("setting", input.dataset.goal, val);
      delete input.dataset.dirty;
    }
    say("Goals saved.");
  });
  $("device-form").addEventListener("submit", (e) => {
    e.preventDefault();
    device = $("device-name").value.replace(/[^A-Za-z0-9_-]/g, "_") || "Phone";
    $("device-name").value = device;
    store(DEVICE_KEY, device);
    say(`This device now logs as ${device}.`);
  });
  for (const input of document.querySelectorAll("[data-id], [data-goal]")) input.addEventListener("input", () => { input.dataset.dirty = "1"; });

  window.addEventListener("online", flush);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) flush(); });
  setInterval(() => { if (!document.hidden) flush(); }, 15000);
  if ("serviceWorker" in navigator && window.isSecureContext) navigator.serviceWorker.register("sw.js").catch(() => {});
  render();
  flush();
}

setUp();
