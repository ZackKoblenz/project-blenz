---
name: blenz-game-release
description: House rules and preflight workflow for shipping a game build - export validation, clean git tree and version bump checks, secret/debug/dev-asset leak scanning, packaging and SHA-256 checksums, git changelog drafting, Steam/itch.io/web platform checklists, and pitching the release candidate in Project Blenz before any public publish. Load it BEFORE cutting a release candidate, exporting a distribution build, tagging a version, writing release notes, or uploading to Steam, itch.io or web, in any engine (Godot, Unity, Unreal, web). Use with blenz-game-baseline and project-blenz. Not for non-game software releases or CI/CD infrastructure setup.
---

# Game release

The owner's standing checklist for turning a working game into a shippable build. A project's own
release docs or the owner's direct words win over this file. Never publish, upload, or push a
public release tag without owner sign-off on the Project Blenz pitch board.

Run the preflight script next to this file (`scripts/preflight.py`) before pitching a release
candidate. Resolve `scripts/preflight.py` relative to this skill's directory, wherever the agent
installed it, and run it with `python` (or `python3` where `python` is not found).

## 1. Clean tree and version bump

- **Clean working tree.** `git status` must be empty before exporting a release candidate. No
  untracked scratch files, dirty scenes, or unmerged feature worktrees.
- **One version everywhere.** Bump the version once and verify it matches across all project
  manifests, export presets, in-game title/settings readout, and the planned git tag (`vX.Y.Z` or
  `vX.Y.Z-rc1`).
- **Content-complete first.** Follow `blenz-game-baseline`: freeze content at least a day before
  release so the final pass is testing and fixing crashes, soft locks, lost saves, and desyncs.

## 2. Export and build validation

- **Clean export directory.** Export into an empty folder named with version and target platform
  (for example `dist/mygame-v1.0.0-win64/`). Never overwrite an older build in place.
- **Engine checks before export.** Run the engine's headless import and test suite first. For
  Godot: `godot --headless --path . --import` (zero `ERROR` lines) and all headless test scenes.
- **Release flags only.** Confirm debug builds, verbose logging, god mode, noclip, hitbox/eyes
  debug overlays, and dev hotkeys are stripped or gated behind a dev-only flag.
- **Keep player Show FPS.** Per `blenz-game-baseline`, the settings menu **Show FPS** toggle stays
  in release builds (off by default).
- **Smoke test the exported binary.** Launch the exported build outside the editor (not just
  in-editor play), reach the main menu, start a run, save, reload, and quit cleanly. Note what
  still needs a human playtest on target hardware.

## 3. Leak and hygiene scan

Before packaging, scan the export folder and repo for leaks:

- **Secrets and credentials:** `.env`, `.env.*`, `*.pem`, `*.key`, API tokens, `credentials*`,
  `secrets*`, store upload keys.
- **Debug and temp artifacts:** `*.pdb`, `*.dSYM`, `*.tmp`, `*.bak`, `*.orig`, `*.log`,
  `.DS_Store`, `Thumbs.db`.
- **Dev and audition folders:** `docs/audio_candidates/`, `raw_assets/`, `.git/`, scratch scripts,
  or test scenes accidentally bundled into the export.
- **Unoptimized or oversized assets:** raw source files (`.psd`, `.blend`, `.xcf`, `.bmp`,
  uncompressed `.wav` where compressed audio is expected) and unusually large files (default flag
  threshold: 50 MB).
- **Code markers (optional):** run with `--check-todos` when auditing for stray `TODO`/`FIXME`
  markers or hardcoded debug flags in shipped scripts.

## 4. Packaging and SHA-256 checksums

- **Consistent archive naming:** `<slug>-v<version>-<platform>.zip` (or `.tar.gz` on Linux). Put
  the game inside a single top-level folder inside the archive so extracting it does not scatter
  files.
- **Required files check:** verify the executable/entry file, data pack (`.pck`, `_Data`, etc.),
  `README` or `LICENSE` (if required), and platform runtime files exist and are non-empty.
- **SHA-256 checksums:** generate `SHA256SUMS.txt` alongside the packaged artifacts using
  `scripts/preflight.py --write-checksums`. Include the checksums in the release candidate pitch.

## 5. Changelog from git history

- Draft player-facing release notes from `git log <last-tag>..HEAD` (the preflight script groups
  commits into **Added**, **Changed**, **Fixed**, and **Other**).
- Rewrite commit messages into clear, plain American English (per `blenz-game-baseline`): no
  internal refactor jargon, no commit hashes in player copy, no winking taglines.
- Call out save-file compatibility or breaking changes at the top.

## 6. Platform checklists

Check the target platform(s) before pitching:

### Steam
- Correct Steam App ID (`steam_appid.txt` is **not** shipped in the final depot upload).
- Depot build scripts point to the clean export folder; launch options match executable paths for
  each OS.
- Steamworks SDK DLLs/SOs/dylibs match the build architecture; achievements/cloud saves tested on
  a private beta branch first.
- Store page content warnings, system requirements, and controller support tags match the build.

### itch.io
- Archive size within itch.io limits; butler channel names match OS (`win`, `linux`, `mac`,
  `html5`).
- `README` or store description notes controls, known issues, and content warnings.
- Cover art, screenshots, and pricing/visibility (draft vs public) confirmed before switching live.

### Web (HTML5 / WebGL)
- Entry point is `index.html` at the archive root; relative asset paths are lowercase and
  case-exact (Linux/CDN hosts are case-sensitive).
- SharedArrayBuffer / COOP+COEP headers checked if the engine uses threads (e.g. Godot 4 web
  exports).
- First-load size is reasonable; audio unlocks cleanly on first user gesture; tested in a local
  HTTP server (not `file://`).

## 7. Run preflight and pitch in Project Blenz

1. Run the preflight script against the build folder and repo:

   ```bash
   python "<helper>" --build-dir dist/mygame-v1.0.0-win64 --repo . \
     --require mygame.exe --require mygame.pck \
     --changelog --write-checksums --out docs/pitches/release-v1.0.0-preflight.json
   ```

   The script outputs JSON containing `passed`, `metrics`, `warnings`, `checksums`, `changelog`,
   and a ready-to-use `pitch_option`.

2. Fix every `error`-severity warning before pitching. Document any accepted `warning` items
   explicitly.

3. Pitch the release candidate on the Project Blenz board (load the `project-blenz` skill) before
   any public upload or tag push. Include:
   - Version, git commit/tag, target platforms, and preflight `metrics` + `warnings`.
   - Player-facing changelog draft.
   - Artifact filenames, sizes, and SHA-256 checksums.
   - Clear options: **Approve for publish** vs **Hold / request changes**.

4. Only tag, upload, or flip visibility to public after the owner sends `approved` in Project Blenz.
