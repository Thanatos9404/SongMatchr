@echo off
echo Training SongMatchr ML Model...
echo.

cd backend

REM Activate venv
call venv\Scripts\activate.bat

echo Step 1: Generating synthetic training data...
echo This will create 2000 examples (takes 1-2 minutes)
echo.
python -m app.ml.training.bootstrap_data

if errorlevel 1 (
    echo.
    echo ERROR: Failed to generate training data
    echo.
    echo Common issues:
    echo 1. Database not running - Start PostgreSQL service
    echo 2. Database not initialized - Run: python -c "from app.db.session import init_db; import asyncio; asyncio.run(init_db())"
    echo 3. Check backend\.env has correct DATABASE_URL
    echo.
    pause
    exit /b 1
)

echo.
echo Step 2: Training LightGBM model...
echo This will take 2-5 minutes
echo.
python -m app.ml.training.train_model

if errorlevel 1 (
    echo.
    echo ERROR: Failed to train model
    pause
    exit /b 1
)

echo.
echo ========================================
echo ML Model training completed successfully!
echo Model saved to: ml\models\ranker_v1.pkl
echo ========================================
echo.
echo You can now start the backend server.
echo.
pause
