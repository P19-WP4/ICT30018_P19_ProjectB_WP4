@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel% EQU 0 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating project virtual environment...
    %PYTHON% -m venv .venv
    if errorlevel 1 goto :error
)
echo Installing/checking dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error
echo.
echo Project running locally at http://127.0.0.1:5000/
echo Press Ctrl+C to stop. Do not run model experiments without checking API usage/costs.
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto :error
exit /b 0
:error
echo.
echo Startup encountered an error. Check Python 3.10+ and your internet connection.
pause
exit /b 1
