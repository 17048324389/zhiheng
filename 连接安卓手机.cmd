@echo off
cd /d "%~dp0"
set "ADB=%LOCALAPPDATA%\ExamLab\platform-tools\adb.exe"
"%ADB%" devices
"%ADB%" reverse tcp:8765 tcp:8765 && "%ADB%" install -r Zhiheng-debug.apk && "%ADB%" shell am start -n cn.examlab.app/.LoginActivity
pause
