#!/usr/bin/env python3
"""Keep a game's devlog: dated entries with screenshots and clips, built into one page.

Usage:
  python devlog.py new "TITLE" [--tags gameplay,art] [--media FILE ...] [--date YYYY-MM-DD] [--project DIR]
  python devlog.py build [--project DIR]
  python devlog.py backfill [--project DIR] [--remote NAME] [--no-fetch] [--by day|week] [--since YYYY-MM-DD]
                            [--dry-run]
  python devlog.py --self-test

Entries live in DIR/devlog/entries/<date>-<slug>.md, media in DIR/devlog/media/<date>-<slug>/,
and `build` writes DIR/devlog/index.html. `backfill` drafts entries for the big days in the
commit history of the remote with the newest work (all remotes fetched first), with the images those commits added or changed, and
remembers where it stopped in DIR/devlog/.history. Standard library only.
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
.tag.draft{{border-color:var(--gold);color:var(--gold)}}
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
    page, n, counts, problems = render(root)
    log = root / "devlog"
    log.mkdir(parents=True, exist_ok=True)
    (log / "index.html").write_text(page, encoding="utf-8")
    return n, counts, problems


def render(root):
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
        draft = meta.get("draft", "").lower() in ("true", "yes", "1")
        if draft:
            mine.append("draft from git history; rewrite it and remove the draft line")
        problems += ["%s: %s" % (f.name, p) for p in mine]
        used.update(meta["tags"])
        tags = "".join('<span class="tag">%s</span>' % html.escape(t) for t in meta["tags"])
        commit = ' <span>commit <code>%s</code></span>' % html.escape(meta["commit"]) if meta.get("commit") else ""
        if draft:
            tags = '<span class="tag draft">draft</span>' + tags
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
    page = PAGE.format(name=name, summary=summary, buttons=buttons,
                       entries="\n".join(entries) or '<p class="empty">No entries yet. Add one with devlog.py new.</p>')
    return page, len(parsed), counts, problems


# ---------------------------------------------------------------- backfill from git history

MODEL = {".glb", ".gltf", ".fbx", ".obj", ".blend", ".vox", ".dae", ".3ds", ".usd", ".usdz"}
SOUND = {".wav", ".ogg", ".mp3", ".flac", ".aif", ".aiff", ".opus"}
SCENE = {".tscn", ".scn", ".unity", ".umap", ".prefab", ".tmx", ".ldtk", ".level"}
CODE = {".gd", ".cs", ".cpp", ".cc", ".c", ".h", ".hpp", ".rs", ".js", ".ts", ".lua", ".py", ".go",
        ".gdshader", ".shader", ".hlsl", ".glsl", ".java", ".kt", ".swift"}
STORY_EXT = {".md", ".txt", ".json", ".dialogue", ".ink", ".yarn", ".csv", ".tres", ".yaml", ".yml"}
STORY_PATH = re.compile(r"dialog|story|lore|canon|narrative|quest|script/|scripts?/dialog|barks", re.I)
UI_PATH = re.compile(r"(^|/|_|-)(ui|hud|menus?|icons?|fonts?|widgets?)(/|_|-|\.|$)", re.I)
LEVEL_PATH = re.compile(r"level|map|world|stage|arena|room|area|zone|dungeon", re.I)
SKIP_PATH = re.compile(r"^(devlog/|\.github/|\.godot/|\.vscode/|\.idea/)|(^|/)\.godot/|\.(import|uid|meta|lock)$"
                       r"|(^|/)(\.gitignore|\.gitattributes|package-lock\.json)$", re.I)
BIG = re.compile(r"\b(add(s|ed)?|new|implement(s|ed)?|introduc\w*|replac\w*|rework\w*|redesign\w*|overhaul\w*"
                 r"|first|prototype|milestone|release[sd]?|demo|playable|cut|scrap\w*|drop(s|ped)?|remov\w*)\b", re.I)
SMALL = re.compile(r"\b(fix\w*|typo|refactor\w*|clean\w*|format\w*|lint|bump|wip|tweak\w*|merge)\b", re.I)
# "cut" is left out: in commit messages it usually means "reduce" (cut draw calls), not a pivot.
PIVOT = re.compile(r"\b(scrap\w*|revert\w*|abandon\w*|pivot\w*)\b", re.I)
MEDIA_LIMIT = 4              # pictures pulled into one drafted entry
MEDIA_MAX_BYTES = 8 << 20    # skip blobs bigger than this


def category(path):
    p, ext = path.lower(), os.path.splitext(path.lower())[1]
    if SKIP_PATH.search(p):
        return None
    if ext in SOUND:
        return "audio"
    if ext in MODEL:
        return "art"
    if ext in IMAGE or ext in VIDEO:
        return "ui" if UI_PATH.search(p) else "art"
    if STORY_PATH.search(p) and ext in STORY_EXT:
        return "story"
    if ext in SCENE:
        return "level" if LEVEL_PATH.search(p) else "gameplay"
    if ext in CODE:
        return "ui" if UI_PATH.search(p) else "gameplay"
    return "other"


def git(root, *args, binary=False, timeout=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode:
        return None
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def default_branch(root, remote):
    head = (git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/%s/HEAD" % remote) or "").strip()
    for ref in [head] + ["%s/%s" % (remote, b) for b in ("main", "master", "trunk", "develop")]:
        if ref and git(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}"):
            return ref
    return None


def history_ref(root, fetch, notes, remote=None):
    """The main branch of the remote with the newest work (all remotes fetched first), or local HEAD.

    Projects often have several remotes, such as a GitLab where work happens and a stale GitHub
    mirror, so no remote name is assumed. `remote` picks one by name.
    """
    remotes = (git(root, "remote") or "").split()
    if remote and remote not in remotes:
        raise SystemExit("no remote named %s; this project has: %s" % (remote, ", ".join(remotes) or "none"))
    wanted = [remote] if remote else remotes
    if fetch:
        for r in wanted:
            if git(root, "fetch", "--quiet", "--tags", r, timeout=300) is None:
                notes.append("could not fetch %s; using its history already on this computer" % r)
    found = []
    for r in wanted:
        ref = default_branch(root, r)
        if ref:
            when = (git(root, "log", "-1", "--format=%ct", ref) or "0").strip()
            found.append((int(when or 0), ref))
        else:
            notes.append("%s has no main branch here" % r)
    if not found:
        if remotes:
            notes.append("using local HEAD")
        return "HEAD"
    found.sort(reverse=True)
    if len(found) > 1:
        notes.append("read %s, the remote branch with the newest commits (also found %s; use --remote to "
                     "pick another)" % (found[0][1], ", ".join(ref for _, ref in found[1:])))
    return found[0][1]


def read_history(root, rng):
    out = git(root, "log", "--reverse", "--no-merges", "-M", "--date=short",
              "--format=%x1e%H%x1f%h%x1f%ad%x1f%s", "--name-status", rng)
    commits = []
    for rec in (out or "").split("\x1e"):
        if not rec.strip():
            continue
        head, _, files = rec.partition("\n")
        sha, short, date, subject = (head.split("\x1f") + ["", "", "", ""])[:4]
        changes = []
        for line in files.splitlines():
            bits = line.split("\t")
            if len(bits) >= 2 and bits[0]:
                changes.append((bits[0][0], bits[-1]))  # renames keep the new path
        commits.append({"sha": sha, "short": short, "date": date, "subject": subject.strip(), "files": changes})
    return commits


def commit_tags(root):
    tags = {}
    out = git(root, "for-each-ref", "refs/tags", "--format=%(objectname) %(*objectname) %(refname:short)") or ""
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3:
            tags.setdefault(parts[1], []).append(parts[2])       # annotated: peeled commit
        elif len(parts) == 2:
            tags.setdefault(parts[0], []).append(parts[1])
    return tags


def group_key(date, by):
    if by == "week":
        d = dt.date.fromisoformat(date)
        return (d - dt.timedelta(days=d.weekday())).isoformat()
    return date


def dominant(commit):
    """The category most of a commit's files fall in, or None when it only touches other files."""
    counts = {}
    for _, path in commit["files"]:
        cat = category(path)
        if cat and cat != "other":
            counts[cat] = counts.get(cat, 0) + 1
    return max(TAGS, key=lambda t: counts.get(t, 0)) if counts else None


