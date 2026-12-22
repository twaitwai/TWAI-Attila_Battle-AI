# twai_start3.ps1 - starts the commander with the tactics core (M2), terrain map, display and Total War: Attila.
# New compared to twai_start2.ps1: twai_general2.py (Claude makes the battle plan, twai_tactics.py carries it out).
# Layout twai_mod: this script is in start\, the Python files in ..\code, the data in ..\data, config.json in ..\
# Start: double-click "2 Start TWAI.bat" in the TWAI folder (the parent of twai_mod)

$ErrorActionPreference = "Continue"
$mod = Split-Path $PSScriptRoot -Parent
$code = Join-Path (Split-Path $PSScriptRoot -Parent) "code"
$inst1 = Join-Path $PSScriptRoot "twai_inst1.py"
# INST1: Python 3.10+ from the PATH ("python"), else the Python launcher ("py -3"). The Windows Store stub "python" fails the test.
$py = $null; $pyPre = @()
$pyTest = "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 3)"
if (Get-Command python -ErrorAction SilentlyContinue) { & python -c $pyTest *> $null; if ($LASTEXITCODE -eq 0) { $py = "python" } }
if (-not $py -and (Get-Command py -ErrorAction SilentlyContinue)) { & py -3 -c $pyTest *> $null; if ($LASTEXITCODE -eq 0) { $py = "py"; $pyPre = @("-3") } }
$pu = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"   # INST2: per-user winget install
if (-not $py -and (Test-Path $pu)) { & $pu -c $pyTest *> $null; if ($LASTEXITCODE -eq 0) { $py = $pu } }
if (-not $py) {
    Write-Host "Python 3.10 or newer is missing. Install Python from https://www.python.org/downloads/" -ForegroundColor Red
    Write-Host "    (tick 'Add python.exe to PATH'), then double click '1 Install TWAI.bat'." -ForegroundColor Red
    Read-Host "Press Enter to exit"; exit 1
}
$pyw = if ($py -eq "py") { "pyw" } elseif ($py -like "*python.exe") { Join-Path (Split-Path $py -Parent) "pythonw.exe" } else { "pythonw" }
# ATT2: every game name comes from twai_game.py (one place). Attila values are the fallback if the file is missing.
function Get-GameValue($key, $fallback) {
    $gm = Join-Path $code "twai_game.py"
    if (Test-Path $gm) { $v = "$((& $py @pyPre $gm $key) | Select-Object -Last 1)".Trim(); if ($v) { return $v } }
    return $fallback
}
$gameName = Get-GameValue "GAME_NAME" "Total War: Attila"
$gameSub = Get-GameValue "GAME_SUBDIR" "Total War Attila"
$gameProc = Get-GameValue "PROCESS" "Attila"
$gameApp = Get-GameValue "STEAM_APP_ID" "325610"
$memRead = (Get-GameValue "MEMREAD_ON" "0") -eq "1"
# Game folder: INST1 asks twai_paths (TWAI_GAME, config.json, Steam libraries) and the Steam folder in the registry.
# Fallback: ..\config.json ({"game_dir": "..."}), else the Steam default folder
$game = $null
if (Test-Path $inst1) { $found = "$((& $py @pyPre $inst1 game) | Select-Object -Last 1)".Trim(); if ($found) { $game = $found } }
if (-not $game) {
    $game = "C:\Program Files (x86)\Steam\steamapps\common\$gameSub"
    $cfg = Join-Path $mod "config.json"
    if (Test-Path $cfg) {
        try { $c = Get-Content $cfg -Raw | ConvertFrom-Json; if ($c.game_dir) { $game = $c.game_dir } }
        catch { Write-Host "config.json not readable, using the Steam default folder: $cfg" -ForegroundColor Yellow }
    }
}

Write-Host ""
Write-Host "TWAI - commander with tactics core" -ForegroundColor Yellow
Write-Host ""

