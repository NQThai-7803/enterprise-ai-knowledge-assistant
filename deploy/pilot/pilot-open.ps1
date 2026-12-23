#Requires -RunAsAdministrator
# Opens the pilot stack to the internet through Tailscale Funnel (DEC-050):
#   https://<this machine's tailnet name>/ -> http://127.0.0.1:18480, the pilot's nginx.
# The owner runs it before each session; deploy\pilot\pilot-close.ps1 closes it after.
# It refuses when the stack does not already answer the Funnel name (pilot.ps1 host + up), so a
# tester never meets nginx's 444 or the API's host check. Prints a warning with the opening
# time, then `tailscale funnel status`. Before opening it runs `pilot.ps1 warmup` (two answers,
# so the LLM and the chat worker's models are loaded) and stops if that fails.
# Saved with a UTF-8 BOM: Windows PowerShell 5.1 reads a file without one as ANSI, and the
# warning is Vietnamese.
$ErrorActionPreference = 'Stop'
$Port = 18480
$Tailscale = (Get-Command tailscale -ErrorAction SilentlyContinue).Source
if (-not $Tailscale) { $Tailscale = "$env:ProgramFiles\Tailscale\tailscale.exe" }

$state = & $Tailscale status --json | ConvertFrom-Json
if ($state.BackendState -ne 'Running') { throw "Tailscale is $($state.BackendState): log in first" }
$name = $state.Self.DNSName.TrimEnd('.')

function Get-ContainerEnv([string]$Container, [string]$Key) {
    $vars = docker inspect $Container --format '{{json .Config.Env}}' | ConvertFrom-Json
    if ($LASTEXITCODE) { throw "$Container is not running: deploy\pilot\pilot.ps1 up" }
    (@($vars) | Where-Object { $_ -like "$Key=*" } | Select-Object -First 1) -replace "^$Key=", ''
}
$names = -split (Get-ContainerEnv 'eaka-pilot-frontend-1' 'FRONTEND_SERVER_NAMES')
$trusted = (Get-ContainerEnv 'eaka-pilot-api-1' 'TRUSTED_HOSTS') -split ','
if ($names -notcontains $name -or $trusted -notcontains $name) {
    throw "the stack does not answer $name yet: deploy\pilot\pilot.ps1 host -Name $name, then deploy\pilot\pilot.ps1 up (it recreates api and frontend: before 2026-12-17 only)"
}
$code = curl.exe -s -o NUL -w '%{http_code}' -H "Host: $name" "http://127.0.0.1:$Port/health/live"
if ($code -ne '200') { throw "nginx answered $code for Host $name (000 = 444, no answer)" }

# The first question after a cold start waits for the models: answer two before testers come.
& "$PSScriptRoot\pilot.ps1" warmup
& $Tailscale funnel --bg --yes $Port
if ($LASTEXITCODE) { throw 'tailscale funnel failed (Funnel and HTTPS must be enabled for this tailnet)' }
$opened = Get-Date -Format 'yyyy-MM-dd HH:mm'
Write-Warning "Funnel đang mở ra internet (mở lúc $opened): https://$name/ - đóng bằng deploy\pilot\pilot-close.ps1"
& $Tailscale funnel status
