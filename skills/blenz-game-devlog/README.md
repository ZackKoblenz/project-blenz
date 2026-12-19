# blenz-game-devlog

An Agent Skill that keeps a game's devlog: a dated, illustrated chronicle of major changes (new
models, art, story beats, gameplay systems, levels, milestones, pivots and decided Project Blenz
pitches) with before/after screenshots and short clips. The entries build into one page,
`devlog/index.html`, that tells the story of how the game was made. It pairs with
`blenz-game-baseline`.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-devlog/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-devlog.skill` (a zip file) into `~/.claude/skills/`, so you end up with
`~/.claude/skills/blenz-game-devlog/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-devlog.skill`.

## Make it load every time

Add this to the "Game work" section of your `~/.claude/CLAUDE.md` (or your agent's project
instructions):

```markdown
After any major visible or design change to a game (new model, art, story beat, gameplay system,
level, milestone, pivot or decided pitch), call the Skill tool with `blenz-game-devlog` and log it.
Load it before such a change too, so you can capture a "before" screenshot.
```

## Devlog script

Standard library only (Python 3.8+; git is used for the commit hash if present):

```bash
python scripts/devlog.py new "Dash combat" --tags gameplay --media before.png after.png clip.mp4
python scripts/devlog.py build
python scripts/devlog.py backfill --dry-run   # draft entries from the remote's git history
python scripts/devlog.py --self-test
```

## Files

- `SKILL.md`: what deserves an entry, how to capture media, and how to write entries.
- `scripts/devlog.py`: creates entries, copies media in, drafts entries from git history, and builds
  `devlog/index.html`. Project Blenz shows the page in each project's Devlog tab.
