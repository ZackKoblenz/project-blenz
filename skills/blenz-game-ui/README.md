# blenz-game-ui

An Agent Skill with house rules for game UI: in-world (diegetic) UI first, a small HUD, prompts
that only appear when the action works, 2-line subtitles with a log, safe areas, one font, and how to check UI work. It pairs with the `blenz-game-baseline` skill.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-ui/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-ui.skill` (a zip file) into `~/.claude/skills/`, so you end up with
`~/.claude/skills/blenz-game-ui/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-ui.skill`.

## Make it load every time

Claude often skips skills for quick requests. Add this line to the "Game work" section of your
`~/.claude/CLAUDE.md` (see the `blenz-game-baseline` README for the full section):

```markdown
For any game HUD, menu, settings screen, prompt, subtitle, font or other UI work, also call the Skill
tool with `blenz-game-ui` before you design or change it.
```

## Make it yours

The rules are one person's preferences from a shipped horror game, and some numbers (safe-area
pixels, subtitle timing) are starting values. Edit `SKILL.md` to change them.

## Files

- `SKILL.md`: the rules.
- `overview.html`: a one-page visual summary. Open it in a browser.
