# Installs Project Blenz for Claude Code on Windows, plus any of the Blenz game skills you pick.
# Run install.cmd (double-click), or: powershell -ExecutionPolicy Bypass -File install.ps1
$ErrorActionPreference = "Stop"

$src = Join-Path $PSScriptRoot "skills"
$snippets = Join-Path $PSScriptRoot "snippets"
$dest = Join-Path $HOME ".claude\skills"
$backup = Join-Path $HOME (".claude\skill-backups\" + (Get-Date -Format "yyyy-MM-dd_HHmmss"))
$gameSkills = @("blenz-game-baseline", "blenz-game-ui", "blenz-game-audio", "blenz-game-assets")
$about = @{
    "blenz-game-baseline" = "house rules for game work: fun first, dialogue, how agents split work";
    "blenz-game-ui"       = "HUDs, prompts, subtitles and menus";
    "blenz-game-audio"    = "loudness, mixing, scare cues, measuring levels";
    "blenz-game-assets"   = "how art and models are made, checked and approved"
}

function Install-Skill($name) {
    $target = Join-Path $dest $name
    if (Test-Path $target) {
        # Old copies go outside the skills folder, so Claude never loads two versions.
        New-Item -ItemType Directory -Force $backup | Out-Null
        Move-Item $target (Join-Path $backup $name)
        Write-Host "  Moved your old $name to $backup"
    }
    Copy-Item (Join-Path $src $name) $target -Recurse
    Write-Host "  Installed $name"
}

Write-Host ""
Write-Host "Installing into $dest"
Write-Host ""
New-Item -ItemType Directory -Force $dest | Out-Null
Install-Skill "project-blenz"
$installed = @("project-blenz")

Write-Host ""
Write-Host "The Blenz game skills are optional house rules for making games:"
foreach ($g in $gameSkills) { Write-Host ("  {0,-20} {1}" -f $g, $about[$g]) }
$choice = Read-Host "Install them too? [A]ll four, [n]one, or [p]ick one by one (A/n/p)"
foreach ($g in $gameSkills) {
    $take = $false
    if ($choice -match '^[pP]') { $take = (Read-Host "  Install $g? (Y/n)") -notmatch '^[nN]' }
    elseif ($choice -notmatch '^[nN]') { $take = $true }
    if ($take) { Install-Skill $g; $installed += $g }
}

# Claude picks skills from short descriptions and often skips them for quick requests.
# A few lines in CLAUDE.md make it load them every time.
$claudeMd = Join-Path $HOME ".claude\CLAUDE.md"
$current = if (Test-Path $claudeMd) { Get-Content $claudeMd -Raw } else { "" }
# Game lines first, so they land right under an existing game heading.
$missing = @(($installed[1..9] + "project-blenz") | Where-Object { $_ -and $current -notmatch [regex]::Escape($_) })
Write-Host ""
if ($missing.Count -eq 0) {
    Write-Host "Your CLAUDE.md already mentions every installed skill. Left it as it is."
} else {
    $answer = Read-Host "Add a few lines to $claudeMd so Claude loads these skills every time? (Y/n)"
    if ($answer -match '^[nN]') {
        Write-Host "Skipped. The lines to add are in the snippets folder."
    } else {
        $text = ""
        foreach ($name in $missing) {
            if ($name -ne "project-blenz" -and $current -notmatch "## Game work \(Blenz" -and $text -notmatch "## Game work \(Blenz") {
                $text += Get-Content (Join-Path $snippets "game-heading.md") -Raw
            }
            $text += Get-Content (Join-Path $snippets "$name.md") -Raw
        }
        Add-Content -Path $claudeMd -Value $text -Encoding utf8
        Write-Host "Added lines for: $($missing -join ', ')"
    }
}

Write-Host ""
if (-not ((Get-Command python -ErrorAction SilentlyContinue) -or (Get-Command py -ErrorAction SilentlyContinue))) {
    Write-Warning "Python was not found. Project Blenz needs Python 3.8 or later: https://www.python.org/downloads/"
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Warning "git was not found. Project Blenz needs git: https://git-scm.com/downloads"
}
Write-Host "Done. Restart Claude Code to load the skills."
