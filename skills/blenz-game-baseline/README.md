# blenz-game-baseline

An Agent Skill with house rules for making games with AI agents: fun-first priorities, American
English, how to write dialogue and story text (say it straight, show don't tell), how agents
split and verify work, asset approval, and docs that come with a visual page.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-baseline/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-baseline.skill` (it is a zip file) into `~/.claude/skills/`, so you
end up with `~/.claude/skills/blenz-game-baseline/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-baseline.skill`.

## Make it load every time (important)

Claude picks skills from a short description, and for quick requests like "write some NPC barks"
it often answers without checking any skill. In our tests the skill loaded for 2 of 8 game
prompts on its own, and for 8 of 8 once this section was in CLAUDE.md. Add it to your global
`~/.claude/CLAUDE.md` (or a game project's CLAUDE.md):

```markdown
## Game work (blenz-game-baseline)

IMPORTANT: When a request involves a video game in any way - writing any game text (NPC dialogue,
barks, notes, letters, signs, UI copy, store pages, character sheets), reviewing game dialogue,
starting or scoping a game or game jam, or building game systems - your FIRST action is to call
the Skill tool with `blenz-game-baseline`, then follow it. Do this even for short writing requests you
could answer directly: its rules change what a good answer is.
```

Non-game requests (stories, emails, general code questions) did not load it in testing.

## Subagents

Subagents do not inherit skills. The skill tells the lead session to paste the rules each agent
needs into its brief.

## Make it yours

The rules are one person's preferences. Edit `SKILL.md` to change them. A project's own
CLAUDE.md always wins over the skill where they disagree.

## Files

- `SKILL.md`: the rules.
- `references/dialogue.md`: rejected lines next to their rewrites, and a checklist for any line.
- `references/american-english.md`: British-to-American swaps and date rules.
- `overview.html`: a one-page visual summary. Open it in a browser.
