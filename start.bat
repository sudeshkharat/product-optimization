@echo off
rem Double-click this file to start the backend and the frontend.
rem Each one opens in its own PowerShell window.

title Product Optimization - Start

if not exist "%~dp0backend\venv\Scripts\python.exe" goto no_venv
if not exist "%~dp0backend\.env" goto no_env
if not exist "%~dp0frontend\node_modules" goto no_modules

echo Starting backend on http://127.0.0.1:8000 ...
start "Backend" /D "%~dp0backend" powershell -NoExit -Command ".\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

echo Starting frontend on http://localhost:5173 ...
start "Frontend" /D "%~dp0frontend" powershell -NoExit -Command "npm.cmd run dev"

rem Wait a little, then open the website
timeout /t 8 /nobreak >nul
start "" http://localhost:5173
exit /b 0

:no_venv
echo Python venv not found in backend\venv
echo Open PowerShell in the backend folder and run:
echo   python -m venv venv
echo   .\venv\Scripts\python.exe -m pip install -r requirements.txt
pause
exit /b 1

:no_env
echo backend\.env not found.
echo Copy backend\.env.example to backend\.env and add your API keys.
pause
exit /b 1

:no_modules
echo Frontend packages not found.
echo Open PowerShell in the frontend folder and run:
echo   npm.cmd install
pause
exit /b 1
