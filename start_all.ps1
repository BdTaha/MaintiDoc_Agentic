# Starts everything in order: Docker, database, AI model, then the Telegram bot with avatar calls.
# -CallsOnly opens the call page on this computer instead. It is also used when Telegram cannot be reached.
param([switch]$CallsOnly)

$ErrorActionPreference = 'Continue'
Set-Location -LiteralPath $PSScriptRoot
$Host.UI.RawUI.WindowTitle = 'MaintiDoc'

function Show-Step($text) { Write-Host "`n$text" -ForegroundColor Cyan }
function Stop-WithMessage($text) { Write-Host "`n$text" -ForegroundColor Red; exit 1 }
function Test-Docker { cmd /c 'docker info >nul 2>&1'; $LASTEXITCODE -eq 0 }
function Test-Port($port) { [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) }
function Get-Json($url) { try { Invoke-RestMethod $url -TimeoutSec 4 } catch { $null } }
function Wait-Until($seconds, [scriptblock]$ready) {
    $end = (Get-Date).AddSeconds($seconds)
    while (-not (& $ready)) {
        if ((Get-Date) -gt $end) { return $false }
        Write-Host '.' -NoNewline
        Start-Sleep 2
    }
    return $true
}

if ((Test-Port 8503) -or (Test-Port 8504)) {
    Stop-WithMessage 'MaintiDoc is already running. Use its window, or open "STOP MaintiDoc" first.'
}

Show-Step '1/4  Docker'
if (-not (Test-Docker)) {
    $desktop = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (-not (Test-Path -LiteralPath $desktop)) { Stop-WithMessage 'Docker Desktop is not installed.' }
    Start-Process -FilePath $desktop
    if (-not (Wait-Until 180 { Test-Docker })) { Stop-WithMessage 'Docker did not start. Open Docker Desktop, wait until it is running, then try again.' }
}
Write-Host 'OK'

Show-Step '2/4  Database'
cmd /c 'docker compose up -d --wait 2>&1' | Out-Null
if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'The database did not start. To see why, run: docker compose up' }
Write-Host 'OK'

Show-Step '3/4  AI model'
if (-not (Test-Port 11435)) {
    $script = Join-Path $PSScriptRoot 'run_ollama.ps1'
    Start-Process powershell -WindowStyle Minimized -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
}
if (-not (Wait-Until 60 { Get-Json 'http://127.0.0.1:11435/api/version' })) { Stop-WithMessage 'The AI model server did not start. Look at its minimized window.' }
$models = (Get-Json 'http://127.0.0.1:11435/api/tags').models.name
foreach ($name in 'qwen3.5:4b-q4_K_M', 'maintidoc-health:latest') {
    if ($models -notcontains $name) { Stop-WithMessage "The AI model $name is missing from this computer." }
}
Write-Host 'OK'

if (-not $CallsOnly) {
    try { Invoke-WebRequest 'https://api.telegram.org' -UseBasicParsing -TimeoutSec 10 | Out-Null }
    catch {
        if (-not $_.Exception.Response) {
            Write-Host "`nTelegram cannot be reached. Opening the call page on this computer instead." -ForegroundColor Yellow
            $CallsOnly = $true
        }
    }
}

if (-not $CallsOnly) {
    Show-Step '4/4  Telegram bot (1 to 2 minutes). Wait for "Calls are open".'
    & (Join-Path $PSScriptRoot 'run_telegram.ps1')
    exit $LASTEXITCODE
}

Show-Step '4/4  Call page (1 to 2 minutes). It opens by itself.'
$script = Join-Path $PSScriptRoot 'run_calls.ps1'
$service = Start-Process powershell -NoNewWindow -PassThru -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
$state = $null
$ended = Wait-Until 240 {
    $script:state = Get-Json 'http://127.0.0.1:8504/health'
    $service.HasExited -or $script:state.status -in 'ready', 'error'
}
if ($script:state.status -ne 'ready') { Stop-WithMessage "The call page did not start. $($script:state.error)" }
Write-Host "`nReady: http://127.0.0.1:8504" -ForegroundColor Green
Start-Process 'http://127.0.0.1:8504'
$service.WaitForExit()
