# Pilot stack helper (DEC-048): the demo stack of deploy\demo under the project eaka-pilot, with
# corpus v3 and the 10 pilot accounts p01..p10.pilot@example.test instead of UAT corpus v2.
#   deploy\pilot\pilot.ps1 init -AccountsFile <path outside the repository>
#   deploy\pilot\pilot.ps1 up | seed | check [-Matrix <corpus v3 dev yaml>] [-Base <https url>] [-Quick | -Latency] | warmup | report -From -To | logs -LogDir <dir> | down
#   deploy\pilot\pilot.ps1 host -Name <Funnel name> | rotate -AccountsFile <path> | lock | unlock
# Run it from the pilot's own clone, after deploy\demo\demo.ps1 init and build there (DEMO.md).
# Passwords: user environment variables EAKA_PILOT_P01_PASSWORD .. EAKA_PILOT_P10_PASSWORD and
# EAKA_PILOT_ADMIN_PASSWORD (admin.uat on this stack), made by `init` when missing. They are never
# printed; `init` writes them, with the e-mails, to -AccountsFile for the owner; `rotate` replaces
# all 11. `up` sets them again and locks manager.uat and staff.uat, which the UAT seed of every
# `up` resets to the demo passwords. Nothing here publishes the stack beyond 127.0.0.1:
# deploy\pilot\pilot-open.ps1 does, through Tailscale Funnel (DEC-050).
# Logs: PILOT_LOG_DIR in the clone's .env, a directory outside the repository, gets the nginx
# and api logs of the pilot week (compose.pilot.yaml, added to every compose call here).
# check -Quick / -Latency without -Matrix read the question file from PILOT_MATRIX_FILE there.
# A check that fails while Funnel is open ends with a reminder to run pilot-close.ps1.
# Saved with a UTF-8 BOM: Windows PowerShell 5.1 reads a file without one as ANSI, and the
# reminder is Vietnamese.
param([Parameter(Mandatory)][ValidateSet('init', 'up', 'seed', 'check', 'warmup', 'report', 'logs', 'down', 'host', 'rotate', 'lock', 'unlock')]
    [string]$Action,
    [string]$AccountsFile, [string]$Matrix, [string]$Base, [string]$From, [string]$To, [string]$LogDir,
    [string]$Name, [switch]$Quick, [switch]$Latency)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $Root
$env:EAKA_DEMO_PROJECT = 'eaka-pilot'
$env:EAKA_DEMO_OVERLAY = "$Root\deploy\pilot\compose.pilot.yaml"  # the logs in PILOT_LOG_DIR
$Demo = "$Root\deploy\demo\demo.ps1"
$Emails = [ordered]@{}
foreach ($n in 1..10) { $Emails['P{0:D2}' -f $n] = 'p{0:D2}.pilot@example.test' -f $n }
$Emails['ADMIN'] = 'admin.uat@example.test'
$Keys = @($Emails.Keys)
$PassKeys = $Keys | ForEach-Object { @('-e', "PILOT_${_}_PASSWORD") }
$commit = git -C $Root rev-parse --short HEAD
if (-not $env:DEMO_BACKEND_IMAGE) { $env:DEMO_BACKEND_IMAGE = "eaka-backend:demo-$commit" }
if (-not $env:DEMO_FRONTEND_IMAGE) { $env:DEMO_FRONTEND_IMAGE = "eaka-frontend:demo-$commit" }
$files = @('-p', 'eaka-pilot', '--profile', 'frontend', '-f', 'compose.yaml',
    '-f', 'compose.uat-corpus-v2.yaml', '-f', "$Root\deploy\demo\compose.demo.yaml", '-f', $env:EAKA_DEMO_OVERLAY)
function Invoke-Docker { $ErrorActionPreference = 'Continue'; docker @args; if ($LASTEXITCODE) { throw "docker $($args[0]) failed" } }

function Get-DotEnv([string]$Key) {
    # The last KEY=value line of this clone's .env, read as UTF-8, without surrounding quotes.
    $line = Get-Content -Encoding UTF8 (Join-Path $Root '.env') | Where-Object { $_ -match "^$Key=" } | Select-Object -Last 1
    if ($line) { ($line -replace "^$Key=", '').Trim().Trim('"') }
}

function Test-FunnelOpen {
    # As pilot-close.ps1: an empty `tailscale funnel status` ('', '{}' or 'null') means closed.
    $ErrorActionPreference = 'Continue'
    $tailscale = (Get-Command tailscale -ErrorAction SilentlyContinue).Source
    if (-not $tailscale) { return $false }
    $status = (& $tailscale funnel status --json 2>$null | Out-String) -replace '\s', ''
    $status -notin '', '{}', 'null'
}

