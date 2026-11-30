@echo off
title SLEEVE AI
cd /d "%~dp0"

rem Portable copy: bundled Python in runtime\python. Developer copy: backend\.venv.
set "PY=runtime\python\python.exe"
if not exist "%PY%" set "PY=backend\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo.
  echo  Could not find the bundled Python runtime.
  echo  Make sure you EXTRACTED the whole zip first ^(right-click the zip ^> Extract All^),
  echo  then double-click "Start SLEEVE AI.bat" inside the extracted folder.
  echo.
  pause
  exit /b 1
)

"%PY%" launcher.py
if errorlevel 1 (
  echo.
  echo  SLEEVE AI stopped with an error. See the messages above.
  pause
)
