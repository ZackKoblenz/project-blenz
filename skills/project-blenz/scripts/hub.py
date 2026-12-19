#!/usr/bin/env python3
"""Project Blenz: one local website for every project agents work on.

It lists projects opened or pitched by any local agent and projects from Claude Code history.
Review worktree sizes, commits ahead of or behind upstream, docs and assets. The pitch board
returns each decision and its feedback to the agent that submitted the options.

Usage (Python 3.8+, standard library only; git on PATH):
  python hub.py pitch PITCH.json [--project DIR] [--no-open] [--no-wait]  submit options and print the decision by default
  python hub.py wait PITCH_ID                                 wait again for a pitch already sent
  python hub.py open [--project DIR] [--no-open]              register a project and print its URL
  python hub.py serve                                         run the hub (pitch/open start it for you)
  python hub.py password                                      set the password for other devices
  python hub.py lan on|off                                    let other devices on your network sign in
  python hub.py tailscale on|off                              let devices on your tailnet sign in

Hub address: $BLENZ_HUB_URL, else "url" in ~/.blenz/config.json, else http://127.0.0.1:7777.
State (pitches, decisions, size cache, log) lives in ~/.blenz/hub/ ($BLENZ_HOME moves ~/.blenz).
With "lan": true in ~/.blenz/config.json the hub also answers on this computer's network addresses.
"tailscale": true does the same through `tailscale serve`, so only devices on your tailnet reach it.
Other devices must sign in with the password; this computer never has to.

PITCH.json (file paths are relative to the pitch file; "id" is optional):
  {"id": "door-latch", "title": "Workshop door sound", "question": "Which latch?",
   "options": [
     {"id": "old", "label": "Current rattle", "file": "audio/door_old.ogg", "current": true},
     {"id": "new", "label": "Short latch 0.4 s", "file": "audio/door_new.ogg", "note": "-22 dBFS"},
     {"id": "line", "label": "Bark B", "text": "Feed the reindeer."}]}
"""
import argparse
import getpass
import hashlib
import hmac
import html
import http.cookies
import json
import mimetypes
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import activity
import skill_manager
import worktree_health

HUB_SCRIPTS = {
    "activity.js", "skill_manager.js", "worktree_health.js", "compare.js",
    "annotations.js", "history.js", "notifications.js", "ui_review.js", "insights.js",
}

HOME = Path(os.environ.get("BLENZ_HOME") or Path.home() / ".blenz")
STATE = HOME / "hub"
DEFAULT_URL = "http://127.0.0.1:7777"
PAGE = Path(__file__).with_name("hub.html")
ABOUT = Path(__file__).with_name("landing.html")
DEVLOG_TOOL = Path(__file__).resolve().parents[2] / "blenz-game-devlog" / "scripts" / "devlog.py"
AUTH = STATE / "auth.json"  # password hash, file-key secret, signed-in sessions
SESSION_DAYS = 30
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

KINDS = {
    "audio": ".ogg .opus .wav .mp3 .flac .m4a .aac",
    "video": ".mp4 .webm .mov .mkv .ogv",
    "image": ".png .jpg .jpeg .gif .webp .svg .bmp .tga .exr .hdr .psd .kra",
    "model": ".glb .gltf .fbx .obj .blend .dae .stl .vox .usd .usda .usdz",
    "text": ".txt .csv .tsv .json .yaml .yml .po .xml",
    "doc": ".md .markdown .html .htm",
}
EXT_KIND = {e: k for k, exts in KINDS.items() for e in exts.split()}
for ext, kind in {".ogg": "audio/ogg", ".opus": "audio/ogg", ".wav": "audio/wav", ".flac": "audio/flac",
                  ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".webm": "video/webm", ".webp": "image/webp",
                  ".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".md": "text/plain",
                  ".markdown": "text/plain", ".csv": "text/plain", ".tsv": "text/plain", ".po": "text/plain",
                  ".yaml": "text/plain", ".yml": "text/plain"}.items():
    mimetypes.add_type(kind, ext)


def kind_of(name):
    return EXT_KIND.get(os.path.splitext(name)[1].lower())


def hub_url():
    url = os.environ.get("BLENZ_HUB_URL")
    if not url:
        try:
            url = json.loads((HOME / "config.json").read_text(encoding="utf-8"))["url"]
        except (OSError, ValueError, KeyError):
            url = DEFAULT_URL
    return url.rstrip("/")


def config():
    return read_json(HOME / "config.json", {})


def lan_names():
    """Host names and IPv4 addresses other devices can use to reach this computer."""
    host = socket.gethostname()
    names = {host.lower(), host.lower() + ".local"}
    try:
        names.update(info[4][0] for info in socket.getaddrinfo(host, None, socket.AF_INET))
    except OSError:
        pass
    return names - {"127.0.0.1"}


def tailnet_names():
    """This computer's MagicDNS names and Tailscale IPv4 address, or nothing without Tailscale."""
    try:
        out = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True,
                             timeout=10, creationflags=NO_WINDOW).stdout
        me = json.loads(out)["Self"]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return set()
    full = me.get("DNSName", "").rstrip(".").lower()
    return {n for n in (full, full.split(".")[0]) if n} | {ip for ip in me.get("TailscaleIPs", []) if "." in ip}


