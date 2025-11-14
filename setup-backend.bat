@echo off
echo SongMatchr Backend Setup
echo ========================
echo.

cd backend

echo Step 1: Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment!
    pause
    exit /b 1
)
echo.

echo Step 2: Activating virtual environment...
call venv\Scripts\activate.bat
echo.

echo Step 3: Upgrading pip...
python -m pip install --upgrade pip setuptools wheel
echo.

echo Step 4: Installing dependencies (this may take 5-10 minutes)...
pip install -r requirements.txt --no-cache-dir

if errorlevel 1 (
    echo.
    echo ERROR: Failed to install dependencies!
    echo Trying again...
    pip install -r requirements.txt --no-cache-dir --prefer-binary
    
    if errorlevel 1 (
        echo.
        echo ERROR: Installation failed!
        pause
        exit /b 1
    )
)
echo.

echo Step 5: Creating .env file...
if exist ".env" (
    echo .env file already exists, skipping...
) else (
    copy ..\.env.example .env
    echo.
    echo IMPORTANT: Edit backend\.env and add your Spotify credentials:
    echo - SPOTIFY_CLIENT_ID
    echo - SPOTIFY_CLIENT_SECRET
    echo.
    echo Get them from: https://developer.spotify.com/dashboard
    echo.
)

echo.
echo Step 6: Initializing database...
echo Make sure PostgreSQL is running!
echo.

python -c "from app.db.session import init_db; import asyncio; asyncio.run(init_db())"

if errorlevel 1 (
    echo.
    echo ERROR: Database initialization failed!
    echo.
    echo Please check:
    echo 1. PostgreSQL is running: net start postgresql-x64-14
    echo 2. Database 'songmatchr' exists
    echo 3. backend\.env has correct DATABASE_URL
    echo.
    echo To create database, run:
    echo   psql -U postgres -f ..\setup_database.sql
    echo.
    pause
    exit /b 1
)

echo.
echo Creating necessary directories...
if not exist "uploads" mkdir uploads

echo.
echo ========================================
echo Backend setup completed successfully!
echo ========================================
echo.
echo Next steps:
echo 1. Edit backend\.env with your Spotify credentials
echo 2. Run: train-model.bat
echo 3. Run: start-backend.bat
echo.
pause
