#!/usr/bin/env python3
"""Audit game UI screenshots, target resolutions, safe areas, and WCAG contrast.

Stdlib-only (Python 3). Outputs JSON with `ui_review`, `metrics`, and `warnings`
ready to attach to Project Blenz pitch options.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any

PRESETS: dict[str, tuple[int, int]] = {
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "4k": (3840, 2160),
    "steam-deck": (1280, 800),
    "ultrawide": (2560, 1080),
    "mobile": (390, 844),
}

STANDARD_ASPECTS: list[tuple[str, float]] = [
    ("16:9", 16 / 9),
    ("16:10", 16 / 10),
    ("21:9", 64 / 27),
    ("32:9", 32 / 9),
    ("4:3", 4 / 3),
    ("3:2", 3 / 2),
    ("9:16", 9 / 16),
    ("9:19.5", 390 / 844),
]

ASPECT_TOLERANCE = 0.02


def parse_image_size(path: str | Path) -> tuple[int, int, str]:
    """Return (width, height, format) by parsing PNG or JPEG headers with struct."""
    with open(path, "rb") as f:
        header = f.read(24)
        if len(header) < 2:
            raise ValueError(f"File too small to be PNG or JPEG: {path}")

        # PNG: 8-byte signature + 4-byte IHDR length + b"IHDR" + >II width, height
        if header[:8] == b"\x89PNG\r\n\x1a\n":
            if len(header) < 24 or header[12:16] != b"IHDR":
                raise ValueError(f"Invalid PNG IHDR chunk: {path}")
            width, height = struct.unpack(">II", header[16:24])
            if width <= 0 or height <= 0:
                raise ValueError(f"Invalid PNG dimensions {width}x{height}: {path}")
            return width, height, "PNG"

        # JPEG: SOI 0xFFD8 followed by marker segments until SOF0..SOF15 (except DHT/DAC/JPG)
        if header[:2] == b"\xff\xd8":
            f.seek(2)
            sof_markers = {
                0xC0, 0xC1, 0xC2, 0xC3,
                0xC5, 0xC6, 0xC7,
                0xC9, 0xCA, 0xCB,
                0xCD, 0xCE, 0xCF,
            }
            while True:
                byte = f.read(1)
                if not byte:
                    break
                if byte != b"\xff":
                    continue
                marker = f.read(1)
                while marker == b"\xff":
                    marker = f.read(1)
                if not marker:
                    break
                code = marker[0]
                if code in (0x00, 0x01, 0xD8, 0xD9) or 0xD0 <= code <= 0xD7:
                    continue
                length_bytes = f.read(2)
                if len(length_bytes) < 2:
                    break
                (seg_len,) = struct.unpack(">H", length_bytes)
                if seg_len < 2:
                    raise ValueError(f"Corrupt JPEG segment length in {path}")
                if code in sof_markers:
                    sof = f.read(5)
                    if len(sof) < 5:
                        raise ValueError(f"Truncated JPEG SOF segment in {path}")
                    _, height, width = struct.unpack(">BHH", sof)
                    if width <= 0 or height <= 0:
                        raise ValueError(f"Invalid JPEG dimensions {width}x{height}: {path}")
                    return width, height, "JPEG"
                f.seek(seg_len - 2, os.SEEK_CUR)
            raise ValueError(f"JPEG SOF marker not found: {path}")

    raise ValueError(f"Unsupported image format (expected PNG or JPEG): {path}")


def aspect_info(width: int, height: int) -> dict[str, Any]:
    """Compute exact ratio, decimal value, and nearest standard aspect label."""
    ratio = width / height
    g = math.gcd(width, height)
    exact = f"{width // g}:{height // g}"
    matched_label = None
    for label, std_ratio in STANDARD_ASPECTS:
        if abs(ratio - std_ratio) / std_ratio <= ASPECT_TOLERANCE:
            matched_label = label
            break
    return {
        "ratio": round(ratio, 4),
        "exact": exact,
        "label": matched_label or exact,
        "is_standard": matched_label is not None,
    }


def compute_safe_areas(width: int, height: int) -> dict[str, dict[str, int]]:
    """Compute action-safe (5% inset) and title-safe (10% inset) bounding boxes."""
    ax = round(width * 0.05)
    ay = round(height * 0.05)
    tx = round(width * 0.10)
    ty = round(height * 0.10)
    return {
        "action_safe": {
            "inset_pct": 5,
            "x": ax,
            "y": ay,
            "width": width - 2 * ax,
            "height": height - 2 * ay,
        },
        "title_safe": {
            "inset_pct": 10,
            "x": tx,
            "y": ty,
            "width": width - 2 * tx,
            "height": height - 2 * ty,
        },
    }


def parse_hex_color(value: str) -> tuple[int, int, int]:
    """Parse #RGB or #RRGGBB hex string into (r, g, b) ints 0..255."""
    s = value.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"Invalid hex color: {value!r}")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    """WCAG 2.1 relative luminance."""
    def channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg_hex: str, bg_hex: str) -> dict[str, Any]:
    """Compute WCAG 2.1 contrast ratio and AA/AAA pass flags."""
    l1 = relative_luminance(parse_hex_color(fg_hex))
    l2 = relative_luminance(parse_hex_color(bg_hex))
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    ratio = (lighter + 0.05) / (darker + 0.05)
    return {
        "fg": fg_hex.strip(),
        "bg": bg_hex.strip(),
        "ratio": round(ratio, 2),
        "aa_normal": ratio >= 4.5,
        "aa_large": ratio >= 3.0,
        "aaa_normal": ratio >= 7.0,
        "aaa_large": ratio >= 4.5,
    }


