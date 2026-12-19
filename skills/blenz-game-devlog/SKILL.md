---
name: blenz-game-devlog
description: Keeps a game's devlog - a dated, illustrated chronicle of major changes (new models, art, story beats, gameplay systems, levels, UI, audio direction, approved pitches, milestones, pivots and cut features) with before/after screenshots, images and short videos, rendered into one page that retells how the game was made. Load it AFTER landing any major visible or design change to a game, after the owner approves a Project Blenz pitch, at milestones (first playable, demo, release), and BEFORE making a visible change you will want a "before" shot of. Also load it when the owner asks for a devlog, a dev diary, progress post, "what changed this week", the story of the project so far, or to backfill a devlog from git history. Use with blenz-game-baseline. Not for commit messages, patch notes or release changelogs (blenz-game-release covers those).
---

# Game devlog

A devlog tells the story of how the game was made: what it looked like at each step, what changed,
and why. It is for the owner first (to remember the journey and see progress) and for players
later (store posts, a "making of" page). A commit log cannot tell that story, because it has no
pictures and no reasons, so this skill keeps a separate one.

A project's own instructions or the owner's direct words win over this file. Everything below is
written for the project's agents; follow `blenz-game-baseline` for language and tone.

## Where it lives

```
devlog/
  entries/2026-12-19-dash-combat.md    one file per entry, named date-slug
  media/2026-12-19-dash-combat/        that entry's screenshots, images and clips
  index.html                           the built chronicle (generated, never hand-edited)
  .history                             the last commit `backfill` read
```

Use `scripts/devlog.py` next to this file for all of it. Resolve the path relative to this skill's
folder and run it with `python` (or `python3`):

```
python scripts/devlog.py new "Dash combat" --tags gameplay --project <game root> \
    --media before.png after.png clip.mp4
python scripts/devlog.py build --project <game root>
```

`new` creates the entry with today's date, the current commit and the media copied in, and prints
the entry's path so you can write the body. `build` renders `devlog/index.html`. Run `build` after
every new or edited entry. The owner reads the page in the **Devlog** tab of Project Blenz, on the
computer or their phone; the tab rebuilds the page itself when entries are newer than it.

## Starting from an existing project: backfill from git history

A project that started before the devlog still has its story in the remote's commit history.
`backfill` drafts entries from it:

```
python scripts/devlog.py backfill --project <game root> --dry-run   # see what it would draft
python scripts/devlog.py backfill --project <game root>
```

It fetches every remote (GitHub, GitLab or any other git host) and reads the main branch of the
one with the newest commits, since projects often keep a stale mirror beside the remote where work
happens. Pass `--remote NAME` to read a different one. It drafts one entry per theme for each day
with a big change: new art, audio, levels or story files, release
tags, or commit messages like "add", "rework" or "cut". Quiet days of fixes are skipped. Each
draft pulls in the real images those commits added or changed, as before/after pairs when a file
was replaced. It remembers the last commit it read in `devlog/.history`, so the next run only
drafts newer history. Use `--by week` for a long, busy history, and `--since YYYY-MM-DD` to start
later. The owner can also start it from the **Draft from git history** button in the Devlog tab.

Drafts are marked `draft: true` and only list commit messages. They are raw material, not the
devlog. After a backfill:

1. Read each draft with its commits (`git show <commit>`) and the project's docs, then rewrite the
   body: what changed, why, and what it replaced. Commit messages rarely say why; the docs,
   pitches and canon often do.
2. Merge drafts that tell one story, and delete ones nobody would miss.
3. For the milestones and biggest changes, a screenshot of the game at that point is worth the
   effort: check the commit out in a separate worktree, run it, capture it, and remove the
   worktree. Mark anything you could not capture "screenshot needed".
4. Remove the `draft: true` line from each entry you finish, then run `build`.

Never invent history. If the commits and docs do not say why something changed, say what changed
and leave the reason out, or ask the owner.

## What deserves an entry

Log the changes someone would want to see in a "making of" video:

- **gameplay**: a new mechanic, system, enemy, weapon, control change or rule change
- **art**: a new model, character, environment, texture pass, lighting or art-direction shift
- **story**: a new story beat, character, ending, or a rewrite of existing canon
- **level**: a new level or area, or a major layout rework
- **ui**: a HUD, menu or prompt overhaul
- **audio**: a new music direction, a sound pass, a new voice
- **milestone**: kickoff, first playable, vertical slice, demo, playtest, release
- **pivot**: a change of direction, a cut feature, or something tried and abandoned, and why.
  These are the best parts of the story; never leave them out because they look like failure.
- **decision**: a Project Blenz pitch the owner decided. Show the option they picked *and* the ones
  they turned down, with their feedback.

Do not log bug fixes, refactors, tuning tweaks or tooling work on their own. If several small
changes add up to something visible ("combat feels heavier"), log the result once.

Small games may have an entry every few days; a busy week may have several a day. If you are not
sure an entry is worth it, add it: the owner can delete an entry, but cannot recover a screenshot
of something that has since changed.

## Media: the pictures are the story

- **Take the "before" shot before you change anything visible.** Once the change lands, the old
  look is gone. If you are about to change a model, level, UI or effect, capture it first and keep
  the file until the entry is written.
- **Show the change, not the editor.** Use in-game screenshots from the player's view at the
  game's real resolution. Editor shots are fine for models, node graphs or level layouts when that
  is the point of the entry.
- **Before/after pairs** for anything that replaced something else. Use the same camera angle.
- **Short clips for motion.** Anything about feel, animation, effects or flow needs a video:
  3 to 15 seconds, `.mp4` or `.webm`, no audio unless the entry is about audio. Use the engine's
  movie writer or capture tool, or `ffmpeg` if installed. Do not use GIFs; they are far larger for
  the same clip.
- **Keep it light.** Screenshots as `.png` or `.webp` under about 2 MB each, clips under about
  10 MB. If the repo uses Git LFS, the media folder belongs in it.
- **Reuse what exists.** Pitch option files, playtest screenshots, asset preview renders and
  performance charts already show the change; copy them in rather than capturing again.
- If you cannot capture media headlessly, say so in the entry ("screenshot needed") and ask the
  owner for one. Never fake a screenshot with a mockup and present it as the game.

## Writing an entry

The entry file has a short header, then the body in plain Markdown:

```markdown
---
title: Dash combat
date: 2026-12-19
tags: gameplay, milestone
commit: 3f2a9c1
---
The player can now dash through enemies and chain hits. Before this, combat was stand-and-shoot,
and the first playtest called it "slow."

![Before: standing still and shooting](../media/2026-12-19-dash-combat/before.png)
![After: chaining three dashes](../media/2026-12-19-dash-combat/clip.mp4)

We tried a double jump first and cut it: it broke every arena layout.
```

- **Say what changed, why, and what it replaced.** "Why" is what turns a list into a story.
- Plain, specific and honest. No hype ("epic", "game-changing"), no apologizing. Follow
  `blenz-game-baseline` for American English and month-first dates in prose.
- A caption under every picture or clip, saying what it shows.
- Credit the owner's decisions and feedback as theirs; credit agent work as agent work. Do not
  claim feel or fun was verified unless a person played it.
- Three to eight sentences is typical. Milestones and pivots can be longer.

## Before you finish

1. The entry has at least one picture or clip, or says why it has none.
2. `python scripts/devlog.py build` ran without errors and reported the new entry.
3. Tell the owner in one line that the entry was added, with the path to `devlog/index.html`.

The devlog is private to the project. Never post it, or any part of it, to a store page, social
site or public repo without the owner's go-ahead.
