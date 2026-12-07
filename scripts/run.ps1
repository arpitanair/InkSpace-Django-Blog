$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$inkspacePython = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $inkspacePython)) { throw 'Run .\scripts\setup.ps1 first.' }
& $inkspacePython manage.py runserver 127.0.0.1:8000
