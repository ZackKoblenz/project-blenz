---
name: blenz-game-baseline
description: House style and universal rules for game work, plus opt-in genre profiles (horror, action, cozy/puzzle, narrative/sim). Load it BEFORE writing any game text - NPC dialogue, barks, item or lore notes, letters, signs, UI copy, itch.io or Steam store pages, character sheets - because default writing breaks its rules (no winking tag lines, show don't tell, American English, month-first dates) and the result gets rejected. Also load it before starting, scoping or planning a game or game jam (it sets the game's direction with the owner before any scaffold), spawning subagents to build game systems, or reviewing game dialogue or code, in any engine (Godot, Unity, Unreal, web). Covers fun-first priorities, controller support, how agents split and verify work, debug tools, asset approval, docs that need a visual page, and genre profiles in references/profiles/. Pitching options to the owner is covered by the project-blenz skill. Not for non-game writing or general programming questions.
---

# Game baseline

These are the owner's standing universal rules for game work, learned across real projects. Treat
them as the default for every game. Precedence when rules disagree:

1. The owner's direct words
2. The project's own instructions (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md` or equivalent), `blenz-profile.md`, or design doc
3. Any active genre profile in `references/profiles/`
4. The universal defaults in this file

When you start a new game, run the kickoff in section 0 before you build anything. Then copy the
parts that apply into the project's agent instructions (or point to this skill from it), declare a
genre profile if one fits, and create a canon doc for the story (see "Canon doc" below). When you brief a subagent, paste the sections it needs (including any
active profile); subagents do not inherit skills.

## Project profiles

Genre-specific creative and design defaults live outside this file so non-horror games do not
inherit horror assumptions.

Available profiles:
- [references/profiles/horror.md](references/profiles/horror.md) — chase/threat rules, looping levels, checkpoints, gore boundaries, sincere dread
- [references/profiles/action.md](references/profiles/action.md) — responsive controls, telegraphs, enemy roles, fast restarts, combat debug
- [references/profiles/cozy-puzzle.md](references/profiles/cozy-puzzle.md) — reversible mistakes, teach-by-play, rule consistency, puzzle debug
- [references/profiles/narrative-sim.md](references/profiles/narrative-sim.md) — explicit story state, grounded consequences, voice discipline, timeline debug

**How to select a profile:**
1. Check the project root for `blenz-profile.md`, or a `Profile:` / `Genre profile:` line in the
   project's agent instruction file (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, or equivalent) or game
   design doc.
2. If one or more profiles are declared (for example `horror` or `narrative-sim, horror`), read the
   matching file(s) in `references/profiles/` and apply them alongside this file.
3. **If no profile is declared, default to the universal rules in this file only.** Do not apply
   horror or other genre defaults unless declared or requested. When starting a new project that
   clearly fits a profile, propose adding `blenz-profile.md` (or a line in the project's agent
   instructions) and confirm with the owner.

Minimal `blenz-profile.md` example at project root:

```markdown
Profile: horror
Notes: First-person stealth; checkpoints at safe rooms.
```

## 0. New game kickoff: set the direction before the scaffold

A prototype is only as good as the direction behind it. Before you create a project, pick an engine
or write any scaffold code for a new game, lead the owner through these questions:

1. **What engine?** (Godot, Unity, Unreal, web, other)
2. **What platform(s)?** (PC, Mac, Linux, web, mobile, Switch, PlayStation, Xbox, Steam Deck)
3. **What demographic?** (who plays it: age range, experience level, what else they play)
4. **What genre?**
5. **When should this release?** (a date, a jam deadline, or "no date yet")
6. **What is the gameplay goal?** (what the player is trying to do, and what the core loop
   feels like moment to moment)
7. **What games should it feel like?** (two or three reference games, and what to take from
   each: "the dash from Hades, the dread of Iron Lung")
8. **What should the player feel in the first 30 seconds?** (this decides what gets built first)
9. **Who is making it, and with what?** (solo or a team; who does art, audio and writing; how much
   generated, bought or free asset-pack content is acceptable)
10. **How does it make money, if at all?** (premium, free, free with a demo, jam entry, portfolio
    piece)
11. **How long is a play session?** (5-minute runs or 2-hour sittings; this drives saves,
    checkpoints and pacing)
12. **What is off-limits?** (content to avoid, the target age rating, features the owner never
    wants)
13. **What is the smallest playable version?** (the one thing the first prototype must prove before
    anything else is built)

Questions 1-6 are required. Questions 7-13 sharpen the prototype; ask them too, but accept "not
sure yet" and record it as open.

How to run it:
- **Lead, don't just ask.** For each question, give two or three concrete options with a
  recommendation and a one-line reason, based on what the owner has already said. Example: "Godot
  (recommended: fast 2D iteration and free web export) or Unity."
- Ask a few questions at a time, not all thirteen at once. Skip any the owner has already answered.
- **Check that the answers fit together and say so plainly.** Examples: a two-week deadline with an
  open-world goal; a console target with a web-only engine; a young audience with a gore-heavy
  genre. Propose a fix, such as a smaller goal or a different platform.
