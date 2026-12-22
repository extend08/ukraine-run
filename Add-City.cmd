@echo off
rem Adds your city to the game or rebuilds it. See cities/README.md.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Setup.cmd first.
    if "%~1"=="" pause
    exit /b 1
)
".venv\Scripts\python.exe" -B -X utf8 tools\unreal\add_city.py %*
set "rc=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %rc%
