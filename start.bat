@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running setup.bat first...
    call setup.bat
)

echo Starting AI YouTube Studio on http://127.0.0.1:8765 ...
echo (Close with stop.bat or Ctrl+C in the server window)

start "AI YouTube Studio Backend" /D "%~dp0backend" "%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765

timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:8765"
