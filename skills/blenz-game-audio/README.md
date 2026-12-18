# blenz-game-audio

An Agent Skill with house rules for game audio: how new sounds are picked and approved, loudness
targets, bus compressor and limiter, measuring levels, sparse scare cues, music mood, playback
hygiene and Godot audio traps. It pairs with the `blenz-game-baseline` skill. It does not cover audio
settings menus.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-game-audio/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills by name.

**Claude Code:** unzip `blenz-game-audio.skill` (a zip file) into `~/.claude/skills/`, so you end up with
`~/.claude/skills/blenz-game-audio/SKILL.md`. Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload `blenz-game-audio.skill`.

## Make it load every time

Claude often skips skills for quick requests. Add this line to the "Game work" section of your
`~/.claude/CLAUDE.md` (see the `blenz-game-baseline` README for the full section):

```markdown
For any game sound, music, ambience, mixing, loudness or sound-picking work, also call the Skill
tool with `blenz-game-audio` before you add, replace or change audio.
```

## Make it yours

The rules are one person's preferences from a shipped horror game, and the numbers (loudness
target, compressor, cue timing) are starting values. Edit `SKILL.md` to change them.

## Files

- `SKILL.md`: the rules.
- `overview.html`: a one-page visual summary. Open it in a browser.
