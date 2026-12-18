---
name: blenz-project-management
description: House rules for multi-agent project coordination - task assignment, file ownership boundaries, git worktree hygiene, reporting live agent status to Project Blenz, coordinating review rounds via pitches, and integration/handoff checklists. Load it BEFORE splitting work across subagents or parallel agents, creating git worktrees, updating Project Blenz activity status, or merging and handing off multi-agent branches, in any project. Pairs with project-blenz. Not for single-file quick edits by one agent with no worktrees or handoffs.
---

# Project management

Standing rules for running multiple agents on one repository without stepping on each other's
files, losing track of who is doing what, or leaving dirty worktrees behind. A project's own
instructions (`AGENTS.md`, `CLAUDE.md` or equivalent) or the owner's direct words win over this
file when they disagree.

Pair this skill with `project-blenz` whenever a task needs the owner to choose between options
or review deliverables.

## 1. Task assignment and ownership boundaries

Before starting parallel work or spawning subagents, define the boundary in writing:

- **One owner per file.** Assign each agent a disjoint set of files or directories it may edit.
  Never let two agents edit the same file concurrently.
- **Name the integrator.** One lead agent owns shared files (manifests, configs, lockfiles,
  index/entrypoint files, route tables) and performs merges. Workers report needed shared-file
  changes in their handoff instead of editing them directly.
- **Split by feature or module, not by layer across shared files.** Prefer vertical slices with
  clean interfaces over horizontal passes that touch every file in the repo.
- **State done criteria up front.** Every assignment names: owned paths, read-only references,
  exact deliverable, and the command or check that proves it works.
- **Brief subagents explicitly.** Subagents do not inherit this skill automatically. Paste their
  owned paths, worktree/branch, reporting expectation, and handoff checklist into the prompt.

## 2. Git worktree ownership and hygiene

- **One worktree per task.** Give each parallel agent its own git worktree and branch (for
  example `feat/<task>` or `fix/<task>`). Never share a single working directory between two
  writing agents.
- **Keep worktrees sibling or external.** Place linked worktrees outside the main repo tree
  (such as `../<repo>-<task>` or a dedicated `.worktrees/` directory ignored by git) so build
  tools and scanners do not recurse into them.
- **No overlapping edits.** If a worker discovers it needs a change outside its owned files,
  stop and ask the lead rather than editing unowned files silently.
- **Merge cleanly.** Rebase or merge the target branch into the task worktree first, resolve
  conflicts there, and re-run verification before merging back. Never force-overwrite another
  agent's changes.
- **Clean up after merge.** Remove merged worktrees (`git worktree remove <path>`), delete
  merged local branches, and run `git worktree prune` so the Project Blenz Worktrees tab stays
  accurate and disk space does not leak.
- **No stray artifacts.** Keep scratch files, logs, and temporary outputs out of commits.

## 3. Reporting live agent status to Project Blenz

Report agent progress to the local Project Blenz hub so the owner can see who is running,
waiting, or done without digging through terminals.

- **Endpoint:** `POST <hub_url>/api/activity` with header `X-Blenz: 1` and JSON body:

  ```json
  {
    "agent": "audio-worker",
    "task": "Normalize door SFX candidates and prepare pitch",
    "project": "my-project",
    "branch": "feat/door-sfx",
    "status": "running"
  }
  ```

- **Fields:**
  - `agent` (required, up to 100 printable chars): stable name for this agent or role.
  - `task` (required, up to 1000 printable chars): concise summary of the current task.
  - `project` (optional, up to 260 printable chars): repository name (auto-detected by helper).
  - `branch` (optional, up to 512 printable chars): current git branch (auto-detected by helper).
  - `status` (required): one of `running`, `waiting`, or `finished`.
- **When to report:**
  - `running` when starting a task or moving to a major new step.
  - `waiting` when blocked on owner input, a pitch decision, or another agent.
  - `finished` when the task is verified and handed off.
- **Helper script:** `scripts/report_activity.py` lives next to this file (Python 3 stdlib only).
  Resolve its path relative to this skill's directory and run it from the project or worktree
  directory with `python` (or `python3`):

  ```bash
  python "<helper>" --agent "ui-worker" --task "Build HUD layout" --status running
  python "<helper>" --agent "ui-worker" --task "Waiting on HUD pitch" --status waiting
  python "<helper>" --agent "ui-worker" --task "HUD layout merged and verified" --status finished
  ```

- **Check active worktrees and open tasks:**

  ```bash
  python "<helper>" --list
  ```

- **Hub address:** uses `--url`, else `BLENZ_HUB_URL`, else `"url"` in `~/.blenz/config.json`,
  else `http://127.0.0.1:7777`. If the hub is not running, continue the task and note that
  activity reporting was skipped.

## 4. Coordinating review rounds via Blenz pitches

- **Pitch, do not poll in chat.** Whenever the owner must choose between options (assets, UI
  drafts, copy, designs, architecture alternatives), load `project-blenz` and submit a pitch.
- **Avoid duplicate pitches.** Decide up front whether subagents pitch directly from their
  worktree or pass candidates to the lead to submit one combined pitch.
- **Tag pitches with ownership.** Include `agent`, `task`, and `branch` in the pitch payload (or
  report `waiting` via `/api/activity`) so the hub links open decisions to the right worktree.
- **One pitch per decision; new pitch per round.** If the owner responds with `revise` and
  feedback, apply the changes and submit a new pitch with a new `id` (and `parent_id` pointing to
  the prior pitch when supported). Never overwrite a decided pitch or assume approval.
- **Resume cleanly.** After a decision returns, switch status back to `running`, apply the
  approved choice, and mark `finished` once verified.

## 5. Integration and handoff checklists

### Worker handoff checklist

Before reporting `finished` to the lead or owner:

- [ ] Only owned files were modified (verify with `git status` and `git diff --stat`).
- [ ] All changes are committed cleanly on the task branch with no untracked scratch files.
- [ ] Required tests, builds, or self-checks were run; exact pass/fail output is quoted.
- [ ] Any open pitches or required shared-file follow-ups are listed explicitly.
- [ ] Activity status is updated to `finished` (or `waiting` if awaiting a pitch decision).
- [ ] Handoff summary includes: branch and worktree path, files changed, verification run, and
  any caveats or risks.

### Lead integration checklist

Before merging worker branches and closing the task:

- [ ] Confirm no two worker branches modified the same file unexpectedly.
- [ ] Merge branches in dependency order and resolve any shared-file updates once.
- [ ] Re-run project verification (tests, lint, build) on the integrated branch.
- [ ] Verify every pending Blenz pitch for the milestone has a recorded decision.
- [ ] Remove merged worktrees (`git worktree remove`) and prune stale refs (`git worktree prune`).
- [ ] Report final `finished` status to Project Blenz and summarize what landed for the owner.
