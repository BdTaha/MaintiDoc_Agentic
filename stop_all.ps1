# Stops only MaintiDoc's own programs. The data stays. Docker Desktop is left open, since other projects may use it.
$ErrorActionPreference = 'Continue'
Set-Location -LiteralPath $PSScriptRoot

$own = [regex]::Escape($PSScriptRoot) + '\\(start_all\.ps1|run_\w+\.ps1|telegram_bot\.py|whatsapp_bot\.py|calls\.py|mcp_knowledge\.py)'
$found = Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and (
        ($_.Name -in 'python.exe', 'powershell.exe' -and $_.CommandLine -match $own) -or
        ($_.Name -eq 'cloudflared.exe' -and $_.CommandLine -match '--url http://127\.0\.0\.1:850[34]'))
}
# One by one, never with their children: Docker Desktop is a child of the window that opened it, and must close cleanly.
foreach ($id in @($found.ProcessId) | Where-Object { $_ }) { cmd /c "taskkill /PID $id /F >nul 2>&1" }
$server = Get-NetTCPConnection -LocalPort 11435 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($server -and (Get-Process -Id $server.OwningProcess).ProcessName -eq 'ollama') { cmd /c "taskkill /PID $($server.OwningProcess) /T /F >nul 2>&1" }
Write-Host 'Assistant and AI model stopped.'
if ($found | Where-Object { $_.CommandLine -match 'telegram_bot\.py' }) {
    & (Join-Path $PSScriptRoot 'run_telegram.ps1') hide-button  # the button would lead nowhere
}

cmd /c 'docker info >nul 2>&1'
if ($LASTEXITCODE -eq 0) {
    cmd /c 'docker compose stop 2>&1' | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host 'Database stopped. Your data is kept.' } else { Write-Host 'The database could not be stopped.' -ForegroundColor Red }
}