def plan_groups(commits, tags, by):
    """One candidate entry per theme per day (or week); quiet ones are skipped."""
    groups = {}
    for c in commits:
        c["tags"] = tags.get(c["sha"], [])
        theme = "milestone" if c["tags"] else dominant(c)
        if theme:
            groups.setdefault((group_key(c["date"], by), theme), []).append(c)
    plans, quiet = [], 0
    for (date, theme), cs in sorted(groups.items(), key=lambda kv: (kv[0][0], TAGS.index(kv[0][1]))):
        cats, added = {}, []
        for c in cs:
            for status, path in c["files"]:
                cat = category(path)
                if cat and cat != "other":
                    cats[cat] = cats.get(cat, 0) + 1
                    if status == "A" and cat in ("art", "audio", "level", "story"):
                        added.append(path)
        touched = sum(1 for c in cs for _, p in c["files"] if category(p) not in (None, "other"))
        tagged = [t for c in cs for t in c["tags"]]
        big = [c for c in cs if BIG.search(c["subject"])]
        all_small = all(SMALL.search(c["subject"]) for c in cs)
        if not (tagged or added or big or (touched >= 8 and not all_small)):
            quiet += 1
            continue
        best = next((c for c in cs if c["tags"]), None) or max(
            cs, key=lambda c: (bool(BIG.search(c["subject"])), sum(category(p) not in (None, "other") for _, p in c["files"])))
        others = sorted((t for t in cats if t != theme), key=lambda t: (-cats[t], TAGS.index(t)))
        labels = [theme] + ([] if theme == "milestone" else others[:2])
        if any(PIVOT.search(c["subject"]) for c in big):
            labels.append("pivot")
        title = re.sub(r"^\w+(\([^)]*\))?!?:\s*", "", best["subject"]) or "Changes"
        title = title[:1].upper() + title[1:]
        if tagged:
            title = "%s: %s" % (", ".join(tagged), title)
        plans.append({"date": date, "commits": cs, "tags": labels, "title": title, "added": added})
    return plans, quiet


