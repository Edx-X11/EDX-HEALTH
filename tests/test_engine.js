// Tests for the JavaScript journal engine (server/pwa/engine.js): node tests/test_engine.js
// The journal in tests/fixtures/sync is also replayed by the RBIScript app and the Python hub; all three must give
// exactly tests/fixtures/expected_state.json.
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const engine = require("../server/pwa/engine.js");

const FIXTURES = path.join(__dirname, "fixtures");
const TODAY = "2026-03-15";
const journals = fs.readdirSync(path.join(FIXTURES, "sync")).filter((n) => /^journal_.*\.jsonl$/.test(n)).sort()
  .map((n) => fs.readFileSync(path.join(FIXTURES, "sync", n), "utf8")).join("\n");
let passed = 0;
function test(name, fn) { fn(); passed += 1; console.log("ok  " + name); }

test("the fixture journals fold to the expected state", () => {
  const expected = JSON.parse(fs.readFileSync(path.join(FIXTURES, "expected_state.json"), "utf8"));
  assert.deepStrictEqual(engine.load(journals, TODAY), expected);
});

test("an event in two journals counts once, oldest first", () => {
  const events = engine.parseJournals(journals);
  assert.strictEqual(events.length, 53);
  assert.strictEqual(new Set(events.map((e) => e.id)).size, 53);
  for (let i = 1; i < events.length; i++) assert.ok(events[i - 1].t <= events[i].t);
});

test("readings outside a sensible range are refused", () => {
  assert.strictEqual(engine.problem("metric", "heart_rate", 72), null);
  for (const [kind, key, val] of [["metric", "heart_rate", 900], ["metric", "steps", -5], ["metric", "made_up", 1],
    ["cycle", "Torrential", 0], ["med_add", "  ", 30], ["setting", "id.shoe_size", 0], ["med_refill", "X", 0],
    ["nonsense", "x", 1], ["metric", "toString", 1], ["setting", "constructor", 1]]) {
    assert.notStrictEqual(engine.problem(kind, key, val), null, `${kind} ${key} ${val}`);
  }
});

test("days and dates", () => {
  assert.strictEqual(engine.dayNumber("1970-01-01"), 0);
  assert.strictEqual(engine.dayNumber("2024-02-29"), 19782);
  assert.ok(engine.isDay("2026-03-15"));
  assert.ok(!engine.isDay("2026-02-30"));
  assert.ok(!engine.isDay("15/03/2026"));
});

test("cycle maths", () => {
  const entries = [["2026-01-05", "Medium"], ["2026-01-06", "Heavy"], ["2026-01-09", "Light"], ["2026-01-20", "Spotting"],
    ["2026-02-02", "Light"], ["2026-03-03", "Medium"]].map(([day, flow]) => ({ day, flow }));
  const starts = engine.periodStarts(entries);
  assert.deepStrictEqual(starts, ["2026-01-05", "2026-02-02", "2026-03-03"]);
  assert.strictEqual(engine.averageLength(starts), 29);
  assert.strictEqual(engine.averageLength(["2026-01-05"], 30), 30);
  assert.deepStrictEqual([1, 5, 7, 9, 15, 16, 28, 29].map((d) => engine.phaseName(d, 28)),
    ["Menstrual", "Menstrual", "Follicular", "Ovulatory", "Ovulatory", "Luteal", "Luteal", "Late"]);
});

test("junk lines and odd keys are skipped without breaking anything", () => {
  const text = ['{"id":"a","t":1,"day":"2026-03-15","device":"d","kind":"metric","key":"__proto__","val":5}',
    '{"id":"b","t":2,"day":"2026-03-15","device":"d","kind":"setting","key":"constructor","val":5}',
    "[1,2,3]", "null", '{"id":"c","t":"soon","day":"2026-03-15","kind":"metric","key":"steps","val":1}',
    '{"id":"d","t":3,"day":"2026-03-15","device":"d","kind":"metric","key":"steps","val":40}'].join("\r\n");
  const state = engine.load(text, TODAY);
  assert.strictEqual(state.totals.steps, 40);
  assert.strictEqual(state.events, 3);
  assert.deepStrictEqual(Object.keys(state.goals).sort(), Object.keys(engine.GOALS).sort());
  assert.strictEqual(({}).polluted, undefined);
});

console.log(`${passed} passed`);
