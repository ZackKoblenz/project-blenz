# Installs Project Blenz on Windows, plus any of the Blenz game skills you pick.
# Run install.cmd (double-click), or: powershell -ExecutionPolicy Bypass -File install.ps1
# In a terminal you pick skills with the arrow keys and space. With piped input or an old console
# it asks for numbers instead, so it also works from scripts.
param([ValidateSet("claude", "shared", "both")][string]$Target)
$ErrorActionPreference = "Stop"

$src = Join-Path $PSScriptRoot "skills"
$snippets = Join-Path $PSScriptRoot "snippets"
$skills = @(
    [pscustomobject]@{ Name = "project-blenz";            Hint = "pitch board and project hub, always installed"; On = $true; Locked = $true },
    [pscustomobject]@{ Name = "blenz-game-baseline";      Hint = "universal game rules and genre profiles"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-ui";            Hint = "HUDs, prompts, subtitles, safe areas and menus"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-audio";         Hint = "loudness, mixing, analyzer and scare cues"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-assets";        Hint = "3D/image inspection, budgets and approvals"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-playtesting";   Hint = "automated playtest scenarios and bug reports"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-performance";   Hint = "frame times, draw calls, VRAM budgets and A/B"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-narrative";     Hint = "canon, character voice, continuity and dialogue"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-release";       Hint = "export preflight, leak scans and changelogs"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-game-devlog";        Hint = "illustrated log of major changes, built into one page"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "blenz-project-management"; Hint = "agent coordination, worktrees and live status"; On = $true; Locked = $false }
)
$question = "Which skills should be installed?"
$agents = @(
    [pscustomobject]@{ Name = "Claude Code";  Hint = "~/.claude/skills"; On = $true; Locked = $false },
    [pscustomobject]@{ Name = "Shared agents"; Hint = "Codex, Gemini CLI, OpenCode  ~/.agents/skills"; On = $false; Locked = $false }
)

# Terminal styling. The layout follows the Tokless installer's checklist.
# Colors need a console that understands ANSI codes. The glyphs need a modern font,
# which Windows Terminal and VS Code have and the classic console usually lacks.
$interactive = -not [Console]::IsInputRedirected -and -not [Console]::IsOutputRedirected
$vt = $interactive -and $Host.UI.SupportsVirtualTerminal -and -not $env:NO_COLOR
$fancy = $vt -and ($env:WT_SESSION -or $env:TERM_PROGRAM)
if ($fancy) { [Console]::OutputEncoding = [Text.Encoding]::UTF8 }
$E = [char]27
$GOLD = "1;38;5;221"; $KEY = "38;5;214"; $PICK = "1;38;5;115"; $ON = "38;5;115"
$CURSOR = "1;38;5;117"; $WARN = "38;5;216"; $DIM = "2"; $BOLD = "1"

function Paint($style, $text) { if ($vt) { "{0}[{1}m{2}{0}[0m" -f $E, $style, $text } else { "$text" } }
function Glyph($code, $ascii) { if ($fancy) { [string][char]$code } else { $ascii } }
$G = @{
    Dot = (Glyph 0x25CF "*"); On = (Glyph 0x25C9 "(x)"); Off = (Glyph 0x25EF "( )")
    Ptr = (Glyph 0x276F ">"); Tick = (Glyph 0x2713 "+"); Done = (Glyph 0x2714 "+"); Warn = (Glyph 0x26A0 "!")
    Bar = (Glyph 0x2502 "|"); Top = (Glyph 0x250C "+"); Mid = (Glyph 0x251C "+"); End = (Glyph 0x2514 "+")
    Rule = (Glyph 0x2500 "-"); Sep = (Glyph 0xB7 "-")
    Arrows = $(if ($fancy) { [string][char]0x2191 + "/" + [char]0x2193 } else { "up/down" })
}
$labelW = ($skills | ForEach-Object { $_.Name.Length } | Measure-Object -Maximum).Maximum

function Say($text) { [Console]::WriteLine($text) }
function Stem($text) { Say ((Paint $DIM "$($G.Bar)   ") + $text) }
function Node($glyph, $text) { Say ((Paint $DIM "$glyph  ") + (Paint $BOLD $text)) }
function Ask($text, $hint) {
    [Console]::Write((Paint $DIM "$($G.Bar)   ") + (Paint $CURSOR "?") + " " + (Paint $BOLD $text) + " " + (Paint $DIM $hint) + " ")
    $line = [Console]::ReadLine()
    if ([Console]::IsInputRedirected) { Say "" }  # piped answers are not echoed
    if ($null -eq $line) { "" } else { $line.Trim() }
}

