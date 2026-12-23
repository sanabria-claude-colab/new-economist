#!/usr/bin/env python3
"""Build The New Economist website from the edition data files.

Each edition is one JSON file in data/, named YYMMDD.json. This script checks
every edition, then writes editions/YYMMDD.html for each one and index.html
(latest edition plus the archive). It never touches data/.

Usage:  python3 scripts/build_site.py          (run from the repository root)
Exit code 1 means a quality check failed: nothing is written, fix the data.

Edition file format:
{
  "code": "261017",                      # YYMMDD, same as the file name
  "date": "2026-10-17",                  # ISO date of the edition
  "title": "Creative edition title",
  "window": "Covering Friday 16 Oct, 06:00 to Saturday 17 Oct, 06:00 (Copenhagen time)",
  "note": "",                            # optional: what went wrong, if anything
  "stories": [
    {
      "region": "European Union",        # one of REGIONS below
      "title": "...",
      "why": "Why it matters for the student (one or two sentences)",
      "body": "Paragraph one.\\n\\nParagraph two.",   # 500-2000 characters
                                          # a paragraph starting "## " is a subheading,
                                          # e.g. "## Different interpretations"
      "table": {                          # optional, figures only, built by us
        "caption": "...", "headers": ["", "..."], "rows": [["...", "..."]]
      },
      "links": [{"title": "Source: headline", "url": "https://..."}]
    }
  ]
}
"""
import datetime as dt
import hashlib
import html
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "editions"

SITE_NAME = "The New Economist"
REGIONS = ["European Union", "United States", "World", "Denmark", "Argentina"]
REGION_IDS = {r: r.lower().replace(" ", "-") for r in REGIONS}
BODY_MIN, BODY_MAX = 500, 2000

e = html.escape


# ---------- quality checks ----------

def check(ed, name):
    problems = []
    for key in ("code", "date", "title", "window", "stories"):
        if not ed.get(key):
            problems.append(f"{name}: missing '{key}'")
    if problems:
        return problems
    if ed["code"] != name.removesuffix(".json"):
        problems.append(f"{name}: code {ed['code']} does not match the file name")
    try:
        d = dt.date.fromisoformat(ed["date"])
        if d.strftime("%y%m%d") != ed["code"]:
            problems.append(f"{name}: date {ed['date']} does not match code {ed['code']}")
    except ValueError:
        problems.append(f"{name}: date '{ed['date']}' is not YYYY-MM-DD")
    if not 1 <= len(ed["stories"]) <= 15:
        problems.append(f"{name}: {len(ed['stories'])} stories (must be 1-15)")
    seen = set()
    for i, s in enumerate(ed["stories"], 1):
        where = f"{name} story {i}"
        for key in ("region", "title", "why", "body", "links"):
            if not s.get(key):
                problems.append(f"{where}: missing '{key}'")
        if s.get("region") and s["region"] not in REGIONS:
            problems.append(f"{where}: region '{s['region']}' is not one of {REGIONS}")
        t = s.get("title", "").strip().lower()
        if t in seen:
            problems.append(f"{where}: duplicate title")
        seen.add(t)
        n = len(s.get("body", ""))
        if not BODY_MIN <= n <= BODY_MAX:
            problems.append(f"{where}: body is {n} characters (must be {BODY_MIN}-{BODY_MAX})")
        for link in s.get("links", []):
            if not str(link.get("url", "")).startswith("https://"):
                problems.append(f"{where}: link '{link.get('url')}' must start with https://")
            if not link.get("title"):
                problems.append(f"{where}: a link has no title")
        tb = s.get("table")
        if tb:
            width = len(tb.get("headers", []))
            if not width or any(len(r) != width for r in tb.get("rows", [])):
                problems.append(f"{where}: table rows must match the number of headers")
    return problems


# ---------- page parts ----------

def css_version():
    """Short fingerprint of the stylesheet, so browsers fetch it again whenever it changes."""
    return hashlib.sha256((ROOT / "assets" / "style.css").read_bytes()).hexdigest()[:10]


# Runs before the page is drawn, so a reader who chose dark never sees a light flash.
THEME_HEAD = """<script>
try { if (localStorage.getItem("ne-theme") === "dark") document.documentElement.dataset.theme = "dark"; } catch (err) {}
</script>"""

THEME_BUTTON = """<button class="theme-toggle" type="button" aria-label="Switch between light and dark mode">
<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>
<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
<span class="label">Dark</span></button>"""

THEME_SCRIPT = """<script>
(function () {
  var root = document.documentElement, btn = document.querySelector(".theme-toggle");
  if (!btn) return;
  var label = btn.querySelector(".label");
  function show() { label.textContent = root.dataset.theme === "dark" ? "Light" : "Dark"; }
  show();
  btn.addEventListener("click", function () {
    var dark = root.dataset.theme !== "dark";
    if (dark) root.dataset.theme = "dark"; else delete root.dataset.theme;
    try { localStorage.setItem("ne-theme", dark ? "dark" : "light"); } catch (err) {}
    show();
  });
})();
</script>"""


