# Profile: Narrative / Sim

Creative and design defaults for narrative, adventure, management, and life-sim games. Apply
alongside the universal rules in `SKILL.md`. Confirm these defaults with the owner early; the
game's design doc or the owner's direct words win where they disagree.

## World state and consequences

- **Explicit state tables:** Keep story flags, schedules, inventory, and relationship values in
  central, inspectable data structures — never scatter narrative state across ad-hoc scene scripts.
- **Grounded payoffs:** Choices produce concrete, in-world consequences (dialogue callbacks,
  changed schedules, new items, altered spaces) that respect literal continuity.
- **No narrative soft locks:** Critical story progression must remain reachable even if the player
  misses optional leads, fails a check, or visits scenes out of order.

## Dialogue and pacing

- **Voice discipline:** Check every new line against the character sheet and canon doc so voices
  stay distinct across long scripts.
- **Interactive beats:** Keep individual dialogue turns concise and break up exposition with
  player action, choice, or exploration.
- **Clean saves:** Save and restore state reliably across day, chapter, and scene boundaries.

## Debug additions

In addition to the universal debug tools, wire up:

- **Timeline jumps:** Jump to any day, chapter, time of day, or story beat, and fast-forward
  clocks or NPC schedules.
- **State inspector:** View and edit story flags, quests, inventory, and relationship values at
  runtime.
- **Event triggers:** Trigger specific scenes, conversations, or endings directly for testing.
