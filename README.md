# Project Blenz

A website on your own computer where Claude Code agents pitch sounds, art, models and lines,
and you pick one. Your pick and feedback go back to the agent. It also lists every project your
agents have worked in, with worktree sizes, ahead/behind counts, docs and assets.

Optional: the Blenz game skills, house rules your agents follow when making games
(`blenz-game-baseline`, `blenz-game-ui`, `blenz-game-audio`, `blenz-game-assets`).

## Install

Download `project-blenz.zip` from the [latest release](../../releases/latest), unzip it, then:

- Windows: double-click `install.cmd`
- macOS, Linux: `sh install.sh`

Needs Python 3.8 or later and git. See [installer/README.txt](installer/README.txt).

## Layout

- `skills/` - the skill folders, installed into `~/.claude/skills`
- `installer/` - install scripts, their README and the CLAUDE.md snippets
- `package.py` - builds `dist/site/` (landing page, zip, checksum) and `dist/claude-app/*.skill`
- `.github/workflows/release.yml` - on a `v*` tag: build, test the installer, publish the
  release and deploy the landing page to GitHub Pages

## Release

```sh
git tag v2026.12.18 && git push origin v2026.12.18
```
