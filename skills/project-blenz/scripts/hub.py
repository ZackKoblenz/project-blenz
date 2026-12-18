#!/usr/bin/env python3
"""Project Blenz: one local website for every project agents work on.

It lists every git project a Claude Code session has run in (worktrees with size and commits
ahead/behind their remote), each project's docs (.md and .html, viewable in the page), its assets
(audio, video, image, model, text), and the pitch board, where the owner plays candidates, ticks
one, adds feedback and sends it back to the agent that pitched.

Usage (Python 3.8+, standard library only; git on PATH):
  python hub.py pitch PITCH.json [--project DIR] [--no-open]  pitch, wait for the owner, print decision
  python hub.py wait PITCH_ID                                 wait again for a pitch already sent
  python hub.py open [--project DIR]                          open Project Blenz in the browser
  python hub.py serve                                         run the hub (pitch/open start it for you)

Hub address: $BLENZ_HUB_URL, else "url" in ~/.blenz/config.json, else http://127.0.0.1:7777.
State (pitches, decisions, size cache, log) lives in ~/.blenz/hub/ ($BLENZ_HOME moves ~/.blenz).

PITCH.json (file paths are relative to the pitch file; "id" is optional):
  {"id": "door-latch", "title": "Workshop door sound", "question": "Which latch?",
   "options": [
     {"id": "old", "label": "Current rattle", "file": "audio/door_old.ogg", "current": true},
     {"id": "new", "label": "Short latch 0.4 s", "file": "audio/door_new.ogg", "note": "-22 dBFS"},
     {"id": "line", "label": "Bark B", "text": "Feed the reindeer."}]}
"""
import argparse
import hashlib
import json
import mimetypes
import os
import re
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

HOME = Path(os.environ.get("BLENZ_HOME") or Path.home() / ".blenz")
STATE = HOME / "hub"
DEFAULT_URL = "http://127.0.0.1:7777"
PAGE = Path(__file__).with_name("hub.html")
ABOUT = Path(__file__).with_name("landing.html")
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
        path = self.worktree(pid, wtid)["path"]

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
        return self.cached(("files", pid, wtid), 15, make)

    def all_docs(self, pid):
        """The newest copy of every doc across all of a project's worktrees."""
        wts = self.worktrees(pid)
        newest = {}
        for w, files in zip(wts, self.pool.map(lambda w: self.files(pid, w["id"]), wts)):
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
            for o in p["options"]:
                file = o.pop("file", None)
                if file:
                    o["name"] = os.path.basename(file)
            out.append(p)
        return sorted(out, key=lambda p: p["created"], reverse=True)

    def add_pitch(self, body):
        if not isinstance(body, dict) or not body.get("title") or not body.get("options"):
            raise ValueError("pitch needs a title and at least one option")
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
        project_path = body.get("project_path")
        common = self.common_dir(project_path)
        if common:
            self.add_path(project_path)
        base = safe_id(body.get("id") or body["title"]) or "pitch"
        pitch_id, n = base, 2
        while (STATE / "pitches" / (pitch_id + ".json")).exists():
            pitch_id, n = "%s-%d" % (base, n), n + 1
        pitch = {"id": pitch_id, "title": str(body["title"]), "question": str(body.get("question") or ""),
                 "options": options, "created": datetime.now().isoformat(timespec="seconds"),
                 "project_id": short_id(common) if common else None,
                 "project_name": os.path.basename(self.main_root(common)) if common else None,
                 "worktree": project_path}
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
        option = next((o for o in pitch["options"] if o["id"] == body.get("option_id")), None)
        if option is None:
            raise ValueError("unknown option")
        decision = {"pitch_id": pitch_id, "title": pitch["title"], "project": pitch.get("project_name"),
                    "worktree": pitch.get("worktree"), "approved": option,
                    "rejected": [o for o in pitch["options"] if o is not option],
                    "feedback": str(body.get("feedback", "")).strip(),
                    "decided_at": datetime.now().isoformat(timespec="seconds")}
        with self.lock:
            if d.exists():
                raise FileExistsError("already decided")
            write_json(d, decision)
        return decision


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    hub = None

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

    def host_ok(self):
        # Blocks DNS-rebinding pages from reading the hub through another host name.
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in ("127.0.0.1:%d" % port, "localhost:%d" % port)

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
        elif path == "/health":
            self.send_json({"app": "blenz-hub"})
        elif path == "/api/projects":
            pending = {}
            for p in hub.pitches():
                if not p["decision"]:
                    pending[p.get("project_id")] = pending.get(p.get("project_id"), 0) + 1
            out = [{"id": p["id"], "name": p["name"], "root": p["root"], "active": p["active"],
                    "pending": pending.get(p["id"], 0)} for p in hub.scan().values()]
            self.send_json({"projects": out, "inbox": sum(pending.values())})
        elif (m := re.fullmatch(r"/api/projects/(\w+)/worktrees", path)):
            self.send_json(hub.worktrees(m.group(1)))
        elif (m := re.fullmatch(r"/api/projects/(\w+)/files", path)):
            self.send_json(hub.files(m.group(1), query.get("wt", [""])[0]))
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
        if not self.host_ok() or self.headers.get("X-Blenz") != "1":
            return self.send_error(403)

        def route():
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError:
                raise ValueError("bad JSON")
            if self.path == "/api/pitches":
                self.send_json({"id": self.hub.add_pitch(body)})
            elif self.path == "/api/decide":
                self.send_json(self.hub.decide(body))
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
    httpd = ThreadingHTTPServer(("127.0.0.1", url.port or 80), Handler)
    print("Project Blenz on %s" % hub_url(), flush=True)
    httpd.serve_forever()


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
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "serve"],
                     stdin=subprocess.DEVNULL, stdout=log, stderr=log, **kwargs)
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
    ap.add_argument("command", choices=["pitch", "wait", "open", "serve"])
    ap.add_argument("target", nargs="?", help="pitch file (pitch) or pitch id (wait)")
    ap.add_argument("--project", help="project folder (default: current folder)")
    ap.add_argument("--no-open", action="store_true", help="do not open the browser")
    a = ap.parse_args()
    if a.command == "serve":
        return serve()
    project = str(Path(a.project or os.getcwd()).resolve())
    ensure_hub()
    if a.command == "open":
        try:
            target = "#/p/" + api("POST", "/api/projects", {"path": project})["id"]
        except SystemExit:
            target = ""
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
        print("Pitched %s at %s - waiting for the owner" % (pitch_id, url), flush=True)
        if not a.no_open:
            webbrowser.open(url)
        wait(pitch_id)
    else:
        print("Waiting on %s at %s/#/pitch/%s" % (a.target, hub_url(), a.target), flush=True)
        wait(safe_id(a.target))


if __name__ == "__main__":
    main()
