@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Run-Unreal.ps1" %*
set "rc=%ERRORLEVEL%"
if not "%rc%"=="0" if "%~1"=="" pause
exit /b %rc%
