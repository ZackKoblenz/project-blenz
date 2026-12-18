#!/usr/bin/env python3
"""Validate and aggregate game playtest JSON/JSONL runs into a Markdown bug report
and a Project Blenz metrics/warnings JSON payload.

Python 3 stdlib only.
"""

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VALID_STATUSES = {"pass", "fail", "error", "skip"}


def load_run(path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[str]]:
    """Load a JSON or JSONL playtest run. Returns (meta, scenarios, parse_warnings)."""
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError(f"Empty playtest input file: {path}")

    meta: Dict[str, Any] = {}
    scenarios: List[Dict[str, Any]] = []
    warnings: List[str] = []

    if path.suffix.lower() == ".jsonl":
        for idx, line in enumerate(raw.splitlines(), start=1):
            text = line.strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError as exc:
                warnings.append(f"Line {idx}: invalid JSON ({exc.msg})")
                continue
            if not isinstance(obj, dict):
                warnings.append(f"Line {idx}: expected JSON object, got {type(obj).__name__}")
                continue
            if obj.get("type") == "meta" or ("scenarios" not in obj and "status" not in obj and "run_id" in obj):
                meta.update(obj)
            else:
                scenarios.append(obj)
        return meta, scenarios, warnings

    # Standard JSON file
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc

    if isinstance(data, list):
        for idx, item in enumerate(data, start=1):
            if isinstance(item, dict):
                scenarios.append(item)
            else:
                warnings.append(f"Entry {idx}: expected object, got {type(item).__name__}")
    elif isinstance(data, dict):
        meta = {k: v for k, v in data.items() if k != "scenarios"}
        raw_scenarios = data.get("scenarios", [])
        if not isinstance(raw_scenarios, list):
            raise ValueError("'scenarios' field must be a list")
        for idx, item in enumerate(raw_scenarios, start=1):
            if isinstance(item, dict):
                scenarios.append(item)
            else:
                warnings.append(f"Scenario {idx}: expected object, got {type(item).__name__}")
    else:
        raise ValueError("Top-level JSON must be an object or array")

    return meta, scenarios, warnings


def _as_str_list(value: Any, field: str, scen_label: str, warnings: List[str]) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(v) for v in value]
    warnings.append(f"{scen_label}: '{field}' should be a list, got {type(value).__name__}")
    return []


def _as_float_list(value: Any, field: str, scen_label: str, warnings: List[str]) -> List[float]:
    if value is None:
        return []
    if not isinstance(value, list):
        warnings.append(f"{scen_label}: '{field}' should be a list of numbers")
        return []
    out: List[float] = []
    for v in value:
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append(float(v))
        else:
            warnings.append(f"{scen_label}: non-numeric entry in '{field}' ignored")
    return out


