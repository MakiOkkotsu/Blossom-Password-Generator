@echo off
setlocal
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo Project virtual environment not found. Create it and install requirements first.
    pause
    exit /b 1
)

if not exist "assets\blossom.ico" (
    echo Blossom icon not found at assets\blossom.ico.
    pause
    exit /b 1
)

if not exist "assets\blossom.manifest" (
    echo Windows DPI-awareness manifest not found at assets\blossom.manifest.
    pause
    exit /b 1
)

"venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name Blossom --icon "assets\blossom.ico" --manifest "assets\blossom.manifest" --add-data "assets\blossom.ico;assets" "blossom.py"
if errorlevel 1 (
    echo Application build failed.
    pause
    exit /b 1
)

echo.
echo Standalone app created at: dist\Blossom.exe
echo This executable is unsigned; Windows may show a SmartScreen warning.
pause
endlocal
