#!/usr/bin/env python3
"""Analyze game audio files and emit JSON metrics for Project Blenz.

Stdlib-only for WAV PCM files (8/16/24/32-bit). Uses ffprobe/ffmpeg from PATH
when available to decode compressed or non-PCM formats (OGG, MP3, FLAC, etc.).
"""

from __future__ import annotations

import argparse
import array
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

SILENCE_DBFS = -60.0
SILENCE_LINEAR = 10.0 ** (SILENCE_DBFS / 20.0)
CLIP_THRESHOLD = 0.999
LOOP_CLICK_DBFS = -35.0
FLOOR_DBFS = -120.0
CHANNEL_WEIGHTS = (1.0, 1.0, 1.0, 1.41, 1.41)


def _to_dbfs(linear: float) -> float:
    if linear <= 1e-6:
        return FLOOR_DBFS
    return 20.0 * math.log10(linear)


def _probe_audio(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=sample_rate,channels,bits_per_raw_sample,bits_per_sample",
        "-of",
        "json",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {}
    try:
        data = json.loads(proc.stdout)
        streams = data.get("streams") or []
        return streams[0] if streams else {}
    except json.JSONDecodeError:
        return {}


def _read_wav_pcm(path: Path) -> tuple[list[float], int, int, int]:
    """Read uncompressed PCM WAV into interleaved float samples in [-1.0, 1.0]."""
    with wave.open(str(path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    bit_depth = sampwidth * 8
    if nframes == 0:
        return [], sample_rate, channels, bit_depth

    if sampwidth == 1:
        samples = [(b - 128) / 128.0 for b in raw]
    elif sampwidth == 2:
        arr = array.array("h")
        arr.frombytes(raw)
        if sys.byteorder != "little":
            arr.byteswap()
        samples = [s / 32768.0 for s in arr]
    elif sampwidth == 3:
        total = len(raw) // 3
        samples = [
            int.from_bytes(raw[i * 3 : i * 3 + 3], "little", signed=True) / 8388608.0
            for i in range(total)
        ]
    elif sampwidth == 4:
        arr = array.array("i")
        arr.frombytes(raw)
        if sys.byteorder != "little":
            arr.byteswap()
        samples = [s / 2147483648.0 for s in arr]
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

    return samples, sample_rate, channels, bit_depth


def _load_audio(path: Path) -> tuple[list[float], int, int, int]:
    """Load audio as interleaved float samples in [-1.0, 1.0]."""
    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")

    if path.suffix.lower() == ".wav":
        try:
            return _read_wav_pcm(path)
        except (wave.Error, ValueError):
            pass

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            f"Unsupported audio format '{path.suffix or 'unknown'}' without ffmpeg on PATH. "
            "Provide uncompressed PCM WAV or install ffmpeg."
        )

    probe = _probe_audio(path)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_wav = Path(tmpdir) / "decoded.wav"
        cmd = [
            ffmpeg,
            "-v",
            "error",
            "-y",
            "-i",
            str(path),
            "-acodec",
            "pcm_s16le",
            str(tmp_wav),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not tmp_wav.is_file():
            err = (proc.stderr or "").strip() or "ffmpeg decode failed"
            raise RuntimeError(f"Failed to decode {path.name}: {err}")
        samples, sample_rate, channels, bit_depth = _read_wav_pcm(tmp_wav)

    for key in ("bits_per_raw_sample", "bits_per_sample"):
        val = probe.get(key)
        if val and str(val).isdigit() and int(val) > 0:
            bit_depth = int(val)
            break

    return samples, sample_rate, channels, bit_depth


def _compute_approx_lufs(samples: list[float], sample_rate: int, channels: int) -> float:
    """BS.1770-style gated RMS loudness estimate (400 ms blocks, 100 ms hop)."""
    num_frames = len(samples) // channels if channels > 0 else 0
    if num_frames == 0 or sample_rate <= 0:
        return FLOOR_DBFS

    block_frames = max(1, int(round(0.4 * sample_rate)))
    hop_frames = max(1, int(round(0.1 * sample_rate)))
    weights = [
        CHANNEL_WEIGHTS[c] if c < len(CHANNEL_WEIGHTS) else 1.0
        for c in range(channels)
    ]

    if num_frames <= block_frames:
        starts = [0]
        block_len = num_frames
    else:
        starts = list(range(0, num_frames - block_frames + 1, hop_frames))
        block_len = block_frames

    block_powers: list[float] = []
    block_lufs: list[float] = []

    for start in starts:
        end = start + block_len
        weighted_ms = 0.0
        for c in range(channels):
            col = samples[start * channels + c : end * channels + c : channels]
            ms = sum(x * x for x in col) / block_len
            weighted_ms += weights[c] * ms
        if weighted_ms > 1e-12:
            lufs = -0.691 + 10.0 * math.log10(weighted_ms)
            if lufs > -70.0:
                block_powers.append(weighted_ms)
                block_lufs.append(lufs)

    if not block_powers:
        return FLOOR_DBFS

    mean_abs = sum(block_powers) / len(block_powers)
    rel_threshold = -0.691 + 10.0 * math.log10(mean_abs) - 10.0
    gated = [p for p, l in zip(block_powers, block_lufs) if l > rel_threshold]
    if not gated:
        return FLOOR_DBFS

    mean_gated = sum(gated) / len(gated)
    return max(FLOOR_DBFS, -0.691 + 10.0 * math.log10(mean_gated))


def analyze_file(path: Path, loop_mode: bool = False) -> dict[str, Any]:
    samples, sample_rate, channels, bit_depth = _load_audio(path)
    num_frames = len(samples) // channels if channels > 0 else 0
    duration_s = round(num_frames / sample_rate, 4) if sample_rate > 0 else 0.0

    if num_frames == 0:
        warnings = ["Audio file contains 0 frames."]
        return {
            "file": str(path),
            "duration_s": 0.0,
            "sample_rate": sample_rate,
            "channels": channels,
            "bit_depth": bit_depth,
            "peak_dbfs": FLOOR_DBFS,
            "rms_dbfs": FLOOR_DBFS,
            "approx_lufs": FLOOR_DBFS,
            "crest_factor_db": 0.0,
            "clipping": False,
            "clipped_samples": 0,
            "leading_silence_ms": 0.0,
            "trailing_silence_ms": 0.0,
            "loop_seam_db": FLOOR_DBFS,
            "warnings": warnings,
            "metrics": {
                "duration": "0.00 s",
                "format": f"{sample_rate} Hz, {channels} ch, {bit_depth}-bit",
                "loudness": "silent",
                "peak": "silent",
                "clipping": "none",
                "silence": "empty",
                "loop_seam": "n/a",
            },
        }

    peak = 0.0
    sum_sq = 0.0
    clipped_samples = 0

    for x in samples:
        ax = abs(x)
        if ax > peak:
            peak = ax
        if ax >= CLIP_THRESHOLD:
            clipped_samples += 1
        sum_sq += x * x

    rms = math.sqrt(sum_sq / len(samples))
    peak_dbfs = round(_to_dbfs(peak), 2)
    rms_dbfs = round(_to_dbfs(rms), 2)
    approx_lufs = round(_compute_approx_lufs(samples, sample_rate, channels), 2)
    crest_factor_db = round(peak_dbfs - rms_dbfs, 2) if rms > 1e-6 else 0.0
    clipping = clipped_samples > 0

    first_active: int | None = None
    last_active: int | None = None
    for frame in range(num_frames):
        base = frame * channels
        if any(abs(samples[base + c]) >= SILENCE_LINEAR for c in range(channels)):
            first_active = frame
            break

    if first_active is None:
        leading_silence_ms = round(duration_s * 1000.0, 2)
        trailing_silence_ms = 0.0
    else:
        for frame in range(num_frames - 1, first_active - 1, -1):
            base = frame * channels
            if any(abs(samples[base + c]) >= SILENCE_LINEAR for c in range(channels)):
                last_active = frame
                break
        assert last_active is not None
        leading_silence_ms = round((first_active / sample_rate) * 1000.0, 2)
        trailing_silence_ms = round(((num_frames - 1 - last_active) / sample_rate) * 1000.0, 2)

    last_base = (num_frames - 1) * channels
    max_seam_jump = max(
        abs(samples[last_base + c] - samples[c]) for c in range(channels)
    )
    loop_seam_db = round(_to_dbfs(max_seam_jump), 2)
    loop_click_risk = loop_seam_db > LOOP_CLICK_DBFS

    warnings: list[str] = []
    if clipping:
        warnings.append(
            f"Clipping detected: {clipped_samples} samples >= {CLIP_THRESHOLD} full scale "
            f"(peak {peak_dbfs:.2f} dBFS); attenuate or limit below -1 dBFS."
        )
    elif peak_dbfs > -1.0:
        warnings.append(
            f"Peak exceeds -1.0 dBFS ceiling ({peak_dbfs:.2f} dBFS); attenuate or add limiter."
        )

    if approx_lufs > -10.0:
        warnings.append(
            f"Audio is very loud (approx {approx_lufs:.2f} LUFS); check mix target "
            "(one-shot SFX target is -22 dBFS gated RMS, -6 dBFS peak)."
        )
    elif rms_dbfs < -45.0:
        warnings.append(
            f"Audio is very quiet (RMS {rms_dbfs:.2f} dBFS, approx {approx_lufs:.2f} LUFS); "
            "verify gain or recording level."
        )

    if leading_silence_ms > 50.0:
        warnings.append(
            f"Excessive leading silence ({leading_silence_ms:.1f} ms below {SILENCE_DBFS:.0f} dBFS); "
            "trim start to avoid playback latency."
        )
    if trailing_silence_ms > 250.0:
        warnings.append(
            f"Excessive trailing silence ({trailing_silence_ms:.1f} ms below {SILENCE_DBFS:.0f} dBFS); "
            "trim tail to save memory and voice slots."
        )

    if loop_mode and loop_click_risk:
        warnings.append(
            f"Loop seam click risk ({loop_seam_db:.2f} dBFS jump > {LOOP_CLICK_DBFS:.0f} dBFS); "
            "add a ~6 ms edge fade or match zero-crossings."
        )

    seam_label = (
        f"{loop_seam_db:.1f} dB (click risk)"
        if loop_click_risk
        else f"{loop_seam_db:.1f} dB (clean)"
    )

    metrics = {
        "duration": f"{duration_s:.2f} s",
        "format": f"{sample_rate} Hz, {channels} ch, {bit_depth}-bit",
        "loudness": f"{approx_lufs:.1f} LUFS (RMS {rms_dbfs:.1f} dBFS)",
        "peak": f"{peak_dbfs:.1f} dBFS (crest {crest_factor_db:.1f} dB)",
        "clipping": f"yes ({clipped_samples} samples)" if clipping else "none",
        "silence": f"lead {leading_silence_ms:.1f} ms / trail {trailing_silence_ms:.1f} ms",
        "loop_seam": seam_label,
    }

    return {
        "file": str(path),
        "duration_s": duration_s,
        "sample_rate": sample_rate,
        "channels": channels,
        "bit_depth": bit_depth,
        "peak_dbfs": peak_dbfs,
        "rms_dbfs": rms_dbfs,
        "approx_lufs": approx_lufs,
        "crest_factor_db": crest_factor_db,
        "clipping": clipping,
        "clipped_samples": clipped_samples,
        "leading_silence_ms": leading_silence_ms,
        "trailing_silence_ms": trailing_silence_ms,
        "loop_seam_db": loop_seam_db,
        "warnings": warnings,
        "metrics": metrics,
    }


def _write_test_wav(
    path: Path, samples: list[float], sample_rate: int = 16000, channels: int = 1
) -> None:
    pcm = bytearray()
    for s in samples:
        clamped = max(-1.0, min(1.0, s))
        val = int(round(clamped * 32767.0))
        pcm.extend(struct.pack("<h", val))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))


def run_self_test() -> None:
    sr = 16000
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # 1. Clean 1 s 50 Hz sine wave at 0.5 amplitude (clean loop seam < -35 dBFS)
        n = sr
        sine = [0.5 * math.sin(2.0 * math.pi * 50.0 * i / sr) for i in range(n)]
        clean_wav = tmp / "clean.wav"
        _write_test_wav(clean_wav, sine, sr, 1)
        res = analyze_file(clean_wav, loop_mode=True)
        assert abs(res["duration_s"] - 1.0) < 0.001, res
        assert res["sample_rate"] == sr and res["channels"] == 1 and res["bit_depth"] == 16
        assert -6.1 < res["peak_dbfs"] < -5.9, res["peak_dbfs"]
        assert -9.1 < res["rms_dbfs"] < -8.9, res["rms_dbfs"]
        assert 2.9 < res["crest_factor_db"] < 3.1, res["crest_factor_db"]
        assert not res["clipping"] and res["clipped_samples"] == 0
        assert res["leading_silence_ms"] < 2.0 and res["trailing_silence_ms"] < 2.0
        assert res["loop_seam_db"] < LOOP_CLICK_DBFS, res["loop_seam_db"]
        assert not any("Loop seam" in w for w in res["warnings"]), res["warnings"]
        assert "(clean)" in res["metrics"]["loop_seam"]
        assert isinstance(res["metrics"], dict) and "loudness" in res["metrics"]
        json.dumps(res, allow_nan=False)

        # 2. Clipped signal
        clipped = [1.0 if i % 2 == 0 else -1.0 for i in range(sr // 4)]
        clip_wav = tmp / "clipped.wav"
        _write_test_wav(clip_wav, clipped, sr, 1)
        res_clip = analyze_file(clip_wav)
        assert res_clip["clipping"] is True and res_clip["clipped_samples"] > 0
        assert any("Clipping detected" in w for w in res_clip["warnings"])

        # 3. Leading (100 ms) and trailing (300 ms) silence
        lead = [0.0] * int(0.1 * sr)
        body = [0.25 * math.sin(2.0 * math.pi * 220.0 * i / sr) for i in range(int(0.5 * sr))]
        trail = [0.0] * int(0.3 * sr)
        sil_wav = tmp / "silence.wav"
        _write_test_wav(sil_wav, lead + body + trail, sr, 1)
        res_sil = analyze_file(sil_wav)
        assert 98.0 <= res_sil["leading_silence_ms"] <= 105.0, res_sil["leading_silence_ms"]
        assert 298.0 <= res_sil["trailing_silence_ms"] <= 305.0, res_sil["trailing_silence_ms"]
        assert any("leading silence" in w.lower() for w in res_sil["warnings"])
        assert any("trailing silence" in w.lower() for w in res_sil["warnings"])

        # 4. Loop seam click risk
        seam_samples = [0.5] + [0.0] * (sr // 4 - 2) + [-0.5]
        seam_wav = tmp / "seam.wav"
        _write_test_wav(seam_wav, seam_samples, sr, 1)
        res_seam = analyze_file(seam_wav, loop_mode=True)
        assert res_seam["loop_seam_db"] > -1.0, res_seam["loop_seam_db"]
        assert any("Loop seam click risk" in w for w in res_seam["warnings"])

        # 5. Quiet signal
        quiet = [0.002 * math.sin(2.0 * math.pi * 440.0 * i / sr) for i in range(sr // 2)]
        quiet_wav = tmp / "quiet.wav"
        _write_test_wav(quiet_wav, quiet, sr, 1)
        res_quiet = analyze_file(quiet_wav)
        assert any("very quiet" in w.lower() for w in res_quiet["warnings"])

        # 6. Stereo signal
        stereo = []
        for i in range(sr // 2):
            v = 0.25 * math.sin(2.0 * math.pi * 100.0 * i / sr)
            stereo.extend((v, v))
        stereo_wav = tmp / "stereo.wav"
        _write_test_wav(stereo_wav, stereo, sr, 2)
        res_stereo = analyze_file(stereo_wav)
        assert res_stereo["channels"] == 2 and abs(res_stereo["duration_s"] - 0.5) < 0.001
        assert -12.2 < res_stereo["peak_dbfs"] < -11.9, res_stereo["peak_dbfs"]

    print(json.dumps({"self_test": "passed", "checks": 6}))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze game audio files and emit JSON metrics for Project Blenz."
    )
    parser.add_argument("file", nargs="?", help="Path to audio file (WAV, or OGG/MP3/FLAC via ffmpeg)")
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Flag loop seam discontinuities (> -35 dBFS) as warnings",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Generate synthetic WAV files in a temp dir and verify all metrics",
    )
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return 0

    if not args.file:
        parser.error("the following arguments are required: file (or use --self-test)")

    try:
        result = analyze_file(Path(args.file), loop_mode=args.loop)
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    indent = 2 if args.pretty else None
    print(json.dumps(result, indent=indent, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