def tailscale(*args):
    r = subprocess.run(["tailscale", *args], capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
    if r.returncode:
        sys.exit("tailscale %s failed: %s" % (" ".join(args), (r.stderr or r.stdout).strip()))


def norm(p):
    return os.path.normcase(os.path.normpath(p))


def short_id(text, n=10):
    return hashlib.sha1(norm(text).encode()).hexdigest()[:n]


def safe_id(text):
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", str(text)).strip("-")[:60]


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        if default is None:
            raise
        return default


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, encoding="utf-8",
                           errors="replace", env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
                           creationflags=NO_WINDOW, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def disk_usage(root):
    total, stack = 0, [root]
    while stack:
        try:
            entries = list(os.scandir(stack.pop()))
        except OSError:
            continue
        for e in entries:
            try:
                if e.is_dir(follow_symlinks=False):
                    if not (hasattr(e, "is_junction") and e.is_junction()):
                        stack.append(e.path)
                else:
                    total += e.stat(follow_symlinks=False).st_size
            except OSError:
                pass
    return total


# ---------------------------------------------------------------- hub state

class Hub:
    def __init__(self):
        self.lock = threading.Lock()
        self.devlog_lock = threading.Lock()
        self.pool = ThreadPoolExecutor(8)
        self.repo_of = {}  # normalized cwd -> git common dir (or None)
        self.projects, self.scanned = {}, 0
        self.cache = {}  # key -> (time, value)
        self.sizes = read_json(STATE / "sizes.json", {})
        self.size_queue, self.size_event = set(), threading.Event()
        threading.Thread(target=self.size_worker, daemon=True).start()

    def cached(self, key, ttl, make):
        hit = self.cache.get(key)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        value = make()
        self.cache[key] = (time.time(), value)
        return value

    # -- projects

    def session_cwds(self):
        """Yield (cwd, last active) for every folder a Claude Code session ran in."""
        base = Path.home() / ".claude" / "projects"
        if not base.is_dir():
            return
        for d in base.iterdir():
            logs = list(d.glob("*.jsonl")) if d.is_dir() else []
            if not logs:
                continue
            newest = max(logs, key=lambda p: p.stat().st_mtime)
            with newest.open(encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh):
                    if i > 50:
                        break
                    try:
                        cwd = json.loads(line).get("cwd")
                    except (ValueError, AttributeError):
                        continue
                    if cwd:
                        yield cwd, newest.stat().st_mtime
                        break

    def common_dir(self, cwd):
        if not cwd or not os.path.isdir(cwd):
            return None
        out = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
        return os.path.normpath(out.strip()) if out else None

    def add_path(self, path):
        paths = read_json(STATE / "projects.json", [])
        if norm(path) not in map(norm, paths):
            write_json(STATE / "projects.json", paths + [path])
            self.scanned = 0

    def scan(self):
        with self.lock:
            if time.time() - self.scanned < 60:
                return self.projects
            found = {}
            for cwd, active in self.session_cwds():
                found[cwd] = max(found.get(cwd, 0), active)
            for p in read_json(STATE / "projects.json", []):
                found.setdefault(p, 0)
            new = [c for c in found if norm(c) not in self.repo_of]
            for c, common in zip(new, self.pool.map(self.common_dir, new)):
                self.repo_of[norm(c)] = common
            projects = {}
            for cwd, active in found.items():
                common = self.repo_of.get(norm(cwd))
                if common:
                    pid = short_id(common)
                    p = projects.setdefault(pid, {"id": pid, "common": common, "active": 0})
                    p["active"] = max(p["active"], active)
            for p in projects.values():
                old = self.projects.get(p["id"])
                p["root"] = old["root"] if old else self.main_root(p["common"])
                p["name"] = os.path.basename(p["root"])
            self.projects, self.scanned = projects, time.time()
            return projects

    def main_root(self, common):
        if os.path.basename(common).lower() == ".git":
            return os.path.dirname(common)
        out = git(common, "worktree", "list", "--porcelain") or ""
        m = re.match(r"worktree (.+)", out)
        return os.path.normpath(m.group(1)) if m else common

    def project(self, pid):
        p = self.scan().get(pid)
        if not p:
            raise LookupError("unknown project")
        return p

    # -- worktrees, sizes, files

    def worktrees(self, pid):
        root = self.project(pid)["root"]

        def make():
            wts = []
            for block in (git(root, "worktree", "list", "--porcelain") or "").strip().split("\n\n"):
                info = dict(line.split(" ", 1) if " " in line else (line, "") for line in block.splitlines())
                path = info.get("worktree")
                if not path or not os.path.isdir(path):
                    continue
                branch = info.get("branch", "")
                branch = branch[11:] if branch.startswith("refs/heads/") else "detached " + info.get("HEAD", "")[:7]
                wts.append({"id": short_id(path, 8), "path": os.path.normpath(path), "branch": branch,
                            "main": not wts})

            def sync(w):
                up = git(w["path"], "rev-parse", "--abbrev-ref", "@{u}")
                counts = up and git(w["path"], "rev-list", "--left-right", "--count", "HEAD...@{u}")
                if counts:
                    ahead, behind = counts.split()
                    w.update(upstream=up.strip(), ahead=int(ahead), behind=int(behind))
                else:
                    w.update(upstream=None, ahead=None, behind=None)
            list(self.pool.map(sync, wts))
            return wts

        wts = self.cached(("wt", pid), 20, make)
        for w in wts:
            w["size"] = self.size_of(w["path"])
        return wts

    def worktree(self, pid, wtid):
        w = next((w for w in self.worktrees(pid) if w["id"] == wtid), None)
        if not w:
            raise LookupError("unknown worktree")
        return w

    def size_of(self, path):
        with self.lock:
            hit = self.sizes.get(norm(path))
            if not hit or time.time() - hit[1] > 3600:
                self.size_queue.add(path)
                self.size_event.set()
        return hit[0] if hit else None

    def size_worker(self):
        while True:
            self.size_event.wait()
            with self.lock:
                if not self.size_queue:
                    self.size_event.clear()
                    continue
                path = self.size_queue.pop()
            total = disk_usage(path)
            with self.lock:
                self.sizes[norm(path)] = [total, time.time()]
                write_json(STATE / "sizes.json", self.sizes)

    def files(self, pid, wtid):
        return self.path_files(self.worktree(pid, wtid)["path"])

    def path_files(self, path):
        def make():
            items = []
            for rel in set((git(path, "ls-files", "-z", "-co", "--exclude-standard") or "").split("\0")):
                kind = rel and kind_of(rel)
                if kind:
                    try:
                        st = os.stat(os.path.join(path, rel))
                    except OSError:
                        continue
                    items.append({"path": rel, "kind": kind, "size": st.st_size, "mtime": st.st_mtime})
            return sorted(items, key=lambda f: f["path"].lower())
        return self.cached(("files", norm(path)), 15, make)

    def all_docs(self, pid):
        """The newest copy of every doc across all of a project's worktrees."""
        wts = self.worktrees(pid)  # pool tasks below must not call worktrees(): it uses the pool too
        newest = {}
        for w, files in zip(wts, self.pool.map(lambda w: self.path_files(w["path"]), wts)):
            for f in files:
                if f["kind"] != "doc":
                    continue
                hit = newest.get(f["path"])
                copies = hit["copies"] + 1 if hit else 1
                if not hit or f["mtime"] > hit["mtime"]:
                    hit = dict(f, wt=w["id"], branch=w["branch"])
                hit["copies"] = copies
                newest[f["path"]] = hit
        return sorted(newest.values(), key=lambda f: f["path"].lower())

    # -- devlog (built by the optional blenz-game-devlog skill, when it is installed beside this one)

    def devlog_status(self, pid, wtid):
        log = Path(self.worktree(pid, wtid)["path"]) / "devlog"
        entries = sorted((log / "entries").glob("*.md"))
        page = log / "index.html"
        built = page.stat().st_mtime if page.is_file() else 0
        drafts = 0
        for f in entries:
            try:
                head = f.read_text(encoding="utf-8", errors="replace")[:1500]
            except OSError:
                continue
            drafts += bool(re.search(r"^draft:\s*(true|yes|1)\s*$", head, re.M | re.I))
        return {"entries": len(entries), "drafts": drafts, "built": built, "tool": DEVLOG_TOOL.is_file(),
                "stale": bool(entries) and any(f.stat().st_mtime > built for f in entries),
                "history": (log / ".history").is_file()}

    def run_devlog(self, pid, wtid, *args):
        path = self.worktree(pid, wtid)["path"]
        if not DEVLOG_TOOL.is_file():
            raise LookupError("install the blenz-game-devlog skill to build a devlog")
        if not self.devlog_lock.acquire(blocking=False):
            raise ValueError("the devlog is already being updated; try again in a moment")
        try:
            r = subprocess.run([sys.executable, str(DEVLOG_TOOL), *args, "--project", path],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=900,
                               creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise ValueError("the devlog script took longer than 15 minutes")
        finally:
            self.devlog_lock.release()
        self.cache.pop(("files", norm(path)), None)
        self.cache.pop(("docs", pid), None)
        out = (r.stdout + r.stderr).strip()
        if r.returncode and args[0] != "build":  # build exits 1 for missing media but still writes the page
            raise ValueError(out.splitlines()[-1] if out else "the devlog script failed")
        return {"output": out[-4000:], "status": self.devlog_status(pid, wtid)}

    def raw_path(self, pid, wtid, rel):
        root = Path(self.worktree(pid, wtid)["path"]).resolve()
        f = (root / rel).resolve()
        if root not in f.parents or not f.is_file():
            raise LookupError("no such file")
        return f

    # -- pitches

    def pitches(self, pid=None):
        out = []
        for f in (STATE / "pitches").glob("*.json"):
            p = read_json(f)
            if pid and p.get("project_id") != pid:
                continue
            p["decision"] = read_json(STATE / "decisions" / f.name, {}) or None
            masked = p.get("blind") and not p["decision"]
            if masked:
                for field in ("project_name", "worktree", "agent", "task", "branch"):
                    p.pop(field, None)
            for i, o in enumerate(p["options"], 1):
                file = o.pop("file", None)
                if masked:
                    # Only expose display data. A filename or a custom field can identify the author.
                    public = {"id": o["id"], "kind": o["kind"], "label": "Option %d" % i}
                    if file:
                        public["name"] = "option-%d%s" % (i, Path(file).suffix)
                    if "text" in o:
                        public["text"] = o["text"]
                    for k in ("metrics", "insights", "warnings"):
                        if k in o:
                            public[k] = o[k]
                    p["options"][i - 1] = public
                elif file:
                    o["name"] = os.path.basename(file)
            out.append(p)
        return sorted(out, key=lambda p: p["created"], reverse=True)

    def add_pitch(self, body):
        if not isinstance(body, dict) or not body.get("title") or not body.get("options"):
            raise ValueError("pitch needs a title and at least one option")
        mode = body.get("mode", "single")
        if mode not in ("single", "multiple", "rank"):
            raise ValueError("mode must be single, multiple or rank")
        blind = body.get("blind", False)
        if not isinstance(blind, bool):
            raise ValueError("blind must be a boolean")
        options, seen = [], set()
        for i, o in enumerate(body["options"]):
            o = dict(o)
            o["id"] = safe_id(o.get("id") or "option-%d" % (i + 1)) or "option-%d" % (i + 1)
            if o["id"] in seen:
                raise ValueError("duplicate option id: " + o["id"])
            seen.add(o["id"])
            o["label"] = str(o.get("label") or o["id"])
            if o.get("file"):
                if not os.path.isabs(o["file"]) or not os.path.isfile(o["file"]):
                    raise ValueError("option %s: file not found: %s" % (o["id"], o["file"]))
                o["kind"] = kind_of(o["file"]) or "other"
            elif o.get("text"):
                o["kind"] = "text"
            else:
                raise ValueError("option %s needs a file or text" % o["id"])
            options.append(o)
        if blind:
            secrets.SystemRandom().shuffle(options)
            for o in options:
                o["original_id"], o["id"] = o["id"], secrets.token_hex(12)
        project_path = body.get("project_path")
        common = self.common_dir(project_path)
        pitch = {"title": str(body["title"]), "question": str(body.get("question") or ""),
                 "options": options, "created": datetime.now().isoformat(timespec="seconds"),
                 "project_id": short_id(common) if common else None,
                 "project_name": os.path.basename(self.main_root(common)) if common else None,
                 "worktree": project_path, "mode": mode, "blind": blind}
        for key, limit in (("agent", 100), ("task", 300), ("branch", 250)):
            if key in body:
                if not isinstance(body[key], str) or len(body[key]) > limit:
                    raise ValueError("%s must be text up to %d characters" % (key, limit))
                pitch[key] = body[key].strip()
        if isinstance(body.get("ui_review"), bool):
            pitch["ui_review"] = body["ui_review"]
        if isinstance(body.get("metrics"), dict):
            pitch["metrics"] = body["metrics"]
        parent_id = body.get("parent_id")
        if parent_id is not None:
            if not parent_id or parent_id != safe_id(parent_id):
                raise ValueError("invalid parent pitch id")
            parent = read_json(STATE / "pitches" / (parent_id + ".json"), {})
            if parent.get("id") != parent_id:
                raise ValueError("unknown parent pitch")
            if parent.get("project_id") != pitch["project_id"] or (
                    not common and norm(parent.get("worktree") or "") != norm(project_path or "")):
                raise ValueError("parent pitch belongs to a different project")
            pitch["parent_id"] = parent_id
        base = safe_id(body.get("id") or body["title"]).rstrip("-") or "pitch"
        with self.lock:
            if common:
                self.add_path(project_path)
            pitch_id, n = base, 2
            while (STATE / "pitches" / (pitch_id + ".json")).exists():
                suffix = "-%d" % n
                pitch_id, n = base[:60 - len(suffix)] + suffix, n + 1
            pitch["id"] = pitch_id
            write_json(STATE / "pitches" / (pitch_id + ".json"), pitch)
        return pitch_id

    def pitch_file(self, pitch_id, option_id):
        p = read_json(STATE / "pitches" / (safe_id(pitch_id) + ".json"), {})
        o = next((o for o in p.get("options", []) if o["id"] == option_id), None)
        if not o or not o.get("file") or not os.path.isfile(o["file"]):
            raise LookupError("no such file")
        return Path(o["file"])

    def decide(self, body):
        pitch_id = safe_id(body.get("pitch_id", ""))
        pitch = read_json(STATE / "pitches" / (pitch_id + ".json"), {})
        if not pitch:
            raise LookupError("unknown pitch")
        d = STATE / "decisions" / (pitch_id + ".json")
        action = body.get("action", "approve")
        feedback = body.get("feedback", "")
        mode = pitch.get("mode", "single")
        selected = []
        if action == "revise":
            if not isinstance(feedback, str) or not feedback.strip():
                raise ValueError("describe the requested changes")
        elif action == "approve":
            ids = [body.get("option_id")] if mode == "single" else body.get("option_ids")
            by_id = {o["id"]: o for o in pitch["options"]}
            if not isinstance(ids, list) or not ids:
                raise ValueError("select at least one option")
            if any(not isinstance(i, str) or i not in by_id for i in ids):
                raise ValueError("unknown option")
            if len(set(ids)) != len(ids):
                raise ValueError("each option can only be selected once")
            if mode == "rank" and len(ids) != len(by_id):
                raise ValueError("rank every option")
            selected = [by_id[i] for i in ids]
        else:
            raise ValueError("unknown decision action")
        annotations = []
        raw_ann = body.get("annotations")
        if raw_ann is not None:
            if not isinstance(raw_ann, list) or len(raw_ann) > 100:
                raise ValueError("annotations must be a list of up to 100 items")
            valid_ids = {o["id"] for o in pitch["options"]}
            for item in raw_ann:
                if not isinstance(item, dict):
                    continue
                oid = item.get("option_id")
                text = str(item.get("text", "")).strip()
                if oid not in valid_ids or not text:
                    continue
                try:
                    x = max(0.0, min(1.0, round(float(item.get("x", 0)), 3)))
                    y = max(0.0, min(1.0, round(float(item.get("y", 0)), 3)))
                except (TypeError, ValueError):
                    continue
                annotations.append({"option_id": oid, "x": x, "y": y, "text": text[:500]})
        decision = {"action": action, "pitch_id": pitch_id, "title": pitch["title"], "project": pitch.get("project_name"),
                    "worktree": pitch.get("worktree"), "mode": mode, "selected": selected,
                    "approved": selected[0] if selected else None,
                    "rejected": [o for o in pitch["options"] if o not in selected],
                    "feedback": str(feedback).strip(),
                    "annotations": annotations,
                    "decided_at": datetime.now().isoformat(timespec="seconds")}
        with self.lock:
            if d.exists():
                raise FileExistsError("already decided")
            write_json(d, decision)
        return decision


# ---------------------------------------------------------------- login

class Auth:
    """The password other devices sign in with. Requests from this computer skip it."""

    def __init__(self):
        self.lock = threading.Lock()
        self.data, self.mtime = {}, -1
        self.fails = {}  # client ip -> (failed tries, locked until)

    def current(self):
        # `hub.py password` writes the file from another process, so reload it when it changes.
        try:
            mtime = AUTH.stat().st_mtime
        except OSError:
            mtime = None
        if mtime != self.mtime:
            self.data, self.mtime = read_json(AUTH, {}), mtime
        return self.data

    def save(self, data):
        write_json(AUTH, data)
        self.data, self.mtime = data, AUTH.stat().st_mtime

    def has_password(self):
        return "hash" in self.current()

    @staticmethod
    def pbkdf2(password, salt):
        return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000).hex()

    @staticmethod
    def digest(sid):
        return hashlib.sha256(sid.encode()).hexdigest()

    def set_password(self, password):
        salt = secrets.token_hex(16)
        # A new secret and no sessions: every device has to sign in again.
        self.save({"salt": salt, "hash": self.pbkdf2(password, salt), "secret": secrets.token_hex(32),
                   "sessions": {}})

    def login(self, ip, password):
        with self.lock:  # one check at a time also slows guessing
            tries, until = self.fails.get(ip, (0, 0))
            if time.time() < until:
                raise PermissionError("Too many wrong passwords. Try again in a few minutes.")
            d = self.current()
            if not ("hash" in d and hmac.compare_digest(self.pbkdf2(password, d["salt"]), d["hash"])):
                tries += 1
                self.fails[ip] = (tries, time.time() + 300 if tries >= 5 else 0)
                raise PermissionError("Wrong password.")
            self.fails.pop(ip, None)
            sid = secrets.token_urlsafe(32)
            now = time.time()
            sessions = {k: v for k, v in d.get("sessions", {}).items() if v > now}
            sessions[self.digest(sid)] = now + SESSION_DAYS * 86400
            self.save(dict(d, sessions=sessions))
            return sid

    def session(self, sid):
        """The stored digest of a live session, or None."""
        key = self.digest(sid)
        return key if self.current().get("sessions", {}).get(key, 0) > time.time() else None

    def logout(self, sid):
        with self.lock:
            d = self.current()
            sessions = dict(d.get("sessions", {}))
            if sessions.pop(self.digest(sid), None):
                self.save(dict(d, sessions=sessions))

    def file_key(self, session):
        # Sandboxed docs load their images without the login cookie, so the page gives them
        # a read-only key in the path. It dies with the session.
        return hmac.new(bytes.fromhex(self.current()["secret"]), session.encode(), "sha256").hexdigest()[:32]

    def key_ok(self, key):
        now = time.time()
        return any(v > now and hmac.compare_digest(self.file_key(k), key)
                   for k, v in self.current().get("sessions", {}).items())


LOGIN_PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Sign in to Project Blenz</title>
<link rel="icon" type="image/svg+xml" href="favicon.svg">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#11141c;color:#ebe7dc;
font:16px/1.5 system-ui,sans-serif}form{background:#171b26;border:1px solid #2c3346;border-radius:14px;
padding:28px;width:min(340px,86vw)}h1{font-size:22px;margin:0 0 4px}p{color:#9aa2b6;margin:0 0 18px;font-size:14px}
label{display:block;font-size:14px;margin-bottom:6px}input{box-sizing:border-box;width:100%;padding:10px 12px;
border-radius:8px;border:1px solid #2c3346;background:#212736;color:#ebe7dc;font:inherit}
input:focus,button:focus{outline:2px solid #ffc94a;outline-offset:2px}button{margin-top:16px;width:100%;padding:11px;
border:0;border-radius:8px;background:#ffc94a;color:#2f2818;font:700 15px system-ui,sans-serif;cursor:pointer}
.err{color:#ff8f7e;margin:12px 0 0}</style></head><body>
<form method="post" action="/login"><h1>Project Blenz</h1><p>Sign in to see this computer's projects.</p>
<label for="pw">Password</label><input id="pw" name="password" type="password" autocomplete="current-password" autofocus required>
<input type="hidden" name="next" id="next"><button type="submit">Sign in</button>{error}</form>
<script>document.getElementById("next").value = location.hash;</script></body></html>"""


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    hub = None
    auth = Auth()
    lan = False
    tailnet = False

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), fmt % args))

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # Keeps file keys in URLs from leaking to other sites through links in docs. Not
        # "no-referrer": with that, browsers send "Origin: null" and the sign-in form fails.
        self.send_header("Referrer-Policy", "same-origin")
        super().end_headers()

    def host_ok(self):
        # Blocks DNS-rebinding pages from reading the hub through another host name.
        host = self.headers.get("Host", "").lower()
        if self.tailnet and self.proxied():
            # `tailscale serve` passes on the name the device used, on port 80 or 443.
            name = re.sub(r":(80|443)$", "", host)
            return name in self.hub.cached(("tailnet names",), 60, tailnet_names)
        name, _, port = host.rpartition(":")
        if port != str(self.server.server_address[1]):
            return False
        return name in ("127.0.0.1", "localhost") or (
            self.lan and name in self.hub.cached(("lan names",), 60, lan_names))

    def proxied(self):
        # `tailscale serve` connects from 127.0.0.1 but adds these headers.
        return bool(self.headers.get("X-Forwarded-For") or self.headers.get("Tailscale-User-Login"))

    def is_local(self):
        return self.client_address[0] in ("127.0.0.1", "::1") and not self.proxied()

    def client_ip(self):
        return self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]

    def cookie_sid(self):
        morsel = http.cookies.SimpleCookie(self.headers.get("Cookie", "")).get("blenz")
        return morsel.value if morsel else ""

    def session(self):
        sid = self.cookie_sid()
        return self.auth.session(sid) if sid else None

    def send_html(self, body, status=200, headers=()):
        body = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def redirect(self, where, headers=()):
        self.send_response(303)
        self.send_header("Location", where)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def login(self):
        # A form post, so no X-Blenz header; checking Origin stops other sites signing you in.
        host = self.headers.get("Host", "")
        if self.headers.get("Origin") not in ("http://" + host, "https://" + host):
            self.log_message("sign-in refused: Origin %r, Host %r", self.headers.get("Origin"), host)
            return self.send_error(403)
        length = min(int(self.headers.get("Content-Length", 0)), 4096)
        form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        try:
            sid = self.auth.login(self.client_ip(), form.get("password", [""])[0])
        except PermissionError as e:
            return self.send_html(LOGIN_PAGE.replace("{error}", '<p class="err">%s</p>' % html.escape(str(e))), 401)
        nxt = form.get("next", [""])[0]
        cookie = "blenz=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d" % (sid, SESSION_DAYS * 86400)
        self.redirect("/" + (nxt if re.fullmatch(r"#[\w/-]*", nxt) else ""), [("Set-Cookie", cookie)])

    def handle_errors(self, fn):
        try:
            fn()
        except LookupError as e:
            self.send_json({"error": str(e).strip("'\"")}, 404)
        except FileExistsError as e:
            self.send_json({"error": str(e)}, 409)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)

    def do_GET(self):
        if not self.host_ok():
            return self.send_error(403)
        path = urllib.parse.urlparse(self.path).path
        if path == "/favicon.svg":
            return self.send_file(PAGE.with_name("favicon.svg"))
        if path == "/login":
            return self.send_html(LOGIN_PAGE.replace("{error}", ""))
        if not self.is_local():
            m = re.fullmatch(r"/k/(\w+)(/raw/.*)", self.path)
            if m and self.auth.key_ok(m.group(1)):
                self.path = m.group(2)
            elif not self.session():
                if path in ("/", "/about") or path.startswith("/pages/"):
                    return self.redirect("/login")
                return self.send_json({"error": "sign in first"}, 401)
        self.handle_errors(self.route_get)

    def route_get(self):
        url = urllib.parse.urlparse(self.path)
        path, query = url.path, urllib.parse.parse_qs(url.query)
        hub = self.hub
        if path in ("/", "/about"):
            body = (PAGE if path == "/" else ABOUT).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path.lstrip("/") in HUB_SCRIPTS and "/" not in path.lstrip("/"):
            body = (SCRIPTS_DIR / path.lstrip("/")).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif (m := re.fullmatch(r"/pages/((?:img/)?[a-z0-9_-]+\.(?:html|css|jpg|png|svg))", path)):
            target = (SCRIPTS_DIR / "pages" / m.group(1)).resolve()
            pages_root = (SCRIPTS_DIR / "pages").resolve()
            if not str(target).startswith(str(pages_root) + os.sep) or not target.is_file():
                raise LookupError("not found")
            body = target.read_bytes()
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if target.suffix in (".html", ".css"):
                ctype += "; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/health":
            self.send_json({"app": "blenz-hub"})
        elif path == "/api/activity":
            self.send_json(activity.listing(STATE))
        elif path == "/api/skills":
            self.send_json(skill_manager.inventory())
        elif path == "/api/projects":
            pending = {}
            for p in hub.pitches():
                if not p["decision"]:
                    pending[p.get("project_id")] = pending.get(p.get("project_id"), 0) + 1
            out = [{"id": p["id"], "name": p["name"], "root": p["root"], "active": p["active"],
                    "pending": pending.get(p["id"], 0)} for p in hub.scan().values()]
            session = None if self.is_local() else self.session()
            self.send_json({"projects": out, "inbox": sum(pending.values()), "remote": bool(session),
                            "filekey": self.auth.file_key(session) if session else ""})
        elif (m := re.fullmatch(r"/api/projects/(\w+)/worktrees", path)):
            pid = m.group(1)
            wts = hub.worktrees(pid)
            proj = hub.scan().get(pid)
            if proj and wts:
                health_map = hub.cached(
                    ("wt-health", pid), 60,
                    lambda: {w["id"]: w.get("health") for w in worktree_health.analyze([dict(x) for x in wts], proj["root"])["worktrees"] if w.get("health")}
                )
                wts = [dict(w, health=health_map[w["id"]]) if w["id"] in health_map else w for w in wts]
            self.send_json(wts)
        elif (m := re.fullmatch(r"/api/projects/(\w+)/files", path)):
            self.send_json(hub.files(m.group(1), query.get("wt", [""])[0]))
        elif (m := re.fullmatch(r"/api/projects/(\w+)/devlog", path)):
            self.send_json(hub.devlog_status(m.group(1), query.get("wt", [""])[0]))
        elif (m := re.fullmatch(r"/api/projects/(\w+)/docs", path)):
            self.send_json(hub.cached(("docs", m.group(1)), 60, lambda: hub.all_docs(m.group(1))))
        elif path == "/api/pitches":
            self.send_json(hub.pitches(query.get("project", [None])[0]))
        elif (m := re.fullmatch(r"/api/pitches/([\w-]+)/decision", path)):
            d = read_json(STATE / "decisions" / (safe_id(m.group(1)) + ".json"), {})
            if not d:
                raise LookupError("not decided")
            self.send_json(d)
        elif (m := re.fullmatch(r"/pitchfile/([\w-]+)/([\w-]+)", path)):
            self.send_file(hub.pitch_file(m.group(1), m.group(2)))
        elif (m := re.fullmatch(r"/raw/(\w+)/(\w+)/(.+)", path)):
            self.send_file(hub.raw_path(m.group(1), m.group(2), urllib.parse.unquote(m.group(3))))
        else:
            raise LookupError("not found")

    def do_POST(self):
        # The custom header forces a CORS preflight, which the hub never answers, so other
        # websites and sandboxed docs cannot post pitches or decisions.
        if not self.host_ok():
            return self.send_error(403)
        if self.path == "/login":
            return self.login()
        if self.headers.get("X-Blenz") != "1":
            return self.send_error(403)
        if not self.is_local() and not self.session():
            return self.send_json({"error": "sign in first"}, 401)
        if self.path == "/logout":
            self.auth.logout(self.cookie_sid())
            self.send_response(204)
            self.send_header("Set-Cookie", "blenz=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")
            self.end_headers()
            return
        if self.path == "/api/stop" and self.is_local():
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return self.send_json({"stopping": True})

        def route():
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError:
                raise ValueError("bad JSON")
            if self.path == "/api/pitches":
                self.send_json({"id": self.hub.add_pitch(body)})
            elif self.path == "/api/decide":
                self.send_json(self.hub.decide(body))
            elif self.path == "/api/activity":
                self.send_json(activity.update(STATE, body))
            elif (m := re.fullmatch(r"/api/projects/(\w+)/worktrees/remove", self.path)):
                res = worktree_health.remove_worktree(self.hub, m.group(1), body.get("wt_id"), confirm=bool(body.get("confirm")))
                self.hub.cache.pop(("wt-health", m.group(1)), None)
                self.send_json(res)
            elif (m := re.fullmatch(r"/api/projects/(\w+)/devlog/(build|backfill)", self.path)):
                self.send_json(self.hub.run_devlog(m.group(1), str(body.get("wt", "")), m.group(2)))
            elif self.path == "/api/projects":
                path = body.get("path", "")
                common = self.hub.common_dir(path)
                if not common:
                    raise ValueError("not a git folder: %s" % path)
                self.hub.add_path(path)
                self.send_json({"id": short_id(common)})
            else:
                raise LookupError("not found")
        self.handle_errors(route)

    def send_file(self, f):
        size = f.stat().st_size
        start, end = 0, size - 1
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and (m.group(1) or m.group(2)) and size:
            if m.group(1):
                start = min(int(m.group(1)), size - 1)
                end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else:
                start = max(size - int(m.group(2)), 0)
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        else:
            self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        # Project files never run with the hub's origin, even when opened in their own tab.
        self.send_header("Content-Security-Policy", "sandbox allow-scripts allow-popups allow-forms")
        self.send_header("Content-Length", str(max(end - start + 1, 0)))
        self.end_headers()
        with f.open("rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = fh.read(min(1 << 16, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)


def serve():
    url = urllib.parse.urlparse(hub_url())
    Handler.hub = Hub()
    Handler.lan = bool(config().get("lan"))
    Handler.tailnet = bool(config().get("tailscale"))
    if (Handler.lan or Handler.tailnet) and not Handler.auth.has_password():
        sys.exit("Access from other devices is on but no password is set. Run: python hub.py password")
    port = url.port or 80
    httpd = ThreadingHTTPServer(("0.0.0.0" if Handler.lan else "127.0.0.1", port), Handler)
    print("Project Blenz on %s" % hub_url(), flush=True)
    if Handler.lan:
        for name in sorted(lan_names()):
            print("  and http://%s:%d for signed-in devices" % (name, port), flush=True)
    httpd.serve_forever()


def restart():
    if alive():
        api("POST", "/api/stop")
        for _ in range(50):
            time.sleep(0.1)
            if not alive():
                break
    ensure_hub()


def read_password(prompt):
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return sys.stdin.readline().rstrip("\r\n")  # piped in, e.g. from a password manager


# ---------------------------------------------------------------- agent side

def api(method, path, body=None, timeout=10):
    req = urllib.request.Request(hub_url() + path, method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-Blenz": "1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("error")
        except ValueError:
            msg = None
        raise LookupError(msg or "HTTP %d" % e.code) if e.code == 404 else SystemExit(
            "hub said: %s" % (msg or "HTTP %d" % e.code))


def alive():
    try:
        return api("GET", "/health", timeout=2).get("app") == "blenz-hub"
    except (OSError, ValueError, LookupError, SystemExit):
        return False


def ensure_hub():
    if alive():
        return
    if urllib.parse.urlparse(hub_url()).hostname not in ("127.0.0.1", "localhost"):
        sys.exit("Project Blenz at %s is not answering" % hub_url())
    STATE.mkdir(parents=True, exist_ok=True)
    log = open(STATE / "hub.log", "a")
    kwargs = {"creationflags": NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" \
        else {"start_new_session": True}
    cmd = [sys.executable, os.path.abspath(__file__), "serve"]
    # On Windows, leave the caller's job so the hub outlives the agent shell that started it.
    away = dict(kwargs, creationflags=kwargs["creationflags"] | subprocess.CREATE_BREAKAWAY_FROM_JOB) \
        if os.name == "nt" else kwargs
    try:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **away)
    except OSError:  # the job forbids breakaway
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **kwargs)
    for _ in range(100):
        time.sleep(0.1)
        if alive():
            return
    sys.exit("Project Blenz did not start; see %s" % (STATE / "hub.log"))


def wait(pitch_id):
    while True:
        try:
            decision = api("GET", "/api/pitches/%s/decision" % pitch_id)
            print("DECISION " + json.dumps(decision, indent=2), flush=True)
            return
        except LookupError:
            time.sleep(1)
        except OSError:  # hub went away; bring it back and keep waiting
            time.sleep(2)
            ensure_hub()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["pitch", "wait", "open", "serve", "password", "lan", "tailscale"])
    ap.add_argument("target", nargs="?", help="pitch file (pitch), pitch id (wait) or on/off (lan, tailscale)")
    ap.add_argument("--project", help="project folder (default: current folder)")
    ap.add_argument("--no-open", action="store_true", help="do not open the browser")
    ap.add_argument("--no-wait", action="store_true", help="submit a pitch and return its ID and URL immediately")
    a = ap.parse_args()
    if a.no_wait and a.command != "pitch":
        ap.error("--no-wait only applies to pitch")
    if a.command == "serve":
        return serve()
    if a.command == "password":
        password = read_password("New password for Project Blenz: ")
        if len(password) < 8:
            sys.exit("Use at least 8 characters.")
        if sys.stdin.isatty() and getpass.getpass("Type it again: ") != password:
            sys.exit("The passwords do not match.")
        Auth().set_password(password)
        print("Password set. Devices that were signed in must sign in again.")
        return
    if a.command == "tailscale":
        if a.target not in ("on", "off"):
            ap.error("tailscale needs on or off")
        if a.target == "on" and not Auth().has_password():
            sys.exit("Set a password first: python hub.py password")
        port = urllib.parse.urlparse(hub_url()).port or 80
        if a.target == "on":
            tailscale("serve", "--bg", "--http=80", "http://127.0.0.1:%d" % port)
        else:
            tailscale("serve", "--http=80", "off")
        write_json(HOME / "config.json", dict(config(), tailscale=a.target == "on"))
        restart()
        if a.target == "off":
            print("Tailscale access is off.")
            return
        print("Tailscale access is on. On a device in your tailnet, open one of these and sign in:")
        for name in sorted(tailnet_names(), key=len, reverse=True):
            if not name[0].isdigit():  # tailscale serve answers by name only
                print("  http://%s/" % name)
        return
    if a.command == "lan":
        if a.target not in ("on", "off"):
            ap.error("lan needs on or off")
        if a.target == "on" and not Auth().has_password():
            sys.exit("Set a password first: python hub.py password")
        write_json(HOME / "config.json", dict(config(), lan=a.target == "on"))
        restart()
        if a.target == "off":
            print("LAN access is off. Only this computer can open Project Blenz.")
            return
        port = urllib.parse.urlparse(hub_url()).port or 80
        print("LAN access is on. On another device, open one of these and sign in:")
        for name in sorted(lan_names()):
            print("  http://%s:%d" % (name, port))
        print("Windows Firewall must allow TCP port %d from your local network." % port)
        return
    project = str(Path(a.project or os.getcwd()).resolve())
    ensure_hub()
    if a.command == "open":
        try:
            target = "#/p/" + api("POST", "/api/projects", {"path": project})["id"]
        except SystemExit:
            target = ""
        if not a.no_open:
            webbrowser.open(hub_url() + "/" + target)
        print(hub_url() + "/" + target)
        return
    if not a.target:
        ap.error("%s needs a target" % a.command)
    if a.command == "pitch":
        src = Path(a.target).resolve()
        pitch = read_json(src)
        for o in pitch.get("options", []):
            if o.get("file"):
                f = (src.parent / o["file"]).resolve()
                if not f.is_file():
                    sys.exit("option %s: file not found: %s" % (o.get("id"), f))
                o["file"] = str(f)
        pitch["project_path"] = project
        pitch_id = api("POST", "/api/pitches", pitch)["id"]
        url = "%s/#/pitch/%s" % (hub_url(), pitch_id)
        if a.no_wait:
            print(json.dumps({"id": pitch_id, "url": url}), flush=True)
        else:
            print("Pitched %s at %s - waiting for the owner" % (pitch_id, url), flush=True)
        if not a.no_open:
            webbrowser.open(url)
        if a.no_wait:
            return
        wait(pitch_id)
    else:
        print("Waiting on %s at %s/#/pitch/%s" % (a.target, hub_url(), a.target), flush=True)
        wait(safe_id(a.target))


if __name__ == "__main__":
    main()
