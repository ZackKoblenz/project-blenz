#!/usr/bin/env python3
"""Compare baseline vs candidate game performance telemetry against budgets.

Accepts JSON or CSV inputs containing either per-frame `frame_ms` samples or
summary stats (`avg_ms`, `p95_ms`, `p99_ms`, `draw_calls`, `vram_mb`, `ram_mb`).
Outputs JSON with deltas, budget checks, and Project Blenz-ready `metrics` and
`warnings`.
"""

import argparse
import csv
import json
import math
import sys
import tempfile
from pathlib import Path


FRAME_LIST_KEYS = ("frame_ms", "frames_ms", "frame_times_ms")
SUMMARY_KEYS = ("avg_ms", "p95_ms", "p99_ms", "max_ms", "draw_calls", "vram_mb", "ram_mb", "cpu_ms", "gpu_ms")


def percentile(sorted_vals, pct):
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    rank = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    if lo == hi:
        return float(sorted_vals[lo])
    frac = rank - lo
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac)


def _to_float(val):
    if val is None or val == "":
        return None
    return float(val)


def _round(val, digits=2):
    if val is None:
        return None
    return round(float(val), digits)


def summarize_frames(frames):
    cleaned = [float(x) for x in frames if x is not None]
    if not cleaned:
        return {}
    cleaned.sort()
    avg_ms = sum(cleaned) / len(cleaned)
    p95_ms = percentile(cleaned, 95.0)
    p99_ms = percentile(cleaned, 99.0)
    return {
        "frame_count": len(cleaned),
        "avg_ms": avg_ms,
        "p95_ms": p95_ms,
        "p99_ms": p99_ms,
        "max_ms": cleaned[-1],
    }


def load_telemetry(path):
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".csv":
        return _load_csv(p)
    return _load_json(p)


def _load_json(path):
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    if isinstance(data, list):
        return _finalize_stats(summarize_frames(data))

    if not isinstance(data, dict):
        raise ValueError(f"Unsupported JSON structure in {path}")

    stats = {}
    for key in FRAME_LIST_KEYS:
        if key in data and isinstance(data[key], list):
            stats.update(summarize_frames(data[key]))
            break

    for key in SUMMARY_KEYS:
        if key in data and data[key] is not None:
            stats.setdefault(key, _to_float(data[key]))

    if "frame_count" in data and data["frame_count"] is not None:
        stats.setdefault("frame_count", int(data["frame_count"]))

    return _finalize_stats(stats)


def _load_csv(path):
    with path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    if not rows:
        raise ValueError(f"CSV file is empty: {path}")

    headers = {h.strip() for h in rows[0].keys() if h}
    stats = {}

    frame_col = next((k for k in FRAME_LIST_KEYS if k in headers), None)
    if frame_col:
        frames = [_to_float(r.get(frame_col)) for r in rows]
        frames = [f for f in frames if f is not None]
        stats.update(summarize_frames(frames))

        for col, agg in (("draw_calls", "avg"), ("cpu_ms", "avg"), ("gpu_ms", "avg"),
                         ("vram_mb", "max"), ("ram_mb", "max")):
            if col in headers:
                vals = [_to_float(r.get(col)) for r in rows]
                vals = [v for v in vals if v is not None]
                if vals:
                    stats[col] = (sum(vals) / len(vals)) if agg == "avg" else max(vals)
    else:
        row = rows[-1]
        for key in SUMMARY_KEYS:
            if key in headers and row.get(key) not in (None, ""):
                stats[key] = _to_float(row[key])

    return _finalize_stats(stats)


def _finalize_stats(stats):
    out = {}
    for key in ("frame_count", *SUMMARY_KEYS):
        if key in stats and stats[key] is not None:
            out[key] = int(stats[key]) if key == "frame_count" else _round(stats[key], 2)
    if out.get("avg_ms") and out["avg_ms"] > 0:
        out["avg_fps"] = _round(1000.0 / out["avg_ms"], 1)
    if out.get("p99_ms") and out["p99_ms"] > 0:
        out["one_percent_low_fps"] = _round(1000.0 / out["p99_ms"], 1)
    return out


def compute_delta(base_val, cand_val):
    if base_val is None or cand_val is None:
        return None
    diff = cand_val - base_val
    pct = (diff / base_val * 100.0) if base_val != 0 else None
    return {
        "diff": _round(diff, 2),
        "pct": _round(pct, 2) if pct is not None else None,
    }


def format_signed(val, suffix=""):
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.2f}{suffix}"


