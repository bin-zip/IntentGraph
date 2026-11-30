@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\runtimes\cpython-3.11.15-windows-x86_64-none\python.exe" (
  ".venv\runtimes\cpython-3.11.15-windows-x86_64-none\python.exe" app\server.py --demo
) else (
  python app\server.py --demo
)
pause
