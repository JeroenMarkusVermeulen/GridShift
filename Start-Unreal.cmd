@echo off
cd /d "%~dp0"
python start_unreal.py %*
if errorlevel 1 (
    if "%~1"=="" pause
    exit /b 1
)
exit /b 0
