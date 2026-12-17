@echo off
echo Stopping AI YouTube Studio local server...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8765" ^| findstr "LISTENING"') do (
    echo Terminating PID %%a ...
    taskkill /F /PID %%a >nul 2>nul
)
echo Done.
