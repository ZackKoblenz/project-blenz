---
name: project-blenz
description: Project Blenz is a local website where the owner reviews what agents make. Load it BEFORE asking the owner to choose between options of any kind - old vs new sound, image or art variants, 3D models, video, rewritten lines, UI drafts, designs - because the choice goes on the pitch board, not in chat; the owner plays or views each option, ticks one, adds feedback, and the decision comes back to you. Also load it when the owner asks to see a project's docs, assets or worktrees (sizes, commits ahead/behind), or to open Project Blenz or the hub. Works in any project, game or not.
---

# Project Blenz

Project Blenz is one website on the owner's computer, shared by every agent on the machine. It has:

- **The pitch board.** Agents pitch options; the owner plays or views each one, ticks one, types
  feedback and sends. The decision comes back to the agent that pitched.
- **Every git project agents have worked in,** found from Claude Code's session history, with its
  worktrees (size on disk, commits ahead of and behind the remote branch).
- **Docs:** every `.md` and `.html` file, rendered in the page, newest copy across worktrees.
- **Assets:** audio, video, images, models and text, by type and folder.

It needs Python 3.8 or later and git. The script lives next to this file in `scripts/hub.py`.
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

   Each option needs a `file` or a `text`. `label`, `note` and `current` are optional.

2. From the project folder (or worktree), run this as a **background** command. It blocks until
   the owner sends:
   `python ~/.claude/skills/project-blenz/scripts/hub.py pitch docs/pitches/door-latch.json`
   It starts Project Blenz if it is not running, files the pitch under this project, opens the
   browser on it, and prints the URL. Tell the owner the URL. Then wait for the background
   command to finish; do not poll.

3. When the owner sends, the command prints `DECISION {...}` with `approved` (the option and its
   file path), `rejected` and `feedback`, and exits. Act on it, for example copy the approved file
   over the shipped one, or run another round that uses the feedback (a new pitch, new id).

## Details

- Audio, video, images and `.glb`/`.gltf` models show in the page; other files get a link. Text
  options show the text. One pitch per decision; many pitches can wait at once.
- Subagents pitch the same way, or list their candidates for the lead to pitch.
- If a wait was lost, `python ~/.claude/skills/project-blenz/scripts/hub.py wait <id>` picks it up again. A decision already sent prints at
  once.
- To show the owner a project's docs, assets or worktrees, run `python ~/.claude/skills/project-blenz/scripts/hub.py open` in the project
  folder. It opens Project Blenz on that project.
- Project Blenz runs at `http://127.0.0.1:7777` and answers only on this computer. To use another
  address, set `BLENZ_HUB_URL` or put `{"url": "..."}` in `~/.blenz/config.json`. State
  (pitches, decisions, size cache, `hub.log`) lives in `~/.blenz/hub/`, outside every project.
- The page loads its fonts, Markdown renderer and 3D viewer from public CDNs. Offline, the page
  still works with plain fonts, plain-text Markdown and no 3D view.