def audit(
    image_paths: list[str],
    target_names: list[str],
    contrast_pairs: list[tuple[str, str]],
) -> dict[str, Any]:
    warnings: list[str] = []
    screenshots: list[dict[str, Any]] = []
    targets: list[dict[str, Any]] = []

    for name in target_names:
        key = name.strip().lower()
        if key not in PRESETS:
            raise ValueError(
                f"Unknown target preset {name!r}. Valid presets: {', '.join(PRESETS)}"
            )
        w, h = PRESETS[key]
        asp = aspect_info(w, h)
        targets.append({
            "preset": key,
            "width": w,
            "height": h,
            "aspect_ratio": asp["label"],
            "aspect_decimal": asp["ratio"],
            "safe_areas": compute_safe_areas(w, h),
        })

    for raw_path in image_paths:
        w, h, fmt = parse_image_size(raw_path)
        asp = aspect_info(w, h)
        safe = compute_safe_areas(w, h)
        entry = {
            "file": str(raw_path),
            "format": fmt,
            "width": w,
            "height": h,
            "aspect_ratio": asp["label"],
            "aspect_exact": asp["exact"],
            "aspect_decimal": asp["ratio"],
            "is_standard_aspect": asp["is_standard"],
            "safe_areas": safe,
        }
        screenshots.append(entry)

        # Low-resolution check (allow portrait mobile captures like 390x844)
        if w < 1280 and h < 720:
            warnings.append(
                f"Low-res capture: {raw_path} is {w}x{h} (below 1280x720 minimum)."
            )

        # Non-standard aspect ratio or odd-pixel fractional scaling check
        if not asp["is_standard"]:
            warnings.append(
                f"Non-standard aspect ratio: {raw_path} is {w}x{h} ({asp['exact']}, {asp['ratio']})."
            )
        if (w % 2 != 0) or (h % 2 != 0):
            warnings.append(
                f"Non-standard scaling (odd pixel dimension): {raw_path} is {w}x{h}."
            )

    covered_ratios = sorted({s["aspect_ratio"] for s in screenshots})
    missing_targets: list[dict[str, Any]] = []

    if targets and screenshots:
        for t in targets:
            t_ratio = t["aspect_decimal"]
            matched = any(
                abs(s["aspect_decimal"] - t_ratio) / t_ratio <= ASPECT_TOLERANCE
                for s in screenshots
            )
            if not matched:
                missing_targets.append({
                    "preset": t["preset"],
                    "resolution": f"{t['width']}x{t['height']}",
                    "aspect_ratio": t["aspect_ratio"],
                })
                warnings.append(
                    f"Missing target aspect ratio: no screenshot covers {t['preset']} "
                    f"({t['width']}x{t['height']}, {t['aspect_ratio']})."
                )
    elif targets and not screenshots:
        warnings.append(
            "No screenshots provided; computed safe-area bounds for target presets only."
        )

    contrast_results: list[dict[str, Any]] = []
    for fg, bg in contrast_pairs:
        res = contrast_ratio(fg, bg)
        contrast_results.append(res)
        if not res["aa_large"]:
            warnings.append(
                f"WCAG contrast fail (AA normal & large): {res['fg']} on {res['bg']} "
                f"is {res['ratio']}:1 (needs >= 3.0:1 large, >= 4.5:1 normal)."
            )
        elif not res["aa_normal"]:
            warnings.append(
                f"WCAG contrast fail (AA normal text): {res['fg']} on {res['bg']} "
                f"is {res['ratio']}:1 (needs >= 4.5:1; passes large text only)."
            )

    return {
        "ui_review": True,
        "metrics": {
            "screenshot_count": len(screenshots),
            "screenshots": screenshots,
            "targets": targets,
            "aspect_ratios_covered": covered_ratios,
            "missing_target_aspect_ratios": missing_targets,
            "contrast_checks": contrast_results,
        },
        "warnings": warnings,
    }


