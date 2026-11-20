@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv || goto failed
)
if not exist ".runtime\python-ready" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
  if not exist ".runtime" mkdir ".runtime"
  type nul > ".runtime\python-ready"
)
if not exist ".runtime\pg-tools\package-lock.json" (
  call npm install --prefix .runtime\pg-tools --no-audit --no-fund embedded-postgres@18.7.0-beta.19 || goto failed
)
node start-local.mjs || goto failed
exit /b 0
:failed
pause
exit /b 1
