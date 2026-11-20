param([string]$PythonVersion = '3.12')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
if (!(Test-Path -LiteralPath '.venv-win/Scripts/python.exe')) {
    & py "-$PythonVersion" -m venv .venv-win
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 (including py launcher), then retry.' }
}
& '.venv-win/Scripts/python.exe' -m pip install -r requirements.windows.lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
Write-Host 'Environment ready. Configure DATABASE_URL locally, then follow README.md for database initialization.'
