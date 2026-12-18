#!/usr/bin/env python3
"""Check game dialogue/narrative scripts against pacing, canon, and branch rules.

Supports Markdown (.md), JSON (.json), and Ink/Yarn/plain `Speaker: Line` scripts.
Outputs JSON with `metrics` and `warnings` ready for Project Blenz pitch options.
Python 3 standard library only.
"""

import argparse
import difflib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

TERMINAL_TARGETS = {"end", "done", "exit", "return", "quit", "stop"}

RE_INK_KNOT = re.compile(r"^\s*={2,}\s*([A-Za-z0-9_.-]+)\s*=*\s*$")
RE_INK_STITCH = re.compile(r"^\s*=\s*([A-Za-z0-9_.-]+)\s*$")
RE_YARN_TITLE = re.compile(r"^\s*title\s*:\s*([A-Za-z0-9_.-]+)\s*$", re.IGNORECASE)
RE_YARN_JUMP = re.compile(r"<<\s*(?:jump|detour)\s+([A-Za-z0-9_.-]+)\s*>>", re.IGNORECASE)
RE_ARROW_TARGET = re.compile(r"(?:^|\s)->\s*([A-Za-z0-9_.-]+)")
RE_WIKI_TARGET = re.compile(r"\[\[([^\]|]+?)(?:\|([^\]]+))?\]\]")
RE_MD_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")
RE_MD_ANCHOR = re.compile(r"\[[^\]]+\]\(#([A-Za-z0-9_.-]+)\)")
RE_HTML_ID = re.compile(r"<!--\s*id\s*:\s*([A-Za-z0-9_.-]+)\s*-->", re.IGNORECASE)
RE_TAG_ID = re.compile(r"#\s*id\s*:\s*([A-Za-z0-9_.-]+)", re.IGNORECASE)
RE_BRACKET_ID = re.compile(r"^\s*\[([A-Za-z0-9_.-]+)\]\s*(.*)$")
RE_SPEAKER_LINE = re.compile(
    r"^\s*(?:[-*+]\s+)?(?:\*\*|__)?([A-Za-z][A-Za-z0-9 _'.-]{0,31})(?:\*\*|__)?\s*:\s*(.+?)\s*$"
)
RE_JUMP_KEYWORD = re.compile(r"^\s*(?:jump|goto)\s+([A-Za-z0-9_.-]+)\s*$", re.IGNORECASE)

NON_SPEAKER_KEYS = {
    "title", "tags", "position", "colorid", "node", "id", "next", "target",
    "note", "notes", "http", "https", "set", "if", "else", "endif",
}


def slugify(text):
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", text.strip().lower()).strip("_")
    return slug


