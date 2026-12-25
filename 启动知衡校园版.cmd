@echo off
cd /d "%~dp0"
python "%~dp0server.py" --open
if errorlevel 1 pause
