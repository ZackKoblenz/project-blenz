"""Worktree health classification and safe removal."""
import os
import subprocess
import time

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STALE_DAYS = 14


def _git(cwd, *args, timeout=15):
    try:
        r = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
            creationflags=NO_WINDOW,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def _default_branch(worktrees, main_root):
    for w in worktrees:
        if w.get("main"):
            branch = w.get("branch") or ""
            if branch and not branch.startswith("detached "):
                return branch
    out = _git(main_root, "symbolic-ref", "--short", "HEAD") if main_root else None
    return out.strip() if out and out.strip() else "main"


def _merged_branches(main_root, main_branch):
    if not main_root or not os.path.isdir(main_root):
        return set()
    out = _git(main_root, "branch", "--merged", main_branch, "--format=%(refname:short)")
    if out is None:
        return set()
    return {line.strip() for line in out.splitlines() if line.strip() and line.strip() != main_branch}


def _is_dirty(w):
    if w.get("dirty") is not None:
        return bool(w["dirty"])
    path = w.get("path")
    if not path or not os.path.isdir(path):
        return False
    out = _git(path, "status", "--porcelain")
    return bool(out.strip()) if out is not None else False


def _age_days(w, now):
    ts = w.get("mtime")
    if ts is None:
        path = w.get("path")
        if path and os.path.isdir(path):
            out = _git(path, "log", "-1", "--format=%ct")
            if out and out.strip().isdigit():
                ts = float(out.strip())
            else:
                try:
                    ts = os.path.getmtime(path)
                except OSError:
                    ts = None
    if ts is None:
        return None
    return max(0, int((now - float(ts)) // 86400))


def analyze(worktrees, main_root):
    """Attach a health dict to each non-main worktree and return worktrees + summary."""
    now = time.time()
    main_branch = _default_branch(worktrees, main_root)
    merged_set = _merged_branches(main_root, main_branch)

    summary = {
        "total": len(worktrees),
        "merged": 0,
        "stale": 0,
        "dirty": 0,
        "reclaimable_count": 0,
        "reclaimable_bytes": 0,
    }

    for w in worktrees:
        if w.get("main"):
            continue

        dirty = _is_dirty(w)
        age = _age_days(w, now)
        branch = w.get("branch") or ""
        ahead = w.get("ahead")
        behind = w.get("behind")
        is_merged = (
            (branch in merged_set)
            or (ahead == 0 and behind is not None and behind > 0)
        )

        if dirty:
            health = {
                "status": "dirty",
                "reclaimable": False,
                "reason": "Uncommitted changes",
                "age_days": age,
            }
            summary["dirty"] += 1
        elif is_merged:
            reason = (
                f"Merged into {main_branch}"
                if branch in merged_set
                else "Behind upstream with no local commits"
            )
            health = {
                "status": "merged",
                "reclaimable": True,
                "reason": reason,
                "age_days": age,
            }
            summary["merged"] += 1
        elif age is not None and age > STALE_DAYS:
            health = {
                "status": "stale",
                "reclaimable": True,
                "reason": f"Idle {age} days",
                "age_days": age,
            }
            summary["stale"] += 1
        else:
            health = {
                "status": "active",
                "reclaimable": False,
                "reason": "Active",
                "age_days": age,
            }

        w["health"] = health
        if health["reclaimable"]:
            summary["reclaimable_count"] += 1
            summary["reclaimable_bytes"] += w.get("size") or 0

    return {"worktrees": worktrees, "summary": summary}


def remove_worktree(hub, pid, wt_id, confirm=False):
    """Safely remove a clean, non-main worktree when confirm is True."""
    if confirm is not True:
        raise ValueError("confirmation required to remove worktree")

    try:
        project = hub.project(pid)
        wt = hub.worktree(pid, wt_id)
    except LookupError as exc:
        raise ValueError(str(exc)) from exc

    if wt.get("main"):
        raise ValueError("cannot remove main worktree")

    if wt.get("dirty") is True:
        raise ValueError("worktree has uncommitted changes")

    status = _git(wt["path"], "status", "--porcelain")
    if status is None:
        raise ValueError("could not verify worktree status")
    if status.strip():
        raise ValueError("worktree has uncommitted changes")

    main_root = project["root"]
    try:
        r = subprocess.run(
            ["git", "-C", str(main_root), "worktree", "remove", wt["path"]],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
            creationflags=NO_WINDOW,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"git worktree remove failed: {exc}") from exc

    if r.returncode != 0:
        msg = (r.stderr or r.stdout or "git worktree remove failed").strip()
        raise ValueError(msg)

    cache = getattr(hub, "cache", None)
    if isinstance(cache, dict):
        cache.pop(("wt", pid), None)
        cache.pop(("docs", pid), None)
        cache.pop(("files", wt["path"]), None)

    return {"removed": wt["id"], "branch": wt["branch"], "path": wt["path"]}
