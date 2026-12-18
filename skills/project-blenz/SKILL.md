---
name: project-blenz
description: Project Blenz is a local website where the owner reviews what agents make. Load it BEFORE asking the owner to choose between options of any kind - old vs new sound, image or art variants, 3D models, video, rewritten lines, UI drafts, designs - because the choice goes on the pitch board, not in chat; the owner plays or views each option, ticks one, adds feedback, and the decision comes back to you. Also load it when the owner asks to see a project's docs, assets or worktrees (sizes, commits ahead/behind), or to open Project Blenz or the hub. Works in any project, game or not.
---

# Project Blenz

Project Blenz is one website on the owner's computer, shared by every agent on the machine. It has:

- **The pitch board.** Agents pitch options; the owner plays or views each one, ticks one (or picks multiple, ranks them, compares side-by-side, annotates images, or requests revisions), adds feedback and sends. The decision comes back to the agent that pitched.
- **Agent activity & Skills.** Live feed of agent tasks, branches, and waiting pitches (`/api/activity`), plus an installed skill inventory across Claude Code and shared agents (`/api/skills`).
- **Git projects and worktrees.** Opening the hub or pitching from a Git folder registers
  that project for any agent. The hub also discovers projects from Claude Code history.
  The Worktrees tab shows disk use, commits ahead/behind upstream, merged/stale/dirty health status, reclaimable disk space, and confirmed cleanup.
- **Docs:** every `.md` and `.html` file, rendered in the page, newest copy across worktrees.
- **Assets:** audio, video, images, models and text, by type and folder.

It needs Python 3.8 or later and git. The script lives next to this file in `scripts/hub.py`.
Resolve `scripts/hub.py` relative to this skill's directory, wherever the agent installed it.
Replace `<helper>` below with that absolute script path. Keep the project as the working directory.
Run it with `python`, or `python3` where `python` is not found (most macOS and Linux machines).

## Pitch, don't ask in chat

Every choice the owner must make between options goes to the pitch board. Do not ask the owner
to pick in chat, and do not ask them to open files by hand.

1. Write a pitch file (any name, for example `docs/pitches/door-latch.json`). File paths are
   relative to it. When something already ships, put it in as an option with `"current": true`,
   so "keep what we have" is always a choice.

   ```json
   {"id": "door-latch", "title": "Workshop door sound", "question": "Which latch?",
    "options": [
      {"id": "old", "label": "Current rattle", "file": "../audio_candidates/door_old.ogg", "current": true},
      {"id": "new", "label": "Short latch, 0.4 s", "file": "../audio_candidates/door_new.ogg", "note": "-22 dBFS RMS"},
      {"id": "bark", "label": "Bark B", "text": "Feed the reindeer."}]}
   ```

   Each option needs a `file` or a `text`. `label`, `note`, `current`, `metrics` (flat key-value dict shown as pills), and `warnings` (list of strings) are optional.

   Optional pitch-level fields:
   - `"mode"`: `"single"` (default), `"multiple"` (select one or more), or `"rank"` (order all options from favorite to least).
   - `"blind": true`: shuffles options and hides option labels, filenames, and agent/branch metadata until the owner submits a decision.
   - `"parent_id": "<earlier-pitch-id>"`: links a revision round to the prior pitch so Decision History groups rounds together.
   - `"agent"`, `"task"`, `"branch"`: identifies who submitted the pitch for the Agent Activity view.
   - `"ui_review": true`: auto-expands safe-area, aspect-ratio, and accessibility overlay toggles on image options.

2. From the project folder or worktree, run this command in the background and share its URL.
   It starts the hub, opens the pitch in the browser and waits for a decision.

   `python "<helper>" pitch docs/pitches/door-latch.json`

   If your agent cannot keep a command running, add `--no-wait`. Save the returned JSON
   `id` and share the `url`. Resume with `python "<helper>" wait <id>` when the owner responds.
   Add `--no-open` for a terminal without a browser. Never assume a selection.
3. When the owner sends, the command prints `DECISION {...}` with:
   - `action`: `"approve"` or `"revise"` (owner rejected all options and asked for another round).
   - `approved` (first pick) and `selected` (ordered list of picked options for `multiple` / `rank`).
   - `rejected`, `feedback`, and `annotations` (image pin notes: `{option_id, x, y, text}`).
   Act on it: copy the approved file over the shipped one, or if `action == "revise"`, incorporate `feedback` and `annotations` and pitch a new round with `"parent_id"` set to the previous pitch's `id`.

## Reporting agent activity

Agents can post live status updates to `POST /api/activity` (with header `X-Blenz: 1`):
`{"agent": "AudioAgent", "task": "Master door SFX", "project": "MyGame", "branch": "sfx/doors", "status": "running"}`
Valid `status` values: `"running"`, `"waiting"`, `"finished"`. Open pitches with `"agent"` set automatically appear as `"waiting"`.

## Details

- Audio, video, images and `.glb`/`.gltf` models show in the page; other files get a link. Text
  options show the text. One pitch per decision; many pitches can wait at once.
- Subagents pitch the same way, or list their candidates for the lead to pitch.
- If a wait was lost, `python "<helper>" wait <id>` picks it up again. A decision already sent prints at
  once.
- To show the owner a project's docs, assets or worktrees, run `python "<helper>" open` in the project
  folder. It opens Project Blenz on that project.
- Project Blenz runs at `http://127.0.0.1:7777` and is local by default. To use another
  address, set `BLENZ_HUB_URL` or put `{"url": "..."}` in `~/.blenz/config.json`. State
  (pitches, decisions, size cache, `hub.log`) lives in `~/.blenz/hub/`, outside every project.
- The page loads its fonts, Markdown renderer and 3D viewer from public CDNs. Offline, the page
  still works with plain fonts, plain-text Markdown and no 3D view.
