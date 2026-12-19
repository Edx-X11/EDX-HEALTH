// EDX-HEALTH widget for Scriptable (iOS, iPadOS and macOS): https://scriptable.app
// 1. In Scriptable, make a new script and paste this file in.
// 2. Set HUB to the address "edx-health url" prints on your computer (it includes the token).
//    The phone must be able to reach the hub: the same Wi-Fi, or Tailscale on both.
// 3. Add a Scriptable widget to the home screen (small or medium) and choose this script.
const HUB = "http://100.64.0.1:8420/?token=PASTE-YOUR-TOKEN";

const ROSE = { bg: new Color("#160c12"), panel: new Color("#331a26"), rose: new Color("#e7a3ad"),
  gold: new Color("#f0a359"), text: new Color("#f3c1c9"), dim: new Color("#b9a0a7"), green: new Color("#8fd6a5") };

function hubUrl(path) {
  const m = HUB.match(/^(https?:\/\/[^/?#]+)[^?#]*(?:\?(.*))?$/);
  return `${m[1]}${path}${m[2] ? "?" + m[2] : ""}`;
}

async function load() {
  const cache = FileManager.local();
  const file = cache.joinPath(cache.cacheDirectory(), "edx-health-widget.json");
  try {
    const req = new Request(hubUrl("/api/widget"));
    req.timeoutInterval = 8;
    const data = await req.loadJSON();
    if (typeof data.steps !== "number") throw new Error(data.error || "unexpected answer");
    cache.writeString(file, JSON.stringify(data));
    return { data, fresh: true };
  } catch (e) {
    // out of reach of the hub: show what it said last time
    if (cache.fileExists(file)) return { data: JSON.parse(cache.readString(file)), fresh: false };
    return { data: null, fresh: false };
  }
}

function bar(widget, pct, colour) {
  const width = 130, height = 6;
  const ctx = new DrawContext();
  ctx.size = new Size(width, height);
  ctx.opaque = false;
  ctx.respectScreenScale = true;
  const track = new Path();
  track.addRoundedRect(new Rect(0, 0, width, height), 3, 3);
  ctx.addPath(track); ctx.setFillColor(ROSE.panel); ctx.fillPath();
  const fill = new Path();
  fill.addRoundedRect(new Rect(0, 0, Math.max(height, width * Math.min(pct, 100) / 100), height), 3, 3);
  ctx.addPath(fill); ctx.setFillColor(colour); ctx.fillPath();
  widget.addImage(ctx.getImage());
}

function line(widget, text, size, colour, bold) {
  const t = widget.addText(text);
  t.font = bold ? Font.boldSystemFont(size) : Font.systemFont(size);
  t.textColor = colour;
  t.lineLimit = 1;
  t.minimumScaleFactor = 0.7;
  return t;
}

const { data, fresh } = await load();
const widget = new ListWidget();
widget.backgroundColor = ROSE.bg;
widget.setPadding(14, 14, 14, 14);
widget.url = HUB;
line(widget, "EDX-HEALTH" + (fresh ? "" : "  (offline)"), 11, ROSE.gold, true);
widget.addSpacer(6);
if (!data) {
  line(widget, "Can't reach the hub.", 12, ROSE.text, false);
  line(widget, "Check HUB in the script.", 10, ROSE.dim, false);
} else {
  line(widget, `${data.steps.toLocaleString()} steps`, 20, ROSE.text, true);
  widget.addSpacer(4);
  bar(widget, data.steps_pct, data.steps_pct >= 100 ? ROSE.green : ROSE.rose);
  widget.addSpacer(6);
  line(widget, `♥ ${data.bpm || "–"} bpm   💧 ${data.water_ml} ml`, 11, ROSE.text, false);
  if (data.cycle_day) line(widget, `Cycle day ${data.cycle_day} · ${data.cycle_phase}`, 10, ROSE.dim, false);
  if (data.meds_due_count) line(widget, `💊 ${data.meds_due.join(", ")}`, 10, ROSE.gold, false);
}
widget.refreshAfterDate = new Date(Date.now() + 15 * 60 * 1000);
Script.setWidget(widget);
if (config.runsInApp) await widget.presentSmall();
Script.complete();
