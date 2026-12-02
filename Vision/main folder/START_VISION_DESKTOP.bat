@echo off
setlocal
cd /d "%~dp0"

where pythonw >nul 2>nul
if errorlevel 1 (
    python desktop.py
) else (
    start "" pythonw desktop.py
)
