@echo off
rem Full-corpus demo for Windows. Double-click for the Chinese UI; start-demo-en.cmd opens the English UI.
setlocal
cd /d "%~dp0.."
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
set "UI_LANG=zh"
if /i "%~1"=="en" set "UI_LANG=en"
set "PAPERS=data\processed\demo_corpus\papers.jsonl"
if not exist "%PAPERS%" (
  echo Missing %PAPERS%. See README section 4 to download the full corpus.
  pause
  exit /b 1
)
rem Open the browser once the index is built and the server answers.
start "" powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 180; $i++) { try { Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8765/api/health | Out-Null; Start-Process 'http://127.0.0.1:8765/?lang=%UI_LANG%'; break } catch { Start-Sleep 1 } }"
"%PY%" app\server.py --papers "%PAPERS%"
pause