foreach ($f in "twai_general2.py", "twai_general.py", "twai_tactics.py", "twai_exec.py", "twai_report.py", "twai_terrain.py", "twai_diag.py", "twai_overlay.py", "twai_paths.py", "twai_game.py", "twai_unitset.py", "twai_map_legend.json", "rules.md", "strategy.md") {
    if (-not (Test-Path (Join-Path $code $f))) { Write-Host "Missing in folder $code`: $f" -ForegroundColor Red; Read-Host "Press Enter to exit"; exit 1 }
}
if (-not (Test-Path $game)) { Write-Host "Game folder not found: $game" -ForegroundColor Red; Read-Host "Press Enter to exit"; exit 1 }
# REL2: TWAI ships no unit data; AB1 builds it on this PC from the game and the mods in used_mods.txt.
# The message shows once per start: now (mod list changed since the last build) or when the game is up (launcher list).
$ab = Join-Path $code "twai_autobuild.py"
$abShown = $false
$abMsg = { param($w) if (-not $abShown -and ($w -eq "changed" -or $w -eq "new")) {
    Write-Host "Unit data is being rebuilt for your new mod list (about 1 minute, TWAI waits for it)." -ForegroundColor Yellow
    $true } else { $abShown } }
if (Test-Path $ab) { $abShown = & $abMsg "$((& $py @pyPre $ab status --dir "$game") | Select-Object -Last 1)".Trim() }
$claudeDirs = @("$env:USERPROFILE\.local\bin", "$env:APPDATA\npm", "$env:LOCALAPPDATA\Programs\claude", "$env:USERPROFILE\.claude\local")
if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
    foreach ($d in $claudeDirs) {
        if ((Test-Path "$d\claude.exe") -or (Test-Path "$d\claude.cmd")) { $env:Path = "$d;$env:Path"; Write-Host "Claude Code found in $d" -ForegroundColor Green; break }
    }
}
& $py @pyPre -c "import PIL" *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Pillow missing. Installing ..." -ForegroundColor Yellow; & $py @pyPre -m pip install pillow }
& $py @pyPre -c "import dxcam, cv2" *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "dxcam or opencv missing. Installing ..." -ForegroundColor Yellow
    & $py @pyPre -m pip install dxcam opencv-python
}

# INST1: Claude check without a prompt (claude --version, claude auth status). Not ready: level 1 at once with a
# message how to get levels 2 and 3. Ready: the player picks the level.
$level = $null; $backend = $null
if (Test-Path $inst1) {
    $res = "$((& $py @pyPre $inst1 level) | Select-Object -Last 1)".Trim() -split " "
    if ($res.Count -ge 2 -and ($res[0] -in "easy", "normal", "hard")) { $level = $res[0]; $backend = $res[1] }
}
if (-not $level) {
    $backend = "claude"
    if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
        Write-Host "Claude Code ('claude') not found. The tactician leads alone with the default plan." -ForegroundColor Yellow
        $backend = "rules"
    }
    Write-Host "Difficulty:"
    Write-Host "  1  standard     (without Claude, default plan of the tactician only)"
    Write-Host "  2  advisor      (Claude plans)"
    Write-Host "  3  strategist   (Claude plans and checks more often)"
    $choice = Read-Host "Choice [3]"
    $level = switch ($choice) { "1" { "easy" } "2" { "normal" } default { "hard" } }
}
# Owner 04.12.: the player sees standard / advisor / strategist; $level keeps the internal words for twai_general2.
$levelName = @{ "easy" = "1 standard"; "normal" = "2 advisor"; "hard" = "3 strategist" }[$level]
Write-Host "Level: $levelName, planner: $backend" -ForegroundColor Green

