@echo off
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "%~dp0bootstrap.ps1"
exit /b %errorlevel%