def evaluate_option_metrics(stats, budgets, deltas=None):
    """Build Project Blenz `metrics` and `warnings` for a single telemetry snapshot."""
    frame_budget = budgets["frame_budget_ms"]
    metrics = {}
    warnings = []

    if "avg_ms" in stats:
        avg_status = "warn" if stats["avg_ms"] > frame_budget else "ok"
        metrics["avg_ms"] = {"label": "Avg Frame", "value": stats["avg_ms"], "unit": "ms", "status": avg_status}
        if avg_status == "warn":
            warnings.append(f"Average frame time {stats['avg_ms']:.2f} ms exceeds {frame_budget:.2f} ms budget ({budgets['target_fps']:.0f} fps)")

    if "p95_ms" in stats:
        p95_status = "warn" if stats["p95_ms"] > frame_budget else "ok"
        metrics["p95_ms"] = {"label": "P95 Frame", "value": stats["p95_ms"], "unit": "ms", "status": p95_status}

    if "p99_ms" in stats:
        p99_over = stats["p99_ms"] > frame_budget
        p99_regressed = False
        if deltas and deltas.get("p99_ms") and deltas["p99_ms"]["pct"] is not None:
            p99_regressed = deltas["p99_ms"]["pct"] > budgets["p99_regression_pct"]
        p99_status = "warn" if (p99_over or p99_regressed) else "ok"
        metrics["p99_ms"] = {"label": "P99 Frame", "value": stats["p99_ms"], "unit": "ms", "status": p99_status}
        if "one_percent_low_fps" in stats:
            metrics["one_percent_low_fps"] = {
                "label": "1% Low",
                "value": stats["one_percent_low_fps"],
                "unit": "fps",
                "status": p99_status,
            }
        if p99_over:
            warnings.append(f"P99 frame time {stats['p99_ms']:.2f} ms exceeds {frame_budget:.2f} ms budget ({budgets['target_fps']:.0f} fps)")
        if p99_regressed:
            d = deltas["p99_ms"]
            warnings.append(
                f"P99 frame time regressed by {format_signed(d['pct'], '%')} ({format_signed(d['diff'], ' ms')}, limit +{budgets['p99_regression_pct']:.1f}%)"
            )

    if deltas and deltas.get("p99_ms") and deltas["p99_ms"]["pct"] is not None:
        d = deltas["p99_ms"]
        delta_status = "warn" if d["pct"] > budgets["p99_regression_pct"] else "ok"
        metrics["p99_delta"] = {
            "label": "P99 Delta",
            "value": format_signed(d["pct"], "%"),
            "status": delta_status,
        }

    if "draw_calls" in stats:
        dc_over = stats["draw_calls"] > budgets["max_draw_calls"]
        metrics["draw_calls"] = {
            "label": "Draw Calls",
            "value": int(round(stats["draw_calls"])),
            "status": "warn" if dc_over else "ok",
        }
        if dc_over:
            warnings.append(f"Draw calls {int(round(stats['draw_calls']))} exceed budget {budgets['max_draw_calls']}")

    if "vram_mb" in stats:
        vram_over = stats["vram_mb"] > budgets["max_vram_mb"]
        metrics["vram_mb"] = {
            "label": "VRAM",
            "value": stats["vram_mb"],
            "unit": "MB",
            "status": "warn" if vram_over else "ok",
        }
        if vram_over:
            warnings.append(f"VRAM {stats['vram_mb']:.1f} MB exceeds budget {budgets['max_vram_mb']:.0f} MB")

    if "ram_mb" in stats:
        ram_over = stats["ram_mb"] > budgets["max_ram_mb"]
        metrics["ram_mb"] = {
            "label": "RAM",
            "value": stats["ram_mb"],
            "unit": "MB",
            "status": "warn" if ram_over else "ok",
        }
        if ram_over:
            warnings.append(f"RAM {stats['ram_mb']:.1f} MB exceeds budget {budgets['max_ram_mb']:.0f} MB")

    return metrics, warnings


def compare_telemetry(baseline, candidate, target_fps=60.0, max_draw_calls=1500,
                      max_vram_mb=2048.0, max_ram_mb=4096.0, p99_regression_pct=5.0):
    frame_budget_ms = _round(1000.0 / target_fps, 2)
    budgets = {
        "target_fps": target_fps,
        "frame_budget_ms": frame_budget_ms,
        "max_draw_calls": max_draw_calls,
        "max_vram_mb": max_vram_mb,
        "max_ram_mb": max_ram_mb,
        "p99_regression_pct": p99_regression_pct,
    }

    deltas = {}
    for key in SUMMARY_KEYS:
        d = compute_delta(baseline.get(key), candidate.get(key))
        if d is not None:
            deltas[key] = d

    base_metrics, base_warnings = evaluate_option_metrics(baseline, budgets)
    cand_metrics, cand_warnings = evaluate_option_metrics(candidate, budgets, deltas=deltas)

    status = "fail" if cand_warnings else "pass"

    return {
        "status": status,
        "budgets": budgets,
        "baseline": baseline,
        "candidate": candidate,
        "deltas": deltas,
        "metrics": cand_metrics,
        "warnings": cand_warnings,
        "pitch_options": [
            {
                "id": "baseline",
                "label": "Baseline (current)",
                "current": True,
                "metrics": base_metrics,
                "warnings": base_warnings,
            },
            {
                "id": "candidate",
                "label": "Candidate",
                "metrics": cand_metrics,
                "warnings": cand_warnings,
            },
        ],
    }


