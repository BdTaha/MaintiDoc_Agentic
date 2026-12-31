$ErrorActionPreference = 'Stop'
$pythonExe = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw 'Run .\setup.ps1 first.'
}
& $pythonExe (Join-Path $PSScriptRoot 'messaging.py') serve @args
exit $LASTEXITCODE
