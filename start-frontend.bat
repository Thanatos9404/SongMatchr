@echo off
echo Starting SongMatchr Frontend...
echo.

cd frontend

REM Check if node_modules exists
if not exist "node_modules\" (
    echo Installing dependencies...
    npm install
    echo.
)

REM Check if .env exists
if not exist ".env" (
    echo Creating .env file...
    echo VITE_API_URL=http://localhost:8000 > .env
)

echo.
echo Starting Vite dev server on http://localhost:5173
echo.
echo Press Ctrl+C to stop
echo.

npm run dev
