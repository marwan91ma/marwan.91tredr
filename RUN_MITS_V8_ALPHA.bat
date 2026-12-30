@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ==============================================
echo MITS V8 ALPHA - QUANTITATIVE AUTONOMOUS CORE
echo ==============================================
call START_MITS.bat
endlocal
