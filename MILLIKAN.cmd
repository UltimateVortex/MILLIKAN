@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\pythonw.exe" (
  echo No se encontro el entorno portable. Extraiga el ZIP completo.
  pause
  exit /b 1
)
start "" "%~dp0runtime\pythonw.exe" -B "%~dp0inicio.py"
