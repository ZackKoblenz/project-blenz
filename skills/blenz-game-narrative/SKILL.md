---
name: blenz-game-narrative
description: House rules for game narrative and dialogue - world canon and bible structure, character voice sheets and forbidden vocabulary, story continuity and timeline consistency, dialogue pacing and subtitle readability, branching state flags, and pitching dialogue variants (including blind comparisons) in Project Blenz. Load it BEFORE writing, editing, branching, localizing or reviewing any game dialogue, script, bark, codex entry, in-world note or lore doc, in any engine, because default habits (contradicting canon, flattening character voices, writing oversized subtitles, leaving broken branch targets, overwriting shipped lines directly) break these rules. Use with blenz-game-baseline. Not for out-of-game marketing copy, technical docs or non-game prose.
---

# Game narrative

The owner's standing rules for game writing, dialogue, lore and branching scripts. A project's own
canon docs or the owner's direct words win over this file. Pair with `blenz-game-baseline` for
American English, deadpan tone and anti-winking dialogue rules.

## 1. World canon and bible structure

- Keep one canonical source of truth for the world (for example `docs/canon.md` plus a structured
  glossary `docs/narrative/canon.json` for automated checks).
- Separate **established canon** (shipped facts), **in-world rumors** (unreliable beliefs characters
  hold), and **open questions** (unsettled ideas). Never treat a rumor or draft note as hard canon.
- Record proper nouns, dates, locations, factions, rules of the world and exact spellings in the
  canon doc. Update canon in the same change when a new fact is approved.
- Never silently contradict shipped canon. If a new scene needs a retcon, flag it to the owner
  first.

## 2. Character voice sheets and forbidden vocabulary

- Every speaking character gets a short **voice sheet**:
  - Cadence and sentence length (clipped vs. rambling, fragments vs. full clauses).
  - Register and vocabulary (trade jargon, formal vs. colloquial, what they notice first).
  - Verbal habits and hard boundaries (what they never admit, never joke about, never say).
- **Hide-the-name test:** if you strip speaker names from a two-person exchange, the reader should
  still tell who is speaking.
- Maintain a **forbidden vocabulary list** in canon (global anachronisms, setting-breaking modern
  slang, out-of-character words per speaker). Check every draft against it.
- Cut winking tags and meta-commentary ("Probably.", "Don't ask.", "Smile anyway."). See
  `blenz-game-baseline/references/dialogue.md`.

## 3. Story continuity and timeline consistency

- Track **who knows what, and when**. A character cannot reference an event, clue or name before
  they could plausibly learn it.
- Check elapsed time, travel order, day/night cycles and item custody across adjacent scenes.
- Keep dialogue and node IDs **stable** once referenced by voiceover files, localization tables or
  save data. Rename an ID only if you update every reference and confirm no save migration breaks.
- When revising a scene, check incoming and outgoing scenes so tone, stakes and physical positions
  still match.

## 4. Dialogue pacing and readability

- **Subtitles:** max **42 characters per line**, max **2 lines** (**84 characters** per subtitle
  block). Split longer speeches into consecutive beats rather than cramming a third line.
- **Reading speed:** target **15 to 20 characters per second** (about 180 words per minute max).
  Keep short lines on screen at least **1.2 seconds**. Never auto-advance faster than a player can
  read while playing.
- **Barks and callouts:** **8 words or fewer** (about 45 characters). Front-load the actionable
  word ("Reloading!", "Left flank!", "Door's jammed!"). No multi-sentence speeches during active
  gameplay.
- **In-world text:** keep PA/radio lines around 12 words and readable notes around 120 words unless
  the owner asks for a longer document. Break long notes into short paragraphs.

## 5. Branching state flags

- Use clear, scoped flag names (`act1_met_warden`, `quest_lantern_given`, `npc_mira_trust`). Prefer
  booleans for milestones and bounded integers for counters or trust levels.
- Keep a single registry of flags: name, type, default value, which nodes set it, and which nodes
  read it.
- **Every branch target must resolve** to a defined node or an explicit terminal (`END`, `DONE`).
  No dangling jumps, unreachable orphan nodes, or unintentional dead ends.
- **Reconverge branches** early. Carry player choices forward with state-gated flavor lines and
  callbacks instead of duplicating whole scenes.

## 6. Pitching dialogue and narrative variants in Project Blenz

- **Never overwrite shipped dialogue directly** when changing voice, tone, pacing or a key story
  beat. Pitch candidates on the Project Blenz pitch board (see the `project-blenz` skill) with the
  shipped version marked `"current": true`.
- Use **blind comparisons** (`"blind": true`) when testing voice rewrites, alternate phrasings or
  tone passes so the owner judges the lines on the page without bias toward "old" or "new".
- Run `scripts/check_narrative.py` on each candidate and include its `metrics` and `warnings` on the
  pitch option so length, reading time and canon checks sit beside the text.

```json
{
  "id": "warden-intro-rewrite",
  "title": "Warden intro dialogue",
  "question": "Which voice lands best?",
  "blind": true,
  "options": [
    {
      "id": "current",
      "label": "Current shipped intro",
      "current": true,
      "text": "Warden: Keep your badge visible. Shift starts at six.",
      "metrics": {"line_count": 1, "word_count": 9, "max_chars_per_line": 46, "warning_count": 0},
      "warnings": []
    },
    {
      "id": "terse",
      "label": "Terse rewrite",
      "text": "Warden: Badge out. Six sharp.",
      "metrics": {"line_count": 1, "word_count": 4, "max_chars_per_line": 21, "warning_count": 0},
      "warnings": []
    }
  ]
}
```

- Act on the owner's decision and feedback. A follow-up pass is a new pitch with a new `id`.

## 7. Checking narrative work

The checker script lives next to this file in `scripts/check_narrative.py`. Resolve it relative to
this skill's directory, wherever the agent installed it, and replace `<helper>` with that absolute
path. Run it with `python`, or `python3` where `python` is not found:

```bash
python "<helper>" path/to/script.ink --canon docs/narrative/canon.json
```

It supports Markdown (`.md`), JSON (`.json`), and Ink/Yarn/plain `Speaker: Line` scripts, and
outputs JSON with `metrics` and `warnings` for subtitle length, unknown or misspelled speakers,
banned terms, duplicate dialogue IDs and broken branch targets.

Before pitching or merging narrative work:
1. Run `check_narrative.py` against the project's canon JSON (if present) and resolve all errors.
2. Verify speaker voices, timeline/knowledge gates and flag transitions.
3. Report: files changed, checker metrics and warnings, and any variants pitched for approval.
