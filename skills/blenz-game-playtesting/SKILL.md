---
name: blenz-game-playtesting
description: House rules and workflows for automated game playtesting - scenario design (happy path, edge cases, input fuzzing, save/load, pause/resume, scene transitions), visual and state regression checks, screenshot capture hooks, structured bug reports, and pitching playtest results to Project Blenz with metrics and warnings. Load it BEFORE writing playtest harnesses, running automated gameplay checks, triaging playtest bugs, or submitting playtest reports, in any engine (Godot, Unity, Unreal, web/canvas). Use with blenz-game-baseline and project-blenz. Not for unit-testing pure math libraries or non-game web apps.
---

# Game playtesting

Standing rules for testing a playable build without fooling yourself. A project's own docs or the
owner's direct words win over this file when they disagree.

You cannot feel the game. Automate the checks you can, capture screenshots, report numbers, and
state clearly what still needs a human playtest.

## 1. Triage and ship-blockers

Match `blenz-game-baseline` priorities. Every finding goes into one of two buckets:

- **Must-fix (never ship):** crashes or unhandled exceptions, softlocks, lost or corrupted saves,
  and run-ending desyncs.
- **Patch-later:** minor visual glitches, polish items, non-blocking warnings, and tuning tweaks.

A green suite with a single softlock or save-loss bug is a failed build.

## 2. Automated gameplay scenarios

Cover these six categories in every playable build before asking the owner to test:

1. **Happy path:** boot -> title screen -> new game -> complete one full core loop (win and loss
   paths) -> return to title. Assert no errors and clean state reset on replay.
2. **Edge cases:** empty inventory, zero health/currency, world boundaries, rapid double-inputs on
   interact/confirm, canceling mid-action, and triggering two events on the same frame.
3. **Input fuzzing:** feed a seeded, deterministic pseudo-random input stream (movement, interact,
   pause, cancel, simultaneous opposing directions) for a fixed tick budget. Always log the seed so
   any crash or softlock reproduces identically.
4. **Save and load:** save mid-run (with non-default inventory, flags, and position), reload from a
   cold state, and assert key fields match. Also test missing, empty, and truncated save files so
   corruption falls back safely instead of crashing.
5. **Pause and resume:** pause during active motion, timers, and audio. Assert simulation time and
   physics freeze, audio ducks or pauses, and unpausing does not cause a huge delta-time jump.
6. **Scene transitions:** enter and exit levels, menus, and cutscenes repeatedly (at least 5 cycles).
   Assert no leaked nodes/entities, no lingering audio beds, and no duplicate event listeners.

## 3. Visual and state regression checks

- **State snapshots:** dump key gameplay state (player bounds, health, inventory, quest flags,
  entity/node count) at checkpoints as JSON. Fail when counts grow unbounded across scene cycles or
  required invariants break.
- **Softlock watchdog:** track a progress marker (objective, room, score, or player movement). If
  valid inputs produce no state change for a configured timeout (for example 15 s of sim time),
  flag `softlock: true` and capture a screenshot immediately.
- **Visual regression:** render from fixed camera poses with a fixed random seed and time-of-day.
  Compare against golden PNGs with a small pixel/perceptual tolerance to catch missing textures,
  broken lighting, or clipped HUD elements.
- **Performance and FPS drops:** sample frame times throughout each scenario. Track minimum FPS,
  average FPS, and count of frames below budget (default threshold: **30 FPS**, or 60 FPS for
  action games). Flag sustained hitches as warnings.

## 4. Screenshot capture hooks

- Wire a deterministic capture hook that saves PNGs named `<scenario>_<step>_<tag>.png` into a
  dedicated folder (for example `docs/playtest_captures/<run_id>/`).
- Always capture: boot/title, key gameplay moments, every failure or softlock frame, and
  before/after frames for visual changes.
- Follow `blenz-game-baseline`: any visible change needs at least **three** screenshots from
  different views or states. Inspect every screenshot yourself before pitching or reporting so you
  catch obvious clipping, black frames, or broken UI first.

## 5. Engine tips

- **Godot 4:** run logic checks with `godot --headless --path . res://tests/<scenario>.tscn` and
  fail on any `ERROR:` or `SCRIPT ERROR:` line. Inject `InputEventAction` / `InputEventKey` via
  `Input.parse_input_event()`. Capture frames on a GPU-capable run with
  `get_viewport().get_texture().get_image().save_png(path)` after `await RenderingServer.frame_post_draw`.
  Read FPS and object counts via `Engine.get_frames_per_second()` and `Performance.get_monitor()`.
- **Unity:** use Unity Test Framework **PlayMode** tests with `InputTestFixture` for deterministic
  input. Use `-batchmode -nographics` for headless logic and a GPU runner with
  `ScreenCapture.CaptureScreenshot` for visual checks. Fail on unexpected logs via
  `LogAssert.ignoreFailingMessages = false`.
- **Unreal Engine:** use Functional Tests or the Automation Framework with `AutomationDriver` for
  input simulation. Run `-NullRHI` for logic tests and `-ExecCmds="Automation RunTests <suite>"` in
  CI. Capture screenshots with `AutomationLibrary::TakeAutomationScreenshot` or `HighResShot`.
- **Web / Canvas / WebGL:** drive the build with Playwright or Puppeteer in Chromium (enable WebGL
  via SwiftShader flags when headless). Capture `page.on("pageerror")` and `console.error`, seed
  `Math.random` and fixed-step clocks before boot, sample `requestAnimationFrame` deltas for FPS,
  and take PNGs with `page.screenshot()`.

## 6. Aggregating runs into bug reports

Have your harness emit one JSON file (a list of scenarios or `{"run_id": ..., "scenarios": [...]}`)
or a JSONL log (one scenario object per line). Each scenario record supports:

```json
{
  "id": "save-load-mid-shift",
  "name": "Save and load mid-shift",
  "status": "fail",
  "duration_s": 12.4,
  "errors": ["NullReferenceException in Inventory.Restore()"],
  "softlock": false,
  "save_loss": true,
  "fps_samples": [60, 58, 22, 19, 55],
  "screenshots": ["captures/save-load_01_fail.png"],
  "repro_steps": ["Start new game", "Pick up wrench", "Save and reload"]
}
```

Use the bundled stdlib script `scripts/playtest_report.py` (resolve relative to this skill's
directory) to validate the log and generate both a Markdown bug report and a Project Blenz JSON
payload with `metrics` and `warnings`:

```bash
python "<skill_dir>/scripts/playtest_report.py" playtest_run.jsonl \
  --md docs/playtest_report.md \
  --blenz docs/pitches/playtest-run.json \
  --fps-threshold 30
```

Run `python "<skill_dir>/scripts/playtest_report.py" --self-test` to verify the script itself.

## 7. Pitching results to Project Blenz

When a playtest run finishes and needs owner review (triage decisions, visual regressions, or
go/no-go before release), pitch the results on Project Blenz (see the `project-blenz` skill) rather
than dumping raw logs in chat:

- Include the generated Markdown report and key failure or comparison screenshots as options in the
  pitch JSON.
- Keep `metrics` (pass rate, counts of failures, errors, softlocks, FPS drops, min/avg FPS) and
  `warnings` (every blocker, softlock, FPS drop, or missing artifact) in the payload so the owner
  sees build health at a glance.
- End your report with an explicit **Needs human playtest** list (feel, pacing, difficulty, audio
  mix, readability). Never claim a build "feels good" from automated runs alone.
