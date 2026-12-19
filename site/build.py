#!/usr/bin/env python3
"""Builds EDX-HEALTH's website from wiki/ (the guide) and site/static.

    pip install markdown
    python3 site/build.py --out _site [--release release.json] [--url https://example/]

--release is the JSON GitHub gives for a release (gh api repos/OWNER/REPO/releases/latest); with it the home page
names the newest version. --url is where the site will live (for canonical links); a site/CNAME file is copied
through for a custom domain.
"""

import argparse
import html
import json
import re
import shutil
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
WIKI = ROOT / "wiki"
STATIC = ROOT / "site" / "static"
REPO = "Edx-X11/EDX-HEALTH"
RELEASES = f"https://github.com/{REPO}/releases"
DEFAULT_URL = "https://edx-x11.github.io/EDX-HEALTH/"

# the guide, in reading order: (wiki file, page name, title, group)
GUIDE = [
    ("Getting-Started", "getting-started.html", "Getting started", "Start"),
    ("Phone-App", "phone-app.html", "The phone app", "Start"),
    ("Android-App", "android.html", "The Android app", "Start"),
    ("Watches-and-Imports", "watches.html", "Watches and imports", "Start"),
    ("Sync-Between-Devices", "sync.html", "Sync between devices", "Start"),
    ("Cycle-Tracking", "cycle.html", "Cycle tracking", "Tracking"),
    ("Medications", "medications.html", "Medications", "Tracking"),
    ("EDX-Quill-Export", "quill-export.html", "EDX Quill export and backups", "Tracking"),
    ("Widgets", "widgets.html", "Widgets", "Tracking"),
    ("Command-Line", "command-line.html", "Command line", "Reference"),
    ("Hub-API", "hub-api.html", "Hub API", "Reference"),
    ("Journal-Format", "journal-format.html", "Journal format", "Reference"),
    ("Privacy-and-Security", "privacy.html", "Privacy and security", "Reference"),
    ("Troubleshooting", "troubleshooting.html", "Troubleshooting", "Reference"),
    ("Building-and-Contributing", "contributing.html", "Building and contributing", "Reference"),
]
WIKI_LINKS = {name: page for name, page, _title, _group in GUIDE}
WIKI_LINKS["Home"] = "docs.html"
FENCE = re.compile(r"^```([\w-]*)\n(.*?)^```[ \t]*$", re.S | re.M)


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def code_block(code: str, lang: str) -> str:
    label = f'<span class="code-lang">{esc(lang)}</span>' if lang and lang != "text" else ""
    return f'<div class="code">{label}<pre><code>{esc(code)}</code></pre></div>'


def wiki_link(target: str, label: str) -> str:
    page, _, anchor = target.strip().partition("#")
    href = WIKI_LINKS.get(page.replace(" ", "-"))
    if href is None:
        raise SystemExit(f"wiki link to a page that doesn't exist: [[{label}|{target}]]")
    return f"[{label}]({href}{'#' + anchor if anchor else ''})"


def render_markdown(text: str) -> str:
    blocks = {}

    def stash(m):
        key = f"CODEBLOCK{len(blocks)}X"
        blocks[key] = code_block(m.group(2).rstrip("\n"), m.group(1))
        return f"\n{key}\n"

    text = FENCE.sub(stash, text)
    # GitHub wiki links: [[Label|Page-Name]] and [[Page Name]]
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", lambda m: wiki_link(m.group(2), m.group(1)), text)
    text = re.sub(r"\[\[([^\]]+)\]\]", lambda m: wiki_link(m.group(1), m.group(1)), text)
    body = markdown.markdown(text, extensions=["tables", "sane_lists", "toc"], extension_configs={"toc": {"permalink": False}})
    for key, value in blocks.items():
        body = body.replace(f"<p>{key}</p>", value).replace(key, value)
    return body


