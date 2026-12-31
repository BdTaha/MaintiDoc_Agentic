$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$pythonExe = $null

if (Get-Command py -ErrorAction SilentlyContinue) {
    try {
        & py -3.11 -c 'import sys; assert sys.version_info[:2] == (3,11)' 2>$null
        if ($LASTEXITCODE -eq 0) { $pythonExe = 'py' }
    } catch { }
}
if (-not $pythonExe) {
    $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
    if (Test-Path -LiteralPath $candidate) { $pythonExe = $candidate }
}
if (-not $pythonExe -and (Get-Command python -ErrorAction SilentlyContinue)) {
    try {
        & python -c 'import sys; assert sys.version_info[:2] == (3,11)' 2>$null
        if ($LASTEXITCODE -eq 0) { $pythonExe = 'python' }
    } catch { }
}
if (-not $pythonExe) {
    throw 'Python 3.11 is required. Install it, then run this setup script again.'
}

if (-not (Test-Path -LiteralPath (Join-Path $projectRoot '.venv\Scripts\python.exe'))) {
    if ($pythonExe -eq 'py') { & py -3.11 -m venv (Join-Path $projectRoot '.venv') }
    else { & $pythonExe -m venv (Join-Path $projectRoot '.venv') }
}
function New-PrivateSecret {
    $randomBytes = New-Object byte[] 32
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($randomBytes) } finally { $generator.Dispose() }
    return ([BitConverter]::ToString($randomBytes)).Replace('-', '').ToLowerInvariant()
}
function Ensure-PrivateEnvSetting {
    param([string]$Text, [string]$Name, [string]$Placeholder)
    $pattern = "(?m)^$([Regex]::Escape($Name))=(.*)$"
    $match = [Regex]::Match($Text, $pattern)
    if ($match.Success -and $match.Groups[1].Value.Trim() -ne $Placeholder -and
        $match.Groups[1].Value.Trim().Length -gt 0) { return $Text }
    $secret = New-PrivateSecret
    if ($match.Success) { return ([Regex]::new($pattern)).Replace($Text, "$Name=$secret", 1) }
    return $Text.TrimEnd() + "`r`n$Name=$secret`r`n"
}
$envPath = Join-Path $projectRoot '.env'
if (-not (Test-Path -LiteralPath $envPath)) {
    Copy-Item -LiteralPath (Join-Path $projectRoot '.env.example') -Destination $envPath
}
$envText = Get-Content -Raw -LiteralPath $envPath
$envText = Ensure-PrivateEnvSetting $envText 'MAINTIDOC_DB_PASSWORD' 'replace-with-a-private-random-password'
[IO.File]::WriteAllText($envPath, $envText, [Text.UTF8Encoding]::new($false))
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
& $venvPython -m pip install --disable-pip-version-check -r (Join-Path $projectRoot 'requirements-lock.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& $venvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Installed Python dependencies are inconsistent.' }
& $venvPython -c 'import psycopg; from psycopg import pq; print(f"Psycopg {psycopg.__version__}: {pq.__impl__} implementation, libpq {pq.version()}")'
if ($LASTEXITCODE -ne 0) { throw 'Psycopg could not load libpq. Check the pinned psycopg-binary installation.' }
& $venvPython -c 'import ollama; print("Ollama Python client ready.")'
if ($LASTEXITCODE -ne 0) { throw 'The pinned Ollama Python client could not be imported.' }
& $venvPython (Join-Path $projectRoot 'scripts\setup_retrieval.py')
if ($LASTEXITCODE -ne 0) { throw 'Search model setup failed.' }
& $venvPython (Join-Path $projectRoot 'scripts\setup_speech.py')
if ($LASTEXITCODE -ne 0) { throw 'Speech model setup failed.' }
Write-Host 'Setup complete. .env contains the private local database password; keep it private.'
