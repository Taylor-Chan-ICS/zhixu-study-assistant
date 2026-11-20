param([Parameter(Mandatory = $true)][string]$DatabaseUrl)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$python = Join-Path (Get-Location) '.venv-win/Scripts/python.exe'
$env:TEST_DATABASE_URL = $DatabaseUrl
$env:DATABASE_URL = $DatabaseUrl
$env:AI_MODE = 'mock'
$env:DEEPSEEK_API_KEY = ''
$env:STUDY_WORKER = 'false'
& $python -c "from sqlalchemy.engine import make_url; import os; assert (make_url(os.environ['TEST_DATABASE_URL']).database or '').endswith('_test'), 'Use a dedicated database ending in _test'"
if ($LASTEXITCODE -ne 0) { throw 'Refusing to use a non-test database.' }
& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Test migrations failed.' }
& $python -c "from pathlib import Path; from scripts import seed; seed.ROOT=Path('.runtime/test-seed'); (seed.ROOT/'data').mkdir(parents=True,exist_ok=True); seed.seed()"
if ($LASTEXITCODE -ne 0) { throw 'Test demo initialization failed.' }
& $python -m pytest -q --junitxml=.runtime/test-results-windows.xml
exit $LASTEXITCODE
