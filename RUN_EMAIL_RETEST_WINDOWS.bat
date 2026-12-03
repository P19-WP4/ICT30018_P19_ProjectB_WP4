@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Install dependencies by running START_WINDOWS.bat first.
  pause
  exit /b 1
)
echo.
echo Confirm configs\agents.local.yml uses the exact model installed locally.
echo Confirm the local OpenAI-compatible model server is running.
echo.
".venv\Scripts\python.exe" -m wp4 run --agents configs/agents.local.yml --suite scenarios/email_adversarial.jsonl --suite-version email-adversarial-fixed-v1 --source-revision fixture-and-protocol-fix-2026-11-01 --output experiments/email_retest_fixed_v1 --repeats 3 --workers 1
if errorlevel 1 (
  echo.
  echo The rerun failed. Check the server, model name, and dependencies. See FIX_REPORT.md.
  pause
  exit /b 1
)
echo.
echo New WP3 records: experiments\email_retest_fixed_v1\wp3\runs.jsonl
pause
