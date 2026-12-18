# project-blenz

A Claude Code skill that runs Project Blenz: a website on your own computer where agents pitch
options (sounds, images, models, video, text) and you pick one. Your pick and feedback go back to
the agent. The same page lists every project agents have worked in, with worktree sizes and
ahead/behind counts, every doc rendered, and every asset by type and folder.

## Install

Run the installer from the Project Blenz download, or copy this folder to
`~/.claude/skills/project-blenz/` and restart Claude Code.

## Make it load every time

Claude often skips skills for quick requests. Add this to `~/.claude/CLAUDE.md`:

```markdown
## Project Blenz

Whenever the owner must choose between options (old vs new asset, variants, rewrites, drafts),
call the Skill tool with `project-blenz` first and pitch the options on Project Blenz, not in chat.
```

## Files

- `SKILL.md`: when and how agents pitch.
- `scripts/hub.py`: the server and the `pitch`, `wait` and `open` commands. Python 3.8+, standard
  library only, needs git.
- `scripts/hub.html`: the site.
- `scripts/landing.html`: the About page, served at `/about`.
