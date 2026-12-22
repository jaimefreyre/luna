@echo off
choice /c TV /m "T Texto (Chat Completions) - V Video (Gradio)"
if errorlevel 3 exit /b 1
if errorlevel 2 (
 "%LOCALAPPDATA%\FreefallCLI\Scripts\pythonw.exe" -I "%LOCALAPPDATA%\FreefallCLI\luna.py" --gradio
) else (
 "%LOCALAPPDATA%\FreefallCLI\Scripts\pythonw.exe" -I "%LOCALAPPDATA%\FreefallCLI\luna.py" --texto
)
