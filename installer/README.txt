Project Blenz
=============

A website on your own computer where Claude Code agents pitch sounds, art, models and lines,
and you pick one. Your pick and feedback go back to the agent. It also lists every project
your agents have worked in, with worktree sizes, ahead/behind counts, docs and assets.

Optional: the Blenz game skills, house rules your agents follow when making games.
  blenz-game-baseline   Fun first, plain American English, dialogue rules, how agents split
                        and check work.
  blenz-game-ui         HUDs, prompts, subtitles and menus.
  blenz-game-audio      Loudness targets, mixing, scare cues, measuring levels.
  blenz-game-assets     How new art and models are made, checked and approved.

Install for Claude Code
-----------------------
Windows:        double-click install.cmd
macOS, Linux:   open a terminal in this folder and run:  sh install.sh

The installer always installs project-blenz, then shows a checklist of the game skills.
On Windows, move with the arrow keys, press Space to tick or untick, A for all, Enter to
install. On macOS and Linux it asks: all four, none, or one by one. Skills you already have move to ~/.claude/skill-backups first. It then
offers to add a few lines to ~/.claude/CLAUDE.md so Claude loads the skills every time.
Restart Claude Code after.

Install for the Claude app (claude.ai or desktop)
-------------------------------------------------
Settings > Capabilities > Skills > upload the files in the claude-app folder you want.
Project Blenz itself needs Claude Code, because it runs on your computer. The game skills
work in the app on their own.

Needs
-----
Python 3.8 or later and git, for Project Blenz.

Try it
------
Ask your agent for something to choose between, like "Make two versions of the door sound."
Project Blenz opens in your browser. To open it yourself, run this in a project folder:
  python ~/.claude/skills/project-blenz/scripts/hub.py open
(On macOS and Linux, use python3.)