def run_self_test() -> None:
    """Verify PNG/JPEG header parsing, safe-area math, and WCAG contrast ratio."""
    # 1. PNG header parsing (synthetic minimal PNG signature + IHDR)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">IIBBBBB", 1920, 1080, 8, 6, 0, 0, 0)
        + b"\x00\x00\x00\x00"
    )
    # Minimal JPEG with SOI + APP0 + SOF0 (1280x800) + EOI
    jpeg_bytes = (
        b"\xff\xd8"
        + b"\xff\xe0" + struct.pack(">H", 4) + b"\x00\x00"
        + b"\xff\xc0" + struct.pack(">HBHH", 11, 8, 800, 1280) + b"\x00" * 4
        + b"\xff\xd9"
    )

    with tempfile.TemporaryDirectory() as tmp:
        png_path = Path(tmp) / "hud_1080p.png"
        jpg_path = Path(tmp) / "hud_deck.jpg"
        png_path.write_bytes(png_bytes)
        jpg_path.write_bytes(jpeg_bytes)

        w, h, fmt = parse_image_size(png_path)
        assert (w, h, fmt) == (1920, 1080, "PNG"), f"PNG parse failed: {(w, h, fmt)}"

        jw, jh, jfmt = parse_image_size(jpg_path)
        assert (jw, jh, jfmt) == (1280, 800, "JPEG"), f"JPEG parse failed: {(jw, jh, jfmt)}"

        # Full audit check with missing ultrawide target
        report = audit(
            [str(png_path), str(jpg_path)],
            ["1080p", "steam-deck", "ultrawide"],
            [("#FFFFFF", "#000000"), ("#777777", "#888888")],
        )
        assert report["ui_review"] is True
        assert len(report["metrics"]["missing_target_aspect_ratios"]) == 1
        assert report["metrics"]["missing_target_aspect_ratios"][0]["preset"] == "ultrawide"
        assert any("ultrawide" in w for w in report["warnings"])
        assert any("WCAG contrast fail" in w for w in report["warnings"])

    # 2. Safe-area math
    sa = compute_safe_areas(1920, 1080)
    assert sa["action_safe"] == {"inset_pct": 5, "x": 96, "y": 54, "width": 1728, "height": 972}, sa
    assert sa["title_safe"] == {"inset_pct": 10, "x": 192, "y": 108, "width": 1536, "height": 864}, sa

    # 3. WCAG contrast ratios
    bw = contrast_ratio("#FFFFFF", "#000000")
    assert bw["ratio"] == 21.0 and bw["aaa_normal"] is True, bw

    same = contrast_ratio("#336699", "#336699")
    assert same["ratio"] == 1.0 and same["aa_large"] is False, same

    # #767676 on #FFFFFF is the canonical WCAG AA normal boundary (~4.54:1)
    aa_edge = contrast_ratio("#767676", "#FFFFFF")
    assert 4.5 <= aa_edge["ratio"] <= 4.6 and aa_edge["aa_normal"] is True and aa_edge["aaa_normal"] is False, aa_edge

    print("ui_audit self-test passed (PNG/JPEG parsing, safe-area math, WCAG contrast, coverage).")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit game UI screenshots for resolution, aspect coverage, safe areas, and WCAG contrast."
    )
    parser.add_argument(
        "images",
        nargs="*",
        help="UI screenshot files (PNG or JPEG).",
    )
    parser.add_argument(
        "--targets",
        action="append",
        default=[],
        help=f"Target presets (comma-separated or repeatable): {', '.join(PRESETS)}",
    )
    parser.add_argument(
        "--contrast",
        action="append",
        default=[],
        metavar="FG,BG",
        help="Hex color pair to check WCAG 2.1 contrast, e.g. --contrast '#FFFFFF,#1A1A1A' (repeatable).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in self-tests and exit.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.self_test:
        run_self_test()
        return 0

    target_names: list[str] = []
    for item in args.targets:
        target_names.extend(part.strip() for part in item.split(",") if part.strip())

    contrast_pairs: list[tuple[str, str]] = []
    for pair in args.contrast:
        parts = [p.strip() for p in pair.split(",")]
        if len(parts) != 2 or not parts[0] or not parts[1]:
            print(f"Invalid --contrast value {pair!r}; expected FG,BG hex pair.", file=sys.stderr)
            return 2
        contrast_pairs.append((parts[0], parts[1]))

    if not args.images and not target_names and not contrast_pairs:
        print("Provide at least one image, --targets preset, --contrast pair, or --self-test.", file=sys.stderr)
        return 2

    try:
        result = audit(args.images, target_names, contrast_pairs)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
