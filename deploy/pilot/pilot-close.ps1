#Requires -RunAsAdministrator
# Closes the pilot's Tailscale Funnel (deploy\pilot\pilot-open.ps1): https on 443 off. The stack
# keeps running on 127.0.0.1:18480 only. Prints `tailscale funnel status`.
$ErrorActionPreference = 'Stop'
$Tailscale = (Get-Command tailscale -ErrorAction SilentlyContinue).Source
if (-not $Tailscale) { $Tailscale = "$env:ProgramFiles\Tailscale\tailscale.exe" }

& $Tailscale funnel --https=443 off
if ($LASTEXITCODE) { throw 'tailscale funnel --https=443 off failed' }
'closed'
& $Tailscale funnel status