def page(title, body, rel=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{e(title)}</title>
{THEME_HEAD}
<link rel="stylesheet" href="{rel}assets/style.css?v={css_version()}">
</head>
<body>
<header class="masthead">{THEME_BUTTON}
<a href="{rel}index.html"><span class="the">The</span> New Economist</a>
<p>Daily briefing on economics, business and finance</p></header>
<main>
{body}
</main>
<footer>
<p>A personal daily briefing. Every story is a summary written for this site; the facts and full reporting belong to the original sources linked under each story. Read them for the complete picture.</p>
</footer>
{THEME_SCRIPT}
</body>
</html>
"""


def long_date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d:%A}, {d.day} {d:%B %Y}"


def ordered(stories):
    return sorted(stories, key=lambda s: REGIONS.index(s["region"]))  # stable within a region


def counts(stories):
    out = []
    for r in REGIONS:
        n = sum(1 for s in stories if s["region"] == r)
        if n:
            out.append(f"{r} {n}")
    return ", ".join(out)


def table_html(tb):
    head = "".join(f"<th>{e(h)}</th>" for h in tb["headers"])
    rows = "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in r) + "</tr>" for r in tb["rows"])
    cap = f"<caption>{e(tb['caption'])}</caption>" if tb.get("caption") else ""
    return f'<div class="table-wrap"><table>{cap}<thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def edition_page(ed, prev_code, next_code):
    stories = ordered(ed["stories"])
    n = len(stories)

    toc, current = [], None
    for i, s in enumerate(stories, 1):
        if s["region"] != current:
            if current:
                toc.append("</ol>")
            current = s["region"]
            toc.append(f'<h3>{e(current)}</h3><ol start="{i}">')
        toc.append(f'<li><a href="#s{i}">{e(s["title"])}</a></li>')
    toc.append("</ol>")

    note = f'<p class="note"><strong>Note:</strong> {e(ed["note"])}</p>' if ed.get("note") else ""
    about = f"""<section class="about" aria-label="About this edition">
{note}
<p class="kicker">Edition {e(ed['code'])} · {e(long_date(ed['date']))}</p>
<h1>{e(ed['title'])}</h1>
<p class="window">{e(ed['window'])}</p>
<p>{n} {'story' if n == 1 else 'stories'}: {e(counts(stories))}.</p>
</section>
<nav class="toc" aria-label="Contents"><h2>Contents</h2>{''.join(toc)}</nav>"""

    parts, current = [], None
    for i, s in enumerate(stories, 1):
        if s["region"] != current:
            current = s["region"]
            parts.append(f'<h2 class="region" id="{REGION_IDS[current]}">{e(current)}</h2>')
        paras = "".join(
            f'<h4>{e(p.strip()[3:])}</h4>' if p.strip().startswith("## ") else f"<p>{e(p.strip())}</p>"
            for p in s["body"].split("\n\n") if p.strip())
        table = table_html(s["table"]) if s.get("table") else ""
        links = "".join(
            f'<li><a href="{e(l["url"])}" rel="noopener" target="_blank">{e(l["title"])}</a></li>' for l in s["links"])
        parts.append(f"""<article id="s{i}">
<h3>{e(s['title'])}</h3>
<p class="why"><span>Why it matters</span> {e(s['why'])}</p>
{paras}
{table}
<p class="sources-label">Sources</p><ul class="sources">{links}</ul>
<p class="top"><a href="#contents-top">Back to contents</a></p>
</article>""")

    nav = '<nav class="pager">'
    nav += f'<a href="{prev_code}.html">← Previous edition</a>' if prev_code else "<span></span>"
    nav += '<a href="../index.html">All editions</a>'
    nav += f'<a href="{next_code}.html">Next edition →</a>' if next_code else "<span></span>"
    nav += "</nav>"

    body = f'<div id="contents-top"></div>{about}\n{"".join(parts)}\n{nav}'
    return page(f"{SITE_NAME} {ed['code']}: {ed['title']}", body, rel="../")


def index_page(editions):
    latest = editions[-1]
    s = ordered(latest["stories"])
    heads = "".join(f'<li><span class="r">{e(x["region"])}</span> {e(x["title"])}</li>' for x in s[:5])
    rows = "".join(
        f'<li><a href="editions/{ed["code"]}.html"><span class="d">{e(long_date(ed["date"]))}</span>'
        f'<span class="t">{e(ed["title"])}</span></a></li>'
        for ed in reversed(editions))
    body = f"""<section class="latest">
<p class="kicker">Latest edition · {e(long_date(latest['date']))}</p>
<h1><a href="editions/{latest['code']}.html">{e(latest['title'])}</a></h1>
<ul class="heads">{heads}</ul>
<p><a class="button" href="editions/{latest['code']}.html">Read today's edition</a></p>
</section>
<section class="archive"><h2>All editions</h2><ul>{rows}</ul></section>"""
    return page(SITE_NAME, body)


# ---------- main ----------

def main():
    files = sorted(DATA.glob("*.json"))
    if not files:
        sys.exit("No edition files in data/")
    editions, problems = [], []
    for f in files:
        try:
            ed = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as err:
            problems.append(f"{f.name}: not valid JSON ({err})")
            continue
        problems += check(ed, f.name)
        editions.append(ed)
    if problems:
        print("Quality checks failed, nothing written:")
        print("\n".join(" - " + p for p in problems))
        sys.exit(1)

    editions.sort(key=lambda x: x["code"])
    OUT.mkdir(exist_ok=True)
    codes = [ed["code"] for ed in editions]
    for i, ed in enumerate(editions):
        prev_code = codes[i - 1] if i > 0 else None
        next_code = codes[i + 1] if i < len(codes) - 1 else None
        (OUT / f"{ed['code']}.html").write_text(edition_page(ed, prev_code, next_code), encoding="utf-8")
    (ROOT / "index.html").write_text(index_page(editions), encoding="utf-8")
    latest = editions[-1]
    print(f"Built {len(editions)} edition(s). Latest: {latest['code']} with "
          f"{len(latest['stories'])} stories ({counts(latest['stories'])}).")


if __name__ == "__main__":
    main()
