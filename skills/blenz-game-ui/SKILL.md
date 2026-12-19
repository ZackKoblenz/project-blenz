---
name: blenz-game-ui
description: House rules for game UI and presentation - HUD layout, interaction prompts, subtitles, menus, controller support with strict controller vs mouse/keyboard input separation, fonts and in-world (diegetic) UI. Load it BEFORE designing, building, reviewing or changing any game HUD, menu, settings screen, prompt, subtitle, pop-up, quest/job display, font choice or screen effect, in any engine, because default game UI habits (floating labels, "Not yet" prompts, crowded HUDs, keyboard keys wired into controller menu focus) break these rules. Use with blenz-game-baseline. Not for websites or app UI.
---

# Game UI

The owner's standing UI preferences, learned on a shipped game. Treat them as defaults; a
project's own instructions (AGENTS.md, CLAUDE.md or equivalent) or the owner's direct words win. Pair with the `blenz-game-baseline` skill
(writing, American English, verification). Each rule says why, so you can judge cases it doesn't
name.

## 1. Put UI in the world first

The owner prefers diegetic UI: information that lives on objects in the game, not on a screen layer.

- **Text belongs on things.** Signs on boards, papers on desks, labels on crates, chalk on slates.
  No floating world labels for story or set dressing.
- **Turn HUD state into props when you can.** Examples that shipped: strikes shown as lumps of coal
  on the player's time card; a late shift shown as a red LATE stamp on a card; today's tasks on a
  job slip the player picks up and pockets (a key re-reads it), not a quest list; clues pinned to a
  red-string case board over the bunk.
- **Props open full-screen when read closely.** A board or paper the player interacts with opens a
  full-screen view of that same object (same layout, same tilt), not a generic text box.
- When a screen-space element is truly needed, style it as an object from the world (a card, a
  stamp, a tag) rather than a flat modern panel.

## 2. Keep the HUD small

- Pin only what the player must watch all the time (for example the clock and the main goal count).
- Show **one** contextual prompt at a time. Keep urgent warnings; drop the rest.
- Short timed alerts can be small icon chips that expire, not text banners.
- Offer a "reduced HUD motion" setting when the HUD animates.
- Put extra detail somewhere the player chooses to look (a board, a log, a pause screen).

## 3. Prompts appear only when the action works

- An interactable takes focus only when the player can use it **right now**. The look ray passes
  through anything unusable.
- No "Not yet", "Needs X" or "Locked" prompts during play. The world shows why (a closed door, an
  empty hook), and the job slip says what is next.
- The interact prompt sits just under the crosshair (about 140 px below center at 1280x720), with a
  small crosshair (about 20 px).

## 4. Subtitles and the dialogue log

- Subtitles show at most **2 lines**. A new line pushes the strip up; a third line bumps the oldest
  out with a short fade (about 0.6 s).
- The same line said twice does not stack. An empty line clears the strip.
- Keep a dialogue log on a key (about 200 lines per session) so nothing said is lost.
- Speaker names appear on subtitles. A name tag can change to show closeness (a character
  introduced by full name, then shown by nickname).

## 5. Safe areas

Keep HUD elements inside a title-safe margin. On a 1280x720 canvas: 80 px in from the left and
right edges, 64 px in from the top and bottom edges. Keep hints in the gutters beside the subtitle column so they never overlap it. Check at the
smallest and largest supported window sizes.

## 6. Fonts and type

- Pick one font that fits the game's period and look, and use it everywhere in the HUD (the shipped
  game used VCR OSD Mono for a VHS feel). Mixed fonts are for in-world documents only, where each
  writer can have a hand.
- Keep text readable at the lowest resolution: test the smallest size on a 1280x720 window.
- All text is American English (see `blenz-game-baseline`).

## 7. Readability of the world

- Give the player character a color code nobody else wears (the shipped game: orange tunic, cream
  trim, and no other elf in orange), so the player's body and their marks are never confused with
  others.
