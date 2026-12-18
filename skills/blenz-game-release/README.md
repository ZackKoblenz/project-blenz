# blenz-game-release

An Agent Skill with house rules and a preflight script for shipping game builds: export validation,
clean git tree and version bump checks, secret/debug/dev-asset leak scanning, packaging with
SHA-256 checksums, categorized changelog drafting from git history, Steam/itch.io/web checklists,
and pitching the release candidate in Project Blenz before any public publish. It pairs with
`blenz-game-baseline` and `project-blenz`.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-release/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-release.skill` (a zip file) into `~/.claude/skills/`, so you end up with
`~/.claude/skills/blenz-game-release/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-release.skill`.

## Make it load every time

Add this line to the "Game work" section of your `~/.claude/CLAUDE.md` (or your agent's project
instructions):

```markdown
For any game export, build packaging, version bump, changelog, release candidate or store upload
work, call the Skill tool with `blenz-game-release` before you package, tag or publish a build.
```

## Preflight script

Run the stdlib-only scanner (requires Python 3.8+ and git):

```bash
python scripts/preflight.py --self-test
```

## Files

- `SKILL.md`: the release checklist and Project Blenz pitch workflow.
- `scripts/preflight.py`: build/repo scanner, SHA-256 checksum generator, and git changelog drafter.
