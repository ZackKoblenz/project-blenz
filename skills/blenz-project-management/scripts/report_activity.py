#!/usr/bin/env python3
"""Lightweight CLI helper to report agent activity to Project Blenz and inspect worktrees/tasks.

Uses Python 3 standard library only and git on PATH.

Examples:
  python report_activity.py --agent ui-worker --task "Build HUD layout" --status running
  python report_activity.py --list
  python report_activity.py --self-test
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL = "http://127.0.0.1:7777"
VALID_STATUSES = ("running", "waiting", "finished")
FIELD_LIMITS = {
    "agent": 100,
    "task": 1000,
    "project": 260,
    "branch": 512,
}
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def blenz_home(env=None):
    env = os.environ if env is None else env
    return Path(env.get("BLENZ_HOME") or Path.home() / ".blenz")


def resolve_hub_url(explicit_url=None, env=None, config_path=None):
    """Resolve hub URL: explicit flag > BLENZ_HUB_URL > ~/.blenz/config.json > default."""
    if explicit_url:
        return explicit_url.rstrip("/")
    env = os.environ if env is None else env
    url = env.get("BLENZ_HUB_URL")
    if not url:
        cfg = Path(config_path) if config_path is not None else blenz_home(env) / "config.json"
        try:
            url = json.loads(cfg.read_text(encoding="utf-8")).get("url")
        except (OSError, ValueError, AttributeError):
            url = None
    return (url or DEFAULT_URL).rstrip("/")


def _run_git(args, cwd=None):
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def detect_git_info(cwd=None):
    """Return (project_name, branch_name) for cwd, falling back cleanly outside git."""
    cwd_path = Path(cwd or os.getcwd()).resolve()
    project = ""
    common = _run_git(["rev-parse", "--git-common-dir"], cwd=cwd_path)
    if common:
        common_path = Path(common)
        if not common_path.is_absolute():
            common_path = (cwd_path / common_path).resolve()
        # For standard repos and linked worktrees, common_dir is <main-repo>/.git
        if common_path.name == ".git":
            project = common_path.parent.name
        else:
            project = common_path.name
    if not project:
        top = _run_git(["rev-parse", "--show-toplevel"], cwd=cwd_path)
        project = Path(top).name if top else cwd_path.name

    branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd_path) or ""
    if branch == "HEAD":
        branch = _run_git(["rev-parse", "--short", "HEAD"], cwd=cwd_path) or "HEAD"
    return project, branch


def build_payload(agent, task, status, project="", branch=""):
    """Validate and construct the /api/activity JSON payload."""
    if status not in VALID_STATUSES:
        raise ValueError(f"status must be one of {', '.join(VALID_STATUSES)}")
    raw = {
        "agent": agent,
        "task": task,
        "project": project,
        "branch": branch,
    }
    payload = {}
    for key, limit in FIELD_LIMITS.items():
        val = raw[key]
        if not isinstance(val, str):
            raise ValueError(f"{key} must be a string")
        cleaned = val.strip()
        if len(cleaned) > limit or (cleaned and not cleaned.isprintable()):
            raise ValueError(f"{key} must be printable text up to {limit} characters")
        payload[key] = cleaned
    if not payload["agent"] or not payload["task"]:
        raise ValueError("agent and task are required")
    payload["status"] = status
    return payload


def post_activity(hub_url, payload, timeout=5):
    """POST payload to <hub_url>/api/activity with X-Blenz: 1."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{hub_url}/api/activity",
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Blenz": "1",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def fetch_activity(hub_url, timeout=5):
    """GET open tasks and recent activity from <hub_url>/api/activity."""
    req = urllib.request.Request(f"{hub_url}/api/activity", method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8") or "[]")


def parse_worktrees_porcelain(output):
    """Parse `git worktree list --porcelain` into a list of dicts."""
    worktrees = []
    current = {}
    for line in output.splitlines():
        if not line.strip():
            if current:
                worktrees.append(current)
                current = {}
            continue
        key, _, value = line.partition(" ")
        if key == "worktree":
            current["path"] = value
        elif key == "HEAD":
            current["head"] = value[:8]
        elif key == "branch":
            prefix = "refs/heads/"
            current["branch"] = value[len(prefix):] if value.startswith(prefix) else value
        elif key == "detached":
            current["branch"] = "(detached)"
        elif key == "bare":
            current["bare"] = True
    if current:
        worktrees.append(current)
    return worktrees


def list_worktrees(cwd=None):
    out = _run_git(["worktree", "list", "--porcelain"], cwd=cwd)
    return parse_worktrees_porcelain(out) if out else []


def print_listing(hub_url, cwd=None):
    worktrees = list_worktrees(cwd=cwd)
    print("Active worktrees:")
    if not worktrees:
        print("  (none detected or not in a git repository)")
    else:
        for wt in worktrees:
            branch = wt.get("branch", "(bare)" if wt.get("bare") else "(unknown)")
            head = wt.get("head", "")
            print(f"  - {wt.get('path', '')} [{branch}] {head}".rstrip())

    print(f"\nOpen tasks / activity ({hub_url}/api/activity):")
    try:
        rows = fetch_activity(hub_url)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        print(f"  (hub unavailable: {exc})")
        return
    if not rows:
        print("  (no activity reported)")
        return
    for row in rows:
        status = row.get("status", "?")
        agent = row.get("agent", "?")
        project = row.get("project") or "-"
        branch = row.get("branch") or "-"
        task = row.get("task", "")
        print(f"  - [{status}] {agent} ({project}@{branch}): {task}")


def run_self_test():
    """Verify payload construction, validation, URL resolution, and worktree parsing offline."""
    # 1. Valid payload construction
    payload = build_payload(
        agent="  worker-1 ",
        task="Implement feature X",
        status="running",
        project="demo-repo",
        branch="feat/x",
    )
    assert payload == {
        "agent": "worker-1",
        "task": "Implement feature X",
        "project": "demo-repo",
        "branch": "feat/x",
        "status": "running",
    }, f"unexpected payload: {payload}"

    # 2. Invalid status rejected
    for bad_status in ("idle", "", "done"):
        try:
            build_payload("worker-1", "task", bad_status)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for status={bad_status!r}")

    # 3. Missing required fields rejected
    for agent, task in (("", "task"), ("   ", "task"), ("worker", ""), ("worker", "  ")):
        try:
            build_payload(agent, task, "waiting")
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for agent={agent!r}, task={task!r}")

    # 4. Length and non-printable checks
    try:
        build_payload("a" * 101, "task", "running")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for overlong agent")

    try:
        build_payload("worker", "line1\nline2", "running")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for non-printable task")

    # 5. URL resolution precedence
    assert resolve_hub_url("http://127.0.0.1:9999/", env={}) == "http://127.0.0.1:9999"
    assert resolve_hub_url(None, env={"BLENZ_HUB_URL": "http://127.0.0.1:8888/"}) == "http://127.0.0.1:8888"
    assert resolve_hub_url(None, env={}, config_path=Path("/nonexistent/blenz/config.json")) == DEFAULT_URL

    # 6. Worktree porcelain parsing
    sample = (
        "worktree /repos/app\n"
        "HEAD 1234567890abcdef\n"
        "branch refs/heads/main\n\n"
        "worktree /repos/app-ui\n"
        "HEAD fedcba0987654321\n"
        "branch refs/heads/feat/hud\n\n"
        "worktree /repos/app-detached\n"
        "HEAD aabbccdd11223344\n"
        "detached\n"
    )
    parsed = parse_worktrees_porcelain(sample)
    assert len(parsed) == 3, f"expected 3 worktrees, got {parsed}"
    assert parsed[0] == {"path": "/repos/app", "head": "12345678", "branch": "main"}
    assert parsed[1] == {"path": "/repos/app-ui", "head": "fedcba09", "branch": "feat/hud"}
    assert parsed[2] == {"path": "/repos/app-detached", "head": "aabbccdd", "branch": "(detached)"}

    print("self-test passed (6/6 checks)")
    return 0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Report agent task/status to Project Blenz and inspect active worktrees/tasks."
    )
    parser.add_argument("--agent", help="Agent name or role (required when reporting)")
    parser.add_argument("--task", help="Short summary of current task (required when reporting)")
    parser.add_argument(
        "--status",
        choices=VALID_STATUSES,
        default="running",
        help="Agent status: running, waiting, or finished (default: running)",
    )
    parser.add_argument("--project", help="Project/repo name (auto-detected from git if omitted)")
    parser.add_argument("--branch", help="Git branch name (auto-detected from git if omitted)")
    parser.add_argument("--cwd", help="Working directory for git auto-detection (default: current dir)")
    parser.add_argument("--url", help="Override Project Blenz hub URL")
    parser.add_argument("--dry-run", action="store_true", help="Print payload JSON without posting")
    parser.add_argument("--list", action="store_true", help="List active git worktrees and open hub tasks")
    parser.add_argument("--self-test", action="store_true", help="Run offline self-tests and exit")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.self_test:
        return run_self_test()

    hub_url = resolve_hub_url(args.url)
    if args.list and not (args.agent or args.task):
        print_listing(hub_url, cwd=args.cwd)
        return 0

    if not args.agent or not args.task:
        print("error: --agent and --task are required (or use --list / --self-test)", file=sys.stderr)
        return 2

    detected_project, detected_branch = detect_git_info(cwd=args.cwd)
    project = args.project if args.project is not None else detected_project
    branch = args.branch if args.branch is not None else detected_branch

    try:
        payload = build_payload(
            agent=args.agent,
            task=args.task,
            status=args.status,
            project=project,
            branch=branch,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps(payload, indent=2))
    else:
        try:
            resp = post_activity(hub_url, payload)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            print(f"error: hub returned HTTP {exc.code}: {detail}", file=sys.stderr)
            return 1
        except (urllib.error.URLError, OSError) as exc:
            print(f"error: could not reach Project Blenz at {hub_url}: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(resp))

    if args.list:
        print()
        print_listing(hub_url, cwd=args.cwd)
    return 0


if __name__ == "__main__":
    sys.exit(main())
