@echo off
setlocal
cd /d "%~dp0"

python -m PyInstaller --noconfirm --clean VisionDesktop.spec
if errorlevel 1 (
    echo.
    echo Desktop build failed. Review the error above.
    pause
    exit /b 1
)

echo.
echo Desktop app created at: "%~dp0dist\VisionDesktop\VisionDesktop.exe"
pause
