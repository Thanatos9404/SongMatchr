@echo off
echo Starting SongMatchr Backend...
echo.

cd backend

REM Check if venv exists
if not exist "venv\" (
    echo ERROR: Virtual environment not found!
    echo Please run setup-backend.bat first
    echo.
    pause
    exit /b 1
)

REM Activate venv
call venv\Scripts\activate.bat

if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment!
    pause
    exit /b 1
)

REM Check if .env exists
if not exist ".env" (
    echo WARNING: .env file not found!
    echo Please create backend\.env with your Spotify credentials
    echo.
    pause
    exit /b 1
)

REM Initialize database tables if needed
python -c "from app.db.session import init_db; import asyncio; asyncio.run(init_db())" 2>nul

echo.
echo ============================================
echo Starting FastAPI server
echo ============================================
echo.
echo Backend API: http://localhost:8000
echo API Docs:    http://localhost:8000/docs
echo Health:      http://localhost:8000/health
echo.
echo Press Ctrl+C to stop
echo.

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
