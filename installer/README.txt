Project Blenz
=============

A website on your own computer where coding agents pitch sounds, art, models and lines,
and you pick one. Your pick and feedback go back to the agent. Open the hub or pitch from a Git project to add it.
Browse its docs, assets and worktrees, sorted by disk use or commits ahead of or behind upstream.

Optional: the Blenz game skills, house rules your agents follow when making games.
  blenz-game-baseline   Fun first, plain American English, dialogue rules, how agents split
                        and check work.
  blenz-game-ui         HUDs, prompts, subtitles and menus.
  blenz-game-audio      Loudness targets, mixing, scare cues, measuring levels.
  blenz-game-assets     How new art and models are made, checked and approved.

Install for local agents
------------------------
Windows: double-click install.cmd
macOS, Linux: open a terminal in this folder and run sh install.sh

Choose Shared agents for Codex, Gemini CLI or OpenCode (~/.agents/skills), Claude
Code (~/.claude/skills), or select both. Other Agent Skills clients can load a
copy of each selected folder from skills/ in their own skills directory.

Windows Terminal uses two checklists. Choose agents first, then optional game
skills. Use the arrows to move, Space to toggle, A to toggle all, Enter to
confirm and Esc to cancel. Select at least one agent. Project Blenz is required.
In plain consoles, enter numbers instead. On macOS and Linux, choose the agent
group, then install all four game skills, skip them or pick them individually.
Older copies move to skill-backups beside each skills directory.
Only the Claude Code installation offers to add instructions to ~/.claude/CLAUDE.md.
Restart your agent to load the skills.

With piped input, the default target is Claude Code. For a different target use
sh install.sh shared or powershell -File install.ps1 -Target shared. Use both
in place of shared to install in both locations.

Install for the Claude app (claude.ai or desktop)
-------------------------------------------------
Settings > Capabilities > Skills > upload the files in the claude-app folder you want.
Project Blenz itself needs a local agent with Python access, because it runs on your computer. The game skills
work in the app on their own.

Needs
-----
Python 3.8 or later and git, for Project Blenz.

Try it
------
Ask your agent for something to choose between, like "Make two versions of the door sound."
Project Blenz opens in your browser. To open it yourself, run this in a project folder:
  python "$HOME/.agents/skills/project-blenz/scripts/hub.py" open

For Claude Code only, replace .agents with .claude. Use PowerShell on Windows.
(On macOS and Linux, use python3.)
