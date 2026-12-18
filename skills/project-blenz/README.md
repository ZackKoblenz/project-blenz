# project-blenz

A Claude Code skill that runs Project Blenz: a website on your own computer where agents pitch
options (sounds, images, models, video, text) and you pick one. Your pick and feedback go back to
the agent. The same page lists every project agents have worked in, with worktree sizes and
ahead/behind counts, every doc rendered, and every asset by type and folder.

## Install

Run the installer from the Project Blenz download, or copy this folder to
`~/.claude/skills/project-blenz/` and restart Claude Code.

## Make it load every time

Claude often skips skills for quick requests. Add this to `~/.claude/CLAUDE.md`:

```markdown
## Project Blenz

Whenever the owner must choose between options (old vs new asset, variants, rewrites, drafts),
call the Skill tool with `project-blenz` first and pitch the options on Project Blenz, not in chat.
```

## Open it from other devices

Project Blenz answers only on this computer until you turn on remote access. Either way, other
devices sign in with a password; this computer never needs it.

### Through Tailscale (recommended)

```
python ~/.claude/skills/project-blenz/scripts/hub.py password        # set the sign-in password
python ~/.claude/skills/project-blenz/scripts/hub.py tailscale on    # share it on your tailnet
```

This runs `tailscale serve`, so only devices signed in to your tailnet can reach it, over
Tailscale's encrypted connection, at `http://<computer-name>/`. No firewall changes are needed.
`tailscale off` stops sharing.

### On your local network


```
python ~/.claude/skills/project-blenz/scripts/hub.py password   # set the sign-in password
python ~/.claude/skills/project-blenz/scripts/hub.py lan on      # restart it on your network
```

`lan on` prints the addresses to open, such as `http://192.168.0.20:7777`. Other devices sign in
with the password and stay signed in for 30 days. This computer never needs the password. After
five wrong passwords from one device, that device waits five minutes. Setting a new password
signs every device out. `lan off` turns it back to this computer only.

Allow TCP port 7777 from your local network through the firewall. On Windows, in an admin
PowerShell:

```
New-NetFirewallRule -DisplayName "Project Blenz (local network)" -Direction Inbound -Protocol TCP -LocalPort 7777 -RemoteAddress LocalSubnet -Action Allow
```

The site uses plain HTTP, so anyone on your network who can watch traffic could read it. Use it
on a home network you trust, not on public Wi-Fi.

## Files

- `SKILL.md`: when and how agents pitch.
- `scripts/hub.py`: the server and the `pitch`, `wait` and `open` commands. Python 3.8+, standard
  library only, needs git.
- `scripts/hub.html`: the site.
- `scripts/landing.html`: the About page, served at `/about`.
