# Project Blenz: marketing copy

## Headlines

Pick one.

- Stop picking sounds in a chat window.
- Your agents pitch. You listen, look and pick.
- One page for every project your agents touch.

## One-liner (store listings, README top line)

Project Blenz gives your AI agents a review room: they pitch sounds, art, models and lines to a
local website, you play them side by side, tick the one you want, and your pick and notes go
straight back to the agent.

## Short pitch

AI agents make a lot of things fast. Picking between them is the slow part. The agent writes
"I made two versions of the door sound, which do you prefer?", and you dig through folders,
open files one by one, and type your answer back into chat.

Project Blenz fixes that. The agent pitches its options to a website on your own computer.
You press play on the old sound and the new one, look at the three icon variants next to each
other, or spin the 3D model. Click the one you like, add a note if you want, and press Send.
The agent gets your pick and your note and keeps working.

The same page shows every project your agents have worked on: each worktree with its size and
how far it is ahead of or behind its remote branch, every doc rendered and readable, and every
asset sorted by type and folder.

## What you get

- **A pitch board.** Audio and video play in the page, one clip at a time, so A/B listening is
  easy. Images show full size. `.glb` and `.gltf` models spin in a 3D viewer. Text options show
  the text.
- **Answers that go back to the agent.** Your pick, the options you passed on and your feedback
  arrive as data the agent acts on. No copying, no retyping.
- **The current version is always on the table.** The shipped asset sits next to the new
  candidates, so "keep what we have" is one click.
- **Every project in one place.** Projects appear on their own from your Claude Code history.
  No setup per project.
- **Worktrees at a glance.** If you run many agents in parallel worktrees, see each one's
  branch, size on disk and commits ahead or behind, plus the total space they use.
- **Docs you can read.** Every `.md` and `.html` file, rendered in the page, in folders. By
  default you see the newest copy of each doc across all worktrees, so the plan an agent
  updated an hour ago in a side branch is the one you read.
- **An asset browser.** Audio, video, images, models and text, in collapsible folders, with
  search. Click to play or view.
- **An inbox.** Every waiting pitch from every project, newest first, with a lamp in the corner
  that lights up when something needs you.

## How it works

1. The agent writes a short pitch file listing its options and runs one command.
2. Project Blenz opens on the pitch. You play, compare, tick one and send.
3. The agent's command finishes with your decision, and the agent carries on.

## Built to stay out of the way

- **Runs on your computer.** The site answers only on `127.0.0.1`. Your files stay on your machine.
- **Nothing to install but the skill.** It needs Python 3.8 or later and git, which most
  developers already have. No packages, no build step, no database.
- **Starts itself.** The first pitch starts the site. Every agent on the machine shares it.
- **Safe by default.** Project files shown in the page cannot act on the board, and other
  websites cannot send pitches or decisions to it.

## Who it's for

- Solo developers and small teams building games with AI agents, where most decisions are
  "which of these sounds or looks right?"
- Anyone running several agents in parallel worktrees who has lost track of what is where.
- Anyone tired of the line "Let me know which one you prefer!"

## More than a website

Project Blenz ships inside the Blenz game skills, a set of house rules your agents follow:

- **blenz-game-baseline:** fun first, plain American English, dialogue that says it straight,
  how agents split and check work, and the pitch board.
- **blenz-game-ui:** HUDs, prompts, subtitles and menus that stay out of the player's way.
- **blenz-game-audio:** loudness targets, mixing, sparse scare cues, and measuring levels
  instead of guessing.
- **blenz-game-assets:** how new art and models are made, checked and approved.

## Quick start

1. Copy the `blenz-game-*` folders into `~/.claude/skills/`.
2. Ask your agent for something you need to choose between: "Make two versions of the door
   sound."
3. Pick one in the browser.

To open the site yourself, run
`python ~/.claude/skills/blenz-game-baseline/scripts/hub.py open` in a project folder.

## Social posts

**Short (under 280 characters)**

My AI agents used to ask "which version do you prefer?" in chat. Now they pitch to a local page:
I play the old and new sound side by side, tick one, add a note, and the agent gets it and keeps
going. It's called Project Blenz.

**Longer**

I build games with AI agents, and most of my day was spent choosing: this door sound or that
one, this icon or that one. The choosing happened in chat, which is a bad place to listen to
audio.

So I built Project Blenz. Agents pitch their options to a website on my machine. I hit play,
compare, tick the one I want and type a note. The agent gets my pick and carries on.

It also shows every project my agents have touched: worktrees with sizes and ahead/behind counts,
every doc, every asset by folder. One tab instead of twenty.

## FAQ

**Do I need a server?**
No. It runs on your own computer and starts when an agent first pitches.

**Does it work with my engine?**
Yes. It works with files, not engines: Godot, Unity, Unreal and web games all work.

**Does it send my files anywhere?**
No. The site loads fonts, the Markdown renderer and the 3D viewer from public CDNs, so those
need internet. Your project files are read from your disk and served only to your own browser.

**Can my whole team use one board?**
Not yet. Each person runs their own copy today. A shared, hosted board is planned.
