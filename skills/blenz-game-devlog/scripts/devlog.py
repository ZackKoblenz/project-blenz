#!/usr/bin/env python3
"""Keep a game's devlog: dated entries with screenshots and clips, built into one page.

Usage:
  python devlog.py new "TITLE" [--tags gameplay,art] [--media FILE ...] [--date YYYY-MM-DD] [--project DIR]
  python devlog.py build [--project DIR]
  python devlog.py --self-test

Entries live in DIR/devlog/entries/<date>-<slug>.md, media in DIR/devlog/media/<date>-<slug>/,
and `build` writes DIR/devlog/index.html. Standard library only.
"""

import argparse
import datetime as dt
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TAGS = ["gameplay", "art", "story", "level", "ui", "audio", "milestone", "pivot", "decision"]
VIDEO = {".mp4", ".webm", ".mov", ".m4v"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".svg"}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "entry"


def short_commit(root):
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                           capture_output=True, text=True, timeout=20)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------------------------------------------------------------- new

def new_entry(root, title, tags, media, date):
    log = root / "devlog"
    stem = "%s-%s" % (date, slugify(title))
    entry = log / "entries" / (stem + ".md")
    n = 2
    while entry.exists():
        entry = log / "entries" / ("%s-%d.md" % (stem, n))
        n += 1
    stem = entry.stem
    unknown = [t for t in tags if t not in TAGS]
    if unknown:
        print("note: unusual tag(s) %s; the usual ones are %s" % (", ".join(unknown), ", ".join(TAGS)))
    lines = ["---", "title: " + title, "date: " + date, "tags: " + ", ".join(tags),
             "commit: " + short_commit(root), "---",
             "What changed, why, and what it replaced.", ""]
    if media:
        folder = log / "media" / stem
        folder.mkdir(parents=True, exist_ok=True)
        for src in map(Path, media):
            if not src.is_file():
                sys.exit("no such media file: %s" % src)
            dest = folder / src.name
            k = 2
            while dest.exists():
                dest = folder / ("%s-%d%s" % (src.stem, k, src.suffix))
                k += 1
            shutil.copy2(src, dest)
            # Empty caption on purpose: build warns until a real one is written.
            lines.append("![](../media/%s/%s)" % (stem, dest.name))
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return entry


# ---------------------------------------------------------------- parse

def parse_entry(path):
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?(.*)\Z", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip()
        body = m.group(2)
    meta.setdefault("title", path.stem)
    meta.setdefault("date", path.stem[:10])
    meta["tags"] = [t.strip().lower() for t in meta.get("tags", "").split(",") if t.strip()]
    return meta, body


def inline(text):
    """Escape text, then apply code, bold, italic and links. Unsafe link targets stay plain text."""
    out, last = [], 0
    for m in re.finditer(r"`([^`]+)`", text):
        out.append(_inline(text[last:m.start()]))
        out.append("<code>%s</code>" % html.escape(m.group(1)))
        last = m.end()
    out.append(_inline(text[last:]))
    return "".join(out)


def _inline(text):
    s = html.escape(text, quote=True)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)

    def link(m):
        url = html.unescape(m.group(2))
        if not safe_url(url):
            return m.group(0)
        return '<a href="%s">%s</a>' % (html.escape(url, quote=True), m.group(1))
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)


def safe_url(url):
    scheme = re.match(r"([a-zA-Z][a-zA-Z0-9+.-]*):", url)
    return not scheme or scheme.group(1).lower() in ("http", "https", "mailto")


