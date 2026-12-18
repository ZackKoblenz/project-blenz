# blenz-game-performance

An Agent Skill with house rules for game performance: frame-time budgets (60 fps / 120 fps, P95/P99
and 1% lows), draw-call and GPU/CPU/VRAM/RAM budgets, shader compilation stutter checks, asset
streaming and GC spike checks, and before/after A/B performance comparisons pitched on Project
Blenz. It pairs with `blenz-game-baseline` and `project-blenz`.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-performance/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by
name.

**Claude Code:** unzip `blenz-game-performance.skill` (a zip file) into `~/.claude/skills/`, so you
end up with `~/.claude/skills/blenz-game-performance/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload
`blenz-game-performance.skill`.

## Make it load every time

Add this snippet to the "Game work" section of your agent's instruction file:

```markdown
For any game performance, frame-time, profiling, draw-call, memory, shader stutter or optimization
work, call the Skill tool with `blenz-game-performance` before you profile or change settings.
```

## Make it yours

The default budgets (60 fps / 16.67 ms, 1500 draw calls, 2048 MB VRAM, 4096 MB RAM, 5% P99
regression limit) are starting values for a mid-tier PC target. Edit `SKILL.md` or pass CLI flags to
`scripts/perf_compare.py` to match your target hardware.

## Files

- `SKILL.md`: the performance rules and A/B workflow.
- `scripts/perf_compare.py`: stdlib-only Python 3 script to compare baseline vs candidate JSON/CSV
  telemetry and emit Project Blenz-ready `metrics` and `warnings`.
