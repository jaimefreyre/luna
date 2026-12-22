@echo off
setlocal
"%LOCALAPPDATA%\FreefallCLI\Scripts\python.exe" -I "%LOCALAPPDATA%\FreefallCLI\live.py" "%~1"
if /i not "%~1"=="test" pause