def run_self_test():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # 1. Passing improvement from raw frame_ms JSON vs CSV
        base_json = tmp_dir / "base.json"
        base_json.write_text(json.dumps({
            "frame_ms": [14.0] * 90 + [15.5] * 8 + [16.2] * 2,
            "draw_calls": 1400,
            "vram_mb": 1800,
            "ram_mb": 2900,
        }), encoding="utf-8")

        cand_csv = tmp_dir / "cand.csv"
        with cand_csv.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["frame_ms", "draw_calls", "vram_mb", "ram_mb"])
            for ms in ([11.0] * 90 + [12.5] * 8 + [13.5] * 2):
                writer.writerow([ms, 950, 1650, 2800])

        res_pass = compare_telemetry(load_telemetry(base_json), load_telemetry(cand_csv))
        assert res_pass["status"] == "pass", f"Expected pass, got {res_pass}"
        assert res_pass["warnings"] == [], f"Expected no warnings, got {res_pass['warnings']}"
        assert res_pass["deltas"]["p99_ms"]["pct"] < 0, "Expected negative P99 delta on improvement"
        assert res_pass["metrics"]["draw_calls"]["status"] == "ok"

        # 2. Regression >5% P99 and budget breaches from summary JSON
        base_sum = tmp_dir / "base_sum.json"
        base_sum.write_text(json.dumps({
            "avg_ms": 11.0, "p95_ms": 13.0, "p99_ms": 14.0,
            "draw_calls": 1100, "vram_mb": 1700, "ram_mb": 3000,
        }), encoding="utf-8")

        cand_bad = tmp_dir / "cand_bad.json"
        cand_bad.write_text(json.dumps({
            "avg_ms": 13.0, "p95_ms": 16.0, "p99_ms": 18.2,
            "draw_calls": 1750, "vram_mb": 2400, "ram_mb": 4500,
        }), encoding="utf-8")

        res_fail = compare_telemetry(load_telemetry(base_sum), load_telemetry(cand_bad))
        assert res_fail["status"] == "fail", "Expected fail on regression and budget breaches"
        assert len(res_fail["warnings"]) == 5, f"Expected 5 warnings, got {res_fail['warnings']}"
        assert any("regressed" in w for w in res_fail["warnings"])
        assert any("Draw calls" in w for w in res_fail["warnings"])
        assert any("VRAM" in w for w in res_fail["warnings"])
        assert any("RAM" in w for w in res_fail["warnings"])
        assert res_fail["metrics"]["p99_ms"]["status"] == "warn"

        # 3. 120 fps budget check (8.33 ms)
        res_120 = compare_telemetry(
            {"avg_ms": 6.0, "p95_ms": 7.5, "p99_ms": 8.0},
            {"avg_ms": 6.2, "p95_ms": 8.0, "p99_ms": 8.6},
            target_fps=120.0,
        )
        assert res_120["budgets"]["frame_budget_ms"] == 8.33
        assert res_120["status"] == "fail"
        assert any("8.33 ms" in w for w in res_120["warnings"])

    print(json.dumps({"self_test": "passed", "checks": 3}))
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Compare baseline vs candidate game performance telemetry against budgets."
    )
    parser.add_argument("baseline", nargs="?", help="Path to baseline telemetry JSON or CSV")
    parser.add_argument("candidate", nargs="?", help="Path to candidate telemetry JSON or CSV")
    parser.add_argument("--target-fps", type=float, default=60.0, help="Target FPS (default: 60)")
    parser.add_argument("--max-draw-calls", type=int, default=1500, help="Max draw calls per frame (default: 1500)")
    parser.add_argument("--max-vram-mb", type=float, default=2048.0, help="Max VRAM in MB (default: 2048)")
    parser.add_argument("--max-ram-mb", type=float, default=4096.0, help="Max RAM in MB (default: 4096)")
    parser.add_argument("--regression-pct", type=float, default=5.0, help="Max allowed P99 regression %% (default: 5.0)")
    parser.add_argument("--output", help="Optional path to write output JSON")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-tests and exit")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.self_test:
        return run_self_test()

    if not args.baseline or not args.candidate:
        print("Error: baseline and candidate paths are required (or pass --self-test).", file=sys.stderr)
        return 2

    baseline = load_telemetry(args.baseline)
    candidate = load_telemetry(args.candidate)
    result = compare_telemetry(
        baseline,
        candidate,
        target_fps=args.target_fps,
        max_draw_calls=args.max_draw_calls,
        max_vram_mb=args.max_vram_mb,
        max_ram_mb=args.max_ram_mb,
        p99_regression_pct=args.regression_pct,
    )

    text = json.dumps(result, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
