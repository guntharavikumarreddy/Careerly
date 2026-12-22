@echo off
setlocal
cd /d "%~dp0"
title Careerly
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" run.py
) else (
  python run.py
)
if errorlevel 1 (
  echo.
  echo Careerly could not start. Check Python and the troubleshooting steps in README.md.
  pause
)
