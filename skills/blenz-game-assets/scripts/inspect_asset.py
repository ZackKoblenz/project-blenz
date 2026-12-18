#!/usr/bin/env python3
"""Inspect 3D models (.glb/.gltf) and standalone assets (.png/.jpg/.wav).

Outputs concise JSON with `metrics` and `warnings` ready to attach to a
Project Blenz pitch option. Python 3 standard library only.
"""

from __future__ import annotations

import argparse
import base64
import json
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any

GLB_MAGIC = b"glTF"
GLB_CHUNK_JSON = 0x4E4F534A  # 'JSON'
GLB_CHUNK_BIN = 0x004E4942   # 'BIN\0'

COMPONENT_BYTE_SIZE = {
    5120: 1,  # BYTE
    5121: 1,  # UNSIGNED_BYTE
    5122: 2,  # SHORT
    5123: 2,  # UNSIGNED_SHORT
    5125: 4,  # UNSIGNED_INT
    5126: 4,  # FLOAT
}

ACCESSOR_TYPE_COMPONENTS = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}

DEFAULT_BUDGET_TRIS = 50_000
MAX_RECOMMENDED_TEX_PX = 2048
MAX_RECOMMENDED_VRAM_MB = 64.0
MIPMAP_FACTOR = 1.33


def is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def parse_png_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def parse_jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    n = len(data)
    sof_markers = {
        0xC0, 0xC1, 0xC2, 0xC3,
        0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB,
        0xCD, 0xCE, 0xCF,
    }
    while i < n:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if i + 2 > n:
            break
        seg_len = struct.unpack(">H", data[i:i + 2])[0]
        if seg_len < 2 or i + seg_len > n:
            break
        if marker in sof_markers and seg_len >= 7:
            height, width = struct.unpack(">HH", data[i + 3:i + 7])
            return width, height
        i += seg_len
    return None


def parse_image_dimensions(data: bytes) -> tuple[int, int] | None:
    return parse_png_dimensions(data) or parse_jpeg_dimensions(data)


def decode_data_uri(uri: str) -> bytes | None:
    if not uri.startswith("data:") or "," not in uri:
        return None
    header, payload = uri.split(",", 1)
    if ";base64" in header:
        try:
            return base64.b64decode(payload)
        except Exception:
            return None
    return payload.encode("utf-8", errors="ignore")


