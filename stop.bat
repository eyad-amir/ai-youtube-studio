@echo off
setlocal
cd /d "%~dp0"
.venv\Scripts\python.exe tools\stop_studio.py
exit /b %errorlevel%
