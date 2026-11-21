param(
    [ValidateRange(1024, 65535)][int]$Port = 8002,
    [ValidateRange(1024, 65535)][int]$PgPort = 55433,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,63}$')][string]$DemoProfile = 'ZhiXuDemo',
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
Set-Location -LiteralPath $projectRoot
$pythonExe = Join-Path $projectRoot '.venv-win/Scripts/python.exe'
$bundledPg = Join-Path $projectRoot '.runtime/review-20261118/postgres/pgsql'
if (!(Test-Path -LiteralPath (Join-Path $bundledPg 'bin/pg_ctl.exe') -PathType Leaf)) {
    $bundledPg = Join-Path $projectRoot 'vendor/postgresql/pgsql'
}
$demoRoot = Join-Path $env:LOCALAPPDATA $DemoProfile
$pgLink = Join-Path $demoRoot 'pgsql'
$pgData = Join-Path $demoRoot 'postgres-data'
$pgLog = Join-Path $demoRoot 'postgres.log'
$pgUser = 'zhixu_demo'
$dbName = 'study_assistant_demo'

if (!(Test-Path -LiteralPath $pythonExe)) {
    throw 'Python environment missing. Run powershell -File scripts/setup.ps1, then retry.'
}
if (!(Test-Path -LiteralPath (Join-Path $bundledPg 'bin/pg_ctl.exe') -PathType Leaf)) {
    throw 'Bundled PostgreSQL is missing from vendor/postgresql/pgsql and the legacy .runtime directory. Restore it from the repository or follow README.md to use your own PostgreSQL.'
}

# PostgreSQL's Windows tools work reliably through this ASCII-only junction.
New-Item -ItemType Directory -Force -Path $demoRoot | Out-Null
if (!(Test-Path -LiteralPath $pgLink)) {
    New-Item -ItemType Junction -Path $pgLink -Target $bundledPg | Out-Null
} else {
    $linkItem = Get-Item -LiteralPath $pgLink -Force
    if ($linkItem.LinkType -ne 'Junction' -or [IO.Path]::GetFullPath($linkItem.Target[0]) -ne $bundledPg) {
        throw "The demo PostgreSQL junction at $pgLink belongs to another installation. Use a different -DemoProfile and -PgPort for this copy."
    }
}
$pgBin = Join-Path $pgLink 'bin'

if (!(Test-Path -LiteralPath (Join-Path $pgData 'PG_VERSION'))) {
    if ((Test-Path -LiteralPath $pgData) -and (Get-ChildItem -LiteralPath $pgData -Force | Select-Object -First 1)) {
        throw 'The demo data directory is not empty and has no PG_VERSION; refusing to initialize over its contents.'
    }
    & (Join-Path $pgBin 'initdb.exe') -D $pgData -U $pgUser --auth=trust --encoding=UTF8 --locale=C
    if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the independent demo PostgreSQL cluster.' }
}

& (Join-Path $pgBin 'pg_ctl.exe') -D $pgData status *> $null
if ($LASTEXITCODE -ne 0) {
    & (Join-Path $pgBin 'pg_ctl.exe') -D $pgData -l $pgLog -o "-h 127.0.0.1 -p $pgPort" -w start
    if ($LASTEXITCODE -ne 0) {
        throw "Could not start the demo PostgreSQL cluster on port $pgPort. See $pgLog. Other database services were not stopped."
    }
}

# Verify the connected cluster before any creation or migration.
$actualData = & (Join-Path $pgBin 'psql.exe') -X -h 127.0.0.1 -p $pgPort -U $pgUser -d postgres -Atqc 'SHOW data_directory'
if ($LASTEXITCODE -ne 0 -or [IO.Path]::GetFullPath([string]$actualData) -ne [IO.Path]::GetFullPath($pgData)) {
    throw "Port $PgPort does not point to this independent demo cluster. No application database was changed."
}

$existingDb = & (Join-Path $pgBin 'psql.exe') -X -h 127.0.0.1 -p $pgPort -U $pgUser -d postgres -Atqc "SELECT 1 FROM pg_database WHERE datname = '$dbName'"
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the independent demo database.' }
if ($existingDb -ne '1') {
    & (Join-Path $pgBin 'createdb.exe') -h 127.0.0.1 -p $pgPort -U $pgUser -T template0 -E UTF8 $dbName
    if ($LASTEXITCODE -ne 0) { throw 'Could not create study_assistant_demo.' }
}

# These variables affect this process and its children only. The real .env is never edited.
$oldDbUrl = $env:DATABASE_URL
$oldWorker = $env:STUDY_WORKER
$oldEncoding = $env:PYTHONIOENCODING
try {
    $env:DATABASE_URL = "postgresql+psycopg2://${pgUser}@127.0.0.1:${pgPort}/${dbName}"
    $env:STUDY_WORKER = 'true'
    $env:PYTHONIOENCODING = 'utf-8'
    # Only this launcher-owned demo database is migrated. Never the .env database.
    & $pythonExe -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Independent demo database migration failed.' }
    # seed() is idempotent. Redirect its exported sample files away from project data/.
    $seedRoot = Join-Path $projectRoot '.runtime/local-demo-seed'
    $env:ZHIXU_DEMO_SEED_ROOT = $seedRoot
    & $pythonExe -c "import os; from pathlib import Path; import scripts.seed as s; s.ROOT=Path(os.environ['ZHIXU_DEMO_SEED_ROOT']); (s.ROOT/'data').mkdir(parents=True,exist_ok=True); s.seed()"
    if ($LASTEXITCODE -ne 0) { throw 'Independent demo initialization failed.' }
    Remove-Item Env:ZHIXU_DEMO_SEED_ROOT -ErrorAction SilentlyContinue
    & $pythonExe -m scripts.preflight
    if ($LASTEXITCODE -ne 0) { throw 'Independent demo startup verification failed.' }
    Write-Host "Demo database: $dbName at 127.0.0.1:$pgPort; original .env preserved."
    if (!$CheckOnly) {
        Write-Host "Open http://127.0.0.1:$Port and log in as public. See the classmate guide for account access."
        Write-Host 'AI mode and model come from your current local configuration. Use the in-app connection check.'
        Write-Host 'Press Ctrl+C to stop the website. The dedicated local demo database stays running.'
        & $pythonExe -m uvicorn app.main:app --host 127.0.0.1 --port $Port
        if ($LASTEXITCODE -ne 0) { throw 'Website stopped with an error. Check whether the selected web port is already in use.' }
    }
} finally {
    $env:DATABASE_URL = $oldDbUrl
    $env:STUDY_WORKER = $oldWorker
    $env:PYTHONIOENCODING = $oldEncoding
    Remove-Item Env:ZHIXU_DEMO_SEED_ROOT -ErrorAction SilentlyContinue
}
