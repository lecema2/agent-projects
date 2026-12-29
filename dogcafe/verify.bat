@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
python -m unittest -q && python quality.py
if errorlevel 1 (
 echo CHECK FAILED
 pause
 exit /b 1
)
echo ALL CHECKS PASSED
pause

