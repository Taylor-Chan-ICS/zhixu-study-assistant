param(
    [ValidateRange(1024,65535)][int]$Port=8002,
    [ValidateRange(1024,65535)][int]$PgPort=55435,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$DemoProfile='ZhiXuShare20261120',
    [string]$PythonExe='',
    [switch]$CheckOnly
)
$ErrorActionPreference='Stop'
$shareRoot=[IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
Set-Location -LiteralPath $shareRoot
$legacyPgCtl = Join-Path $shareRoot '.runtime/review-20261118/postgres/pgsql/bin/pg_ctl.exe'
$repoPgCtl = Join-Path $shareRoot 'vendor/postgresql/pgsql/bin/pg_ctl.exe'
if (!(Test-Path -LiteralPath $legacyPgCtl -PathType Leaf) -and (Test-Path -LiteralPath $repoPgCtl -PathType Leaf)) {
    if (!$PSBoundParameters.ContainsKey('DemoProfile')) { $DemoProfile = 'ZhiXuGitDemo' }
    if (!$PSBoundParameters.ContainsKey('PgPort')) { $PgPort = 55436 }
}
if ([Environment]::Is64BitOperatingSystem -ne $true) { throw 'Windows x64 is required for the bundled runtime.' }
$venvPython=Join-Path $shareRoot '.venv-win/Scripts/python.exe'
if (!(Test-Path -LiteralPath $venvPython)) {
    if ($PythonExe) {
        & $PythonExe -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8"
        if ($LASTEXITCODE -ne 0) { throw 'Use Python 3.12 x64.' }
        & $PythonExe -m venv .venv-win
    } elseif (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8"
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 x64 from python.org, including the py launcher, then retry.' }
        & py -3.12 -m venv .venv-win
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8"
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 x64 from python.org, including the py launcher, then retry.' }
        & python -m venv .venv-win
    } else {
        throw 'Install Python 3.12 x64 from https://www.python.org/downloads/windows/ (include py launcher), then retry.'
    }
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the local Python environment.' }
}
New-Item -ItemType Directory -Force -Path (Join-Path $shareRoot '.runtime') | Out-Null
$lockPath=Join-Path $shareRoot 'requirements.windows.lock.txt'
$lockStream=[IO.File]::OpenRead($lockPath)
$lockAlgorithm=[Security.Cryptography.SHA256]::Create()
try { $lockHash=[BitConverter]::ToString($lockAlgorithm.ComputeHash($lockStream)).Replace('-','') }
finally { $lockStream.Dispose(); $lockAlgorithm.Dispose() }
$readyPath=Join-Path $shareRoot '.runtime/share-env-ready'
$ready=(Test-Path -LiteralPath $readyPath) -and ((Get-Content -LiteralPath $readyPath -Raw).Trim() -eq $lockHash)
if (!$ready) {
    $wheelhouse=Join-Path $shareRoot 'vendor/wheels-win-py312'
    if (Test-Path -LiteralPath $wheelhouse) {
        & $venvPython -m pip install --no-index --find-links $wheelhouse -r $lockPath --disable-pip-version-check
    } else {
        & $venvPython -m pip install -r $lockPath --disable-pip-version-check
    }
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed. Read the error above; the database was not changed.' }
    & $venvPython -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency check failed.' }
    [IO.File]::WriteAllText($readyPath,$lockHash,[Text.Encoding]::ASCII)
}
& $venvPython -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8; import fastapi,sqlalchemy,psycopg2,pypdf; from zoneinfo import ZoneInfo; ZoneInfo('Asia/Shanghai')"
if ($LASTEXITCODE -ne 0) { throw 'Local environment check failed. Run scripts/setup.ps1 or use a fresh copy of the project.' }
if (!$CheckOnly) {
    $busy=[Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object {$_.Port -eq $Port}
    if ($busy) { throw "Web port $Port is in use. Close the other instance or run scripts/start_share.ps1 -Port 8005. No existing process was stopped." }
}
Write-Host "Share version: frontend + backend + attachments; local profile $DemoProfile, PostgreSQL $PgPort."
& (Join-Path $PSScriptRoot 'run_local_demo.ps1') -Port $Port -PgPort $PgPort -DemoProfile $DemoProfile -CheckOnly:$CheckOnly
if ($LASTEXITCODE -ne 0) { throw 'The application stopped. Read the startup message above.' }
