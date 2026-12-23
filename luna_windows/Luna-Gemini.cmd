@echo off
cd /d "%LOCALAPPDATA%\FreefallCLI\gemini-cli" || exit /b 1
"node_modules\node\bin\node.exe" "node_modules\@google\gemini-cli\bundle\gemini.js"
if errorlevel 1 pause
