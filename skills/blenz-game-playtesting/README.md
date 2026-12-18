# blenz-game-playtesting

An Agent Skill with rules and tooling for automated game playtesting: scenario design (happy path,
edge cases, input fuzzing, save/load, pause/resume, scene transitions), visual and state regression
checks, screenshot capture hooks, structured bug report generation, and pitching playtest results
to Project Blenz with `metrics` and `warnings`. It pairs with `blenz-game-baseline` and
`project-blenz`.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-playtesting/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-playtesting.skill` (a zip file) into `~/.claude/skills/`, so you
end up with `~/.claude/skills/blenz-game-playtesting/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-playtesting.skill`.

## Make it load every time

Claude often skips skills for quick requests. Add this line to the "Game work" section of your
`~/.claude/CLAUDE.md` (see the `blenz-game-baseline` README for the full section):

```markdown
For any automated game playtesting, scenario harness, regression check or playtest bug report, also
call the Skill tool with `blenz-game-playtesting` before you write or run playtests.
```

## Files

- `SKILL.md`: the playtesting rules, engine tips, and Project Blenz workflow.
- `scripts/playtest_report.py`: stdlib Python script that validates JSON/JSONL playtest runs and
  outputs a Markdown bug report plus Project Blenz `metrics`/`warnings` JSON (`--self-test` included).