- When the choice is visual or a matter of taste (art direction, mood, reference games), pitch the
  options on Project Blenz with the `project-blenz` skill rather than describing them in chat.
- **Do not build the scaffold until the owner confirms the direction.** If the owner says "just
  pick", choose the recommended answers, state them, and get a yes before building.

Record the answers in `blenz-profile.md` at the project root, so every later agent and subagent
starts from the same direction:

```markdown
Profile: action
Engine: Godot 4
Platforms: PC (Steam), Steam Deck
Audience: 16+, fans of short arcade roguelites
Genre: top-down twin-stick roguelite
Release: game jam, due 3/14
Gameplay goal: clear each arena in under two minutes by chaining dashes through enemies
Feels like: Hades (dash and hit feel), Nuclear Throne (screen-filling chaos)
First 30 seconds: dash through three enemies in one chain and hear the combo land
Team: solo; free asset packs OK for props, no generated character art
Business model: free jam entry, maybe premium later
Session length: 10-minute runs
Off-limits: no gore; aim for an E10+ rating
Smallest playable: one arena, one enemy type, dash plus attack
```

The genre answer usually selects a profile (see "Project profiles" above). The platform answer
decides controller scope (section 8). The release date sets how much scope fits
(section 1). The smallest playable version is the first milestone: build that before anything
else, and get the owner to play it.

## 1. Priorities

- **Fun first.** "A fun game with some bugs is better than a boring game with none." When scoping,
  prefer another fun feature over another polish pass.
- **Never ship:** crashes, soft locks, lost saves, run-ending desyncs. Everything else can be a
  patch. Triage playtest findings into must-fix (those four) and patch-later.
- Content-complete a day or more before the release date, so the last day is testing.

## 2. Language: American English

All player-facing text is American English, and so are new docs.

- Spelling: color, gray, center, cozy, rumor, meter, favorite. "Mrs." and "Mr." take a period.
- Words: cookie (not biscuit), flashlight (not torch), mom (not mum), sled (not sledge), trash
  (not bin), stroller, pacifier, allowance, soccer, teacher (not "Miss"), "check off" (not "tick").
- Dates are month first: `12/23`, `DEC 23`, `Dec 23`. Times as an American would say them
  ("twelve-thirty", not "half twelve").
- Units for the player in feet and miles unless the setting says otherwise.

Full list of swaps and traps: [references/american-english.md](references/american-english.md).

## 3. Writing dialogue and story text

The owner reads every line. These rules cover dialogue, barks, PA lines, notes, letters, signs,
memos, ending text, UI copy and the store page.

### Say it straight

The habit the owner hates: a line states something ordinary, then adds a tag that winks at the
twist, joke, or genre, or tells the reader to notice it. It reads as trying too hard, or as
treating the player as too stupid to work it out.

- Say the plain thing and stop. "Feed the reindeer." The empty stall does the work.
- Cut tags like "Probably.", "Don't ask.", "Don't think about it.", "...anyway.", "if you know what
  I mean", a knowing "right?". Read the line again without the tag; it is nearly always better.
- Characters, institutions, tapes, memos and managers are sincere. They do not know they are in a
  game or a genre piece.
- **The test:** would this person say this, to this listener, if nobody else were reading? If the
  line only works as a nod to the audience, cut it.
- A character may still be funny in their own voice, for their own reasons (a scared kid joking
  to cope is fine). The rule is against the narrator's wink, not against personality.

Examples of rejected lines and their rewrites: [references/dialogue.md](references/dialogue.md).

### Show, don't tell

- No line points the player at a clue, says something is strange, or says what to feel.
  "The printer's got something with your name on it" was rejected as on the nose.
- Prefer objects, echoes and consequences: a made bed that is never made, a stool pushed in,
  a name missing from a list.
- No character explains the lore. If the lore must be stated, one in-world document states it.

### Payoffs make literal sense

Every payoff must work in the world, not just in the plot. A rescue target must have someone in
it; an item cannot be in two places at once; a character cannot know what they could not know.
Check continuity before you ship a story change.

### Notes and found documents

A note stays only if it has a named writer, a named reader, a reason to be in that spot, and a
payoff (a job, a beat, a clue or an edge in play). Otherwise cut it or rewrite it.

### Text in the world

Prefer diegetic text: signs on boards, papers on desks, labels on objects. Avoid floating labels
and UI pop-ups for story. For HUD, menus, prompts, subtitles and settings, load the `blenz-game-ui` skill.

### Characters

Give every named character a character sheet (canon traits with quotes, what others say about
them, personality, fears or wants, habits, arc, feature hooks). Mark what is canon (in the game) and what is
proposed. Use the sheet when writing new lines for them.

### Canon doc

Each game has one story canon doc (for example `docs/STORY_GUIDE.md`) that every line must agree
with. Put these writing rules at the top of it, then the cast, the timeline, rosters and counts.
Update it when the owner decides something. The owner's decisions go in with their date.

