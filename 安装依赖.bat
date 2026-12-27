@echo off
cd /d "%~dp0"
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 (
    echo Python 3.10+ is required. Install it and add it to PATH.
    pause
    exit /b 1
)
python -m pip install -r requirements-dev.txt
if errorlevel 1 (
    echo Dependency installation failed. Check the pip output above.
    pause
    exit /b 1
)
pause
