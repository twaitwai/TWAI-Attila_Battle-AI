@echo off
rem ATT7: memory probe for Total War: Attila. Reads the game memory only, changes nothing.
rem Steps: twai_dev\docs\MEMPROBE_ATTILA.md. Needs administrator rights (Windows asks once).
net session >nul 2>&1
if errorlevel 1 (
    echo Asking Windows for administrator rights ...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
cd /d "%~dp0"
set PY=python
where python >nul 2>&1
if errorlevel 1 set PY=py

:detect
rem ATTB: which build runs (main game, second build, third build), from the running process
set "BUILD="
for /f "usebackq delims=" %%b in (`%PY% twai_memprobe_attila.py which`) do set "BUILD=%%b"
set "BNAME=main build"
if "%BUILD%"=="att_b" set "BNAME=second build"
if "%BUILD%"=="att_c" set "BNAME=third build"
if "%BUILD%"=="none" set "BUILD="
if "%BUILD%"=="" set "BNAME=game not running, type r after the start"
if "%BUILD%"=="" set "BUILD=attila"

:menu
echo.
echo ===== TWAI memory probe for Attila (reads only) =====
echo  Running: %BNAME% (%BUILD%)
echo  Battle 1 (fatigue and formation), game PAUSED for each snapshot:
echo   1 = snapshot fresh     (right after the battle started)
echo   2 = snapshot run       (after ONE unit ran for 2 minutes)
echo   3 = snapshot rest      (after that unit stood still for 1 minute)
echo   4 = snapshot form_on   (a unit in shield wall or another formation)
echo   5 = snapshot form_off  (the same unit out of the formation again)
echo  Battle 2 (losses and morale):
echo   6 = snapshot calm      (paused, before the armies meet)
echo   7 = record 180 s       (game RUNNING, during the melee and the routs)
echo   8 = snapshot hit       (paused, after units lost men or routed)
echo  Battle 3 (deployables, traps and barricades placed in deployment):
echo   10 = dpl items         (find the placed items, no watch)
echo   11 = dpl watch         (find them, then watch 10 minutes; start the battle and let an enemy hit a trap)
echo  End:
echo   9 = make the zip for Claude (lands on the Desktop)
echo   r = check again which build runs
echo   0 = close
set "C="
set /p C=choice:
if "%C%"=="1" %PY% twai_memprobe_attila.py snap fresh --build %BUILD%
if "%C%"=="2" %PY% twai_memprobe_attila.py snap run --build %BUILD%
if "%C%"=="3" %PY% twai_memprobe_attila.py snap rest --build %BUILD%
if "%C%"=="4" %PY% twai_memprobe_attila.py snap form_on --build %BUILD%
if "%C%"=="5" %PY% twai_memprobe_attila.py snap form_off --build %BUILD%
if "%C%"=="6" %PY% twai_memprobe_attila.py snap calm --build %BUILD%
if "%C%"=="7" %PY% twai_memprobe_attila.py record 180 --build %BUILD%
if "%C%"=="8" %PY% twai_memprobe_attila.py snap hit --build %BUILD%
if "%C%"=="9" %PY% twai_memprobe_attila.py zip
if "%C%"=="10" call :dpl 0
if "%C%"=="11" call :dpl 600
if /i "%C%"=="r" goto detect
if "%C%"=="0" exit /b
goto menu

:dpl
set "PL="
set /p PL=what you placed, e.g. spiketrap=2,barricade=2 :
%PY% twai_dplmemprobe.py items --placed %PL% --watch-s %1 --interval 1 --game %BUILD%
exit /b
