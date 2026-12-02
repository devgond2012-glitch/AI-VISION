@echo off
title J.A.R.V.I.S. Launcher - Pulse of AI Edition
color 0B

echo.
echo  ==============================================================
echo   *  J.A.R.V.I.S. MULTIMODAL CORE (EPISODE 15 - PULSE OF AI)  *
echo   *  Just A Rather Very Intelligent System                    *
echo  ==============================================================
echo.
echo  Choose execution mode:
echo  [1] Launch Full Jarvis (agent.py - Real-Time Gemini Live + Cyberpunk HUD)
echo  [2] Launch Standard Jarvis CLI (jarvis.py - Voice/Terminal Assistant)
echo  [3] Launch Jarvis Futuristic HUD GUI (jarvis.py --gui)
echo  [4] Quick System Diagnostics Test
echo  [5] Exit
echo.

set /p choice="  Enter choice (1-5): "

if "%choice%"=="1" goto agent
if "%choice%"=="2" goto cli
if "%choice%"=="3" goto gui
if "%choice%"=="4" goto diag
if "%choice%"=="5" exit

:agent
echo.
echo  Starting Real-Time Gemini Live Neural Bridge & Cyberpunk HUD...
python agent.py
pause
goto end

:cli
echo.
echo  Starting J.A.R.V.I.S. in CLI mode...
python jarvis.py
pause
goto end

:gui
echo.
echo  Launching J.A.R.V.I.S. HUD Interface...
python jarvis.py --gui
pause
goto end

:diag
echo.
echo  Running Hardware & Telemetry Diagnostics...
python -c "import hardware_control as h, software_control as s; print(h.get_system_vitals()); print(h.get_battery_status()); print(s.purge_background_tasks())"
pause
goto end

:end