def load_glb(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = path.read_bytes()
    if len(raw) < 12 or raw[:4] != GLB_MAGIC:
        raise ValueError(f"Not a valid GLB file: {path}")
    version, total_len = struct.unpack("<II", raw[4:12])
    if version != 2:
        raise ValueError(f"Unsupported glTF version {version} (expected 2)")
    end = min(total_len, len(raw))
    offset = 12
    gltf_json: dict[str, Any] | None = None
    bin_chunk = b""
    while offset + 8 <= end:
        chunk_len, chunk_type = struct.unpack("<II", raw[offset:offset + 8])
        offset += 8
        chunk_data = raw[offset:offset + chunk_len]
        offset += chunk_len
        if chunk_type == GLB_CHUNK_JSON and gltf_json is None:
            gltf_json = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == GLB_CHUNK_BIN and not bin_chunk:
            bin_chunk = chunk_data
    if gltf_json is None:
        raise ValueError(f"GLB missing JSON chunk: {path}")
    return gltf_json, bin_chunk


def resolve_buffer_data(
    gltf: dict[str, Any],
    base_dir: Path,
    bin_chunk: bytes,
    warnings: list[str],
) -> list[bytes]:
    buffers: list[bytes] = []
    for idx, buf in enumerate(gltf.get("buffers", [])):
        uri = buf.get("uri")
        if uri is None:
            buffers.append(bin_chunk if idx == 0 else b"")
        elif uri.startswith("data:"):
            decoded = decode_data_uri(uri)
            if decoded is None:
                warnings.append(f"Could not decode data URI for buffer {idx}")
                buffers.append(b"")
            else:
                buffers.append(decoded)
        else:
            buf_path = base_dir / uri
            if buf_path.is_file():
                buffers.append(buf_path.read_bytes())
            else:
                warnings.append(f"Missing external buffer: {uri}")
                buffers.append(b"")
    return buffers


def read_buffer_view_slice(
    gltf: dict[str, Any],
    buffers: list[bytes],
    bv_index: int,
) -> bytes:
    bvs = gltf.get("bufferViews", [])
    if bv_index < 0 or bv_index >= len(bvs):
        return b""
    bv = bvs[bv_index]
    buf_idx = bv.get("buffer", 0)
    if buf_idx < 0 or buf_idx >= len(buffers):
        return b""
    offset = bv.get("byteOffset", 0)
    length = bv.get("byteLength", 0)
    return buffers[buf_idx][offset:offset + length]


def extract_provenance(gltf: dict[str, Any], cli_provenance: str | None) -> str | None:
    if cli_provenance and cli_provenance.strip():
        return cli_provenance.strip()
    asset = gltf.get("asset", {})
    parts: list[str] = []
    copyright_str = asset.get("copyright")
    if isinstance(copyright_str, str) and copyright_str.strip():
        parts.append(copyright_str.strip())
    extras = asset.get("extras")
    if isinstance(extras, dict):
        for key in ("provenance", "source", "license", "author"):
            val = extras.get(key)
            if isinstance(val, str) and val.strip():
                parts.append(f"{key}: {val.strip()}")
    generator = asset.get("generator")
    if isinstance(generator, str) and generator.strip():
        parts.append(f"generator: {generator.strip()}")
    return "; ".join(parts) if parts else None


def inspect_gltf(
    path: Path,
    budget_tris: int,
    cli_provenance: str | None,
) -> dict[str, Any]:
    is_glb = path.suffix.lower() == ".glb"
    warnings: list[str] = []

    if is_glb:
        gltf, bin_chunk = load_glb(path)
    else:
        gltf = json.loads(path.read_text(encoding="utf-8"))
        bin_chunk = b""

    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])
    meshes = gltf.get("meshes", [])
    materials = gltf.get("materials", [])
    nodes = gltf.get("nodes", [])
    animations = gltf.get("animations", [])
    textures = gltf.get("textures", [])
    images = gltf.get("images", [])

    total_triangles = 0
    total_vertices = 0
    bbox_min: list[float] | None = None
    bbox_max: list[float] | None = None
    geom_bv_indices: set[int] = set()
    geom_fallback_bytes = 0

    def track_accessor_bytes(acc_idx: int) -> None:
        nonlocal geom_fallback_bytes
        if not (0 <= acc_idx < len(accessors)):
            return
        acc = accessors[acc_idx]
        bv_idx = acc.get("bufferView")
        if isinstance(bv_idx, int) and 0 <= bv_idx < len(buffer_views):
            geom_bv_indices.add(bv_idx)
        else:
            comp_sz = COMPONENT_BYTE_SIZE.get(acc.get("componentType", 0), 0)
            num_comp = ACCESSOR_TYPE_COMPONENTS.get(acc.get("type", ""), 0)
            geom_fallback_bytes += acc.get("count", 0) * comp_sz * num_comp

    for mesh in meshes:
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            for acc_idx in attrs.values():
                if isinstance(acc_idx, int):
                    track_accessor_bytes(acc_idx)

            pos_idx = attrs.get("POSITION")
            pos_count = 0
            if isinstance(pos_idx, int) and 0 <= pos_idx < len(accessors):
                pos_acc = accessors[pos_idx]
                pos_count = int(pos_acc.get("count", 0))
                total_vertices += pos_count
                acc_min = pos_acc.get("min")
                acc_max = pos_acc.get("max")
                if (
                    isinstance(acc_min, list) and len(acc_min) >= 3
                    and isinstance(acc_max, list) and len(acc_max) >= 3
                ):
                    if bbox_min is None:
                        bbox_min = [float(acc_min[0]), float(acc_min[1]), float(acc_min[2])]
                        bbox_max = [float(acc_max[0]), float(acc_max[1]), float(acc_max[2])]
                    else:
                        for axis in range(3):
                            bbox_min[axis] = min(bbox_min[axis], float(acc_min[axis]))
                            bbox_max[axis] = max(bbox_max[axis], float(acc_max[axis]))

            idx_acc_i = prim.get("indices")
            if isinstance(idx_acc_i, int) and 0 <= idx_acc_i < len(accessors):
                track_accessor_bytes(idx_acc_i)
                elem_count = int(accessors[idx_acc_i].get("count", 0))
            else:
                elem_count = pos_count

            mode = prim.get("mode", 4)  # 4 = TRIANGLES
            if mode == 4:
                total_triangles += elem_count // 3
            elif mode in (5, 6):  # TRIANGLE_STRIP / TRIANGLE_FAN
                total_triangles += max(0, elem_count - 2)

    geom_bytes = geom_fallback_bytes + sum(
        int(buffer_views[i].get("byteLength", 0)) for i in geom_bv_indices
    )

    buffers = resolve_buffer_data(gltf, path.parent, bin_chunk, warnings)
    texture_resolutions: list[str] = []
    max_texture_px = 0
    tex_vram_bytes = 0.0
    npot_textures: list[str] = []

    for idx, img in enumerate(images):
        img_bytes = b""
        if "bufferView" in img and isinstance(img["bufferView"], int):
            img_bytes = read_buffer_view_slice(gltf, buffers, img["bufferView"])
        elif "uri" in img and isinstance(img["uri"], str):
            uri = img["uri"]
            if uri.startswith("data:"):
                img_bytes = decode_data_uri(uri) or b""
            else:
                img_path = path.parent / uri
                if img_path.is_file():
                    img_bytes = img_path.read_bytes()
                else:
                    warnings.append(f"Missing external texture image: {uri}")
        dims = parse_image_dimensions(img_bytes) if img_bytes else None
        if dims is not None:
            w, h = dims
            res_label = f"{w}x{h}"
            texture_resolutions.append(res_label)
            max_texture_px = max(max_texture_px, w, h)
            tex_vram_bytes += w * h * 4 * MIPMAP_FACTOR
            if not (is_power_of_two(w) and is_power_of_two(h)):
                npot_textures.append(res_label)
        elif img_bytes:
            warnings.append(f"Could not parse dimensions for image {idx}")

    estimated_vram_mb = round((geom_bytes + tex_vram_bytes) / (1024 * 1024), 3)
    file_size_kb = round(path.stat().st_size / 1024, 2)

    if bbox_min is not None and bbox_max is not None:
        w = bbox_max[0] - bbox_min[0]
        h = bbox_max[1] - bbox_min[1]
        d = bbox_max[2] - bbox_min[2]
        dimensions_str = f"{w:.2f} x {h:.2f} x {d:.2f} m"
    else:
        dimensions_str = "unknown"

    provenance = extract_provenance(gltf, cli_provenance)

    if total_triangles > budget_tris:
        warnings.append(f"High triangle count: {total_triangles:,} exceeds budget ({budget_tris:,})")
    if npot_textures:
        warnings.append(f"Non-power-of-two textures: {', '.join(npot_textures)}")
    if max_texture_px > MAX_RECOMMENDED_TEX_PX:
        warnings.append(f"Large texture dimension: {max_texture_px}px (> {MAX_RECOMMENDED_TEX_PX}px)")
    if estimated_vram_mb > MAX_RECOMMENDED_VRAM_MB:
        warnings.append(f"High estimated VRAM: {estimated_vram_mb} MB (> {MAX_RECOMMENDED_VRAM_MB} MB)")
    if provenance is None:
        warnings.append("Missing provenance metadata (pass --provenance or set asset.copyright/extras)")

    metrics: dict[str, Any] = {
        "triangles": total_triangles,
        "vertices": total_vertices,
        "meshes": len(meshes),
        "materials": len(materials),
        "nodes": len(nodes),
        "animations": len(animations),
        "textures": max(len(textures), len(images)),
        "max_texture_px": max_texture_px,
        "texture_resolutions": texture_resolutions,
        "dimensions": dimensions_str,
        "estimated_vram_mb": estimated_vram_mb,
        "file_size_kb": file_size_kb,
        "provenance": provenance or "unknown",
    }

    return {
        "file": str(path),
        "type": "glb" if is_glb else "gltf",
        "metrics": metrics,
        "warnings": warnings,
    }