function Format-Row($s, $active) {
    $ptr = if ($active) { (Paint $CURSOR $G.Ptr) + " " } else { " " * ($G.Ptr.Length + 1) }
    $box = if ($s.On) { Paint $ON $G.On } else { Paint $DIM $G.Off }
    $tick = if ($s.On) { Paint $PICK ($G.Tick + " ") } else { " " * ($G.Tick.Length + 1) }
    $label = $s.Name.PadRight($labelW)
    if ($active) { $label = Paint $CURSOR $label } elseif ($s.On) { $label = Paint $PICK $label }
    # Keep every row on one line, or the redraw would drift.
    $used = 4 + $G.Ptr.Length + 1 + $G.On.Length + 2 + $G.Tick.Length + 1 + $labelW + 2
    $room = [Math]::Max(0, [Console]::WindowWidth - $used - 1)
    $hint = $s.Hint
    if ($hint.Length -gt $room) { $hint = $hint.Substring(0, $room) }
    (Paint $DIM "$($G.Bar)   ") + $ptr + $box + "  " + $tick + $label + "  " + (Paint $DIM $hint)
}

function Show-Choice($items, $title, $node) {
    # The finished checklist, printed in place of the live one.
    Node $node $title
    foreach ($s in $items) {
        $box = if ($s.On) { Paint $ON $G.On } else { Paint $DIM $G.Off }
        $name = if ($s.On) { Paint $PICK $s.Name } else { Paint $DIM $s.Name }
        Stem "$box  $name"
    }
}

function Select-WithKeys($items, $title, $node) {
    $n = $items.Count
    $height = $n + 3
    $cur = 0
    while ($items[$cur].Locked) { $cur++ }
    $keys = "  " + (Paint $KEY $G.Arrows) + (Paint $DIM " move $($G.Sep) ") + (Paint $KEY "space") +
        (Paint $DIM " select $($G.Sep) ") + (Paint $KEY "a") + (Paint $DIM " all $($G.Sep) ") +
        (Paint $KEY "enter") + (Paint $DIM " confirm $($G.Sep) ") + (Paint $KEY "esc") + (Paint $DIM " cancel")
    $first = $true
    $warning = ""
    $cancel = $false
    $oldCtrlC = [Console]::TreatControlCAsInput
    [Console]::TreatControlCAsInput = $true
    [Console]::Write("$E[?25l")
    try {
        while ($true) {
            $b = New-Object Text.StringBuilder
            if (-not $first) { [void]$b.Append(("{0}[{1}A" -f $E, $height)) }
            [void]$b.Append("$E[0J")
            [void]$b.Append((Paint $GOLD $G.Dot) + " " + (Paint $BOLD $title) + $warning + "`r`n")
            for ($i = 0; $i -lt $n; $i++) { [void]$b.Append((Format-Row $items[$i] ($i -eq $cur)) + "`r`n") }
            [void]$b.Append((Paint $DIM ("  " + $G.Rule * 60)) + "`r`n")
            [void]$b.Append($keys + "`r`n")
            [Console]::Write($b.ToString())
            $first = $false

            $k = [Console]::ReadKey($true)
            if ($k.Key -eq "Enter") {
                if ($items.On -contains $true) { break }
                $warning = Paint $WARN " Select at least one."
                continue
            }
            $warning = ""
            if ($k.Key -eq "Escape" -or ($k.Key -eq "C" -and ($k.Modifiers -band [ConsoleModifiers]::Control))) { $cancel = $true; break }
            if ($k.Key -eq "UpArrow") { do { $cur = ($cur - 1 + $n) % $n } while ($items[$cur].Locked) }
            if ($k.Key -eq "DownArrow") { do { $cur = ($cur + 1) % $n } while ($items[$cur].Locked) }
            if ($k.Key -eq "Spacebar") { $items[$cur].On = -not $items[$cur].On }
            if ($k.KeyChar -eq "a") {
                $allOn = -not ($items | Where-Object { -not $_.Locked -and -not $_.On })
                $items | Where-Object { -not $_.Locked } | ForEach-Object { $_.On = -not $allOn }
            }
        }
    } finally {
        [Console]::Write("$E[?25h")
        [Console]::TreatControlCAsInput = $oldCtrlC
    }
    [Console]::Write(("{0}[{1}A{0}[0J" -f $E, $height))
    if ($cancel) {
        Node $G.End "Cancelled. Nothing was installed."
        exit 1
    }
    Show-Choice $items $title $node
}

function Select-WithNumbers {
    Node $G.Top $question
    $i = 0
    foreach ($s in $skills) {
        $num = if ($s.Locked) { "-" } else { $i++; "$i" }
        Stem ("$num) " + $s.Name.PadRight($labelW) + "  " + (Paint $DIM $s.Hint))
    }
    $line = Ask "Numbers separated by commas, a = all, n = none" "[Enter = all]"
    $optional = @($skills | Where-Object { -not $_.Locked })
    if ($line -match '^[nN]') { $optional | ForEach-Object { $_.On = $false } }
    elseif ($line -and $line -notmatch '^[aA]') {
        $picked = @($line -split '[,\s]+' | Where-Object { $_ -match '^\d+$' } | ForEach-Object { [int]$_ })
        for ($j = 0; $j -lt $optional.Count; $j++) { $optional[$j].On = $picked -contains ($j + 1) }
    }
}

