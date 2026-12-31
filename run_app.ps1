$ErrorActionPreference = 'Stop'
$pythonExe = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw 'Run .\setup.ps1 first.'
}
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = 'false'
& $pythonExe -m streamlit run (Join-Path $PSScriptRoot 'app.py') --server.address 127.0.0.1 --server.port 8502 @args
exit $LASTEXITCODE
