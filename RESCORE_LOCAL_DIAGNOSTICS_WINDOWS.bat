@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
echo Recalculating local WP4 diagnostics from saved experiment logs.
echo This does not call a model or change historical run evidence.
for /d %%D in (experiments\*) do (
  if exist "%%D\experiment.json" (
    echo Processing %%D
    "%PYTHON%" -m wp4 analyse --experiment "%%D"
    if errorlevel 1 echo WARNING: Could not analyse %%D. If WP3 official scoring was used, rerun with original scorer.
  )
)
echo.
echo Done. Open /experiments and refresh your browser.
pause
