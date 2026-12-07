param([switch]$SkipDemo)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11+ is required to create the environment.' }
}
$inkspacePython = Join-Path (Get-Location) '.venv\Scripts\python.exe'
& $inkspacePython -m pip install -r requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& $inkspacePython scripts/init_env.py
if ($LASTEXITCODE -ne 0) { throw 'Local environment configuration failed.' }
& $inkspacePython manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
if (-not $SkipDemo) {
    & $inkspacePython manage.py seed_demo
    if ($LASTEXITCODE -ne 0) { throw 'Demo generation failed.' }
}
& $inkspacePython manage.py collectstatic --noinput
if ($LASTEXITCODE -ne 0) { throw 'Static asset collection failed.' }
& $inkspacePython manage.py check
if ($LASTEXITCODE -ne 0) { throw 'Django checks failed.' }
Write-Host 'InkSpace is ready. Run .\scripts\run.ps1, then open http://127.0.0.1:8000/.'
