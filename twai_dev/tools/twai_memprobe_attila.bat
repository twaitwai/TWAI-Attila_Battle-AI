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

:menu
echo.
echo ===== TWAI memory probe for Attila (reads only) =====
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
echo  End:
echo   9 = make the zip for Claude (lands on the Desktop)
echo   0 = close
set "C="
set /p C=choice:
if "%C%"=="1" %PY% twai_memprobe_attila.py snap fresh
if "%C%"=="2" %PY% twai_memprobe_attila.py snap run
if "%C%"=="3" %PY% twai_memprobe_attila.py snap rest
if "%C%"=="4" %PY% twai_memprobe_attila.py snap form_on
if "%C%"=="5" %PY% twai_memprobe_attila.py snap form_off
if "%C%"=="6" %PY% twai_memprobe_attila.py snap calm
if "%C%"=="7" %PY% twai_memprobe_attila.py record 180
if "%C%"=="8" %PY% twai_memprobe_attila.py snap hit
if "%C%"=="9" %PY% twai_memprobe_attila.py zip
if "%C%"=="0" exit /b
goto menu