def inspect_image(path: Path, cli_provenance: str | None) -> dict[str, Any]:
    raw = path.read_bytes()
    dims = parse_image_dimensions(raw)
    warnings: list[str] = []
    file_size_kb = round(len(raw) / 1024, 2)

    if dims is None:
        warnings.append("Could not parse image dimensions")
        w, h = 0, 0
        estimated_vram_mb = 0.0
    else:
        w, h = dims
        estimated_vram_mb = round((w * h * 4 * MIPMAP_FACTOR) / (1024 * 1024), 3)
        if not (is_power_of_two(w) and is_power_of_two(h)):
            warnings.append(f"Non-power-of-two texture: {w}x{h}")
        if max(w, h) > MAX_RECOMMENDED_TEX_PX:
            warnings.append(f"Large texture dimension: {max(w, h)}px (> {MAX_RECOMMENDED_TEX_PX}px)")
        if estimated_vram_mb > MAX_RECOMMENDED_VRAM_MB:
            warnings.append(f"High estimated VRAM: {estimated_vram_mb} MB (> {MAX_RECOMMENDED_VRAM_MB} MB)")

    provenance = cli_provenance.strip() if cli_provenance and cli_provenance.strip() else None
    if provenance is None:
        warnings.append("Missing provenance metadata (pass --provenance)")

    ext = path.suffix.lower().lstrip(".")
    asset_type = "jpeg" if ext in ("jpg", "jpeg") else ext
    return {
        "file": str(path),
        "type": asset_type,
        "metrics": {
            "dimensions": f"{w}x{h} px" if dims else "unknown",
            "max_texture_px": max(w, h),
            "texture_resolutions": [f"{w}x{h}"] if dims else [],
            "estimated_vram_mb": estimated_vram_mb,
            "file_size_kb": file_size_kb,
            "provenance": provenance or "unknown",
        },
        "warnings": warnings,
    }