function Install-Skill($name) {
    $skillPath = Join-Path $dest $name
    $note = ""
    if (Test-Path $skillPath) {
        # Old copies go outside the skills folder, so agents never load two versions.
        New-Item -ItemType Directory -Force $backup | Out-Null
        Move-Item $skillPath (Join-Path $backup $name)
        $note = Paint $DIM "  old copy backed up"
    }
    Copy-Item (Join-Path $src $name) $skillPath -Recurse
    Stem ((Paint $ON $G.Done) + " " + $name + $note)
}

# Banner: the name in a gold-to-coral fade.
Say ""
$title = "Project Blenz"
$fade = 221, 221, 220, 214, 214, 215, 215, 209, 209, 210, 210, 210, 210
$banner = ""
for ($i = 0; $i -lt $title.Length; $i++) { $banner += Paint ("1;38;5;" + $fade[$i]) $title[$i] }
Say ("  " + (Paint $GOLD $G.Dot) + " " + $banner + (Paint $DIM "  installer"))
Say ""

$skillNode = $G.Top
if (!$Target -and $interactive) {
    $agentTitle = "Which agents should use Blenz?"
    if ($vt) {
        Select-WithKeys $agents $agentTitle $G.Top
        $Target = if (!$agents[0].On) { "shared" } elseif ($agents[1].On) { "both" } else { "claude" }
        $skillNode = $G.Mid
    } else {
        Node $G.Top $agentTitle
        for ($i = 0; $i -lt $agents.Count; $i++) {
            Stem ("{0}) {1,-15} {2}" -f ($i + 1), $agents[$i].Name, $agents[$i].Hint)
        }
        do {
            $choice = Ask "Enter 1, 2 or both" "[Enter = Claude Code]"
        } until ($choice -match '^(1|2|c|s|b|both|1,2|2,1)?$')
        $Target = switch -Regex ($choice) { "^(2|s)$" { "shared" } "^(b|both|1,2|2,1)$" { "both" } default { "claude" } }
    }
    Stem ""
}
if (!$Target) { $Target = "claude" }
if ($vt) { Select-WithKeys $skills $question $skillNode } else { Select-WithNumbers }

Stem ""
$installed = @($skills | Where-Object { $_.On } | ForEach-Object { $_.Name })
$roots = switch ($Target) { "shared" { ".agents" } "both" { ".claude"; ".agents" } default { ".claude" } }
foreach ($root in $roots) {
    $dest = Join-Path $HOME "$root\skills"
    $backup = Join-Path $HOME ("$root\skill-backups\" + (Get-Date -Format "yyyy-MM-dd_HHmmss_fff"))
    Node $G.Mid "Installing into $dest"
    New-Item -ItemType Directory -Force $dest | Out-Null
    foreach ($name in $installed) { Install-Skill $name }
    if (Test-Path $backup) { Stem (Paint $DIM "Old copies are in $backup") }
}

if ($Target -ne "shared") {
    # Claude picks skills from short descriptions and often skips them for quick requests.
    # A few lines in CLAUDE.md make it load them every time.
    $claudeMd = Join-Path $HOME ".claude\CLAUDE.md"
    $current = if (Test-Path $claudeMd) { Get-Content $claudeMd -Raw } else { "" }
    # Game lines first, so they land right under an existing game heading.
    $missing = @(($installed[1..9] + "project-blenz") | Where-Object { $_ -and $current -notmatch [regex]::Escape($_) })
    Stem ""
    Node $G.Mid "CLAUDE.md"
    if ($missing.Count -eq 0) {
        Stem (Paint $DIM "It already mentions every installed skill. Left it as it is.")
    } elseif ((Ask "Add a few lines so Claude loads these skills every time?" "[Y/n]") -match '^[nN]') {
        Stem (Paint $DIM "Skipped. The lines to add are in the snippets folder.")
    } else {
        $text = ""
        foreach ($name in $missing) {
            if ($name -ne "project-blenz" -and $current -notmatch "## Game work \(Blenz" -and $text -notmatch "## Game work \(Blenz") {
                $text += Get-Content (Join-Path $snippets "game-heading.md") -Raw
            }
            $text += Get-Content (Join-Path $snippets "$name.md") -Raw
        }
        Add-Content -Path $claudeMd -Value $text -Encoding utf8
        Stem ((Paint $ON $G.Done) + " Added lines for " + ($missing -join ", "))
    }

}

if (-not ((Get-Command python -ErrorAction SilentlyContinue) -or (Get-Command py -ErrorAction SilentlyContinue))) {
    Stem (Paint $WARN "$($G.Warn) Python was not found. Project Blenz needs Python 3.8 or later: https://www.python.org/downloads/")
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Stem (Paint $WARN "$($G.Warn) git was not found. Project Blenz needs git: https://git-scm.com/downloads")
}
Stem ""
Say ((Paint $DIM "$($G.End)  ") + (Paint $PICK "Done.") + " Restart your agent to load the skills.")
