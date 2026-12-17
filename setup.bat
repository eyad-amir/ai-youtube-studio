@echo off
setlocal
echo ============================================================
echo   AI YouTube Studio - Local Zero-Cost Windows Setup
echo ============================================================
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.11+ was not found in PATH. Install Python first.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating lightweight Python virtual environment...
    python -m venv .venv || exit /b 1
)

echo [2/4] Installing required Python dependencies...
.venv\Scripts\python.exe -m pip install --no-cache-dir -r backend\requirements.txt || exit /b 1

if not exist ".env" (
    echo [3/4] Creating .env from .env.example...
    copy /Y .env.example .env >nul
)

where npm >nul 2>nul
if not errorlevel 1 (
    echo [4/4] Building React TypeScript dashboard...
    pushd frontend
    call npm ci --no-audit --no-fund || (popd & exit /b 1)
    call npm run build || (popd & exit /b 1)
    popd
) else (
    if not exist frontend\dist\index.html exit /b 1
    echo [WARN] Node.js/npm not found; using prebuilt frontend/dist if present.
)

echo.
echo Setup complete! Run start.bat to launch AI YouTube Studio.
pause
