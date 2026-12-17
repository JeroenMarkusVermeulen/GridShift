@echo off
cd /d "%~dp0"
python start_unreal.py --editor
if errorlevel 1 pause
