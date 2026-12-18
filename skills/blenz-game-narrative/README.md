# blenz-game-narrative

An Agent Skill with house rules for game narrative and dialogue: world canon and bible structure,
character voice sheets and forbidden vocabulary, story continuity and timeline consistency,
dialogue pacing and subtitle readability, branching state flags, and pitching dialogue variants
(including blind comparisons) in Project Blenz. It pairs with the `blenz-game-baseline` skill.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-narrative/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-narrative.skill` (a zip file) into `~/.claude/skills/`, so you end up with
`~/.claude/skills/blenz-game-narrative/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-narrative.skill`.

## Make it load every time

Add this line to the "Game work" section of your `~/.claude/CLAUDE.md` (see the
`blenz-game-baseline` README for the full section):

```markdown
For any game dialogue, narrative, script, bark, lore, branching story or canon work, call the Skill
tool with `blenz-game-narrative` before you write, edit or review narrative files.
```

## Make it yours

Edit `SKILL.md` to adjust subtitle limits, reading speed, bark length or canon conventions for your
project.

## Files

- `SKILL.md`: the rules and Project Blenz pitching workflow.
- `scripts/check_narrative.py`: Python 3 stdlib checker for Markdown, JSON and Ink/Yarn scripts
  (subtitle length, speaker names, banned terms, duplicate IDs, broken branches).