def inspect_wav(path: Path, cli_provenance: str | None) -> dict[str, Any]:
    raw = path.read_bytes()
    warnings: list[str] = []
    file_size_kb = round(len(raw) / 1024, 2)

    channels = 0
    sample_rate = 0
    bits_per_sample = 0
    data_bytes = 0

    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        offset = 12
        while offset + 8 <= len(raw):
            chunk_id = raw[offset:offset + 4]
            chunk_size = struct.unpack("<I", raw[offset + 4:offset + 8])[0]
            offset += 8
            if chunk_id == b"fmt " and chunk_size >= 16 and offset + 16 <= len(raw):
                _, channels, sample_rate, _, _, bits_per_sample = struct.unpack(
                    "<HHIIHH", raw[offset:offset + 16]
                )
            elif chunk_id == b"data":
                data_bytes = min(chunk_size, len(raw) - offset)
            offset += chunk_size + (chunk_size & 1)
    else:
        warnings.append("Not a valid RIFF/WAVE file")

    bytes_per_sec = sample_rate * channels * (bits_per_sample // 8) if bits_per_sample else 0
    duration_s = round(data_bytes / bytes_per_sec, 2) if bytes_per_sec > 0 else 0.0
    estimated_memory_mb = round(data_bytes / (1024 * 1024), 3)

    if estimated_memory_mb > MAX_RECOMMENDED_VRAM_MB:
        warnings.append(f"Large uncompressed audio: {estimated_memory_mb} MB")

    provenance = cli_provenance.strip() if cli_provenance and cli_provenance.strip() else None
    if provenance is None:
        warnings.append("Missing provenance metadata (pass --provenance)")

    return {
        "file": str(path),
        "type": "wav",
        "metrics": {
            "channels": channels,
            "sample_rate_hz": sample_rate,
            "bits_per_sample": bits_per_sample,
            "duration_s": duration_s,
            "estimated_memory_mb": estimated_memory_mb,
            "file_size_kb": file_size_kb,
            "provenance": provenance or "unknown",
        },
        "warnings": warnings,
    }


def inspect_asset(
    path: Path,
    budget_tris: int = DEFAULT_BUDGET_TRIS,
    cli_provenance: str | None = None,
) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Asset not found: {path}")
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        return inspect_gltf(path, budget_tris=budget_tris, cli_provenance=cli_provenance)
    if ext in (".png", ".jpg", ".jpeg"):
        return inspect_image(path, cli_provenance=cli_provenance)
    if ext == ".wav":
        return inspect_wav(path, cli_provenance=cli_provenance)
    raise ValueError(f"Unsupported asset format: {ext} (supported: .glb, .gltf, .png, .jpg, .jpeg, .wav)")


def _make_minimal_png(width: int, height: int) -> bytes:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    raw_scanlines = b"".join(b"\x00" + (b"\x00\x00\x00\xff" * width) for _ in range(height))
    idat = zlib.compress(raw_scanlines)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _make_minimal_glb(tex_w: int = 64, tex_h: int = 64) -> bytes:
    # Two triangles forming a 1.0 x 2.0 x 3.0 m bounding box (4 vertices, 6 indices)
    positions = [
        (0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0),
        (1.0, 2.0, 3.0),
        (0.0, 2.0, 3.0),
    ]
    pos_bytes = b"".join(struct.pack("<3f", *p) for p in positions)
    idx_bytes = struct.pack("<6H", 0, 1, 2, 0, 2, 3)
    png_bytes = _make_minimal_png(tex_w, tex_h)

    pos_off = 0
    idx_off = len(pos_bytes)
    png_off = idx_off + len(idx_bytes)
    bin_data = pos_bytes + idx_bytes + png_bytes
    while len(bin_data) % 4 != 0:
        bin_data += b"\x00"

    gltf = {
        "asset": {
            "version": "2.0",
            "generator": "inspect_asset_self_test",
            "copyright": "CC0-1.0",
        },
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [
            {
                "primitives": [
                    {"attributes": {"POSITION": 0}, "indices": 1, "material": 0}
                ]
            }
        ],
        "materials": [{"name": "TestMat"}],
        "textures": [{"source": 0}],
        "images": [{"bufferView": 2, "mimeType": "image/png"}],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": 4,
                "type": "VEC3",
                "min": [0.0, 0.0, 0.0],
                "max": [1.0, 2.0, 3.0],
            },
            {
                "bufferView": 1,
                "componentType": 5123,
                "count": 6,
                "type": "SCALAR",
            },
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_off, "byteLength": len(pos_bytes)},
            {"buffer": 0, "byteOffset": idx_off, "byteLength": len(idx_bytes)},
            {"buffer": 0, "byteOffset": png_off, "byteLength": len(png_bytes)},
        ],
        "buffers": [{"byteLength": len(bin_data)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    header = struct.pack("<4sII", GLB_MAGIC, 2, total_len)
    json_chunk = struct.pack("<II", len(json_bytes), GLB_CHUNK_JSON) + json_bytes
    bin_chunk = struct.pack("<II", len(bin_data), GLB_CHUNK_BIN) + bin_data
    return header + json_chunk + bin_chunk


def run_self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        glb_path = tmp_dir / "test_asset.glb"
        glb_path.write_bytes(_make_minimal_glb(64, 64))
        res = inspect_asset(glb_path)
        m = res["metrics"]
        assert m["triangles"] == 2, f"Expected 2 triangles, got {m['triangles']}"
        assert m["vertices"] == 4, f"Expected 4 vertices, got {m['vertices']}"
        assert m["meshes"] == 1, f"Expected 1 mesh, got {m['meshes']}"
        assert m["materials"] == 1, f"Expected 1 material, got {m['materials']}"
        assert m["nodes"] == 1, f"Expected 1 node, got {m['nodes']}"
        assert m["textures"] == 1, f"Expected 1 texture, got {m['textures']}"
        assert m["max_texture_px"] == 64, f"Expected 64px texture, got {m['max_texture_px']}"
        assert m["dimensions"] == "1.00 x 2.00 x 3.00 m", f"Unexpected dimensions: {m['dimensions']}"
        expected_vram = round((48 + 12 + 64 * 64 * 4 * MIPMAP_FACTOR) / (1024 * 1024), 3)
        assert m["estimated_vram_mb"] == expected_vram, (
            f"Expected VRAM {expected_vram}, got {m['estimated_vram_mb']}"
        )
        assert res["warnings"] == [], f"Unexpected warnings: {res['warnings']}"

        # Standalone PNG with non-power-of-two size
        png_path = tmp_dir / "sprite.png"
        png_path.write_bytes(_make_minimal_png(100, 50))
        png_res = inspect_asset(png_path, cli_provenance="hand-painted")
        assert png_res["metrics"]["dimensions"] == "100x50 px"
        assert any("Non-power-of-two" in w for w in png_res["warnings"])

        # Standalone WAV (1 sec mono 16-bit 8000 Hz)
        wav_path = tmp_dir / "beep.wav"
        pcm = b"\x00\x00" * 8000
        fmt_chunk = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, 1, 8000, 16000, 2, 16)
        data_chunk = struct.pack("<4sI", b"data", len(pcm)) + pcm
        riff = struct.pack("<4sI4s", b"RIFF", 4 + len(fmt_chunk) + len(data_chunk), b"WAVE")
        wav_path.write_bytes(riff + fmt_chunk + data_chunk)
        wav_res = inspect_asset(wav_path, cli_provenance="synth")
        assert wav_res["metrics"]["duration_s"] == 1.0
        assert wav_res["metrics"]["sample_rate_hz"] == 8000

    print("self-test passed")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect 3D models (.glb/.gltf) and standalone assets (.png/.jpg/.wav)."
    )
    parser.add_argument("path", nargs="?", type=Path, help="Path to asset file")
    parser.add_argument(
        "--budget-tris",
        type=int,
        default=DEFAULT_BUDGET_TRIS,
        help=f"Triangle budget warning threshold (default: {DEFAULT_BUDGET_TRIS})",
    )
    parser.add_argument(
        "--provenance",
        type=str,
        default=None,
        help="Override or supply asset provenance (e.g. 'Blender, made in-house' or license)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in verification tests and exit",
    )
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    if args.path is None:
        parser.error("the following arguments are required: path (or use --self-test)")

    try:
        result = inspect_asset(
            args.path,
            budget_tris=args.budget_tris,
            cli_provenance=args.provenance,
        )
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
