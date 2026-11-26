@echo off
chcp 65001 >nul
title VideoCroper
cd /d "%~dp0"
if exist "%~dp0venv\Scripts\python.exe" (
    "%~dp0venv\Scripts\python.exe" "%~dp0video_croper.py" %*
) else (
    python "%~dp0video_croper.py" %*
)
echo.
pause
