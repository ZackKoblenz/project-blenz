# project-blenz

A local review board for sounds, images, models, video and text. Agents receive your pick
and feedback. The hub includes docs, assets, and a sortable Worktrees tab.

## Install

Choose Shared for Codex, Gemini CLI or OpenCode (`~/.agents/skills/project-blenz/`),
Claude Code (`~/.claude/skills/project-blenz/`), or both. Restart your agent.
For other Agent Skills clients, copy this folder to their skills directory.
The hub needs local Python and Git access.

Run `python "<path-to-this-skill>/scripts/hub.py" open` from a Git folder to register it.
A pitch also registers its project. Claude Code history is discovered automatically.
All clients share the same local hub and decisions. See [SKILL.md](SKILL.md) for the pitch
format and the `--no-wait` option for short-lived commands.

## Optional instructions

If your agent misses the skill, add this to its instruction file (such as `AGENTS.md` or `CLAUDE.md`).

> When the owner chooses between alternatives, use the project-blenz skill to pitch them.

## Open it from other devices

The commands below assume Claude Code. For a shared install, replace `.claude` with `.agents`.

Project Blenz answers only on this computer until you turn on remote access. Either way, other
devices sign in with a password; this computer never needs it.

### Through Tailscale (recommended)

```
python "$HOME/.claude/skills/project-blenz/scripts/hub.py" password        # set the sign-in password
python "$HOME/.claude/skills/project-blenz/scripts/hub.py" tailscale on    # share it on your tailnet
```

This runs `tailscale serve`, so only devices signed in to your tailnet can reach it, over
Tailscale's encrypted connection, at `http://<computer-name>/`. No firewall changes are needed.
`tailscale off` stops sharing.

### On your local network


```
python "$HOME/.claude/skills/project-blenz/scripts/hub.py" password   # set the sign-in password
python "$HOME/.claude/skills/project-blenz/scripts/hub.py" lan on      # restart it on your network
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
