@echo off
setlocal
cd /d "%~dp0"
py -m pytest backend\tests -q
pause
endlocal