## 4. Building with agents

- **One agent per feature, each in its own worktree and branch.** The lead session integrates:
  reviews, merges, wires sub-scenes into the main level, runs the full test suite.
- **Ownership:** scene and level files merge badly. An agent edits only the files its task names.
  New work goes in its own sub-scene; the agent lists the exact wiring steps for the integrator.
- **Shared text tables** (one CSV of lines): each agent appends its own block; the lead resolves.
- **Verify before reporting done.** Run the engine's import and the headless tests; new systems
  get a small headless test scene. Quote the pass/fail lines. For Godot:
  `godot --headless --path . --import` (no ERROR lines) and `godot --headless --path . res://tests/<test>.tscn`.
- **Be honest about limits.** You cannot judge feel, pacing, tone, audio mix or looks headlessly. Say what
  needs a human playtest; never claim it. Use the project's screenshot tool when there is one.
- **Three screenshots for anything visible.** When a change adds or changes something the player
  can see in the game (a model, level, light, effect, HUD, menu, debug view), render three example
  screenshots from the real game and send them to the owner with the report. Pick three different
  views or situations, look at each one yourself first, and fix what is plainly wrong before you
  send them. If the project has no screenshot tool, build a small one (a scene that loads the
  level, places a camera and saves PNGs).
- **Subagent report format:** what was built (files), verification run and its output, integration
  steps, the three screenshots for visible changes, what needs a human to playtest or decide.
- Code: static typing, tunables exported, content in data files not hard-coded, cross-system
  messages through an events bus, never treat "the player" as a singleton (keep co-op possible).

## 5. Debug menu from the first build

Every game has a debug menu or debug console from its first playable build. Don't wait until
testing gets slow.

- **Defaults, always present:** god mode (nothing can hurt or catch the player), noclip (fly
  through walls), and speed modifiers (player move speed and game time scale).
- **Debug views, always present:** a hitbox toggle that draws every entity's collision shapes
  (bodies and trigger areas in different colors) and its interaction, catch, or attack radius. For
  games with AI vision or detection, also include an eyes toggle that draws each entity's eye point,
  facing line and sight cone (its real range and angle). Draw overlays through walls, only near the
  camera, and add new entities to them as they are built.
- **Reassess with every feature.** When a feature lands, ask what a tester needs to reach it,
  trigger it, skip it or see its state, and add that command: jump to a level, day or checkpoint;
  spawn or freeze an enemy; give an item; finish or reset a task; show hidden state (AI target,
  timers, flags).
- A feature's report lists the debug commands it added, or says why it needs none.
- Keep debug tools out of players' hands: hide them behind a dev flag or strip them from release
  builds.
- Headless tests can drive the same commands, so keep them callable from code, not only from
  key presses.

### FPS overlay in player settings

Every game ships with a **Show FPS** toggle in its settings menu, off by default. Unlike the debug
tools, it stays in release builds. When it is on, a small corner readout shows frames per second
(add frame time in ms if it fits). Save the toggle with the other settings. Players use it to
report performance problems, and testers use it on real hardware.

## 6. Assets

- **Never swap a shipped sound or art asset directly.** Build the candidate, put old and new side
  by side (for example `docs/audio_candidates/<name>_old` and `_new`), and let the owner approve
  each one on the pitch board (load the `project-blenz` skill for how to pitch). Level changes (gain, normalization, bus effects) do not
  need per-asset approval.
- For asset rules beyond this (sourcing, naming, art, models), load the `blenz-game-assets` skill.

- Leave unused asset files in place unless the owner says to delete them.
- Check new 3D assets for z-fighting, floating parts and bad normals before calling them done.

## 7. Docs come with a visual

The owner has a short attention span and needs visuals. Whenever you write a `.md` doc (plan,
design doc, character sheets, report), also make a matching visual HTML page next to it
(`docs/NAME.html`): cards, color, drawings, timelines, little at a glance. Publish it as an
artifact when an artifact tool is available, and give both the file path and the link. This
applies to docs, not code or config.

## 8. Controller support

Every game supports a standard gamepad (Xbox, PlayStation, Steam Deck / Switch layouts) alongside
mouse and keyboard from the first playable build, unless the owner explicitly scopes a game as
mouse-only or keyboard-only.

- **Full coverage:** Gameplay movement, camera/aim, interactions, pause, settings, and every menu
  must be playable start-to-finish on a controller with no mouse fallback required.
- **Analog feel:** Apply a radial stick deadzone (about 0.15–0.20) so worn sticks do not drift, and
  keep look/aim sensitivity tunable in settings.
- **Prompts match the active device:** Swap on-screen button glyphs automatically between controller
  and keyboard/mouse based on the last real input received.
- **Clean disconnect:** If the active controller disconnects mid-play, pause the game cleanly
  instead of letting the player die or soft-lock.
- **Separate UI input modes:** Controller UI navigation and mouse/keyboard UI input are separate
  systems. Do not let keyboard keys drive or interact with controller menu focus—see
  `blenz-game-ui` for the exact menu separation rules.