function Write-FunnelReminder {
    $bar = '#' * 72
    foreach ($line in $bar, '#', '#   CHECK LỖI TRONG KHI FUNNEL ĐANG MỞ RA INTERNET.',
        '#   Đóng ngay (PowerShell Administrator): deploy\pilot\pilot-close.ps1', '#', $bar) {
        Write-Host $line -ForegroundColor White -BackgroundColor DarkRed
    }
}

function Test-OutsideRepo([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    if ($full.StartsWith($Root + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "$full is inside the repository" }
    $full
}

function New-PilotPassword {
    # 30 characters: 18 random bytes as base64 (24), no padding, between a fixed prefix and suffix.
    $buffer = New-Object byte[] 18
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
    'Pilot' + [Convert]::ToBase64String($buffer).Replace('+', 'x').Replace('/', 'y') + '!'
}

function Write-AccountsFile([string]$Target, [hashtable]$Passwords) {
    $lines = @('# EAKA pilot accounts (DEC-048, DEC-050); keep this file private', '')
    foreach ($key in $Keys) { $lines += "$($Emails[$key])`t$($Passwords[$key])" }
    New-Item -ItemType Directory -Force (Split-Path $Target) | Out-Null
    [IO.File]::WriteAllLines($Target, $lines, (New-Object Text.UTF8Encoding $false))
}

function Invoke-AccountsScript([string]$Step, [string[]]$Pass) {
    # A one-off api container (the database settings of the api, never a new api container).
    Invoke-Docker compose @files run --rm --no-deps -T @Pass -v "${Root}\deploy\pilot:/app/deploy/pilot:ro" `
        api python deploy/pilot/pilot_accounts.py $Step
}

function Use-PilotPasswords {
    foreach ($key in $Keys) {
        $value = [Environment]::GetEnvironmentVariable("EAKA_PILOT_${key}_PASSWORD", 'User')
        if (-not $value) { throw "EAKA_PILOT_${key}_PASSWORD is not set: run deploy\pilot\pilot.ps1 init" }
        Set-Item "env:PILOT_${key}_PASSWORD" $value
    }
    $env:UAT_ADMIN_PASSWORD = $env:PILOT_ADMIN_PASSWORD  # admin.uat for the seed and the check
    foreach ($role in 'ADMIN', 'MANAGER', 'STAFF') {  # the check: these no longer log in
        $value = [Environment]::GetEnvironmentVariable("EAKA_DEMO_${role}_PASSWORD", 'User')
        if (-not $value) { throw "EAKA_DEMO_${role}_PASSWORD is not set: run deploy\demo\demo.ps1 init" }
        Set-Item "env:DEMO_${role}_PASSWORD" $value
    }
}

function Invoke-InStack([string[]]$Arguments, [string[]]$Mounts = @()) {
    Use-PilotPasswords
    $pass = @('-e', 'UAT_ADMIN_PASSWORD', '-e', 'DEMO_ADMIN_PASSWORD', '-e', 'DEMO_MANAGER_PASSWORD', '-e', 'DEMO_STAFF_PASSWORD') + $PassKeys
    Invoke-Docker run --rm --memory 512m --network 'container:eaka-pilot-api-1' -v "${Root}:/src:ro" @Mounts `
        -e PYTHONIOENCODING=utf-8 @pass --entrypoint python $env:DEMO_BACKEND_IMAGE @Arguments
}

switch ($Action) {
    'init' {
        if (-not $AccountsFile) { throw '-AccountsFile is required (a path outside the repository)' }
        $target = Test-OutsideRepo $AccountsFile
        $passwords = @{}
        foreach ($key in $Keys) {
            $name = "EAKA_PILOT_${key}_PASSWORD"
            $value = [Environment]::GetEnvironmentVariable($name, 'User')
            if (-not $value) {
                $value = New-PilotPassword
                [Environment]::SetEnvironmentVariable($name, $value, 'User')
            }
            $passwords[$key] = $value
        }
        Write-AccountsFile $target $passwords
        "11 passwords (10 pilot, admin.uat) in the user environment; e-mails and passwords written to $target (not printed)"
    }
    'rotate' {
        # New passwords for the 11 accounts on the running stack: the database first, then the user
        # environment and the file, so a failure leaves the old passwords working everywhere.
        if (-not $AccountsFile) { throw '-AccountsFile is required (a path outside the repository)' }
        $target = Test-OutsideRepo $AccountsFile
        $passwords = @{}
        foreach ($key in $Keys) { $passwords[$key] = New-PilotPassword; Set-Item "env:PILOT_${key}_PASSWORD" $passwords[$key] }
        Invoke-AccountsScript 'apply' $PassKeys
        foreach ($key in $Keys) { [Environment]::SetEnvironmentVariable("EAKA_PILOT_${key}_PASSWORD", $passwords[$key], 'User') }
        Write-AccountsFile $target $passwords
        "11 new passwords set on the stack, in the user environment and in $target (not printed)"
    }
    'lock' { Invoke-AccountsScript 'lock' @() }  # after 2026-12-23
    'unlock' { Invoke-AccountsScript 'unlock' @() }  # T13, before the check: the 10 accounts active again
    'host' {
        # The Funnel name (pilot-open.ps1 prints it), for nginx's server_name and the API's
        # TRUSTED_HOSTS, in this clone's .env. A strict pattern: the value lands in nginx.conf.
        if ($Name -notmatch '^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$') {
            throw '-Name must be a host name such as eaka.<tailnet>.ts.net'
        }
        $envFile = Join-Path $Root '.env'
        # UTF8: Windows PowerShell 5.1 reads a file without a BOM as ANSI, and writing that back
        # garbles every Vietnamese value (CHAT_NO_ANSWER_MESSAGE, found on 2026-12-07).
        $lines = @(Get-Content -Encoding UTF8 $envFile | Where-Object { $_ -notmatch '^(FRONTEND_SERVER_NAMES|TRUSTED_HOSTS)=' })
        $lines += "FRONTEND_SERVER_NAMES=$Name", "TRUSTED_HOSTS=localhost,127.0.0.1,$Name"
        [IO.File]::WriteAllLines($envFile, $lines, (New-Object Text.UTF8Encoding $false))
        "$Name set in .env; apply it with deploy\pilot\pilot.ps1 up (it recreates api and frontend: never during 2026-12-17..23)"
    }
    'up' {
        & $Demo up
        # The UAT seed has just given admin.uat, manager.uat and staff.uat their demo passwords.
        Use-PilotPasswords
        Invoke-AccountsScript 'apply' $PassKeys
    }
    'down' { & $Demo down }  # no -v: the volumes stay
    'seed' { Invoke-InStack @('/src/scripts/eval/bootstrap_corpus_v3.py', '--pilot') }
    'warmup' { Invoke-InStack @('/src/deploy/pilot/check_pilot.py', '--warmup') }  # pilot-open.ps1 runs it
    'check' {
        $passed = $false
        try {
            $arguments = @('/src/deploy/pilot/check_pilot.py')
            $mounts = @()
            if ($Base) { $arguments += @('--base', $Base) }  # e.g. the Funnel URL, while it is open
            if (($Quick -or $Latency) -and -not $Matrix) {
                $Matrix = Get-DotEnv 'PILOT_MATRIX_FILE'
                if (-not $Matrix) { throw '-Quick and -Latency need -Matrix or PILOT_MATRIX_FILE in .env (the question file)' }
            }
            if ($Quick) { $arguments += '--quick' }  # 5 answers instead of 50: under 15 minutes through Funnel
            if ($Latency) { $arguments += '--latency' }  # only 10 questions through the stream, timed
            if ($Matrix) {
                # The private question file is mounted read-only on its own; only ids are printed.
                $mounts = @('-v', "$(Test-OutsideRepo $Matrix):/questions.yaml:ro")
                $arguments += @('--matrix', '/questions.yaml')
            }
            Invoke-InStack $arguments $mounts
            $passed = $true
        } finally {
            if (-not $passed -and (Test-FunnelOpen)) { Write-FunnelReminder }
        }
    }
    'report' {
        if (-not $From -or -not $To) { throw '-From and -To (YYYY-MM-DD) are required' }
        # A one-off container reads the database and the logs of PILOT_LOG_DIR (mounted on
        # /var/log/eaka by compose.pilot.yaml); the api container itself is never recreated.
        Invoke-Docker compose @files run --rm --no-deps -T -v "${Root}\scripts:/app/scripts:ro" api `
            python scripts/ops/pilot_report.py --from $From --to $To --log-dir /var/log/eaka
    }
    'logs' {
        # The evening export: the api log of the day, outside the repository.
        if (-not $LogDir) { throw '-LogDir is required (a directory outside the repository)' }
        $dir = Test-OutsideRepo $LogDir
        New-Item -ItemType Directory -Force $dir | Out-Null
        $file = Join-Path $dir ("eaka-pilot-api-{0:yyyy-MM-dd-HHmm}.log" -f (Get-Date))
        cmd /c "docker logs --timestamps eaka-pilot-api-1 > `"$file`" 2>&1"
        if ($LASTEXITCODE) { throw 'docker logs failed' }
        "api log written to $file"
    }
}
