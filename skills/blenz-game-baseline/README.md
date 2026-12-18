# blenz-game-baseline

An Agent Skill with universal house rules for making games with AI agents — fun-first priorities,
American English, writing dialogue and story text (say it straight, show don't tell), how agents
split and verify work, debug tools, asset approval, and docs that come with a visual page — plus
opt-in genre profiles (`horror`, `action`, `cozy-puzzle`, `narrative-sim`).

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-baseline/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-baseline.skill` (it is a zip file) into `~/.claude/skills/`, so you
end up with `~/.claude/skills/blenz-game-baseline/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-baseline.skill`.

## Make it load every time (important)

Agents pick skills from a short description, and for quick requests like "write some NPC barks"
they often answer without checking any skill. In testing, the skill loaded for 2 of 8 game prompts
on its own, and for 8 of 8 once this rule was added to the agent's global or project instruction
file (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, or equivalent):

```markdown
## Game work (blenz-game-baseline)

IMPORTANT: When a request involves a video game in any way - writing any game text (NPC dialogue,
barks, notes, letters, signs, UI copy, store pages, character sheets), reviewing game dialogue,
starting or scoping a game or game jam, or building game systems - your FIRST action is to load
the `blenz-game-baseline` skill, then follow it. Do this even for short writing requests you could
answer directly: its rules change what a good answer is.
```

Non-game requests (stories, emails, general code questions) did not load it in testing.

## Project profiles

Universal engineering, writing, and workflow rules live in `SKILL.md` and apply to every game by
default. Genre-specific creative defaults live in `references/profiles/`:

- `horror.md`
- `action.md`
- `cozy-puzzle.md`
- `narrative-sim.md`

To enable one (or more) for a project, add a `blenz-profile.md` file at the project root or add a
`Profile:` line in your project's agent instruction file (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
or equivalent):

```markdown
Profile: horror
```

If no profile is declared, agents apply only the universal rules in `SKILL.md`.

## Subagents

Subagents do not inherit skills. The skill tells the lead session to paste the rules each agent
needs (including any active profile) into its brief.

## Make it yours

The rules are one person's preferences. Edit `SKILL.md` or the profile files to change them. A
project's own instruction file (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, etc.) or `blenz-profile.md`
always wins over the skill where they disagree.

## Files

- `SKILL.md`: universal rules and profile selection.
- `references/profiles/`: opt-in genre profiles (`horror.md`, `action.md`, `cozy-puzzle.md`, `narrative-sim.md`).
- `references/dialogue.md`: rejected lines next to their rewrites, and a checklist for any line.
- `references/american-english.md`: British-to-American swaps and date rules.
- `overview.html`: a one-page visual summary. Open it in a browser.
