# Profile: Cozy / Puzzle

Creative and design defaults for cozy, relaxing, and puzzle games. Apply alongside the universal
rules in `SKILL.md`. Confirm these defaults with the owner early; the game's design doc or the
owner's direct words win where they disagree.

## Comfort and pacing

- **Reversible mistakes:** Avoid punishing fail states by default. Prefer undo, step-back, or
  instant room reset over progress-wiping setbacks.
- **Respect player time:** Avoid forced wait timers, sluggish unskippable animations, or tedious
  backtracking after a mistake.

## Puzzle readability and fairness

- **Teach by play:** Introduce mechanics through safe, focused early puzzles rather than walls of
  tutorial text.
- **Consistent rules:** Every mechanic follows the same rule everywhere. Hidden exceptions,
  ambiguous interactions, and pixel-hunt solutions are bugs.
- **Legible state:** Make cause-and-effect obvious at a glance using clear silhouettes, audio
  confirmation, and colorblind-safe cues (shape or pattern, not color alone).

## Tone and writing

- **Grounded warmth:** Keep dialogue warm, specific, and sincere. The universal rule against
  winking meta-jokes still holds — characters care about small, real things rather than narrating
  how cozy the game is.

## Debug additions

In addition to the universal debug tools, wire up:

- **Puzzle navigation:** Jump to any level, room, or puzzle; reset the current puzzle cleanly.
- **Solve and skip:** Instant-solve or skip-puzzle command so testers can verify downstream flow.
- **Rule state view:** Toggle showing hidden puzzle state (links, switches, move counts, grid
  coordinates, valid targets).