Write-Host "Pre-check ..."
# INST1: the short Claude test question only on levels 2 and 3. Level 1 shows no Claude lines.
if ($backend -eq "claude") { & $py @pyPre "$code\twai_diag.py" check --dir "$game" --online }
else { & $py @pyPre "$code\twai_diag.py" check --dir "$game" --no-claude }
# UPD1: update check (twai_update.py). Exit code 3 = update installed, the player starts again.
$upd = Join-Path $PSScriptRoot "twai_update.py"
if (Test-Path $upd) {
    & $py @pyPre $upd --root (Split-Path $mod -Parent) --game "$game"
    if ($LASTEXITCODE -eq 3) { Read-Host "Press Enter to exit"; exit 0 }
}
# PACK2 fix 08.12.: the TWAI pack is built from this PC's game files; rebuilt when the game or the TWAI Lua changed
$packLocal = Join-Path $PSScriptRoot "twai_packlocal.py"
if (Test-Path $packLocal) { & $py @pyPre $packLocal check --game "$game" }
$weiter = Read-Host "Continue? [Y/n]"
if ($weiter -eq "n") { exit 0 }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
# twai folder = parent folder of twai_mod. Only files that the game (Lua) has to reach stay in the game folder.
$twaiRoot = Split-Path $mod -Parent
# Logs of the previous session are moved to <twai folder>\twai_dev\archive\twai_alt\<start time> (they are the logs of the session BEFORE this start)
$alt = Join-Path $twaiRoot ("twai_dev\archive\twai_alt\" + $stamp)
# Session copy: at the end of the session logs and interface files are copied to <twai folder>\twai_dev\sessions\<start time>,
# so that everything is in the twai folder
$sitzung = Join-Path $twaiRoot ("twai_dev\sessions\" + $stamp)
# XDIR1: twai_dir.txt names the exchange folder from twai_dir.txt (empty when the switch is off)
$xdirPy = Join-Path $code "twai_xdir.py"
$xdir = ""
if (Test-Path $xdirPy) { $xdir = "$((& $py @pyPre $xdirPy pointer --game "$game") | Select-Object -Last 1)".Trim() }
$logDirs = @($game)
if (-not $xdir) { Write-Host "No twai_dir.txt written: TWAI uses the game folder only." -ForegroundColor Yellow }
if ($xdir -and (Test-Path $xdir)) { $logDirs += $xdir }
foreach ($ld in $logDirs) {
    foreach ($f in "twai_log.txt", "twai_errors.txt", "twai_general_log.txt", "twai_terrain_log.txt", "twai_overlay_log.txt", "twai_error_report.txt", "twai_plans_log.txt", "twai_probe_log.txt", "twai_record_log.txt", "twai_trace_log.txt", "twai_heights_log.txt") {
        $src = Join-Path $ld $f
        if (Test-Path $src) {
            $dst = $alt
            if ($ld -ne $game) { $dst = Join-Path $alt "xdir" }
            New-Item -ItemType Directory -Force $dst | Out-Null; Move-Item $src $dst -Force
        }
    }
}

$mitAnzeige = Read-Host "Show the display (invisible in fullscreen)? [y/N]"

# ATT64, ATTEE: second builds of the game (twai_att64.py; Attila: attila64 in <game>\attila64, attila_ee in <game>\attila_ee).
# Asked once per build that is there and kept in config.json; asked again with the start option --ask. The first yes is
# started (a kept yes is not asked again). The game has no second-build exe (Rome II): nothing is asked.
$att64 = Join-Path $code "twai_att64.py"
$use64 = $false; $sel = ""; $procNames = @($gameProc); $ask64 = ($args -contains "--ask") -or ($args -contains "-ask")
if (Test-Path $att64) {
    $nm = @(& $py @pyPre $att64 names --game "$game" | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
    if ($nm.Count -gt 0) { $procNames = $nm }
    $la = @("list", "--game", "$game"); if ($ask64) { $la += "--ask" }
    $builds = @(& $py @pyPre $att64 @la | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
    foreach ($ln in $builds) {
        $bp = $ln -split "\s+"
        if ($bp.Count -lt 2 -or $bp[1] -eq "none") { continue }
        $bid = $bp[0]; $ch = $bp[1]
        if ($ch -eq "ask" -and -not $ask64) {   # owner 21.12.: an installed second build is used without a question
            $ch = "yes"; & $py @pyPre $att64 remember --value $ch --build $bid | Out-Null
        } elseif ($ch -eq "ask") {   # start option --ask: the old question
            $a64 = Read-Host "Game build $bid found. Start it? [Y/n]"
            $ch = if ($a64 -in "n", "N", "no", "nein") { "no" } else { "yes" }
            & $py @pyPre $att64 remember --value $ch --build $bid | Out-Null
        }
        if ($ch -eq "yes") { $sel = $bid; break }
    }
    $use64 = ($sel -ne "")
}

$t0 = [int64][DateTimeOffset]::UtcNow.ToUnixTimeSeconds()   # ATT64: launch time for the fresh-log test of twai_xdir pick
$spec = @()
if ($use64) { $spec = @(& $py @pyPre $att64 launch --game "$game" --build $sel | ForEach-Object { "$_".Trim() } | Where-Object { $_ }) }
if ($spec.Count -ge 2) {
    Write-Host "Starting the $sel build: $($spec[0])" -ForegroundColor Cyan
    if ($spec.Count -gt 2) {
        Start-Process -FilePath $spec[0] -WorkingDirectory $spec[1] -ArgumentList @($spec[2..($spec.Count - 1)])   # as its desktop shortcut does (no Steam URL)
    } else {
        Start-Process -FilePath $spec[0] -WorkingDirectory $spec[1]
    }
} else {
    Start-Process "steam://rungameid/$gameApp"
}
Write-Host "Waiting for $gameName ..."

$p = $null
for ($i = 0; $i -lt 300 -and -not $p; $i++) { Start-Sleep 2; $p = Get-Process -Name $procNames -ErrorAction SilentlyContinue }
$gen = $null; $ter = $null; $ovl = $null
$xd = $game
if ($p) {
    # XDIR1: twai_xdir pick gives the folder for --dir. ATT64: the folder where the Lua really writes this session (fresh
    # twai_log.txt after the launch), waited for up to 60 s when the game program is not the game folder's exe.
    $exe = "$(($p | Select-Object -First 1).Path)"
    $procFound = "$(($p | Select-Object -First 1).ProcessName)"
    if ((Test-Path $xdirPy) -and ($xdir -or $use64)) {
        $wait = 0
        if ($exe -and ((Split-Path $exe -Parent).TrimEnd("\") -ne "$game".TrimEnd("\"))) { $wait = 60; Write-Host "Waiting for the first TWAI log of the game (up to 60 s) ..." }
        $xd = "$((& $py @pyPre $xdirPy pick --game "$game" --exe "$exe" --since $t0 --wait $wait) | Select-Object -Last 1)".Trim()
    }
    if (-not $xd) { $xd = $game }
    if ($xd -ne $game) { $env:TWAI_GAME = $game; Write-Host "TWAI exchange folder: $xd" -ForegroundColor Cyan }
    $gen = Start-Process $py -ArgumentList ($pyPre + @("`"$code\twai_general2.py`"", "--dir", "`"$xd`"", "--level", $level, "--backend", $backend)) -WindowStyle Minimized -PassThru
    # Z13z7: at level easy Claude never reads a map image (the city recognition still runs, 0 tokens)
    $terArgs = $pyPre + @("`"$code\twai_terrain.py`"", "watch", "--dir", "`"$xd`"")
    if ($level -eq "easy") { $terArgs += "--no-claude" }
    $ter = Start-Process $py -ArgumentList $terArgs -WindowStyle Minimized -PassThru
    # FM1b: fatigue reader from game memory, elevated (UAC prompt). It ends by itself when the game ends. only with the game folder (XDIR1).
    # ATT2: its offsets are Rome II only: skipped while MEMREAD_ON is off in twai_game.py (the fatigue calculation is used).
    if ($memRead -and $xd -eq $game -and -not $use64) {   # DPL4: the memory readers run only with the main game exe
        try {
            Start-Process $py -Verb RunAs -WindowStyle Minimized -ErrorAction Stop -ArgumentList ($pyPre + @("`"$code\twai_fatmem.py`"", "--dir", "`"$game`""))
        } catch {
            Write-Host "Fatigue reader not started (no admin). TWAI uses the fatigue calculation." -ForegroundColor Yellow
        }
    }
    if ($mitAnzeige -eq "y" -or $mitAnzeige -eq "j") {
        $ovl = Start-Process $pyw -ArgumentList ($pyPre + @("`"$code\twai_overlay.py`"", "--dir", "`"$xd`"")) -PassThru
    }
    Write-Host "Commander and terrain map are running."
    Write-Host "$gameName is running. TWAI closes by itself when you quit the game: do NOT close this window by hand." -ForegroundColor Yellow
    if (Test-Path $ab) { $abShown = & $abMsg "$((& $py @pyPre $ab status --dir "$game") | Select-Object -Last 1)".Trim() }
    $gone = 5   # END1: seconds without the game before TWAI ends (owner 04.12.: 5 s)
    $weg = 0
    while ($weg -lt $gone) {
        Start-Sleep 1
        if (Get-Process -Name $procFound -ErrorAction SilentlyContinue) { $weg = 0 } else {   # ATT64: the process that was found
            # ATT64 fix 22.12.: the launcher of one build can start another build: follow the game that runs now
            $q = Get-Process -Name $procNames -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($q) {
                $procFound = "$($q.ProcessName)"; $weg = 0
                Write-Host "The game goes on as $procFound. TWAI stays on."
                continue
            }
            # no game log since the start: only a launcher ran so far, the game may still be loading
            $tl = Get-Item (Join-Path $xd "twai_log.txt") -ErrorAction SilentlyContinue
            $played = $tl -and ([DateTimeOffset]$tl.LastWriteTimeUtc).ToUnixTimeSeconds() -ge $t0
            $gone = if ($played -or $procNames.Count -lt 2) { 5 } else { 60 }
            $weg += 1
            # END1: countdown after the game is gone (a restart within $gone s keeps TWAI running)
            if ($weg -lt $gone) { Write-Host "$gameName ended. TWAI closes in $($gone - $weg) s ..." }
        }
    }
} else {
    Write-Host "$gameName not found. Enter ends everything." -ForegroundColor Red
    Read-Host | Out-Null
}
foreach ($proc in $gen, $ter, $ovl) { if ($proc -and -not $proc.HasExited) { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue } }
Get-CimInstance Win32_Process -Filter "Name like 'claude%'" -ErrorAction SilentlyContinue |
    Where-Object { $gen -and $_.ParentProcessId -eq $gen.Id } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
# REP1 (owner 05.12.): the closing error report only in the owner's working copy (twai_dev\docs is never released)
$devCopy = Test-Path (Join-Path $twaiRoot "twai_dev\docs\STAND.md")
$bericht = Join-Path $xd "twai_error_report.txt"
if ($devCopy) {
    & $py @pyPre "$code\twai_diag.py" report --dir "$xd" | Out-Null
    if (Test-Path $bericht) { Start-Process notepad $bericht }
}
# copy of the session into the twai folder (after the error report so that it is included)
$kopiert = 0
foreach ($f in "twai_log.txt", "twai_errors.txt", "twai_general_log.txt", "twai_terrain_log.txt", "twai_overlay_log.txt", "twai_error_report.txt", "twai_plans_log.txt", "twai_probe_log.txt", "twai_naval_log.txt", "twai_prebattle.txt", "twai_state.txt", "twai_orders.txt", "twai_fight.txt", "twai_stadt_ziele.txt", "twai_record_log.txt", "twai_trace_log.txt", "twai_heights_log.txt") {
    $src = Join-Path $xd $f
    if (Test-Path $src) {
        New-Item -ItemType Directory -Force $sitzung | Out-Null
        Copy-Item $src $sitzung -Force
        $kopiert++
    }
}
if ($devCopy) { Write-Host "Finished. Error report: $bericht" } else { Write-Host "Finished." }
Write-Host "Session copy ($kopiert files): $sitzung"
# END1: the window closes by itself after a countdown; a key keeps it open
$keep = $false
for ($i = 5; $i -gt 0 -and -not $keep; $i--) {
    Write-Host -NoNewline "`rThis window closes in $i s (press a key to keep it open) ...   "
    Start-Sleep 1
    try { if ([Console]::KeyAvailable) { [void][Console]::ReadKey($true); $keep = $true } } catch { }
}
Write-Host ""
if ($keep) { Read-Host "Press Enter to close" | Out-Null }
exit 0
