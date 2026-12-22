@echo off
setlocal
cd /d "%~dp0"
python run.py --stop
if errorlevel 1 pause
