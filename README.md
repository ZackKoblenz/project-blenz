# Project Blenz

A website on your own computer where coding agents pitch sounds, art, models and lines,
and you pick one. Your pick and feedback go back to the agent. Open the hub or pitch from a Git project to add it.
Browse docs and assets. Sort worktrees by disk use or commits ahead of or behind the upstream branch.

Optional: the Blenz game skills, house rules your agents follow when making games
(`blenz-game-baseline`, `blenz-game-ui`, `blenz-game-audio`, `blenz-game-assets`).

## Install

Download `project-blenz.zip` from the [latest release](../../releases/latest), unzip it, then:

- Windows: double-click `install.cmd`
- macOS, Linux: `sh install.sh`

Choose **Shared** for Codex, Gemini CLI or OpenCode (`~/.agents/skills`), **Claude Code**
(`~/.claude/skills`), or **Both**. Restart your agent. Other Agent Skills clients can use
the same skill folders in their own discovery directory. Only the Claude Code target offers
to edit `CLAUDE.md`. The installer leaves `AGENTS.md` alone.

For short-lived commands, use `hub.py pitch file.json --no-open --no-wait` to get a JSON
ID and URL. Resume with `hub.py wait ID`. See the [skill guide](skills/project-blenz/SKILL.md).

Needs Python 3.8 or later and git. See [installer/README.txt](installer/README.txt).

## Layout

- `skills/` - the five portable Agent Skills
- `installer/` - install scripts, their README and the CLAUDE.md snippets
- `package.py` - builds `dist/site/` (landing page, zip, checksum) and `dist/claude-app/*.skill`
- `.github/workflows/release.yml` - on a `v*` tag: build, test the installer, publish the
  release and deploy the landing page to GitHub Pages

## Release

```sh
git tag v2026.12.18 && git push origin v2026.12.18
```
