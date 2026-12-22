@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Install-NWN.ps1" %*
set "result=%ERRORLEVEL%"
if not "%result%"=="0" echo Installation failed. Please review the message above.
if "%~1"=="" pause
exit /b %result%
