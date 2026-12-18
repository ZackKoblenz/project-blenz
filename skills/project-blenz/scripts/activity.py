"""Last reported agent tasks and their outstanding pitch decisions."""
import json
import threading
from datetime import datetime, timezone

_lock = threading.Lock()


def _key(record):
    return record["agent"], record["project"], record["branch"]


def _records(state):
    try:
        return json.loads((state / "activity.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def update(state, body):
    if not isinstance(body, dict):
        raise ValueError("activity must be an object")
    record = {}
    for name, limit in (("agent", 100), ("task", 1000), ("project", 260), ("branch", 512)):
        value = body.get(name, "")
        if not isinstance(value, str) or len(value) > limit or not value.isprintable():
            raise ValueError(f"{name} must be printable text up to {limit} characters")
        record[name] = value.strip()
    if not record["agent"] or not record["task"]:
        raise ValueError("agent and task are required")
    if body.get("status") not in ("running", "waiting", "finished"):
        raise ValueError("status must be running, waiting or finished")
    record["status"] = body["status"]
    with _lock:
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        records = [r for r in _records(state) if _key(r) != _key(record)]
        state.mkdir(parents=True, exist_ok=True)
        tmp = state / "activity.json.tmp"
        tmp.write_text(json.dumps([record] + records), encoding="utf-8")
        tmp.replace(state / "activity.json")
    return record


def listing(state):
    with _lock:
        records = {_key(r): r for r in _records(state)}
    waiting = []
    for file in (state / "pitches").glob("*.json"):
        try:
            pitch = json.loads(file.read_text(encoding="utf-8"))
            if not pitch.get("agent"):
                continue
            decision = state / "decisions" / file.name
            answered = decision.is_file()
            when = datetime.fromtimestamp(decision.stat().st_mtime, timezone.utc) if answered else (
                datetime.fromisoformat(pitch["created"]).astimezone(timezone.utc))
            row = {"agent": pitch["agent"], "task": pitch.get("task") or pitch["title"],
                   "project": pitch.get("project_name") or "", "branch": pitch.get("branch") or "",
                   "status": "answered" if answered else "waiting", "pitch_id": file.stem,
                   "updated_at": when.isoformat()}
        except (OSError, ValueError, KeyError):
            continue
        if not answered:
            waiting.append(row)
        elif row["updated_at"] > records.get(_key(row), {}).get("updated_at", ""):
            records[_key(row)] = row
    for row in waiting:
        records.pop(_key(row), None)
    return sorted(waiting + list(records.values()), key=lambda r: r["updated_at"], reverse=True)