def render_body(body, log_dir, problems, counts):
    """A small Markdown subset: headings, paragraphs, lists, and media lines grouped into galleries."""
    blocks, para, items, figs = [], [], [], []

    def flush():
        if para:
            blocks.append("<p>%s</p>" % inline(" ".join(para)))
            para.clear()
        if items:
            blocks.append("<ul>%s</ul>" % "".join("<li>%s</li>" % inline(i) for i in items))
            items.clear()
        if figs:
            blocks.append('<div class="gallery n%d">%s</div>' % (min(len(figs), 3), "".join(figs)))
            figs.clear()

    for line in body.splitlines():
        s = line.strip()
        media = re.fullmatch(r"!\[([^\]]*)\]\(([^)\s]+)\)", s)
        if media:
            if para or items:
                f = list(figs)
                figs.clear()
                flush()
                figs.extend(f)
            figs.append(render_media(media.group(1).strip(), media.group(2), log_dir, problems, counts))
            continue
        if not s:
            flush()
            continue
        if figs:
            flush()
        h = re.match(r"(#{1,4})\s+(.*)", s)
        if h:
            flush()
            level = min(len(h.group(1)) + 2, 6)
            blocks.append("<h%d>%s</h%d>" % (level, inline(h.group(2)), level))
        elif re.match(r"[-*]\s+", s):
            if para:
                flush()
            items.append(re.sub(r"^[-*]\s+", "", s))
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "\n".join(blocks)


def render_media(caption, src, log_dir, problems, counts):
    if not safe_url(src) or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", src):
        local = None  # remote media is allowed but not checked
        url = src if safe_url(src) else "#"
    else:
        # Entries link media relative to entries/; the page sits one folder up.
        local = os.path.normpath(os.path.join("entries", src)).replace(os.sep, "/")
        url = local
        if local.startswith("..") or not (log_dir / local).is_file():
            problems.append("missing media file: %s" % src)
    if not caption:
        problems.append("no caption for %s" % src)
    ext = os.path.splitext(src.split("?")[0])[1].lower()
    u, c = html.escape(url, quote=True), html.escape(caption)
    if ext in VIDEO:
        counts["videos"] += 1
        tag = '<video src="%s" controls muted playsinline preload="metadata"></video>' % u
    else:
        counts["images"] += 1
        tag = '<a href="%s"><img src="%s" alt="%s" loading="lazy"></a>' % (u, u, c)
    return "<figure>%s%s</figure>" % (tag, "<figcaption>%s</figcaption>" % c if c else "")


def nice_date(iso):
    try:
        d = dt.date.fromisoformat(iso)
        return "%s %d, %d" % (MONTHS[d.month - 1], d.day, d.year)
    except ValueError:
        return iso