def load_canon(canon_path):
    if not canon_path:
        return {}
    with open(canon_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("canon JSON must be a JSON object")
    return data


def detect_format(path, raw_text):
    ext = Path(path).suffix.lower() if path else ""
    if ext == ".json":
        return "json"
    if ext in (".md", ".markdown"):
        return "markdown"
    if ext == ".ink":
        return "ink"
    if ext == ".yarn":
        return "yarn"
    stripped = raw_text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        return "json"
    if re.search(r"^\s*title\s*:", raw_text, re.MULTILINE | re.IGNORECASE) and "---" in raw_text:
        return "yarn"
    if re.search(r"^\s*===\s*[A-Za-z0-9_.-]+", raw_text, re.MULTILINE):
        return "ink"
    if re.search(r"^\s*#{1,6}\s+", raw_text, re.MULTILINE):
        return "markdown"
    return "text"


def parse_json_script(raw_text):
    data = json.loads(raw_text)
    entries = []
    defined_ids = []
    branches = []

    def add_id(item_id, line_no=None):
        if item_id:
            defined_ids.append((str(item_id), line_no))

    def collect_branches(obj, source_id=None, line_no=None):
        for key in ("next", "target", "goto", "jump"):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                branches.append({"target": val.strip(), "line": line_no, "id": source_id})
        for choice in obj.get("choices", []) or []:
            if isinstance(choice, dict):
                for key in ("target", "next", "goto", "jump"):
                    val = choice.get(key)
                    if isinstance(val, str) and val.strip():
                        branches.append({"target": val.strip(), "line": line_no, "id": source_id})

    def walk_entry(item, fallback_id=None):
        if not isinstance(item, dict):
            return
        item_id = item.get("id") or fallback_id
        line_no = item.get("line")
        if item_id:
            add_id(item_id, line_no)
        speaker = item.get("speaker") or item.get("character")
        text = item.get("text")
        if text is None:
            text = item.get("line_text")
        if isinstance(text, list):
            text = "\n".join(str(x) for x in text)
        if text is not None:
            entries.append({
                "id": str(item_id) if item_id else None,
                "speaker": str(speaker).strip() if speaker else None,
                "text": str(text),
                "line": line_no,
            })
        collect_branches(item, str(item_id) if item_id else None, line_no)
        nested = item.get("lines") or item.get("dialogue") or item.get("entries")
        if isinstance(nested, list):
            for child in nested:
                walk_entry(child)

    if isinstance(data, list):
        for item in data:
            walk_entry(item)
    elif isinstance(data, dict):
        container = None
        for key in ("nodes", "lines", "dialogue", "entries"):
            if key in data:
                container = data[key]
                break
        if isinstance(container, list):
            for item in container:
                walk_entry(item)
        elif isinstance(container, dict):
            for node_id, node_val in container.items():
                if isinstance(node_val, list):
                    add_id(node_id)
                    for child in node_val:
                        walk_entry(child)
                else:
                    walk_entry(node_val, fallback_id=node_id)
        else:
            for node_id, node_val in data.items():
                if isinstance(node_val, dict):
                    walk_entry(node_val, fallback_id=node_id)
                elif isinstance(node_val, list):
                    add_id(node_id)
                    for child in node_val:
                        walk_entry(child)

    return entries, defined_ids, branches


def parse_text_script(raw_text, fmt):
    entries = []
    defined_ids = []
    branches = []
    in_yarn_header = False
    current_node = None
    in_code_block = False

    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if fmt == "markdown" and stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block or not stripped:
            continue

        # HTML comment ID (Markdown)
        for m in RE_HTML_ID.finditer(raw_line):
            defined_ids.append((m.group(1), line_no))

        # Yarn node header
        m_title = RE_YARN_TITLE.match(raw_line)
        if m_title:
            current_node = m_title.group(1)
            defined_ids.append((current_node, line_no))
            in_yarn_header = True
            continue
        if stripped == "---":
            in_yarn_header = False
            continue
        if stripped == "===":
            in_yarn_header = False
            current_node = None
            continue
        if in_yarn_header:
            continue

        # Ink knot / stitch
        m_knot = RE_INK_KNOT.match(raw_line)
        if m_knot:
            current_node = m_knot.group(1)
            defined_ids.append((current_node, line_no))
            continue
        m_stitch = RE_INK_STITCH.match(raw_line)
        if m_stitch and fmt in ("ink", "text"):
            current_node = m_stitch.group(1)
            defined_ids.append((current_node, line_no))
            continue

        # Markdown headings define node IDs
        if fmt == "markdown":
            m_head = RE_MD_HEADING.match(raw_line)
            if m_head:
                heading_text = m_head.group(1)
                m_hid = re.search(r"\[#([A-Za-z0-9_.-]+)\]", heading_text)
                node_id = m_hid.group(1) if m_hid else slugify(heading_text)
                if node_id:
                    current_node = node_id
                    defined_ids.append((node_id, line_no))
                continue

        # Branch targets anywhere on the line
        for m in RE_YARN_JUMP.finditer(raw_line):
            branches.append({"target": m.group(1), "line": line_no, "id": current_node})
        for m in RE_ARROW_TARGET.finditer(raw_line):
            branches.append({"target": m.group(1), "line": line_no, "id": current_node})
        for m in RE_WIKI_TARGET.finditer(raw_line):
            target = (m.group(2) or m.group(1)).strip()
            if target:
                branches.append({"target": target, "line": line_no, "id": current_node})
        if fmt == "markdown":
            for m in RE_MD_ANCHOR.finditer(raw_line):
                branches.append({"target": m.group(1), "line": line_no, "id": current_node})
        m_jump = RE_JUMP_KEYWORD.match(raw_line)
        if m_jump:
            branches.append({"target": m_jump.group(1), "line": line_no, "id": current_node})
            continue

        # Skip pure comments or standalone Ink/Yarn control lines
        if stripped.startswith("//") or stripped.startswith("<<") or stripped.startswith("->"):
            continue

        # Optional [line_id] prefix or #id:foo tag
        line_id = None
        work = raw_line
        m_tag = RE_TAG_ID.search(work)
        if m_tag:
            line_id = m_tag.group(1)
            defined_ids.append((line_id, line_no))
            work = RE_TAG_ID.sub("", work).strip()

        m_br = RE_BRACKET_ID.match(work)
        if m_br:
            line_id = m_br.group(1)
            defined_ids.append((line_id, line_no))
            work = m_br.group(2)

        # Strip trailing inline -> target from dialogue text before measuring
        clean_work = RE_ARROW_TARGET.sub("", work).strip()

        m_spk = RE_SPEAKER_LINE.match(clean_work)
        if m_spk:
            speaker = m_spk.group(1).strip()
            text = m_spk.group(2).strip()
            if speaker.lower() in NON_SPEAKER_KEYS:
                continue
            # Unescape literal \n in single-line script formats
            text = text.replace("\\n", "\n")
            entries.append({
                "id": line_id or current_node,
                "speaker": speaker,
                "text": text,
                "line": line_no,
            })

    return entries, defined_ids, branches


def compile_term_pattern(term):
    escaped = re.escape(term.strip())
    if not escaped:
        return None
    return re.compile(r"(?i)(?<!\w)" + escaped + r"(?!\w)")


def check_narrative(script_path, canon=None, max_chars=None, max_lines=None):
    canon = canon or {}
    with open(script_path, "r", encoding="utf-8") as fh:
        raw_text = fh.read()

    fmt = detect_format(script_path, raw_text)
    if fmt == "json":
        entries, defined_ids, branches = parse_json_script(raw_text)
    else:
        entries, defined_ids, branches = parse_text_script(raw_text, fmt)

    limit_chars = max_chars if max_chars is not None else int(canon.get("max_subtitle_chars", 84))
    limit_lines = max_lines if max_lines is not None else int(canon.get("max_subtitle_lines", 2))
    reading_cps = float(canon.get("reading_cps", 18.0))

    raw_speakers = canon.get("speakers") or canon.get("characters") or []
    aliases = canon.get("speaker_aliases") or {}
    canonical_map = {s.lower(): s for s in raw_speakers}
    alias_map = {k.lower(): v for k, v in aliases.items()}

    raw_banned = (
        canon.get("banned_terms")
        or canon.get("forbidden_terms")
        or canon.get("anachronisms")
        or []
    )
    global_banned = [(t, compile_term_pattern(t)) for t in raw_banned if compile_term_pattern(t)]

    speaker_banned = {}
    for spk, terms in (canon.get("speaker_banned_terms") or {}).items():
        compiled = [(t, compile_term_pattern(t)) for t in terms if compile_term_pattern(t)]
        if compiled:
            speaker_banned[spk.lower()] = compiled

    known_targets = {t.lower() for t in (canon.get("known_targets") or [])} | TERMINAL_TARGETS

    warnings = []

    # 1. Duplicate IDs
    seen_ids = {}
    all_defined_lower = set()
    for item_id, line_no in defined_ids:
        key = item_id.lower()
        all_defined_lower.add(key)
        if key in seen_ids:
            first_line = seen_ids[key]
            loc = f" (first seen at line {first_line})" if first_line else ""
            warnings.append({
                "code": "duplicate_id",
                "severity": "error",
                "line": line_no,
                "id": item_id,
                "message": f"Duplicate dialogue/node ID '{item_id}'{loc}.",
            })
        else:
            seen_ids[key] = line_no

    # 2. Dialogue line checks (length, speaker, banned terms)
    total_chars = 0
    total_words = 0
    max_line_len = 0
    speakers_seen = set()

    for entry in entries:
        text = entry["text"]
        speaker = entry["speaker"]
        line_no = entry["line"]
        entry_id = entry["id"]

        lines = [ln for ln in text.splitlines()]
        flat_text = " ".join(ln.strip() for ln in lines if ln.strip())
        char_len = len(flat_text)
        word_len = len(flat_text.split())
        total_chars += char_len
        total_words += word_len
        if char_len > max_line_len:
            max_line_len = char_len

        # Subtitle length / line count check
        if char_len > limit_chars or len(lines) > limit_lines:
            reasons = []
            if char_len > limit_chars:
                reasons.append(f"{char_len} chars (max {limit_chars})")
            if len(lines) > limit_lines:
                reasons.append(f"{len(lines)} lines (max {limit_lines})")
            warnings.append({
                "code": "subtitle_too_long",
                "severity": "warning",
                "line": line_no,
                "id": entry_id,
                "message": f"Subtitle exceeds limit: {', '.join(reasons)}.",
            })

        # Speaker validation
        resolved_speaker = speaker
        if speaker:
            speakers_seen.add(speaker)
            if canonical_map:
                spk_lower = speaker.lower()
                if spk_lower in canonical_map:
                    resolved_speaker = canonical_map[spk_lower]
                elif spk_lower in alias_map:
                    resolved_speaker = alias_map[spk_lower]
                else:
                    suggestion = difflib.get_close_matches(
                        speaker, list(canonical_map.values()), n=1, cutoff=0.6
                    )
                    hint = f" Did you mean '{suggestion[0]}'?" if suggestion else ""
                    warnings.append({
                        "code": "unknown_speaker",
                        "severity": "error",
                        "line": line_no,
                        "id": entry_id,
                        "message": f"Unknown speaker '{speaker}'.{hint}",
                    })

        # Banned terms (global + speaker-specific)
        for term, pat in global_banned:
            if pat.search(text):
                warnings.append({
                    "code": "banned_term",
                    "severity": "warning",
                    "line": line_no,
                    "id": entry_id,
                    "message": f"Banned/anachronistic term '{term}' found.",
                })
        if resolved_speaker:
            for term, pat in speaker_banned.get(resolved_speaker.lower(), []):
                if pat.search(text):
                    warnings.append({
                        "code": "banned_term",
                        "severity": "warning",
                        "line": line_no,
                        "id": entry_id,
                        "message": f"Forbidden term '{term}' for speaker '{resolved_speaker}'.",
                    })

    # 3. Broken branch targets
    for br in branches:
        target = br["target"]
        t_lower = target.lower()
        if t_lower not in all_defined_lower and t_lower not in known_targets:
            suggestion = difflib.get_close_matches(
                target, [i for i, _ in defined_ids], n=1, cutoff=0.6
            )
            hint = f" Did you mean '{suggestion[0]}'?" if suggestion else ""
            warnings.append({
                "code": "broken_branch",
                "severity": "error",
                "line": br["line"],
                "id": br["id"],
                "message": f"Broken branch target '{target}'.{hint}",
            })

    line_count = len(entries)
    avg_chars = round(total_chars / line_count, 1) if line_count else 0.0
    est_seconds = round(total_chars / reading_cps, 1) if reading_cps > 0 else 0.0

    return {
        "file": str(script_path),
        "format": fmt,
        "ok": len(warnings) == 0,
        "metrics": {
            "line_count": line_count,
            "word_count": total_words,
            "unique_speakers": len(speakers_seen),
            "avg_chars_per_line": avg_chars,
            "max_chars_per_line": max_line_len,
            "est_reading_seconds": est_seconds,
            "node_count": len(seen_ids),
            "branch_count": len(branches),
            "warning_count": len(warnings),
        },
        "warnings": warnings,
    }


def run_self_test():
    canon = {
        "speakers": ["Warden", "Mira", "PA"],
        "banned_terms": ["okay", "smartphone"],
        "speaker_banned_terms": {"Warden": ["please"]},
    }

    with tempfile.TemporaryDirectory() as tmp:
        # 1. Ink script triggering all 5 warning categories
        ink_path = os.path.join(tmp, "scene.ink")
        with open(ink_path, "w", encoding="utf-8") as fh:
            fh.write(
                "=== intro ===\n"
                "Warden: Keep your badge visible. #id:line_01\n"
                "Wardn: Please check your smartphone before we walk down the long corridor into the flooded sub-basement. #id:line_01\n"
                "-> missing_knot\n"
                "-> END\n"
            )
        res_ink = check_narrative(ink_path, canon=canon)
        ink_codes = {w["code"] for w in res_ink["warnings"]}
        expected = {
            "subtitle_too_long",
            "unknown_speaker",
            "banned_term",
            "duplicate_id",
            "broken_branch",
        }
        assert expected.issubset(ink_codes), f"Ink missing codes: {expected - ink_codes}"
        assert any("Warden" in w["message"] for w in res_ink["warnings"] if w["code"] == "unknown_speaker")

        # 2. Markdown script (clean pass)
        md_path = os.path.join(tmp, "scene.md")
        with open(md_path, "w", encoding="utf-8") as fh:
            fh.write(
                "# hall_start\n"
                "**Warden:** Badge out. Six sharp.\n"
                "**Mira:** Right behind you.\n"
                "[Continue](#hall_end)\n\n"
                "# hall_end\n"
                "**PA:** Shift begins now.\n"
            )
        res_md = check_narrative(md_path, canon=canon)
        assert res_md["ok"], f"Markdown expected clean pass, got: {res_md['warnings']}"
        assert res_md["metrics"]["line_count"] == 3
        assert res_md["metrics"]["branch_count"] == 1

        # 3. JSON script (3-line subtitle + per-speaker banned term + broken choice target)
        json_path = os.path.join(tmp, "dialogue.json")
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump({
                "nodes": [
                    {
                        "id": "n1",
                        "speaker": "Warden",
                        "text": "Line one.\nLine two.\nLine three, please.",
                        "choices": [{"text": "Go", "target": "n2"}, {"text": "Bad", "target": "ghost_node"}],
                    },
                    {
                        "id": "n2",
                        "speaker": "Mira",
                        "text": "Copy that.",
                        "next": "END",
                    },
                ]
            }, fh)
        res_json = check_narrative(json_path, canon=canon)
        json_codes = {w["code"] for w in res_json["warnings"]}
        assert "subtitle_too_long" in json_codes, f"Expected 3-line subtitle warning: {res_json['warnings']}"
        assert "banned_term" in json_codes, f"Expected speaker banned_term warning: {res_json['warnings']}"
        assert "broken_branch" in json_codes, f"Expected broken_branch warning: {res_json['warnings']}"
        assert res_json["metrics"]["line_count"] == 2

        # 4. Yarn script (clean jump)
        yarn_path = os.path.join(tmp, "gate.yarn")
        with open(yarn_path, "w", encoding="utf-8") as fh:
            fh.write(
                "title: gate_open\n"
                "---\n"
                "Mira: Latch is loose.\n"
                "<<jump gate_inside>>\n"
                "===\n"
                "title: gate_inside\n"
                "---\n"
                "Warden: Stay quiet.\n"
                "===\n"
            )
        res_yarn = check_narrative(yarn_path, canon=canon)
        assert res_yarn["ok"], f"Yarn expected clean pass, got: {res_yarn['warnings']}"
        assert res_yarn["format"] == "yarn"

    print(json.dumps({"self_test": "passed", "cases": 4}, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Check game dialogue/script files against canon, readability, and branch rules."
    )
    parser.add_argument("script", nargs="?", help="Path to Markdown, JSON, Ink, Yarn, or text script.")
    parser.add_argument("--canon", help="Optional path to canon/glossary JSON file.")
    parser.add_argument("--max-chars", type=int, default=None, help="Max subtitle characters (default: 84).")
    parser.add_argument("--max-lines", type=int, default=None, help="Max subtitle lines (default: 2).")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any warnings are found.")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-tests and exit.")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    if not args.script:
        parser.error("script path is required unless --self-test is given")

    canon = load_canon(args.canon)
    result = check_narrative(
        args.script,
        canon=canon,
        max_chars=args.max_chars,
        max_lines=args.max_lines,
    )
    print(json.dumps(result, indent=2))
    if args.strict and not result["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
