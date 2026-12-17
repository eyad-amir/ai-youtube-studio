@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running setup.bat first...
    call setup.bat || exit /b 1
)

powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) { Write-Error 'Port 8765 already in use'; exit 1 }" || exit /b 1
echo Starting AI YouTube Studio on http://127.0.0.1:8765 ...
echo (Close with stop.bat or Ctrl+C in the server window)

start "AI YouTube Studio Backend" /D "%~dp0backend" "%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --no-access-log

powershell -NoProfile -Command "foreach ($i in 1..45) { try { if ((Invoke-RestMethod http://127.0.0.1:8765/api/system/health -TimeoutSec 2).status -eq 'ok') { exit 0 } } catch {}; Start-Sleep 1 }; Write-Error 'Startup failed'; exit 1" || exit /b 1
start "" "http://127.0.0.1:8765"
