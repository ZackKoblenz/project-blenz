#!/bin/sh
# Installs Project Blenz on macOS and Linux, plus any of the Blenz game skills you pick.
# Run: sh install.sh
set -e

here=$(cd "$(dirname "$0")" && pwd)
target=${1:-}
if [ -z "$target" ] && [ -t 0 ]; then
  echo "Which agents should use Blenz?"
  echo "  Claude Code    ~/.claude/skills"
  echo "  Shared agents  Codex, Gemini CLI, OpenCode (~/.agents/skills)"
  printf "Install for [C]laude Code, [s]hared agents, or [b]oth? (C/s/b) "
  read -r target || exit 1
fi
case "$target" in
  ""|c|C|claude) roots=".claude" ;;
  s|S|shared) roots=".agents" ;;
  b|B|both) roots=".claude .agents" ;;
  *) echo "Use sh install.sh [claude|shared|both]" >&2; exit 1 ;;
esac
game_skills="blenz-game-baseline blenz-game-ui blenz-game-audio blenz-game-assets blenz-game-playtesting blenz-game-performance blenz-game-narrative blenz-game-release blenz-game-devlog blenz-project-management"

install_skill() {
  if [ -e "$dest/$1" ]; then
    # Old copies go outside the skills folder, so agents never load two versions.
    mkdir -p "$backup"
    mv "$dest/$1" "$backup/"
    echo "  Moved your old $1 to $backup"
  fi
  cp -R "$here/skills/$1" "$dest/$1"
  echo "  Installed $1"
}

installed="project-blenz"

echo
echo "The optional Blenz skills cover game craft and multi-agent workflows:"
echo "  blenz-game-baseline       universal game rules and genre profiles"
echo "  blenz-game-ui             HUDs, prompts, subtitles, safe areas and menus"
echo "  blenz-game-audio          loudness, mixing, analyzer and scare cues"
echo "  blenz-game-assets         3D/image inspection, budgets and approvals"
echo "  blenz-game-playtesting    automated playtest scenarios and bug reports"
echo "  blenz-game-performance    frame times, draw calls, VRAM budgets and A/B"
echo "  blenz-game-narrative      canon, character voice, continuity and dialogue"
echo "  blenz-game-release        export preflight, leak scans and changelogs"
echo "  blenz-game-devlog         illustrated log of major changes, built into one page"
echo "  blenz-project-management  agent coordination, worktrees and live status"
printf "Install them too? [A]ll ten, [n]one, or [p]ick one by one (A/n/p) "
read -r choice || choice=a
for g in $game_skills; do
  take=no
  case "$choice" in
    [pP]*) printf "  Install %s? (Y/n) " "$g"; read -r one || one=y
           case "$one" in [nN]*) ;; *) take=yes ;; esac ;;
    [nN]*) ;;
    *) take=yes ;;
  esac
  if [ "$take" = yes ]; then installed="$installed $g"; fi
done

for root in $roots; do
  dest="$HOME/$root/skills"
  backup="$HOME/$root/skill-backups/$(date +%Y-%m-%d_%H%M%S)-$$"
  echo "Installing into $dest"
  mkdir -p "$dest"
  for name in $installed; do install_skill "$name"; done
done

if [ "$roots" != ".agents" ]; then
    # Claude picks skills from short descriptions and often skips them for quick requests.
    # A few lines in CLAUDE.md make it load them every time.
    md="$HOME/.claude/CLAUDE.md"
    missing=""
    # Game lines first, so they land right under an existing game heading.
    for name in ${installed#project-blenz} project-blenz; do
      if [ ! -f "$md" ] || ! grep -q "$name" "$md"; then missing="$missing $name"; fi
    done
    echo
    if [ -z "$missing" ]; then
      echo "Your CLAUDE.md already mentions every installed skill. Left it as it is."
    else
      printf "Add a few lines to %s so Claude loads these skills every time? (Y/n) " "$md"
      read -r answer || answer=y
      case "$answer" in
        [nN]*) echo "Skipped. The lines to add are in the snippets folder." ;;
        *)
          heading_done=no
          if [ -f "$md" ] && grep -q "## Game work (Blenz" "$md"; then heading_done=yes; fi
          for name in $missing; do
            if [ "$name" != project-blenz ] && [ "$heading_done" = no ]; then
              cat "$here/snippets/game-heading.md" >> "$md"; heading_done=yes
            fi
            cat "$here/snippets/$name.md" >> "$md"
          done
          echo "Added lines for:$missing" ;;
      esac
    fi

fi

echo
command -v python3 >/dev/null 2>&1 || command -v python >/dev/null 2>&1 || \
  echo "Warning: Python was not found. Project Blenz needs Python 3.8 or later: https://www.python.org/downloads/"
command -v git >/dev/null 2>&1 || echo "Warning: git was not found. Project Blenz needs git: https://git-scm.com/downloads"
echo "Done. Restart your agent to load the skills."
