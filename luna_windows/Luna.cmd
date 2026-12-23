@echo off
setlocal
cd /d "%LOCALAPPDATA%\FreefallCLI" || exit /b 1
start "" "Scripts\pythonw.exe" -I "luna.py"
