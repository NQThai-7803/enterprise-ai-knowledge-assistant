#Requires -RunAsAdministrator
# Closes the pilot's Tailscale Funnel (deploy\pilot\pilot-open.ps1): https on 443 off. The stack
# keeps running on 127.0.0.1:18480 only. Prints `tailscale funnel status` and fails unless it is
# empty.
$ErrorActionPreference = 'Stop'
$Tailscale = (Get-Command tailscale -ErrorAction SilentlyContinue).Source
if (-not $Tailscale) { $Tailscale = "$env:ProgramFiles\Tailscale\tailscale.exe" }

& $Tailscale funnel --https=443 off
if ($LASTEXITCODE) { throw 'tailscale funnel --https=443 off failed' }
# Empty = nothing served or funnelled at all: `{}` (or `null` when no config was ever set).
$status = (& $Tailscale funnel status --json | Out-String) -replace '\s', ''
if ($LASTEXITCODE) { throw 'tailscale funnel status failed' }
& $Tailscale funnel status
if ($status -notin '', '{}', 'null') { throw 'tailscale funnel status is not empty: something is still served (above)' }
"closed $(Get-Date -Format 'yyyy-MM-dd HH:mm'): tailscale funnel status is empty"
