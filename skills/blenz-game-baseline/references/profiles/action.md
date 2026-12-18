# Profile: Action

Creative and design defaults for action, combat, shooter, and platformer games. Apply alongside
the universal rules in `SKILL.md`. Confirm these defaults with the owner early; the game's design
doc or the owner's direct words win where they disagree.

## Feel and readability

- **Responsiveness first:** Favor crisp input handling (input buffering, coyote time for jumps,
  clear cancel windows, readable hitstop) over sluggish realism.
- **Clear telegraphs:** Every enemy attack, hazard, and phase shift has a distinct visual and audio
  wind-up before active frames.
- **Distinct enemy roles:** Enemies fill readable roles (rusher, ranged, area denial, heavy) so
  encounters parse at a glance during fast play.

## Pacing and iteration

- **Fast restarts:** Failure returns the player to active play in seconds, with fair checkpoints
  and skippable transitions.
- **Data-driven feel:** Export movement and combat tunables (speeds, damage, cooldowns, i-frames,
  knockback, stamina) into data files or inspector fields so combat feel can be tuned without
  rewriting logic.

## Writing and combat UI

- **Scannable under pressure:** Combat barks, callouts, and HUD prompts stay ultra-short. Never
  interrupt active controls with unskippable text boxes.

## Debug additions

In addition to the universal debug tools, wire up:

- **Combat toggles:** God mode / invulnerability, infinite ammo or stamina, one-hit kill, and
  enemy freeze.
- **Frame inspection:** Hitbox/hurtbox/active-frame overlays and a time-scale slow-motion toggle
  for checking timing windows.
- **Encounter jumps:** Commands to load any arena, wave, or boss phase directly.
