# blenz-project-management

An Agent Skill for coordinating multiple agents on a repository: clear task assignment and file
ownership boundaries, git worktree hygiene, live agent status reporting to Project Blenz
(`POST /api/activity`), review rounds via Blenz pitches, and worker/lead handoff checklists. It
pairs with the `project-blenz` skill.

## Install

**Codex, Gemini CLI and OpenCode:** Choose Shared in the installer or copy this folder
to `~/.agents/skills/blenz-project-management/`. Restart the agent. For automatic loading, use
the equivalent instructions below in your agent's project instruction file, referring to skills
by name.

**Claude Code:** copy this folder into `~/.claude/skills/blenz-project-management/` (or install
via the installer) so you end up with `~/.claude/skills/blenz-project-management/SKILL.md`.
Restart Claude Code.

**Claude app (claude.ai or desktop):** Settings > Capabilities > Skills > upload
`blenz-project-management.skill`.

## Make it load every time

Add this snippet to your project or global agent instructions (`AGENTS.md`, `CLAUDE.md` or
equivalent):

```markdown
For multi-agent coordination, worktree ownership, activity reporting or review handoffs, call the
Skill tool with `blenz-project-management` before assigning tasks, branching worktrees or handing off.
```

## Files

- `SKILL.md`: the coordination rules and checklists.
- `scripts/report_activity.py`: Python 3 stdlib CLI helper to post agent activity to Project
  Blenz (`POST /api/activity`) and list active worktrees and open tasks.
