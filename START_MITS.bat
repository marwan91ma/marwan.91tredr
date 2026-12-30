@echo off
setlocal
cd /d "%~dp0"
for %%V in (3.12 3.11 3.10 3.13) do (
  py -%%V -c "import sys" >nul 2>nul
  if not errorlevel 1 (
    echo Using Python %%V
    py -%%V bootstrap.py
    goto finished
  )
)
where python >nul 2>nul
if not errorlevel 1 (
  echo Using default Python
  python bootstrap.py
  goto finished
)
echo Python 3 was not found. Install Python 3.10+ 64-bit and try again.
:finished
if errorlevel 1 (
  echo.
  echo MITS could not start. Review the error above.
  pause
)
endlocal
