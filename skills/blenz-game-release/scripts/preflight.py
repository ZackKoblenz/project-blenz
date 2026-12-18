#!/usr/bin/env python3
"""Release preflight scanner for game builds and git repositories.

Stdlib-only helper for the blenz-game-release skill. Scans a build directory
and/or git repo for leaked secrets/debug/temp/dev files, oversized or
unoptimized assets, required release files, SHA-256 checksums, and a
categorized changelog draft from git history. Outputs JSON with `metrics` and
`warnings` ready for Project Blenz pitch options.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SECRET_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*credentials*",
    "*secret*",
    "id_rsa",
    "id_ed25519",
    "steam_appid.txt",
)

DEBUG_TEMP_PATTERNS = (
    "*.pdb",
    "*.tmp",
    "*.temp",
    "*.bak",
    "*.orig",
    "*.swp",
    "*.log",
    ".DS_Store",
    "Thumbs.db",
    "desktop.ini",
)

DEV_DIR_NAMES = {
    ".git",
    ".svn",
    ".hg",
    "__pycache__",
    "audio_candidates",
    "raw_assets",
    ".godot",
    "Library",
    "Intermediate",
    "Saved",
}

UNOPTIMIZED_EXTENSIONS = {
    ".psd",
    ".xcf",
    ".blend",
    ".blend1",
    ".bmp",
    ".tif",
    ".tiff",
    ".tga",
    ".wav",
}

TEXT_SCAN_EXTENSIONS = {
    ".gd",
    ".cs",
    ".cpp",
    ".h",
    ".hpp",
    ".js",
    ".ts",
    ".py",
    ".lua",
    ".json",
    ".cfg",
    ".ini",
    ".toml",
    ".yaml",
    ".yml",
    ".txt",
    ".md",
    ".html",
    ".xml",
}

TODO_RE = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")
DEBUG_FLAG_RE = re.compile(
    r"\b(GOD_MODE|NOCLIP|DEBUG_MENU|ENABLE_CHEATS|ALLOW_DEBUG)\s*[:=]\s*(true|1)\b",
    re.IGNORECASE,
)

CATEGORY_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("added", re.compile(r"^(feat|add|added|new|implement)(\(.*?\))?[!:]|\badd(ed)?\b", re.I)),
    ("fixed", re.compile(r"^(fix|bugfix|hotfix|patch)(\(.*?\))?[!:]|\bfix(ed|es)?\b", re.I)),
    (
        "changed",
        re.compile(
            r"^(change|changed|update|updated|refactor|perf|improve|polish|balance|tweak)(\(.*?\))?[!:]",
            re.I,
        ),
    ),
)


def _norm_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _matches_any(name: str, patterns: tuple[str, ...]) -> bool:
    low = name.lower()
    return any(fnmatch.fnmatch(low, pat.lower()) for pat in patterns)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_git(repo: Path, args: list[str]) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(repo),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return 127, "", "git executable not found"


def inspect_git(repo: Path, expected_version: str | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    warnings: list[dict[str, Any]] = []
    info: dict[str, Any] = {
        "is_repo": False,
        "clean": None,
        "branch": None,
        "commit": None,
        "latest_tag": None,
        "dirty_files": 0,
    }

    code, out, err = _run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    if code != 0 or out.lower() != "true":
        warnings.append(
            {
                "severity": "warning",
                "category": "git",
                "path": str(repo),
                "message": f"Not a git repository ({err or 'rev-parse failed'}).",
            }
        )
        return info, warnings

    info["is_repo"] = True
    _, branch, _ = _run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    _, commit, _ = _run_git(repo, ["rev-parse", "--short", "HEAD"])
    _, status_out, _ = _run_git(repo, ["status", "--porcelain"])
    code_tag, tag_out, _ = _run_git(repo, ["describe", "--tags", "--abbrev=0"])

    dirty_lines = [line for line in status_out.splitlines() if line.strip()]
    info["branch"] = branch or None
    info["commit"] = commit or None
    info["latest_tag"] = tag_out if code_tag == 0 and tag_out else None
    info["dirty_files"] = len(dirty_lines)
    info["clean"] = len(dirty_lines) == 0

    if dirty_lines:
        warnings.append(
            {
                "severity": "error",
                "category": "git_dirty",
                "path": str(repo),
                "message": f"Working tree is not clean ({len(dirty_lines)} uncommitted change(s)).",
            }
        )

    if expected_version:
        want_tag = expected_version if expected_version.startswith("v") else f"v{expected_version}"
        code_exact, exact_tag, _ = _run_git(repo, ["tag", "--points-at", "HEAD"])
        tags_at_head = [t.strip() for t in exact_tag.splitlines() if t.strip()] if code_exact == 0 else []
        info["tags_at_head"] = tags_at_head
        if want_tag not in tags_at_head and expected_version not in tags_at_head:
            warnings.append(
                {
                    "severity": "warning",
                    "category": "version_tag",
                    "path": str(repo),
                    "message": f"HEAD is not tagged with {want_tag} (tags at HEAD: {tags_at_head or 'none'}).",
                }
            )

    return info, warnings


def build_changelog(repo: Path, since: str | None = None, limit: int = 200) -> dict[str, Any]:
    ref_since = since
    if not ref_since:
        code_tag, tag_out, _ = _run_git(repo, ["describe", "--tags", "--abbrev=0"])
        if code_tag == 0 and tag_out:
            ref_since = tag_out

    rev_range = f"{ref_since}..HEAD" if ref_since else "HEAD"
    code, out, _ = _run_git(repo, ["log", rev_range, f"-n{limit}", "--pretty=format:%h%x1f%s"])
    categories: dict[str, list[str]] = {"added": [], "changed": [], "fixed": [], "other": []}
    commits: list[dict[str, str]] = []

    if code == 0 and out:
        for line in out.splitlines():
            if "\x1f" not in line:
                continue
            sha, subject = line.split("\x1f", 1)
            subject = subject.strip()
            if not subject or subject.lower().startswith("merge "):
                continue
            commits.append({"sha": sha, "subject": subject})
            placed = False
            for cat, pattern in CATEGORY_RULES:
                if pattern.search(subject):
                    categories[cat].append(subject)
                    placed = True
                    break
            if not placed:
                categories["other"].append(subject)

    md_lines: list[str] = []
    heading_map = [("added", "Added"), ("changed", "Changed"), ("fixed", "Fixed"), ("other", "Other")]
    for key, title in heading_map:
        items = categories[key]
        if items:
            md_lines.append(f"### {title}")
            for item in items:
                md_lines.append(f"- {item}")
            md_lines.append("")

    return {
        "since": ref_since,
        "range": rev_range,
        "commit_count": len(commits),
        "categories": categories,
        "markdown": "\n".join(md_lines).strip(),
    }


def scan_build_dir(
    build_dir: Path,
    required_files: list[str],
    max_asset_mb: float,
    check_todos: bool,
    write_checksums: bool,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, str]]:
    warnings: list[dict[str, Any]] = []
    checksums: dict[str, str] = {}
    metrics: dict[str, Any] = {
        "build_dir": str(build_dir),
        "file_count": 0,
        "total_bytes": 0,
        "total_mb": 0.0,
        "artifact_count": 0,
        "todo_hits": 0,
        "oversized_files": 0,
    }

    if not build_dir.exists() or not build_dir.is_dir():
        warnings.append(
            {
                "severity": "error",
                "category": "missing_build_dir",
                "path": str(build_dir),
                "message": "Build directory does not exist or is not a directory.",
            }
        )
        return metrics, warnings, checksums

    max_bytes = int(max_asset_mb * 1024 * 1024)
    seen_dev_dirs: set[str] = set()

    for current_root, dirnames, filenames in os.walk(build_dir):
        root_path = Path(current_root)
        # Flag leaked dev directories and avoid descending into .git/huge caches
        for dname in list(dirnames):
            if dname in DEV_DIR_NAMES or dname.endswith(".dSYM"):
                rel_dir = _norm_rel(root_path / dname, build_dir)
                if rel_dir not in seen_dev_dirs:
                    seen_dev_dirs.add(rel_dir)
                    warnings.append(
                        {
                            "severity": "error",
                            "category": "dev_dir_leak",
                            "path": rel_dir,
                            "message": f"Development or debug directory leaked into build: {rel_dir}",
                        }
                    )
                if dname == ".git":
                    dirnames.remove(dname)

        for fname in sorted(filenames):
            fpath = root_path / fname
            if fpath.is_symlink():
                continue
            rel = _norm_rel(fpath, build_dir)
            if fname == "SHA256SUMS.txt":
                continue

            size = fpath.stat().st_size
            metrics["file_count"] += 1
            metrics["total_bytes"] += size

            if _matches_any(fname, SECRET_PATTERNS):
                warnings.append(
                    {
                        "severity": "error",
                        "category": "secret_leak",
                        "path": rel,
                        "message": f"Potential secret or dev credential file in build: {rel}",
                    }
                )
            elif _matches_any(fname, DEBUG_TEMP_PATTERNS):
                warnings.append(
                    {
                        "severity": "warning",
                        "category": "debug_temp_file",
                        "path": rel,
                        "message": f"Stray debug or temporary file in build: {rel}",
                    }
                )

            ext = fpath.suffix.lower()
            if ext in UNOPTIMIZED_EXTENSIONS:
                warnings.append(
                    {
                        "severity": "warning",
                        "category": "unoptimized_asset",
                        "path": rel,
                        "message": f"Unoptimized/source asset extension ({ext}) in build: {rel}",
                    }
                )

            if size > max_bytes:
                metrics["oversized_files"] += 1
                size_mb = round(size / (1024 * 1024), 2)
                warnings.append(
                    {
                        "severity": "warning",
                        "category": "oversized_asset",
                        "path": rel,
                        "message": f"File exceeds {max_asset_mb} MB limit ({size_mb} MB): {rel}",
                    }
                )

            if check_todos and ext in TEXT_SCAN_EXTENSIONS and size <= 2 * 1024 * 1024:
                try:
                    text = fpath.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    text = ""
                todo_matches = TODO_RE.findall(text)
                if todo_matches:
                    metrics["todo_hits"] += len(todo_matches)
                    warnings.append(
                        {
                            "severity": "warning",
                            "category": "todo_marker",
                            "path": rel,
                            "message": f"Found {len(todo_matches)} TODO/FIXME marker(s) in {rel}",
                        }
                    )
                debug_matches = DEBUG_FLAG_RE.findall(text)
                if debug_matches:
                    warnings.append(
                        {
                            "severity": "error",
                            "category": "debug_flag",
                            "path": rel,
                            "message": f"Hardcoded debug/cheat flag enabled in {rel}",
                        }
                    )

            checksums[rel] = _sha256_file(fpath)

    for req in required_files:
        req_path = build_dir / req
        if not req_path.exists():
            warnings.append(
                {
                    "severity": "error",
                    "category": "missing_required",
                    "path": req,
                    "message": f"Required release file missing: {req}",
                }
            )
        elif req_path.is_file() and req_path.stat().st_size == 0:
            warnings.append(
                {
                    "severity": "error",
                    "category": "empty_required",
                    "path": req,
                    "message": f"Required release file is empty: {req}",
                }
            )

    metrics["total_mb"] = round(metrics["total_bytes"] / (1024 * 1024), 2)
    metrics["artifact_count"] = len(checksums)

    if write_checksums and checksums:
        sums_path = build_dir / "SHA256SUMS.txt"
        lines = [f"{digest}  {rel}" for rel, digest in sorted(checksums.items())]
        sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        metrics["checksums_file"] = str(sums_path)

    return metrics, warnings, checksums


def make_pitch_option(report: dict[str, Any], version: str | None) -> dict[str, Any]:
    metrics = report["metrics"]
    warnings = report["warnings"]
    errors = [w for w in warnings if w["severity"] == "error"]
    warns = [w for w in warnings if w["severity"] == "warning"]
    label_ver = version or metrics.get("git_commit") or "candidate"

    lines = [
        f"Release candidate: {label_ver}",
        f"Status: {'PASS' if report['passed'] else 'BLOCKED'} ({len(errors)} error(s), {len(warns)} warning(s))",
    ]
    if "file_count" in metrics:
        lines.append(f"Build: {metrics['file_count']} file(s), {metrics['total_mb']} MB")
    if metrics.get("git_commit"):
        clean_str = "clean" if metrics.get("git_clean") else "DIRTY"
        lines.append(f"Git: {metrics.get('git_branch')} @ {metrics['git_commit']} ({clean_str})")
    if warnings:
        lines.append("")
        lines.append("Warnings:")
        for w in warnings[:10]:
            lines.append(f"- [{w['severity'].upper()}] {w['message']}")
        if len(warnings) > 10:
            lines.append(f"- ... and {len(warnings) - 10} more")
    if report.get("changelog") and report["changelog"].get("markdown"):
        lines.append("")
        lines.append("Changelog draft:")
        lines.append(report["changelog"]["markdown"])

    return {
        "id": f"rc-{re.sub(r'[^a-zA-Z0-9._-]+', '-', str(label_ver)).strip('-') or 'candidate'}",
        "label": f"Approve release {label_ver}",
        "note": f"{len(errors)} errors, {len(warns)} warnings, {metrics.get('total_mb', 0)} MB",
        "text": "\n".join(lines),
    }


def run_preflight(
    build_dir: Path | None = None,
    repo: Path | None = None,
    required_files: list[str] | None = None,
    max_asset_mb: float = 50.0,
    check_todos: bool = False,
    include_changelog: bool = False,
    since: str | None = None,
    version: str | None = None,
    write_checksums: bool = False,
) -> dict[str, Any]:
    warnings: list[dict[str, Any]] = []
    metrics: dict[str, Any] = {}
    checksums: dict[str, str] = {}
    changelog: dict[str, Any] | None = None

    if build_dir is not None:
        b_metrics, b_warnings, checksums = scan_build_dir(
            build_dir=build_dir,
            required_files=required_files or [],
            max_asset_mb=max_asset_mb,
            check_todos=check_todos,
            write_checksums=write_checksums,
        )
        metrics.update(b_metrics)
        warnings.extend(b_warnings)

    if repo is not None:
        g_info, g_warnings = inspect_git(repo, expected_version=version)
        metrics["git_is_repo"] = g_info["is_repo"]
        metrics["git_clean"] = g_info["clean"]
        metrics["git_branch"] = g_info["branch"]
        metrics["git_commit"] = g_info["commit"]
        metrics["git_latest_tag"] = g_info["latest_tag"]
        metrics["git_dirty_files"] = g_info["dirty_files"]
        warnings.extend(g_warnings)
        if include_changelog and g_info["is_repo"]:
            changelog = build_changelog(repo, since=since)
            metrics["changelog_commits"] = changelog["commit_count"]

    error_count = sum(1 for w in warnings if w["severity"] == "error")
    warning_count = sum(1 for w in warnings if w["severity"] == "warning")
    metrics["error_count"] = error_count
    metrics["warning_count"] = warning_count

    report: dict[str, Any] = {
        "passed": error_count == 0,
        "metrics": metrics,
        "warnings": warnings,
        "checksums": checksums,
        "changelog": changelog,
    }
    report["pitch_option"] = make_pitch_option(report, version=version)
    return report


def run_self_test() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="blenz_release_selftest_"))
    try:
        repo = tmp / "repo"
        build = tmp / "build"
        repo.mkdir()
        build.mkdir()

        # Set up a tiny git repo with a tag and 3 categorized commits
        for cmd in (
            ["init"],
            ["config", "user.email", "test@example.com"],
            ["config", "user.name", "Test User"],
        ):
            code, _, err = _run_git(repo, cmd)
            assert code == 0, f"git {cmd} failed: {err}"

        (repo / "README.md").write_text("hello\n", encoding="utf-8")
        _run_git(repo, ["add", "."])
        _run_git(repo, ["commit", "-m", "chore: initial commit"])
        _run_git(repo, ["tag", "v0.1.0"])

        (repo / "a.txt").write_text("1\n", encoding="utf-8")
        _run_git(repo, ["add", "."])
        _run_git(repo, ["commit", "-m", "feat: add flashlight battery"])

        (repo / "b.txt").write_text("2\n", encoding="utf-8")
        _run_git(repo, ["add", "."])
        _run_git(repo, ["commit", "-m", "fix: prevent soft lock at basement door"])

        (repo / "c.txt").write_text("3\n", encoding="utf-8")
        _run_git(repo, ["add", "."])
        _run_git(repo, ["commit", "-m", "balance: lower footstep volume"])

        # Populate build directory with clean + bad files
        (build / "game.exe").write_bytes(b"MZ" + b"\x00" * 64)
        (build / ".env").write_text("API_KEY=secret\n", encoding="utf-8")
        (build / "game.pdb").write_bytes(b"symbols")
        (build / "scratch.tmp").write_text("temp", encoding="utf-8")
        (build / "big.bin").write_bytes(b"x" * (2 * 1024 * 1024))
        (build / "script.gd").write_text("# TODO: remove\nconst GOD_MODE = true\n", encoding="utf-8")

        report = run_preflight(
            build_dir=build,
            repo=repo,
            required_files=["game.exe", "game.pck"],
            max_asset_mb=1.0,
            check_todos=True,
            include_changelog=True,
            version="v0.2.0",
            write_checksums=True,
        )

        categories = {w["category"] for w in report["warnings"]}
        assert not report["passed"], "Expected preflight to fail on leaked/missing files"
        assert "secret_leak" in categories, f"Missing secret_leak in {categories}"
        assert "debug_temp_file" in categories, f"Missing debug_temp_file in {categories}"
        assert "oversized_asset" in categories, f"Missing oversized_asset in {categories}"
        assert "todo_marker" in categories, f"Missing todo_marker in {categories}"
        assert "debug_flag" in categories, f"Missing debug_flag in {categories}"
        assert "missing_required" in categories, f"Missing missing_required in {categories}"
        assert report["metrics"]["git_clean"] is True
        assert report["metrics"]["artifact_count"] == 6
        assert "game.exe" in report["checksums"]
        assert len(report["checksums"]["game.exe"]) == 64
        assert (build / "SHA256SUMS.txt").exists()
        assert report["changelog"]["since"] == "v0.1.0"
        assert len(report["changelog"]["categories"]["added"]) == 1
        assert len(report["changelog"]["categories"]["fixed"]) == 1
        assert len(report["changelog"]["categories"]["changed"]) == 1
        assert "pitch_option" in report and report["pitch_option"]["text"]

        # Clean build verification
        clean_build = tmp / "clean_build"
        clean_build.mkdir()
        (clean_build / "game.exe").write_bytes(b"MZ" + b"\x00" * 32)
        (clean_build / "game.pck").write_bytes(b"GDPC" + b"\x00" * 32)
        clean_report = run_preflight(
            build_dir=clean_build,
            repo=repo,
            required_files=["game.exe", "game.pck"],
            max_asset_mb=10.0,
            check_todos=True,
        )
        assert clean_report["passed"] is True, f"Expected clean build to pass: {clean_report['warnings']}"
        assert clean_report["metrics"]["error_count"] == 0
        assert clean_report["metrics"]["warning_count"] == 0

        print("SELF-TEST PASSED: all preflight checks, checksums, changelog, and pitch_option verified.")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Game release preflight scanner (stdlib only) for blenz-game-release."
    )
    parser.add_argument("--build-dir", type=Path, help="Path to exported build directory to scan.")
    parser.add_argument("--repo", type=Path, help="Path to git repository to inspect.")
    parser.add_argument(
        "--require",
        action="append",
        default=[],
        help="Relative file path required inside --build-dir (repeatable).",
    )
    parser.add_argument(
        "--max-asset-mb",
        type=float,
        default=50.0,
        help="Warn on files larger than this size in MB (default: 50).",
    )
    parser.add_argument(
        "--check-todos",
        action="store_true",
        help="Scan text/script files in --build-dir for TODO/FIXME markers and hardcoded debug flags.",
    )
    parser.add_argument(
        "--changelog",
        action="store_true",
        help="Generate a categorized changelog draft from git log.",
    )
    parser.add_argument(
        "--since",
        type=str,
        default=None,
        help="Git tag or ref to start changelog from (default: latest reachable tag).",
    )
    parser.add_argument(
        "--version",
        type=str,
        default=None,
        help="Expected release version (e.g. v1.0.0) for tag check and pitch label.",
    )
    parser.add_argument(
        "--write-checksums",
        action="store_true",
        help="Write SHA256SUMS.txt into --build-dir.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write JSON report in addition to stdout.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in self-test in a temporary directory and exit.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.self_test:
        return run_self_test()

    if args.build_dir is None and args.repo is None:
        print("Error: provide at least --build-dir or --repo (or run --self-test).", file=sys.stderr)
        return 2

    report = run_preflight(
        build_dir=args.build_dir,
        repo=args.repo,
        required_files=args.require,
        max_asset_mb=args.max_asset_mb,
        check_todos=args.check_todos,
        include_changelog=args.changelog,
        since=args.since,
        version=args.version,
        write_checksums=args.write_checksums,
    )

    payload = json.dumps(report, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