def pick_media(group):
    """Image and video files the group added or changed: (path, before-rev or None, after-rev)."""
    first_touch, last_touch, status = {}, {}, {}
    for c in group["commits"]:
        for st, path in c["files"]:
            ext = os.path.splitext(path.lower())[1]
            if (ext in IMAGE or ext in VIDEO) and category(path) and st in "AMR":
                first_touch.setdefault(path, c["sha"])
                last_touch[path] = c["sha"]
                status.setdefault(path, st)
            elif st == "D":
                last_touch.pop(path, None)
    picks = sorted(last_touch, key=lambda p: (status[p] != "A", p))[:MEDIA_LIMIT]
    return [(p, None if status[p] == "A" else first_touch[p] + "^", last_touch[p]) for p in picks]


def extract(root, rev, path, dest):
    size = (git(root, "cat-file", "-s", "%s:%s" % (rev, path)) or "").strip()
    if not size.isdigit() or int(size) > MEDIA_MAX_BYTES:
        return False
    data = git(root, "show", "%s:%s" % (rev, path), binary=True)
    if data is None:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return True


def backfill(root, fetch=True, by="day", since=None, dry_run=False, remote=None):
    notes = []
    if git(root, "rev-parse", "--git-dir") is None:
        raise SystemExit("not a git repository: %s" % root)
    ref = history_ref(root, fetch, notes, remote)
    tip = (git(root, "rev-parse", ref + "^{commit}") or "").strip()
    if not tip:
        raise SystemExit("this repository has no commits yet")
    log = root / "devlog"
    mark = log / ".history"
    last = mark.read_text(encoding="utf-8").strip() if mark.is_file() else ""
    rng = ref
    # last..tip skips everything already read, even when the reading moves to another remote.
    if last and git(root, "cat-file", "-e", last + "^{commit}") is not None:
        rng = "%s..%s" % (last, tip)
    elif last:
        notes.append("the last drafted commit is not on this computer; reading all of %s" % ref)
    commits = [c for c in read_history(root, rng) if not since or c["date"] >= since]
    plans, quiet = plan_groups(commits, commit_tags(root), by)
    made, pictures = [], 0
    for g in plans:
        if dry_run:
            n_pics = sum(2 if before else 1 for _, before, _ in pick_media(g))
            pictures += n_pics
            made.append("%s  %-24s %2d pics  %s" % (g["date"], ",".join(g["tags"]), n_pics, g["title"]))
            continue
        stem = "%s-%s" % (g["date"], slugify(g["title"]))
        entry = log / "entries" / (stem + ".md")
        n = 2
        while entry.exists():
            entry = log / "entries" / ("%s-%d.md" % (stem, n))
            n += 1
        stem = entry.stem
        media_lines = []
        for path, before, after in pick_media(g):
            name = path.replace("/", "__")
            if before and extract(root, before, path, log / "media" / stem / ("before-" + name)):
                media_lines.append("![Before: %s](../media/%s/before-%s)" % (path, stem, name))
                pictures += 1
            if extract(root, after, path, log / "media" / stem / name):
                media_lines.append("![%s: %s](../media/%s/%s)" % ("After" if before else "Added", path, stem, name))
                pictures += 1
        cs = g["commits"]
        lines = ["---", "title: " + g["title"], "date: " + g["date"], "tags: " + ", ".join(g["tags"]),
                 "commit: " + cs[-1]["short"], "commits: %s..%s" % (cs[0]["short"], cs[-1]["short"]),
                 "source: git history", "draft: true", "---",
                 "Drafted from git history. Say what changed and why, then delete the `draft` line above.", ""]
        lines += ["- %s (`%s`)" % (c["subject"], c["short"]) for c in cs[:12]]
        if len(cs) > 12:
            lines.append("- and %d more commits" % (len(cs) - 12))
        new_assets = [p for p in g["added"] if os.path.splitext(p.lower())[1] in MODEL | SOUND | SCENE | STORY_EXT]
        if new_assets:
            lines += ["", "New files: " + ", ".join("`%s`" % p for p in new_assets[:8])]
        if media_lines:
            lines += [""] + media_lines
        else:
            lines += ["", "Screenshot needed: these commits changed no images."]
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text("\n".join(lines) + "\n", encoding="utf-8")
        made.append(str(entry))
    if not dry_run:
        log.mkdir(parents=True, exist_ok=True)
        mark.write_text(tip + "\n", encoding="utf-8")
    return {"ref": ref, "commits": len(commits), "entries": made, "quiet": quiet, "pictures": pictures,
            "notes": notes}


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
    if shutil.which("git"):
        backfill_test()
    else:
        print("git not found; skipped the backfill test")
    print("self-test passed")
    return 0


