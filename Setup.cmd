@echo off
rem Prepares the city, models and textures of a fresh checkout. See README.md.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating the Python environment...
    py -3.11 -m venv .venv 2>nul || python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo Python 3.11 was not found. Install it from https://www.python.org/downloads/
    if "%~1"=="" pause
    exit /b 1
)
".venv\Scripts\python.exe" -B -X utf8 tools\unreal\prepare.py %*
set "rc=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %rc%