def page(site_url: str, title: str, body: str, current: str, description: str) -> str:
    nav = [("index.html", "Home"), ("getting-started.html", "Get started"), ("phone-app.html", "Phone app"),
           ("android.html", "Android"), ("watches.html", "Watches"), ("docs.html", "Docs"), (f"https://github.com/{REPO}", "GitHub")]
    links = "".join(f'<a href="{href}"{" aria-current=\"page\"" if href == current else ""}>{label}</a>' for href, label in nav)
    full_title = "EDX-HEALTH: health tracking that stays on your devices" if current == "index.html" else f"{title} · EDX-HEALTH"
    canonical = site_url + ("" if current == "index.html" else current)
    host = site_url.split("//", 1)[-1].strip("/")
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="theme-color" content="#160c12" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#fbf4f5" media="(prefers-color-scheme: light)">
<script>try{{var t=localStorage.getItem('edx-theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="EDX-HEALTH">
<meta property="og:image" content="{site_url}img/window-summary.png">
<meta name="author" content="Maddie/Matta (E_DX)">
<link rel="icon" href="edx-logo.png">
<link rel="preload" href="fonts/SourceSans3.woff" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="edx-load.css">
<script src="edx-load.js"></script>
<link rel="stylesheet" href="health.css">
</head>
<body>
<div class="edx-load follow-scheme" aria-hidden="true"><img src="edx-logo.png" width="112" height="112" alt=""><p>EDX-HEALTH<span>{esc(host)}</span></p><b><i></i></b></div>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <a class="brand" href="index.html"><span class="brand-mark">♥</span> EDX-HEALTH</a>
  <nav aria-label="Site">{links}</nav>
  <button class="theme" type="button" aria-label="Switch between dark and light" title="Dark / light">◐</button>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <p>EDX-HEALTH is MIT licensed · made by <a href="https://maddie.etworks.xyz/">Maddie/Matta (E_DX)</a> for RBIndustries ·
  part of <a href="https://etworks.xyz/">etworks.xyz</a></p>
  <p><a href="https://github.com/{REPO}">Source</a> · <a href="{RELEASES}">Releases</a> ·
  <a href="https://github.com/{REPO}/wiki">Wiki</a> · <a href="https://github.com/{REPO}/issues">Report a problem</a></p>
  <p>A personal tracker, not a medical device. Nothing here is medical advice.</p>
</footer>
<script src="health.js"></script>
</body>
</html>
"""


FEATURES = [
    ("Yours, on your devices", "No account and no cloud. Your data is a folder of plain text files you can read, back up and sync however you like."),
    ("Journals that merge", "Each device appends to its own journal. Copy the files between devices in any order and every device shows the same day, with nothing counted twice."),
    ("A phone app that waits", "Taps are kept on the phone until the hub has them, so logging works when your computer is asleep or you're out."),
    ("An Android app, two ways", "Full keeps its own journal on the phone and needs nothing else. Lite is a companion to the hub on your computer."),
    ("Watches without their clouds", "Apple Health exports, Gadgetbridge databases, Bluetooth heart-rate sensors, CSV files and simple JSON webhooks."),
    ("Cycle tracking you can check", "Cycle day, average length and phase are worked out from the days you logged, by rules written down on one page."),
    ("Medications and supply", "A daily tick for each one, doses left, low-supply warnings and reminders when a time has passed."),
    ("Reports for EDX Quill", "Export the day as an EDX Quill document or a self-checking .rbicrate, then save it as Word or PDF."),
    ("Widgets", "Waybar, Rainmeter, Scriptable and KWGT, all reading one small JSON summary."),
]

PARTS = [
    ("Desktop app and commands", "A window in E_DX Rose and the <code>edx-health</code> command, written in <a href=\"https://script.etworks.xyz/\">RBIScript</a>.", "Needs Java 21 and RBIScript"),
    ("Hub", "The phone app and the addresses watches post to, on port 8420. One Python file, no dependencies.", "Needs Python 3"),
    ("Tools and widgets", "Bluetooth heart rate, Gadgetbridge import, an Android step counter, and widgets for four systems.", "Each page says what it needs"),
]


def home(rel) -> str:
    version = ""
    if rel and rel.get("tag_name"):
        version = (f'<p class="small">Newest release: <a href="{esc(rel.get("html_url", RELEASES))}">{esc(rel["tag_name"])}</a>'
                   f' · every download is checked against its SHA-256 before it is unpacked.</p>')
    features = "".join(f'<div class="card"><h3>{esc(t)}</h3><p>{esc(d)}</p></div>' for t, d in FEATURES)
    parts = "".join(f'<div class="card"><h3>{esc(t)}</h3><p>{d}</p><p class="small">{esc(n)}</p></div>' for t, d, n in PARTS)
    sh = "curl -fsSL https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.sh | sh"
    ps = "irm https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.ps1 | iex"
    first = "edx-health                  # the desktop window\nedx-health log steps 4200\nedx-health med add \"Vitamin D3\" \"2000 IU\" 09:00\nedx-health serve            # the phone app, on port 8420\nedx-health url              # the address to open on your phone"
    return f"""
<section class="hero">
  <div>
    <p class="eyebrow">Activity · vitals · cycle · medications</p>
    <h1>Health tracking that stays on your devices</h1>
    <p class="lede">EDX-HEALTH keeps your steps, heart rate, cycle and medications in plain files in your home folder.
    A desktop app, a phone app and your watch all write to them, and they merge without a server.</p>
    <div class="actions">
      <a class="btn" href="getting-started.html">Get started</a>
      <a class="btn ghost" href="{RELEASES}/latest">Download</a>
      <a class="btn ghost" href="docs.html">Read the docs</a>
    </div>
    {version}
  </div>
  <div class="hero-code"><img class="shot" src="img/window-summary.png" width="700" height="626" alt="The EDX-HEALTH desktop window: today's steps, move, exercise, stand and water against their goals, with heart rate, cycle phase and medications due below"></div>
</section>

<section aria-labelledby="install">
  <h2 id="install">Install</h2>
  <div class="install-grid">
    <div class="install"><h3>Linux, macOS and Android (Termux)</h3>{code_block(sh, "sh")}</div>
    <div class="install"><h3>Windows (PowerShell)</h3>{code_block(ps, "powershell")}</div>
  </div>
  {code_block(first, "sh")}
  <p class="small">The pictures on this page were made from made-up data.</p>
</section>

<section aria-labelledby="what">
  <h2 id="what">What it does</h2>
  <div class="cards">{features}</div>
</section>

<section aria-labelledby="phone">
  <h2 id="phone">On your phone</h2>
  <p class="lede">The hub serves a small web app you can add to your home screen. It follows your phone's dark or light mode.</p>
  <div class="phones">
    <figure><img src="img/phone-today-dark.png" width="390" height="844" loading="lazy" alt="The phone app's Today card with progress bars and quick-add buttons, in the dark E_DX Rose theme"><figcaption>Today</figcaption></figure>
    <figure><img src="img/phone-cycle-dark.png" width="390" height="844" loading="lazy" alt="The phone app's Cycle card: the phase estimate, flow buttons, and fields for symptoms, mood and day"><figcaption>Cycle</figcaption></figure>
    <figure><img src="img/phone-meds-dark.png" width="390" height="844" loading="lazy" alt="The phone app's medications list with a Take button, doses left and a low-supply warning"><figcaption>Medications</figcaption></figure>
    <figure><img src="img/phone-today-light.png" width="390" height="844" loading="lazy" alt="The Today card in the light Rose Dawn theme"><figcaption>Rose Dawn, in light mode</figcaption></figure>
  </div>
</section>

<section aria-labelledby="parts">
  <h2 id="parts">Three parts, one folder</h2>
  <div class="parts">{parts}</div>
  <p>With only Python you get the whole phone app. Add Java and RBIScript for the desktop window, the commands, imports and reports.</p>
</section>

<p class="notice">EDX-HEALTH is a personal tracker. It isn't a medical device, cycle phases are calendar estimates, and nothing it shows is medical advice.</p>
"""


def side_nav(current: str) -> str:
    out, group = [], None
    for _name, href, title, grp in GUIDE:
        if grp != group:
            out.append(f'<p class="side-group">{esc(grp)}</p>')
            group = grp
        out.append(f'<a href="{href}"{" aria-current=\"page\"" if href == current else ""}>{esc(title)}</a>')
    return "".join(out)


def first_paragraph(text: str) -> str:
    for block in text.split("\n\n"):
        line = " ".join(block.strip().split())
        if line and not line.startswith(("#", "|", "```", ">", "-", "*")):
            line = re.sub(r"\[\[([^\]|]+)(\|[^\]]+)?\]\]", r"\1", line)
            line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line).replace("`", "").replace("**", "")
            return line[:155].rsplit(" ", 1)[0] + "…" if len(line) > 155 else line
    return "EDX-HEALTH guide."


def guide_page(site_url: str, index: int) -> str:
    name, href, title, _group = GUIDE[index]
    text = (WIKI / f"{name}.md").read_text(encoding="utf-8")
    body = render_markdown(text)
    toc = "".join(f'<a href="#{m.group(1)}">{m.group(2)}</a>' for m in re.finditer(r'<h2 id="([^"]+)">(.*?)</h2>', body))
    pager = '<nav class="pager" aria-label="More pages">'
    pager += f'<a href="{GUIDE[index - 1][1]}"><span>Previous</span>{esc(GUIDE[index - 1][2])}</a>' if index > 0 else "<span></span>"
    pager += f'<a href="{GUIDE[index + 1][1]}"><span>Next</span>{esc(GUIDE[index + 1][2])}</a>' if index + 1 < len(GUIDE) else "<span></span>"
    pager += "</nav>"
    layout = f"""<div class="doc-layout">
<aside class="side"><nav aria-label="Guide">{side_nav(href)}</nav></aside>
<article class="doc">{body}{pager}
<p class="small"><a href="https://github.com/{REPO}/blob/main/wiki/{name}.md">Edit this page on GitHub</a></p></article>
<aside class="toc" aria-label="On this page">{'<p>On this page</p>' + toc if toc else ''}</aside>
</div>"""
    return page(site_url, title, layout, href, first_paragraph(text))


def docs_hub(site_url: str) -> str:
    cards, group = [], None
    for name, href, title, grp in GUIDE:
        if grp != group:
            if group is not None:
                cards.append("</div>")
            cards.append(f'<h2>{esc(grp)}</h2><div class="cards">')
            group = grp
        summary = first_paragraph((WIKI / f"{name}.md").read_text(encoding="utf-8"))
        cards.append(f'<a class="card" href="{href}"><h3>{esc(title)}</h3><p>{esc(summary)}</p></a>')
    cards.append("</div>")
    body = ('<section class="hero small-hero"><div><p class="eyebrow">Docs</p><h1>The EDX-HEALTH guide</h1>'
            '<p class="lede">Everything, from installing it to the file format. The same pages are on the '
            f'<a href="https://github.com/{REPO}/wiki">GitHub wiki</a>.</p></div></section>' + "".join(cards))
    return page(site_url, "Docs", body, "docs.html", "The EDX-HEALTH guide: install, phone app, watches, sync, tracking and reference.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", help="JSON for the newest release, from the GitHub API")
    ap.add_argument("--url", default=None, help=f"where the site lives (default: site/CNAME's domain, or {DEFAULT_URL})")
    ap.add_argument("--out", default="_site")
    args = ap.parse_args()

    cname = ROOT / "site" / "CNAME"
    site_url = args.url or (f"https://{cname.read_text(encoding='utf-8').strip()}/" if cname.is_file() else DEFAULT_URL)
    if not site_url.endswith("/"):
        site_url += "/"
    rel = None
    if args.release and Path(args.release).is_file():
        try:
            rel = json.loads(Path(args.release).read_text(encoding="utf-8"))
        except ValueError:
            rel = None

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(STATIC, out)
    if cname.is_file():
        shutil.copy(cname, out / "CNAME")
    (out / ".nojekyll").write_text("")

    pages = {"index.html": page(site_url, "EDX-HEALTH", home(rel), "index.html",
                                "EDX-HEALTH: activity, vitals, cycle and medication tracking that stays on your own devices. "
                                "A desktop app, a phone app and your watch, merged without a server."),
             "docs.html": docs_hub(site_url)}
    for i, (_name, href, _title, _group) in enumerate(GUIDE):
        pages[href] = guide_page(site_url, i)
    missing = sorted(set(p.stem for p in WIKI.glob("*.md")) - {g[0] for g in GUIDE} - {"Home", "_Sidebar"})
    if missing:
        raise SystemExit(f"wiki pages that aren't in the site's GUIDE list: {', '.join(missing)}")
    for name, text in pages.items():
        (out / name).write_text(text, encoding="utf-8")
    not_found = page(site_url, "Page not found", '<section class="hero small-hero"><div><h1>Page not found</h1>'
                     '<p class="lede">That page isn\'t here. Try the <a href="docs.html">docs</a> or the <a href="index.html">home page</a>.</p></div></section>',
                     "404.html", "Page not found.")
    (out / "404.html").write_text(not_found.replace('href="', f'href="{site_url}').replace(f'href="{site_url}http', 'href="http').replace(f'href="{site_url}#', 'href="#')
                                  .replace('src="', f'src="{site_url}').replace(f'src="{site_url}http', 'src="http'), encoding="utf-8")
    urls = [site_url] + [site_url + name for name in pages if name != "index.html"]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"  <url><loc>{esc(u)}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site_url}sitemap.xml\n", encoding="utf-8")
    print(f"Built {len(pages) + 1} pages in {out} for {site_url}")


if __name__ == "__main__":
    main()
