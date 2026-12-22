@echo off
setlocal
cd /d "%LOCALAPPDATA%\FreefallCLI" || exit /b 1
echo Demo local con captura de pantalla. No se ejecutan acciones.
"Scripts\freefall.exe" run --provider fake:demo --decider local --dry-run --no-tap --text hola
if /i not "%~1"=="test" pause
