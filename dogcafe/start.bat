@echo off
cd /d "%~dp0"
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
  python app.py
  pause
  exit /b
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
  py -3 app.py
  pause
  exit /b
)
echo Python 3.11 or newer is required. Install Python and reopen this file.
pause
