@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "%~dp0iphone.py" --show
if errorlevel 1 pause