- Each threat has a readable tell (a sound, a light, a pose) so the player can learn its rule.
- Cards, stamps and tags tilt a little to feel hand-placed. In Godot, containers zero a child's
  rotation every sort: reapply the tilt in the container's `sort_children` signal.

## 8. Controller support and input separation

Build every menu, settings screen, modal, and HUD with controllers in mind from the start, while
keeping controller UI navigation and mouse/keyboard UI input **strictly separate**.

- **Design menus for controllers:** Every focusable control needs a clear focus ring/state, a
  predictable D-pad/left-stick focus graph (no dead ends or unreachable controls), standard
  confirm/back bindings (A/Cross to confirm, B/Circle to cancel/back, LB/RB for tabs), and zero
  hover-only interactions.
- **Treat controller and mouse/keyboard as separate UI inputs:** Maintain two clean, independent
  input paths—one for controller navigation, one for mouse/keyboard. Never merge them into a single
  shared menu-navigation pipeline.
- **Keyboards must NOT interact with controller menu support:** Do not bind keyboard keys (Arrow
  keys, WASD, Tab, Enter, Space, etc.) into the controller menu focus graph, and do not let
  keyboard events move, trigger, or mutate controller focus state. Letting keyboard input poke at
  controller menu navigation complicates focus management and causes dual-highlight states, ghost
  focus, stuck selections, and modal bugs.
- **Clean mode switching:** When gamepad input arrives, activate controller UI mode (show focus
  indicator, hide or park the mouse cursor). When mouse movement, clicks, or keyboard input arrives,
  switch to mouse/keyboard UI mode (clear controller focus highlight, show cursor) without
  forwarding keyboard events into the controller focus system. (A universal Escape / Start pause
  toggle is fine as long as it does not drive controller focus traversal.)

## 9. Checking UI work

- Send the owner three in-game screenshots of every visible UI change (see `blenz-game-baseline`).
- You cannot judge looks headlessly. Use the project's screenshot tool (render the real level or
  screen to an image and read it) before calling UI done, and say what still needs a human eye.
- **Multi-resolution screenshot capture:** Capture the changed HUD, menu, or prompt across the
  target aspect ratios the game supports, not only one desktop window. Common presets: `1080p`
  (1920x1080), `1440p` (2560x1440), `4k` (3840x2160), `steam-deck` (1280x800, 16:10), `ultrawide`
  (2560x1080, 21:9), and `mobile` (390x844). Always include the smallest and largest supported
  window sizes.
- **Run `scripts/ui_audit.py` before pitching:** This stdlib-only Python 3 script reads PNG/JPEG
  headers directly, computes action-safe (5% inset) and title-safe (10% inset) bounds, checks target
  aspect-ratio coverage, flags low-res or non-standard scaling captures, and optionally checks
  WCAG 2.1 contrast ratios for HUD text/background color pairs:

  ```bash
  python scripts/ui_audit.py hud_1080p.png hud_deck.png hud_ultrawide.png \
    --targets 1080p,steam-deck,ultrawide \
    --contrast "#F5E6C8,#1C1917"
  ```

  Run `python scripts/ui_audit.py --self-test` to verify the script if modified. Fix any warnings
  (missing target aspect ratios, low-res captures, contrast failures) before sending for review.
- New UI gets a small headless test for its logic (stacking, focus rules, hide/show conditions).
- **Pitching UI options to Project Blenz:** Stage big UI changes as a reviewable draft
  (screenshots or a branch) for the owner's verdict before merging, like art and audio candidates.
  Pitch the captured screenshots on the pitch board (see the `project-blenz` skill) and attach the
  `ui_audit.py` JSON output (`"ui_review": true`, `metrics`, and `warnings`) to each pitch option.
  Setting `"ui_review": true` enables Project Blenz's safe-area and accessibility overlays so the
  reviewer can inspect margins and readability directly on the screenshots.
- When you write a UI plan or spec as a `.md`, give it a visual page (mock-ups beat prose) per
  `blenz-game-baseline`.
