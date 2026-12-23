@echo off
cd /d "%LOCALAPPDATA%\FreefallCLI" || exit /b 1
"agy.exe" login
if errorlevel 1 pause