def aggregate_run(
    meta: Dict[str, Any],
    scenarios: List[Dict[str, Any]],
    parse_warnings: List[str],
    fps_threshold: float = 30.0,
    check_files: bool = False,
    base_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate scenario records and compute metrics, warnings, and triaged bugs."""
    warnings: List[str] = list(parse_warnings)
    normalized: List[Dict[str, Any]] = []
    bugs: List[Dict[str, Any]] = []
    all_fps: List[float] = []
    all_screenshots: List[str] = []

    passed = 0
    failed = 0
    skipped = 0
    error_count = 0
    softlock_count = 0
    save_loss_count = 0
    fps_drop_count = 0
    total_duration = 0.0

    for idx, raw in enumerate(scenarios, start=1):
        sid = str(raw.get("id") or raw.get("name") or f"scenario-{idx}")
        name = str(raw.get("name") or sid)
        status = str(raw.get("status") or "").strip().lower()
        if status not in VALID_STATUSES:
            warnings.append(f"{name}: invalid or missing status '{status}', treating as 'error'")
            status = "error"

        duration = raw.get("duration_s", 0.0)
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration < 0:
            warnings.append(f"{name}: invalid duration_s '{duration}', defaulting to 0.0")
            duration = 0.0
        duration = float(duration)
        total_duration += duration

        errors = _as_str_list(raw.get("errors"), "errors", name, warnings)
        repro = _as_str_list(raw.get("repro_steps"), "repro_steps", name, warnings)
        screenshots = _as_str_list(raw.get("screenshots"), "screenshots", name, warnings)
        scen_warnings = _as_str_list(raw.get("warnings"), "warnings", name, warnings)
        softlock = bool(raw.get("softlock", False))
        save_loss = bool(raw.get("save_loss", False))

        fps_samples = _as_float_list(raw.get("fps_samples"), "fps_samples", name, warnings)
        min_fps_val = raw.get("min_fps")
        if isinstance(min_fps_val, (int, float)) and not isinstance(min_fps_val, bool):
            min_fps = float(min_fps_val)
            if not fps_samples:
                fps_samples = [min_fps]
        else:
            min_fps = min(fps_samples) if fps_samples else None

        all_fps.extend(fps_samples)
        drops_in_scen = sum(1 for f in fps_samples if f < fps_threshold)
        explicit_drops = raw.get("fps_drops")
        if isinstance(explicit_drops, int) and not isinstance(explicit_drops, bool) and explicit_drops > drops_in_scen:
            drops_in_scen = explicit_drops

        if check_files:
            for shot in screenshots:
                p = Path(shot)
                if not p.is_absolute() and base_dir is not None:
                    p = base_dir / p
                if not p.is_file():
                    warnings.append(f"{name}: missing screenshot file '{shot}'")

        all_screenshots.extend(screenshots)
        error_count += len(errors)
        if softlock:
            softlock_count += 1
        if save_loss:
            save_loss_count += 1
        fps_drop_count += drops_in_scen

        # Treat unhandled errors, softlocks, or save loss as failed even if status said pass
        effective_status = status
        if status == "pass" and (errors or softlock or save_loss):
            warnings.append(f"{name}: marked 'pass' despite errors/softlock/save_loss; promoting to 'fail'")
            effective_status = "fail"

        if effective_status == "pass":
            passed += 1
        elif effective_status == "skip":
            skipped += 1
        else:
            failed += 1

        # Classify bugs
        severity: Optional[str] = None
        reasons: List[str] = []
        if softlock:
            severity = "blocker"
            reasons.append("softlock detected")
        if save_loss:
            severity = "blocker"
            reasons.append("save/load data loss")
        if errors:
            severity = "blocker"
            reasons.append(f"{len(errors)} error(s)/exception(s)")
        if effective_status in ("fail", "error") and severity is None:
            severity = "major"
            reasons.append(f"scenario {effective_status}")
        if drops_in_scen > 0:
            if severity is None:
                severity = "major"
            reasons.append(f"{drops_in_scen} FPS sample(s) below {fps_threshold:g}")
        if scen_warnings:
            if severity is None:
                severity = "minor"
            reasons.extend(scen_warnings)

        entry = {
            "id": sid,
            "name": name,
            "status": effective_status,
            "duration_s": round(duration, 3),
            "errors": errors,
            "softlock": softlock,
            "save_loss": save_loss,
            "fps_drops": drops_in_scen,
            "min_fps": round(min_fps, 2) if min_fps is not None else None,
            "screenshots": screenshots,
            "repro_steps": repro,
            "warnings": scen_warnings,
            "severity": severity,
        }
        normalized.append(entry)

        if severity is not None:
            bugs.append({
                "scenario_id": sid,
                "scenario": name,
                "severity": severity,
                "summary": "; ".join(reasons),
                "errors": errors,
                "repro_steps": repro,
                "screenshots": screenshots,
            })

    total = len(normalized)
    executed = total - skipped
    pass_rate = round((passed / executed) * 100.0, 2) if executed > 0 else 0.0
    overall_min_fps = round(min(all_fps), 2) if all_fps else None
    overall_avg_fps = round(sum(all_fps) / len(all_fps), 2) if all_fps else None

    if total == 0:
        warnings.append("No playtest scenarios found in input.")
    if softlock_count > 0:
        warnings.append(f"BLOCKER: {softlock_count} softlock(s) detected.")
    if save_loss_count > 0:
        warnings.append(f"BLOCKER: {save_loss_count} save-loss failure(s) detected.")
    if error_count > 0:
        warnings.append(f"BLOCKER: {error_count} unhandled error(s)/exception(s) logged.")
    if fps_drop_count > 0:
        warnings.append(
            f"Performance: {fps_drop_count} FPS sample(s) dropped below {fps_threshold:g} FPS"
            + (f" (min {overall_min_fps:g} FPS)." if overall_min_fps is not None else ".")
        )
    if failed > 0:
        warnings.append(f"{failed} of {executed} executed scenario(s) failed.")

    metrics = {
        "scenarios_total": total,
        "scenarios_passed": passed,
        "scenarios_failed": failed,
        "scenarios_skipped": skipped,
        "pass_rate_pct": pass_rate,
        "errors": error_count,
        "softlocks": softlock_count,
        "save_loss": save_loss_count,
        "fps_drops": fps_drop_count,
        "fps_threshold": fps_threshold,
        "min_fps": overall_min_fps,
        "avg_fps": overall_avg_fps,
        "screenshots": len(all_screenshots),
        "duration_s": round(total_duration, 3),
    }

    return {
        "meta": {
            "run_id": str(meta.get("run_id") or datetime.now(timezone.utc).strftime("playtest-%Y%m%d-%H%M%S")),
            "build": str(meta.get("build") or meta.get("version") or "unknown"),
            "engine": str(meta.get("engine") or "unknown"),
            "seed": meta.get("seed"),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "metrics": metrics,
        "warnings": warnings,
        "bugs": bugs,
        "scenarios": normalized,
        "screenshots": all_screenshots,
    }


def render_markdown(report: Dict[str, Any]) -> str:
    """Render aggregated playtest results as a clean Markdown bug report."""
    meta = report["meta"]
    m = report["metrics"]
    lines: List[str] = [
        f"# Playtest Report: {meta['run_id']}",
        "",
        f"- **Build:** `{meta['build']}` | **Engine:** `{meta['engine']}`"
        + (f" | **Seed:** `{meta['seed']}`" if meta.get("seed") is not None else ""),
        f"- **Generated:** {meta['generated_at']}",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Scenarios | {m['scenarios_passed']} passed / {m['scenarios_failed']} failed / {m['scenarios_skipped']} skipped ({m['scenarios_total']} total) |",
        f"| Pass rate | {m['pass_rate_pct']}% |",
        f"| Errors / exceptions | {m['errors']} |",
        f"| Softlocks | {m['softlocks']} |",
        f"| Save-loss failures | {m['save_loss']} |",
        f"| FPS drops (< {m['fps_threshold']:g}) | {m['fps_drops']} |",
        f"| Min / Avg FPS | {m['min_fps'] if m['min_fps'] is not None else 'n/a'} / {m['avg_fps'] if m['avg_fps'] is not None else 'n/a'} |",
        f"| Screenshots | {m['screenshots']} |",
        f"| Total duration | {m['duration_s']} s |",
        "",
    ]

    if report["warnings"]:
        lines.append("## Warnings")
        lines.append("")
        for w in report["warnings"]:
            lines.append(f"- {w}")
        lines.append("")

    severity_order = {"blocker": 0, "major": 1, "minor": 2}
    bugs = sorted(report["bugs"], key=lambda b: severity_order.get(b["severity"], 9))

    lines.append("## Triaged Findings")
    lines.append("")
    if not bugs:
        lines.append("No bugs, softlocks, or performance regressions recorded.")
        lines.append("")
    else:
        for b in bugs:
            tag = b["severity"].upper()
            lines.append(f"### [{tag}] {b['scenario']} (`{b['scenario_id']}`)")
            lines.append("")
            lines.append(f"- **Summary:** {b['summary']}")
            if b["errors"]:
                lines.append("- **Errors:**")
                for err in b["errors"]:
                    lines.append(f"  - `{err}`")
            if b["repro_steps"]:
                lines.append("- **Repro steps:**")
                for i, step in enumerate(b["repro_steps"], start=1):
                    lines.append(f"  {i}. {step}")
            if b["screenshots"]:
                lines.append("- **Screenshots:** " + ", ".join(f"`{s}`" for s in b["screenshots"]))
            lines.append("")

    if report["screenshots"]:
        lines.append("## Captured Screenshots")
        lines.append("")
        for shot in report["screenshots"]:
            lines.append(f"- `{shot}`")
        lines.append("")

    lines.append("## Needs Human Playtest")
    lines.append("")
    lines.append("- Game feel, controls responsiveness, pacing, difficulty balance, and audio mix.")
    lines.append("")

    return "\n".join(lines)


def build_blenz_payload(
    report: Dict[str, Any],
    md_path: Optional[Path] = None,
    blenz_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Build Project Blenz pitch + metrics/warnings JSON."""
    meta = report["meta"]
    m = report["metrics"]
    warnings = report["warnings"]
    blockers = [b for b in report["bugs"] if b["severity"] == "blocker"]

    def _rel(target: Path) -> str:
        if blenz_path is not None:
            try:
                return os.path.relpath(target, blenz_path.parent).replace("\\", "/")
            except ValueError:
                pass
        return str(target).replace("\\", "/")

    options: List[Dict[str, Any]] = []
    summary_text = (
        f"Build {meta['build']} ({meta['engine']}): "
        f"{m['scenarios_passed']}/{m['scenarios_total']} passed ({m['pass_rate_pct']}%), "
        f"{m['errors']} errors, {m['softlocks']} softlocks, {m['fps_drops']} FPS drops."
    )
    if md_path is not None:
        options.append({
            "id": "playtest-report",
            "label": "Full playtest bug report",
            "file": _rel(md_path),
            "note": summary_text,
        })
    else:
        options.append({
            "id": "playtest-summary",
            "label": "Playtest summary",
            "text": summary_text,
            "note": f"{len(blockers)} blocker(s)",
        })

    for idx, shot in enumerate(report["screenshots"][:6], start=1):
        options.append({
            "id": f"screenshot-{idx}",
            "label": Path(shot).name,
            "file": shot.replace("\\", "/"),
            "note": "Captured during automated playtest",
        })

    if blockers:
        question = f"{len(blockers)} ship-blocker(s) found. Triage or confirm fixes before release?"
    elif m["scenarios_failed"] > 0 or warnings:
        question = "Non-blocking issues found. Ship as patch-later or fix before release?"
    else:
        question = "All automated playtest scenarios passed. Ready for human playtest?"

    return {
        "id": meta["run_id"],
        "title": f"Playtest: {meta['build']} ({meta['run_id']})",
        "question": question,
        "metrics": m,
        "warnings": warnings,
        "options": options,
    }


def run_self_test() -> int:
    """Run built-in verification covering JSON, JSONL, validation, Markdown, and Blenz output."""
    sample_jsonl = "\n".join([
        json.dumps({"type": "meta", "run_id": "test-run-01", "build": "v0.4.2", "engine": "godot4", "seed": 42}),
        json.dumps({
            "id": "happy-path",
            "name": "Happy path core loop",
            "status": "pass",
            "duration_s": 8.5,
            "fps_samples": [60, 59, 60],
            "screenshots": ["shots/happy_01.png"],
        }),
        json.dumps({
            "id": "fuzz-night-1",
            "name": "Input fuzzing night 1",
            "status": "fail",
            "duration_s": 15.2,
            "softlock": True,
            "errors": ["NullReferenceException in Door.interact()"],
            "fps_samples": [60, 24, 18, 55],
            "screenshots": ["shots/fuzz_softlock.png"],
            "repro_steps": ["Run seed 42", "Interact while pausing"],
        }),
        json.dumps({
            "id": "save-load",
            "name": "Save and load integrity",
            "status": "pass",
            "duration_s": 4.0,
            "save_loss": True,
        }),
        json.dumps({
            "id": "skip-vr",
            "name": "VR headset check",
            "status": "skip",
            "duration_s": 0.0,
        }),
        "{broken json line",
    ])

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        jsonl_file = tmp_path / "run.jsonl"
        jsonl_file.write_text(sample_jsonl, encoding="utf-8")

        meta, scenarios, parse_warnings = load_run(jsonl_file)
        assert meta["run_id"] == "test-run-01", meta
        assert len(scenarios) == 4, len(scenarios)
        assert any("invalid JSON" in w for w in parse_warnings), parse_warnings

        report = aggregate_run(meta, scenarios, parse_warnings, fps_threshold=30.0)
        m = report["metrics"]
        assert m["scenarios_total"] == 4, m
        assert m["scenarios_passed"] == 1, m
        assert m["scenarios_failed"] == 2, m  # fuzz-night-1 + promoted save-load
        assert m["scenarios_skipped"] == 1, m
        assert m["pass_rate_pct"] == 33.33, m
        assert m["errors"] == 1, m
        assert m["softlocks"] == 1, m
        assert m["save_loss"] == 1, m
        assert m["fps_drops"] == 2, m
        assert m["min_fps"] == 18.0, m
        assert m["screenshots"] == 2, m

        md = render_markdown(report)
        assert "# Playtest Report: test-run-01" in md
        assert "[BLOCKER] Input fuzzing night 1" in md
        assert "NullReferenceException in Door.interact()" in md
        assert "## Needs Human Playtest" in md

        blenz = build_blenz_payload(report, md_path=tmp_path / "report.md", blenz_path=tmp_path / "pitch.json")
        assert blenz["metrics"]["softlocks"] == 1
        assert any("BLOCKER" in w for w in blenz["warnings"])
        assert len(blenz["options"]) == 3  # report + 2 screenshots

        # Also verify standard JSON object input
        json_file = tmp_path / "run.json"
        json_file.write_text(
            json.dumps({
                "run_id": "json-clean",
                "build": "v1.0.0",
                "scenarios": [{"id": "boot", "name": "Boot test", "status": "pass", "duration_s": 1.2, "fps_samples": [60, 60]}],
            }),
            encoding="utf-8",
        )
        j_meta, j_scen, j_warn = load_run(json_file)
        j_rep = aggregate_run(j_meta, j_scen, j_warn, fps_threshold=30.0)
        assert j_rep["metrics"]["pass_rate_pct"] == 100.0
        assert j_rep["warnings"] == []

    print("SELF-TEST PASSED")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate and aggregate a JSON/JSONL playtest run into Markdown and Project Blenz JSON."
    )
    parser.add_argument("input", nargs="?", help="Path to playtest run .json or .jsonl file")
    parser.add_argument("--md", help="Write Markdown bug report to this file (prints to stdout if omitted)")
    parser.add_argument("--blenz", help="Write Project Blenz pitch JSON (with metrics and warnings) to this file")
    parser.add_argument("--fps-threshold", type=float, default=30.0, help="FPS below this counts as a drop (default: 30)")
    parser.add_argument("--check-files", action="store_true", help="Warn if referenced screenshot files do not exist")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-test and exit")
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_test()

    if not args.input:
        parser.error("Provide an input JSON/JSONL file or use --self-test")

    in_path = Path(args.input)
    if not in_path.is_file():
        print(f"Error: input file not found: {in_path}", file=sys.stderr)
        return 2

    try:
        meta, scenarios, parse_warnings = load_run(in_path)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    report = aggregate_run(
        meta,
        scenarios,
        parse_warnings,
        fps_threshold=args.fps_threshold,
        check_files=args.check_files,
        base_dir=in_path.parent,
    )

    md_text = render_markdown(report)
    md_path = Path(args.md) if args.md else None
    if md_path is not None:
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(md_text, encoding="utf-8")
    else:
        print(md_text)

    if args.blenz:
        blenz_path = Path(args.blenz)
        blenz_path.parent.mkdir(parents=True, exist_ok=True)
        payload = build_blenz_payload(report, md_path=md_path, blenz_path=blenz_path)
        blenz_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    has_blockers = any(b["severity"] == "blocker" for b in report["bugs"])
    return 1 if has_blockers or report["metrics"]["scenarios_failed"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