# ---------------------------------------------------------------- build

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name} devlog</title>
<style>
:root{{--bg:#12151d;--panel:#1a1f2b;--line:#2b3242;--ink:#e8e6df;--dim:#9aa0ad;--gold:#f2c55c;--teal:#6cc4b0}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}}
header{{max-width:860px;margin:0 auto;padding:48px 20px 12px}}
h1{{font-size:clamp(30px,6vw,46px);line-height:1.1;margin:0 0 8px;letter-spacing:-.01em}}
.sub{{color:var(--dim);margin:0 0 20px}}
.bar{{display:flex;flex-wrap:wrap;gap:8px;align-items:center}}
.bar button{{font:inherit;font-size:14px;color:var(--ink);background:var(--panel);border:1px solid var(--line);
  border-radius:999px;padding:5px 13px;cursor:pointer}}
.bar button[aria-pressed=true]{{background:var(--gold);color:#1a1405;border-color:var(--gold)}}
.bar .order{{margin-left:auto}}
main{{max-width:860px;margin:0 auto;padding:12px 20px 80px;position:relative}}
.entry{{position:relative;padding:0 0 44px 30px;border-left:2px solid var(--line)}}
.entry::before{{content:"";position:absolute;left:-8px;top:6px;width:14px;height:14px;border-radius:50%;
  background:var(--bg);border:3px solid var(--teal)}}
.entry.milestone::before,.entry.pivot::before{{border-color:var(--gold)}}
.meta{{color:var(--dim);font-size:14px;display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center}}
.tag{{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:1px 9px;color:var(--ink)}}
.entry h2{{margin:4px 0 10px;font-size:24px;line-height:1.25}}
.entry h3,.entry h4{{margin:18px 0 6px}}
.entry p,.entry ul{{margin:0 0 12px;max-width:68ch}}
code{{background:var(--panel);padding:1px 5px;border-radius:4px;font-size:.9em}}
a{{color:var(--teal)}}
.gallery{{display:grid;gap:10px;margin:6px 0 16px}}
.gallery.n2{{grid-template-columns:1fr 1fr}}.gallery.n3{{grid-template-columns:repeat(3,1fr)}}
figure{{margin:0;background:var(--panel);border:1px solid var(--line);border-radius:8px;overflow:hidden}}
figure img,figure video{{display:block;width:100%;height:auto;background:#000}}
figcaption{{font-size:14px;color:var(--dim);padding:7px 11px}}
.empty{{color:var(--dim)}}
@media (max-width:600px){{.gallery.n2,.gallery.n3{{grid-template-columns:1fr}}.entry{{padding-left:20px}}}}
</style>
</head>
<body>
<header>
<h1>{name}</h1>
<p class="sub">{summary}</p>
<div class="bar" role="toolbar" aria-label="Filter entries">{buttons}
<button class="order" id="order" aria-pressed="false">Newest first</button></div>
</header>
<main id="log">
{entries}
</main>
<script>
const log=document.getElementById("log"),btns=[...document.querySelectorAll("[data-tag]")];
btns.forEach(b=>b.onclick=()=>{{btns.forEach(x=>x.setAttribute("aria-pressed",x===b));
  const t=b.dataset.tag;log.querySelectorAll(".entry").forEach(e=>e.hidden=t!=="all"&&!e.classList.contains(t));}});
const order=document.getElementById("order");
order.onclick=()=>{{const on=order.getAttribute("aria-pressed")!=="true";order.setAttribute("aria-pressed",on);
  [...log.children].reverse().forEach(e=>log.appendChild(e));}};
</script>
</body>
</html>
"""


def build(root):
    log = root / "devlog"
    files = sorted((log / "entries").glob("*.md"))
    counts, problems, entries, used = {"images": 0, "videos": 0}, [], [], set()
    parsed = sorted(((parse_entry(f), f) for f in files), key=lambda x: (x[0][0]["date"], x[1].name))
    for (meta, body), f in parsed:
        mine = []
        before = dict(counts)
        content = render_body(body, log, mine, counts)
        if counts == before and "screenshot needed" not in body.lower():
            mine.append("no screenshot or clip (write 'screenshot needed' if none is possible)")
        if "What changed, why, and what it replaced." in body:
            mine.append("body is still the template line")
        problems += ["%s: %s" % (f.name, p) for p in mine]
        used.update(meta["tags"])
        tags = "".join('<span class="tag">%s</span>' % html.escape(t) for t in meta["tags"])
        commit = ' <span>commit <code>%s</code></span>' % html.escape(meta["commit"]) if meta.get("commit") else ""
        entries.append('<article class="entry %s" id="%s">\n<div class="meta"><time datetime="%s">%s</time>%s%s</div>\n'
                       '<h2>%s</h2>\n%s\n</article>' % (
                           " ".join(re.sub(r"[^a-z0-9-]", "", t) for t in meta["tags"]), html.escape(f.stem),
                           html.escape(meta["date"]), html.escape(nice_date(meta["date"])), commit, tags,
                           inline(meta["title"]), content))
    name = html.escape(root.resolve().name)
    if parsed:
        first, last = parsed[0][0][0]["date"], parsed[-1][0][0]["date"]
        summary = "Devlog: %d entries from %s to %s" % (len(parsed), nice_date(first), nice_date(last))
    else:
        summary = "Devlog: no entries yet"
    buttons = '<button data-tag="all" aria-pressed="true">All</button>' + "".join(
        '<button data-tag="%s" aria-pressed="false">%s</button>' % (html.escape(t), html.escape(t.capitalize()))
        for t in [t for t in TAGS if t in used] + sorted(used - set(TAGS)))
    log.mkdir(parents=True, exist_ok=True)
    (log / "index.html").write_text(PAGE.format(
        name=name, summary=summary, buttons=buttons,
        entries="\n".join(entries) or '<p class="empty">No entries yet. Add one with devlog.py new.</p>'),
        encoding="utf-8")
    return len(parsed), counts, problems


# ---------------------------------------------------------------- self-test

def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "My Game"
        root.mkdir()
        shot = Path(tmp) / "after.png"
        shot.write_bytes(b"\x89PNG\r\n\x1a\n")
        clip = Path(tmp) / "clip.mp4"
        clip.write_bytes(b"\0")
        e = new_entry(root, "Dash combat!", ["gameplay"], [shot, clip], "2026-12-19")
        assert e.name == "2026-12-19-dash-combat.md", e.name
        assert new_entry(root, "Dash combat!", [], [], "2026-12-19").name == "2026-12-19-dash-combat-2.md"
        n, counts, problems = build(root)
        assert n == 2 and counts == {"images": 1, "videos": 1}, (n, counts)
        assert any("template line" in p for p in problems) and any("no caption" in p for p in problems)
        assert any("no screenshot" in p for p in problems)

        e.write_text("---\ntitle: Dash <b>combat</b>\ndate: 2026-12-19\ntags: gameplay, pivot\ncommit: abc1234\n---\n"
                     "We **cut** the double jump. See [notes](javascript:alert(1)) and [site](https://x.dev).\n\n"
                     "![Before](../media/2026-12-19-dash-combat/after.png)\n"
                     "![After <script>](../media/2026-12-19-dash-combat/clip.mp4)\n\n"
                     "- one\n- two\n", encoding="utf-8")
        (root / "devlog/entries/2026-12-19-dash-combat-2.md").write_text(
            "---\ntitle: Kickoff\ndate: 2026-12-01\ntags: milestone\n---\nScreenshot needed.\n"
            "![Gone](../media/nope.png)\n", encoding="utf-8")
        n, counts, problems = build(root)
        page = (root / "devlog/index.html").read_text(encoding="utf-8")
        assert "<b>" not in page and "&lt;b&gt;" in page and "<script>]" not in page
        assert "javascript:" not in page.replace("[notes](javascript:alert(1))", "")
        assert 'href="javascript' not in page and 'href="https://x.dev"' in page
        assert "<strong>cut</strong>" in page and "<li>two</li>" in page
        assert 'src="media/2026-12-19-dash-combat/after.png"' in page and "<video" in page
        assert 'class="gallery n2"' in page
        assert page.index("Kickoff") < page.index("Dash &lt;b&gt;combat"), "oldest entry comes first"
        assert "Dec 19, 2026" in page and "Dec 1, 2026" in page
        assert problems == ["2026-12-19-dash-combat-2.md: missing media file: ../media/nope.png"], problems
        assert 'data-tag="milestone"' in page and 'data-tag="pivot"' in page
    print("self-test passed")
    return 0


# ---------------------------------------------------------------- CLI

def main():
    if "--self-test" in sys.argv[1:]:
        return self_test()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="start an entry")
    n.add_argument("title")
    n.add_argument("--tags", default="", help="comma list: " + ", ".join(TAGS))
    n.add_argument("--media", nargs="*", default=[], help="screenshots, images or clips to copy in")
    n.add_argument("--date", default=dt.date.today().isoformat())
    n.add_argument("--project", default=".")
    b = sub.add_parser("build", help="render devlog/index.html")
    b.add_argument("--project", default=".")
    args = ap.parse_args()
    root = Path(args.project).resolve()
    if args.cmd == "new":
        tags = [t.strip().lower() for t in args.tags.split(",") if t.strip()]
        print(new_entry(root, args.title, tags, args.media, args.date))
        return 0
    entries, counts, problems = build(root)
    print("Built %s: %d entries, %d images, %d videos" % (
        root / "devlog" / "index.html", entries, counts["images"], counts["videos"]))
    for p in problems:
        print("  warning: " + p)
    return 1 if any("missing media file" in p for p in problems) else 0


if __name__ == "__main__":
    sys.exit(main())
