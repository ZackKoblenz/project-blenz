"""Skill inventory and hub configuration summary for Project Blenz."""
import hashlib
import json
import os
import re
import urllib.parse
from pathlib import Path

DEFAULT_URL = "http://127.0.0.1:7777"
TARGETS = (
    ("claude", "Claude Code", Path(".claude") / "skills"),
    ("shared", "Shared agents", Path(".agents") / "skills"),
)


def _read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _file_hash(path):
    try:
        raw = Path(path).read_bytes().replace(b"\r\n", b"\n")
        return hashlib.sha256(raw).hexdigest()
    except OSError:
        return None


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _parse_frontmatter(skill_md):
    """Parse name and description from YAML frontmatter in SKILL.md."""
    try:
        text = Path(skill_md).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta = {}
    key = None
    buf = []
    for line in lines[1:]:
        if line.strip() in ("---", "..."):
            break
        if key is not None and (line.startswith(" ") or line.startswith("\t") or not line.strip()):
            if line.strip():
                buf.append(line.strip())
            continue
        if key is not None:
            meta[key] = _unquote(" ".join(buf))
            key, buf = None, []
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not m:
            continue
        k, v = m.group(1).lower(), m.group(2).strip()
        if v in ("", "|", ">", "|-", ">-"):
            key, buf = k, []
        else:
            meta[k] = _unquote(v)
    if key is not None:
        meta[key] = _unquote(" ".join(buf))
    return {k: meta[k] for k in ("name", "description") if k in meta}


def _scan_skills_dir(base):
    """Return {folder_name: Path} for subdirectories containing SKILL.md."""
    found = {}
    if not base.is_dir():
        return found
    try:
        entries = list(base.iterdir())
    except OSError:
        return found
    for entry in entries:
        try:
            if entry.is_dir() and (entry / "SKILL.md").is_file():
                found[entry.name] = entry
        except OSError:
            continue
    return found


def hub_config():
    """Return non-sensitive hub configuration summary (never hashes or secrets)."""
    home = Path(os.environ.get("BLENZ_HOME") or Path.home() / ".blenz")
    cfg = _read_json(home / "config.json")
    auth = _read_json(home / "hub" / "auth.json")

    raw_url = os.environ.get("BLENZ_HUB_URL") or cfg.get("url") or DEFAULT_URL
    parsed = urllib.parse.urlparse(str(raw_url).strip() or DEFAULT_URL)
    scheme = parsed.scheme or "http"
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if scheme == "https" else 80)
    safe_url = f"{scheme}://{host}:{port}"

    lan = bool(cfg.get("lan", False))
    tailscale = bool(cfg.get("tailscale", False))
    if lan and tailscale:
        remote_mode = "lan+tailscale"
    elif tailscale:
        remote_mode = "tailscale"
    elif lan:
        remote_mode = "lan"
    else:
        remote_mode = "local"

    return {
        "url": safe_url,
        "port": port,
        "lan": lan,
        "tailscale": tailscale,
        "remote_mode": remote_mode,
        "auth_enabled": bool(auth.get("hash")),
    }


def inventory(repo_skills_dir=None):
    """Scan installed and bundled skills and return inventory + hub config."""
    bundled_dir = (
        Path(repo_skills_dir)
        if repo_skills_dir is not None
        else Path(__file__).resolve().parents[2]
    )
    bundled_map = _scan_skills_dir(bundled_dir)

    targets = []
    target_maps = []
    home = Path.home()
    for tid, label, rel in TARGETS:
        tpath = home / rel
        found = _scan_skills_dir(tpath)
        targets.append({
            "id": tid,
            "label": label,
            "path": str(tpath),
            "exists": tpath.is_dir(),
            "count": len(found),
        })
        target_maps.append((label, found))

    all_keys = set(bundled_map)
    for _, found in target_maps:
        all_keys.update(found)

    skills = []
    for key in sorted(all_keys, key=str.lower):
        bundled_path = bundled_map.get(key)
        is_bundled = bundled_path is not None

        agents = []
        paths = {}
        installed_dirs = []
        for label, found in target_maps:
            if key in found:
                agents.append(label)
                paths[label] = str(found[key])
                installed_dirs.append(found[key])

        meta = {}
        for candidate in (*installed_dirs, *([bundled_path] if is_bundled else [])):
            parsed = _parse_frontmatter(candidate / "SKILL.md")
            for field in ("name", "description"):
                if not meta.get(field) and parsed.get(field):
                    meta[field] = parsed[field]

        candidate_dirs = installed_dirs + ([bundled_path] if is_bundled else [])
        has_scripts = any((d / "scripts").is_dir() for d in candidate_dirs)

        if is_bundled and not installed_dirs:
            status = "not-installed"
        elif not is_bundled:
            status = "custom"
        else:
            bundled_hash = _file_hash(bundled_path / "SKILL.md")
            installed_hashes = [_file_hash(d / "SKILL.md") for d in installed_dirs]
            if bundled_hash and all(h == bundled_hash for h in installed_hashes):
                status = "up-to-date"
            else:
                status = "update-available"

        skills.append({
            "name": meta.get("name") or key,
            "description": meta.get("description") or "",
            "bundled": is_bundled,
            "agents": agents,
            "paths": paths,
            "has_scripts": has_scripts,
            "status": status,
        })

    skills.sort(key=lambda s: s["name"].lower())
    return {
        "skills": skills,
        "targets": targets,
        "config": hub_config(),
    }


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
