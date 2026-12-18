# Profile: Horror

Creative and design defaults for horror games. Apply alongside the universal rules in `SKILL.md`.
Confirm these defaults with the owner early; the game's design doc or the owner's direct words win
where they disagree.

## Threats and encounters

- **Distinct threat rules:** One enemy chases. Others threaten in other ways (grab and hold, throw,
  track, block) so the player reads each threat by its rule.
- **Looping spaces:** Levels loop — every room has at least two exits, so the player is never
  cornered, always chased.
- **Checkpoint recovery:** A catch sends the player to a checkpoint, not to the start.

## Tone and writing

- **Sincere institutions:** Institutions, tapes, memos, PA systems, and managers are sincere. They
  do not know they are in a horror game. Deadpan normalcy carries more dread than ominous phrasing.
- **Restraint over spelling it out:** Let empty spaces, missing names, sound cues, and behavior
  carry the unease. Never use dialogue or UI text to tell the player something is creepy or wrong.

## Content boundaries and warnings

- **Gore rules:** Gore is allowed on adult characters to make the player feel guilt; cut away from
  lingering close-ups. Children are never shown hurt or as bodies. Every gore asset gets a human
  look before shipping.
- **Store page warnings:** The store page carries content warnings that match what is in the game.

## Debug additions

In addition to the universal debug tools, wire up:

- **AI sight ("eyes") toggle:** Draw each threat's eye point, facing line, and real sight cone
  through walls near the camera.
- **Threat controls:** Spawn, freeze, despawn, and display current AI state (patrol, alert, chase)
  and target.
- **Lighting toggle:** Full-bright or darkness bypass for inspecting dark spaces and geometry.
