param([int]$Port = 8000, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$python = Join-Path (Get-Location) '.venv-win/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Run powershell -File scripts/setup.ps1 first.' }
& $python -m scripts.preflight
if ($LASTEXITCODE -ne 0) { throw 'Startup check failed. See the message above and README.md.' }
if ($CheckOnly) { exit 0 }
Write-Host "Open http://127.0.0.1:$Port . Press Ctrl+C to stop."
& $python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
exit $LASTEXITCODE