def backfill_test():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "game"
        root.mkdir()
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")

        def commit(date, msg, files, tag=None):
            for name, data in files.items():
                f = root / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(data)
            e = dict(env, GIT_AUTHOR_DATE=date + "T12:00:00", GIT_COMMITTER_DATE=date + "T12:00:00")
            for cmd in (["add", "-A"], ["commit", "-q", "-m", msg]) + ((["tag", tag],) if tag else ()):
                subprocess.run(["git", "-C", str(root), *cmd], check=True, env=e, capture_output=True)

        subprocess.run(["git", "init", "-q", str(root)], check=True)
        commit("2026-10-01", "Add player movement", {"src/player.gd": b"extends Node", "art/hero.png": b"v1"})
        commit("2026-10-02", "Fix typo in comment", {"src/player.gd": b"extends Node # x"})
        commit("2026-10-03", "Rework hero sprite", {"art/hero.png": b"v2", "art/big.png": b"x" * (MEDIA_MAX_BYTES + 1)})
        commit("2026-10-04", "Prepare demo", {"README.txt": b"demo"}, tag="v0.1")
        res = backfill(root, fetch=False)
        assert res["ref"] == "HEAD" and res["commits"] == 4 and res["quiet"] == 1, res
        names = [Path(e).name for e in res["entries"]]
        assert names == ["2026-10-01-add-player-movement.md", "2026-10-03-rework-hero-sprite.md",
                         "2026-10-04-v0-1-prepare-demo.md"], names
        media = root / "devlog/media/2026-10-03-rework-hero-sprite"
        assert (media / "before-art__hero.png").read_bytes() == b"v1"
        assert (media / "art__hero.png").read_bytes() == b"v2"
        assert not (media / "art__big.png").exists(), "oversized blobs are skipped"
        meta, body = parse_entry(Path(res["entries"][0]))
        assert meta["draft"] == "true" and meta["tags"] == ["gameplay", "art"], meta
        assert "![Added: art/hero.png](../media/2026-10-01-add-player-movement/art__hero.png)" in body
        meta, _ = parse_entry(Path(res["entries"][2]))
        assert "milestone" in meta["tags"] and meta["title"].startswith("v0.1: "), meta
        n, counts, problems = build(root)
        assert n == 3 and counts["images"] == 3 and sum("draft from git history" in p for p in problems) == 3
        assert backfill(root, fetch=False)["entries"] == [], "a second run only reads new commits"
        commit("2026-10-05", "Add new boss arena level", {"levels/boss_arena.tscn": b"[scene]"})
        again = backfill(root, fetch=False)
        assert again["commits"] == 1 and len(again["entries"]) == 1, again
        assert parse_entry(Path(again["entries"][0]))[0]["tags"] == ["level"]

        # Several remotes: a stale "origin" mirror and a "gitlab" with newer work. Read the newer one.
        g = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True, env=env)
        for name in ("origin", "gitlab"):
            g("init", "-q", "--bare", str(Path(tmp) / (name + ".git")))
            g("-C", str(root), "remote", "add", name, str(Path(tmp) / (name + ".git")))
        g("-C", str(root), "push", "-q", "origin", "HEAD~2:refs/heads/main")
        commit("2026-10-06", "Add snow shader to the yard", {"art/snow.png": b"snow"})
        g("-C", str(root), "push", "-q", "gitlab", "HEAD:refs/heads/main")
        clone = Path(tmp) / "clone"
        g("clone", "-q", "-o", "origin", str(Path(tmp) / "origin.git"), str(clone))
        g("-C", str(clone), "remote", "add", "gitlab", str(Path(tmp) / "gitlab.git"))
        res = backfill(clone, fetch=True)
        assert res["ref"] == "gitlab/main" and res["commits"] == 6, res
        assert any("snow-shader" in Path(e).name for e in res["entries"]), res["entries"]
        assert any("also found origin/main" in n for n in res["notes"]), res["notes"]
        assert backfill(clone, fetch=False, remote="origin")["commits"] == 0, "origin is behind what was read"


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
    h = sub.add_parser("backfill", help="draft entries from the git history")
    h.add_argument("--project", default=".")
    h.add_argument("--no-fetch", action="store_true", help="do not fetch from the remotes first")
    h.add_argument("--remote", help="read this remote (default: the one with the newest commits)")
    h.add_argument("--by", choices=["day", "week"], default="day", help="one entry per busy day or week")
    h.add_argument("--since", help="skip commits before this date (YYYY-MM-DD)")
    h.add_argument("--dry-run", action="store_true", help="list the entries without writing them")
    args = ap.parse_args()
    root = Path(args.project).resolve()
    if args.cmd == "backfill":
        res = backfill(root, fetch=not args.no_fetch, by=args.by, since=args.since, dry_run=args.dry_run,
                       remote=args.remote)
        for note in res["notes"]:
            print("note: " + note)
        print("%s %d entries from %d commits in %s (%d quiet %s%s skipped, %d pictures)" % (
            "Would draft" if args.dry_run else "Drafted", len(res["entries"]), res["commits"], res["ref"],
            res["quiet"], args.by, "" if res["quiet"] == 1 else "s", res["pictures"]))
        for e in res["entries"]:
            print("  " + e)
        if not args.dry_run and res["entries"]:
            n, counts, _ = build(root)
            print("Built %s: %d entries" % (root / "devlog" / "index.html", n))
        return 0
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
