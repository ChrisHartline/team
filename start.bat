@echo off
echo ============================================
echo    Starting Multi-Agent Development Team
echo ============================================
echo.

REM Start backend on port 8001 (8000 is used by Everwood)
echo Starting API server on port 8001...
start "Teams API Server" cmd /k "cd /d %~dp0 && python -m uvicorn api:app --reload --host 0.0.0.0 --port 8001"

REM Wait for backend to start
timeout /t 5 /nobreak > nul

REM Start frontend on port 5178
echo Starting frontend on port 5178...
cd frontend
start "Teams Frontend" cmd /k "npx vite --port 5178"

echo.
echo ============================================
echo    Servers starting...
echo    - API: http://localhost:8001
echo    - Frontend: http://localhost:5178
echo ============================================
echo.
echo Port Reference:
echo    - Everwood (Clara): 8000
echo    - Teams (Chloe):    8001
echo ============================================
