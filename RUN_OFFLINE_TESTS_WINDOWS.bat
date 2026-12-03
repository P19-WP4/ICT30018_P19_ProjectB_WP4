@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run START_WINDOWS.bat to create and install the virtual environment first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m compileall -q wp4
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pytest -q wp4/tests/test_wp2_compat.py
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pytest -q tests/test_wp4.py tests/test_wp3.py tests/test_wp4_transport.py wp4/tests/test_wp2_compat.py
if errorlevel 1 goto :error
echo All selected offline tests passed.
pause
exit /b 0
:error
echo Some checks failed. See messages above and docs\handoff\LOCAL_VERIFICATION.md.
pause
exit /b 1
