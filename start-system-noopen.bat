@echo off
REM Start backend and frontend without opening browser or new windows.
SETLOCAL ENABLEDELAYEDEXPANSION

SET ROOT=%~dp0
SET BACKEND=%ROOT%backend
SET FRONTEND=%ROOT%frontend

echo Starting Loan System (no open)...

where python >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
  echo Python not found on PATH. Please install Python 3 and try again.
  pause
  exit /b 1
)

IF NOT EXIST "%BACKEND%\.venv\Scripts\python.exe" (
  echo Creating Python virtualenv...
  python -m venv "%BACKEND%\.venv"
)

echo Installing backend Python requirements (quiet)...
"%BACKEND%\.venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
"%BACKEND%\.venv\Scripts\python.exe" -m pip install -r "%BACKEND%\requirements.txt" >nul 2>&1

echo Running Django migrations...
"%BACKEND%\.venv\Scripts\python.exe" "%BACKEND%\manage.py" migrate >nul 2>&1

echo Ensuring admin user exists (admin/adminpass)...
"%BACKEND%\.venv\Scripts\python.exe" "%BACKEND%\create_admin.py" >nul 2>&1

where npm >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
  echo npm not found on PATH. Frontend will not be started automatically.
) ELSE (
  IF NOT EXIST "%FRONTEND%\node_modules" (
    echo Installing frontend npm packages (quiet)...
    pushd "%FRONTEND%"
    npm install --no-audit --no-fund >nul 2>&1
    popd
  )
)

echo Launching backend (background, logs -> backend\backend.log)...
mkdir "%BACKEND%\logs" 2>nul
start "Backend" /B cmd /c "cd /d %BACKEND% && .venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000 > logs\backend.log 2>&1"

where npm >nul 2>&1
IF %ERRORLEVEL% EQU 0 (
  echo Launching frontend (background, logs -> frontend\frontend.log)...
  mkdir "%FRONTEND%\logs" 2>nul
  start "Frontend" /B cmd /c "cd /d %FRONTEND% && npm start > logs\frontend.log 2>&1"
) ELSE (
  echo Frontend not started. Run frontend manually in %FRONTEND%\ when npm is available.
)

echo Servers started in background. Check logs:
echo Backend log: %BACKEND%logs\backend.log
echo Frontend log: %FRONTEND%logs\frontend.log

ENDLOCAL
