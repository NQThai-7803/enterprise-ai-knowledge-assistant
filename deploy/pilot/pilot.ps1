# Pilot stack helper (DEC-048): the demo stack of deploy\demo under the project eaka-pilot, with
# corpus v3 and the 10 pilot accounts p01..p10.pilot@example.test instead of UAT corpus v2.
#   deploy\pilot\pilot.ps1 init -AccountsFile <path outside the repository>
#   deploy\pilot\pilot.ps1 up | seed | check [-Matrix <corpus v3 dev yaml>] | report -From -To | logs -LogDir <dir> | down
# Run it from the pilot's own clone, after deploy\demo\demo.ps1 init and build there (DEMO.md).
# Passwords: user environment variables EAKA_PILOT_P01_PASSWORD .. EAKA_PILOT_P10_PASSWORD, made by
# `init` when missing. They are never printed; `init` writes them, with the e-mails, to
# -AccountsFile for the owner. Nothing here publishes the stack beyond 127.0.0.1.
param([Parameter(Mandatory)][ValidateSet('init', 'up', 'seed', 'check', 'report', 'logs', 'down')]
    [string]$Action,
    [string]$AccountsFile, [string]$Matrix, [string]$From, [string]$To, [string]$LogDir)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $Root
$env:EAKA_DEMO_PROJECT = 'eaka-pilot'
$Demo = "$Root\deploy\demo\demo.ps1"
$Keys = 1..10 | ForEach-Object { 'P{0:D2}' -f $_ }
$commit = git -C $Root rev-parse --short HEAD
if (-not $env:DEMO_BACKEND_IMAGE) { $env:DEMO_BACKEND_IMAGE = "eaka-backend:demo-$commit" }
if (-not $env:DEMO_FRONTEND_IMAGE) { $env:DEMO_FRONTEND_IMAGE = "eaka-frontend:demo-$commit" }
$files = @('-p', 'eaka-pilot', '--profile', 'frontend', '-f', 'compose.yaml',
    '-f', 'compose.uat-corpus-v2.yaml', '-f', "$Root\deploy\demo\compose.demo.yaml")
function Invoke-Docker { $ErrorActionPreference = 'Continue'; docker @args; if ($LASTEXITCODE) { throw "docker $($args[0]) failed" } }

function Test-OutsideRepo([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    if ($full.StartsWith($Root + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "$full is inside the repository" }
    $full
}

function Use-PilotPasswords {
    foreach ($key in $Keys) {
        $value = [Environment]::GetEnvironmentVariable("EAKA_PILOT_${key}_PASSWORD", 'User')
        if (-not $value) { throw "EAKA_PILOT_${key}_PASSWORD is not set: run deploy\pilot\pilot.ps1 init" }
        Set-Item "env:PILOT_${key}_PASSWORD" $value
    }
    $env:UAT_ADMIN_PASSWORD = [Environment]::GetEnvironmentVariable('EAKA_DEMO_ADMIN_PASSWORD', 'User')
    if (-not $env:UAT_ADMIN_PASSWORD) { throw 'EAKA_DEMO_ADMIN_PASSWORD is not set: run deploy\demo\demo.ps1 init' }
}

function Invoke-InStack([string[]]$Arguments) {
    Use-PilotPasswords
    $pass = @('-e', 'UAT_ADMIN_PASSWORD') + ($Keys | ForEach-Object { @('-e', "PILOT_${_}_PASSWORD") })
    Invoke-Docker run --rm --memory 512m --network 'container:eaka-pilot-api-1' -v "${Root}:/src:ro" `
        -e PYTHONIOENCODING=utf-8 @pass --entrypoint python $env:DEMO_BACKEND_IMAGE @Arguments
}

switch ($Action) {
    'init' {
        if (-not $AccountsFile) { throw '-AccountsFile is required (a path outside the repository)' }
        $target = Test-OutsideRepo $AccountsFile
        $lines = @('# EAKA pilot accounts (DEC-048); keep this file private', '')
        foreach ($key in $Keys) {
            $name = "EAKA_PILOT_${key}_PASSWORD"
            $value = [Environment]::GetEnvironmentVariable($name, 'User')
            if (-not $value) {
                $buffer = New-Object byte[] 9
                [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
                $value = 'Pilot' + [Convert]::ToBase64String($buffer).Replace('+', 'x').Replace('/', 'y') + '!'
                [Environment]::SetEnvironmentVariable($name, $value, 'User')
            }
            $lines += "$($key.ToLower()).pilot@example.test`t$value"
        }
        New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
        [IO.File]::WriteAllLines($target, $lines, (New-Object Text.UTF8Encoding $false))
        "10 pilot passwords in the user environment; e-mails and passwords written to $target (not printed)"
    }
    'up' { & $Demo up }
    'down' { & $Demo down }  # no -v: the volumes stay
    'seed' { Invoke-InStack @('/src/scripts/eval/bootstrap_corpus_v3.py', '--pilot') }
    'check' {
        $arguments = @('/src/deploy/pilot/check_pilot.py')
        if ($Matrix) {
            # The private question file is mounted read-only on its own; only ids are printed.
            $full = Test-OutsideRepo $Matrix
            Use-PilotPasswords
            $pass = @('-e', 'UAT_ADMIN_PASSWORD') + ($Keys | ForEach-Object { @('-e', "PILOT_${_}_PASSWORD") })
            Invoke-Docker run --rm --memory 512m --network 'container:eaka-pilot-api-1' -v "${Root}:/src:ro" `
                -v "${full}:/questions.yaml:ro" -e PYTHONIOENCODING=utf-8 @pass --entrypoint python `
                $env:DEMO_BACKEND_IMAGE /src/deploy/pilot/check_pilot.py --matrix /questions.yaml
        } else { Invoke-InStack $arguments }
    }
    'report' {
        if (-not $From -or -not $To) { throw '-From and -To (YYYY-MM-DD) are required' }
        # A one-off container reads the database; the api container itself is never recreated
        # during the pilot. Its access log (uvicorn writes it to stderr) is piped in by cmd,
        # which passes both streams as plain text.
        $compose = "docker compose $($files -join ' ') run --rm --no-deps -T -v ${Root}\scripts:/app/scripts:ro api"
        # Continue: compose writes its container status to stderr, which 5.1 would turn into a stop.
        & { $ErrorActionPreference = 'Continue'; cmd /c "docker logs --timestamps eaka-pilot-api-1 2>&1 | $compose python scripts/ops/pilot_report.py --from $From --to $To --access-log -" }
        if ($LASTEXITCODE) { throw 'pilot_report.py failed' }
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
