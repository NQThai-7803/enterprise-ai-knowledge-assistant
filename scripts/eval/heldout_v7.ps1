# Held-out v7 on the owner's laptop (docs/ops/heldout-v7.md). Run it from the demo's clone, in
# Windows PowerShell, one command after the other:
#   heldout_v7.ps1 lock -Sha256 <workbook> -Items <n> -Recipient <age1...>   owner, eaka-pilot up
#   heldout_v7.ps1 prepare    owner: the stack eaka-heldout7, everything of it in memory
#   heldout_v7.ps1 run        Thinh, alone: the passphrase, the questions, the grades
#   heldout_v7.ps1 seal       Thinh: the results, encrypted to the key of the lock
#   heldout_v7.ps1 wipe       Thinh: nothing of the run is left
# -Rehearsal: the same commands on a made-up workbook, in their own directory, with these around them:
#   heldout_v7.ps1 fake -Rehearsal     makes and encrypts the workbook (age asks for a passphrase)
#   heldout_v7.ps1 search -Rehearsal   after wipe: looks for the workbook's word on this machine
# -Rehearsal -WrongDate: a workbook with a wrong reference date, in a directory of its own: every
#   run must stop before the first question.
# The screen shows item ids, statuses, seconds and counts. An error shows its type and item ids.
# -EnvFile: the demo's .env, when the script does not run from the demo's clone.
# This file is ASCII: Windows PowerShell 5.1 reads a file without a BOM as ANSI.
param([Parameter(Mandatory)][ValidateSet('lock', 'prepare', 'run', 'seal', 'wipe', 'fake', 'search')]
    [string]$Action,
    [switch]$Rehearsal, [switch]$WrongDate, [string]$EnvFile, [string]$Sha256, [int]$Items, [string]$Recipient,
    [switch]$Discard)  # wipe only: throws away results that were not sealed
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $Root
$Project = 'eaka-heldout7'
$Dir = 'C:\dev\eaka-private\heldout-v7'
$Lock = "$Root\docs\eval\heldout-v7.lock"
if ($WrongDate -and -not $Rehearsal) { throw '-WrongDate is for -Rehearsal' }
if ($Rehearsal) {
    $Dir = "$Dir-rehearsal$(if ($WrongDate) { '-wrong-date' })"
    $Lock = "$Dir\heldout-v7.lock"
}
$Book = "$Dir\heldout_v7.xlsx.age"
$Public = "$Dir\heldout-v7-public.txt"
$Sealed = "$Dir\results-v7.tar.gz.age"
$Memory = "$Dir\memory.csv"
$Started = "$Dir\started.txt"
$MinFreeGB = 2.0  # of Windows; to be corrected to the peak of the first rehearsal
if (-not $EnvFile) { $EnvFile = "$Root\.env" }
$Tool = '/src/scripts/eval/heldout_v7.py'
$Set = '/private/heldout_v7.yaml'
$Dates = '2026-12-15', '2027-01-15'

# Windows PowerShell 5.1 turns docker's progress lines on stderr into errors under 'Stop'.
function Invoke-Docker { $ErrorActionPreference = 'Continue'; docker @args; if ($LASTEXITCODE) { throw "docker $($args[0]) failed" } }
function Get-Docker { $ErrorActionPreference = 'Continue'; $out = docker @args 2>$null; if ($LASTEXITCODE) { $null } else { $out } }
function Get-FreeGB { [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 2) }
function Read-Lock {
    if (-not (Test-Path $Lock)) { throw "$Lock is missing" }
    $read = [IO.File]::ReadAllText($Lock) | ConvertFrom-Json
    if ($read.sha256 -notmatch '^[0-9a-f]{64}$' -or $read.age_recipient -notmatch '^age1[0-9a-z]{58}$') { throw "$Lock is not whole" }
    $env:DEMO_BACKEND_IMAGE = $read.image
    $env:DEMO_FRONTEND_IMAGE = 'unused'
    $env:HELDOUT_ENV_FILE = $EnvFile
    $read
}
function Invoke-Compose {
    Invoke-Docker compose --project-directory $Root --env-file $EnvFile -p $Project -f compose.yaml `
        -f compose.uat-corpus-v2.yaml -f deploy/demo/compose.demo.yaml -f scripts/eval/compose.heldout-v7.yaml @args
}
# One-off containers: no log, no swap, the set's volume, this clone read-only.
$Box = 'run', '--rm', '--log-driver', 'none', '--memory', '512m', '--memory-swap', '512m', '--user', '0',
    '-e', 'PYTHONDONTWRITEBYTECODE=1', '-e', 'PYTHONIOENCODING=utf-8', '-v', "${Root}:/src:ro"
$InMemory = '-v', "${Project}_private:/private"
function Invoke-Tool([string[]]$Options, [string[]]$Arguments) {
    Invoke-Docker @Box @InMemory @Options --entrypoint python $env:DEMO_BACKEND_IMAGE $Tool @Arguments
}
function Invoke-Set([string[]]$Arguments) {
    # corpus_v3_dev on the api's network; returns its exit code, prints ids and counts only
    $ErrorActionPreference = 'Continue'
    docker @Box @InMemory --network "container:$Project-api-1" --entrypoint python $env:DEMO_BACKEND_IMAGE $Tool call @Arguments | Out-Host
    $script:Code = $LASTEXITCODE
}
function Invoke-Pipe([string]$Line) {
    # cmd's pipe carries bytes; the one of Windows PowerShell 5.1 would change them
    cmd /c $Line
    if ($LASTEXITCODE) { throw "failed: $(($Line -split ' ')[0])" }
}
function Test-Private([string]$Name) {
    [bool](Get-Docker exec "$Project-vault-1" ls "/private/$Name")
}
function Get-Chunks([string]$Container) {
    $sql = Invoke-Docker @Box --network none --entrypoint python $env:DEMO_BACKEND_IMAGE $Tool chunks-sql
    $user = Invoke-Docker exec $Container printenv POSTGRES_USER
    $database = Invoke-Docker exec $Container printenv POSTGRES_DB
    "$(Invoke-Docker exec $Container psql -U $user -d $database -At -c $sql)".Trim()
}
function Get-ModelDigest([string]$Model) {
    $found = (Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models | Where-Object { $_.name -eq $Model }
    if (-not $found) { throw "Ollama has no $Model" }
    $found.digest
}
function Assert-Ollama($LockData) {
    foreach ($scope in 'Process', 'User', 'Machine') {
        if ([Environment]::GetEnvironmentVariable('OLLAMA_DEBUG', $scope)) { throw "OLLAMA_DEBUG is set ($scope): Ollama would log the prompts" }
    }
    $name = $LockData.settings.LLM_OLLAMA_MODEL
    if ((Get-ModelDigest $name) -ne $LockData.model_digest) { throw "$name is not the model of the lock" }
}
function Assert-Gpu([string]$Model) {
    # an empty prompt only loads the model
    $body = @{ model = $Model; prompt = '' } | ConvertTo-Json
    Invoke-RestMethod -Method Post 'http://127.0.0.1:11434/api/generate' -Body $body -TimeoutSec 300 | Out-Null
    $line = ollama ps | Where-Object { $_ -like "$Model *" }
    if ($line -notmatch '100% GPU') { throw "$Model is not 100% on the GPU: $line" }
    "GPU: $Model 100%"
}
function Assert-Stack {
    $names = @(Get-Docker ps -aq --filter "label=com.docker.compose.project=$Project")
    if (-not $names) { throw "no stack ${Project}: heldout_v7.ps1 prepare" }
    $names += "${Project}_private", "${Project}_uploads_data"
    $check = "docker inspect $($names -join ' ') | docker $($Box -join ' ') -i -v `"${Lock}:/lock.json:ro`" --network none --entrypoint python $env:DEMO_BACKEND_IMAGE $Tool check /lock.json"
    Invoke-Pipe $check
}
function Start-MemoryLog {
    # the lowest free RAM of Windows and the highest use of each container: numbers only
    Start-Job -ArgumentList $Memory, $Project {
        param($file, $project)
        while ($true) {
            $free = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1KB)
            $now = Get-Date -Format s
            $lines = @("$now,windows-free,$free")
            foreach ($row in docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' 2>$null) {
                if ($row -match "^$project-(\S+) ([\d.]+)(MiB|GiB)") {
                    $used = [double]$Matches[2]
                    if ($Matches[3] -eq 'GiB') { $used *= 1024 }
                    $lines += "$now,$($Matches[1]),$([math]::Round($used))"
                }
            }
            [IO.File]::AppendAllLines($file, [string[]]$lines)
            Start-Sleep -Seconds 3
        }
    }
}
function Show-Memory {
    $rows = [IO.File]::ReadAllLines($Memory) | ForEach-Object { $t, $n, $v = $_ -split ','; [pscustomobject]@{ Name = $n; MB = [int]$v } }
    foreach ($group in $rows | Group-Object Name) {
        $range = $group.Group | Measure-Object MB -Minimum -Maximum
        if ($group.Name -eq 'windows-free') { "lowest free RAM of Windows: $($range.Minimum) MB" }
        else { "highest use of $($group.Name): $($range.Maximum) MB" }
    }
}

switch ($Action) {
    'lock' {
        # The configuration, the image and the text chunks of the demo as it runs now.
        if ($Sha256 -notmatch '^[0-9a-f]{64}$' -or $Items -lt 1 -or $Recipient -notmatch '^age1[0-9a-z]{58}$') { throw '-Sha256, -Items and -Recipient, as Thinh sent them' }
        if (Test-Path $Lock) { throw "$Lock exists" }
        $env:DEMO_BACKEND_IMAGE = Invoke-Docker inspect eaka-pilot-api-1 --format '{{.Config.Image}}'
        $running = Invoke-Docker inspect eaka-pilot-postgres-1 --format '{{.State.Running}}'
        if ($running -ne 'true') { throw 'eaka-pilot is not running: its text chunks are read from it' }
        $model = (Invoke-Docker exec eaka-pilot-api-1 printenv LLM_OLLAMA_MODEL)
        $chunks = Get-Chunks 'eaka-pilot-postgres-1'
        Invoke-Pipe "docker inspect eaka-pilot-api-1 | docker $($Box -join ' ') -i --network none --entrypoint python $env:DEMO_BACKEND_IMAGE $Tool lock --sha256 $Sha256 --items $Items --recipient $Recipient --model-digest $(Get-ModelDigest $model) --chunks `"$chunks`" > `"$Lock`""
        "$Lock written: commit it"
    }
    'prepare' {
        $lockData = Read-Lock
        if (Test-Path $Public) { throw "held-out v7 ran already ($Public): it runs once" }
        if (-not (Test-Path $Book)) { throw "$Book is missing" }
        if (-not $Rehearsal -and (git -C $Root status --porcelain)) { throw 'this clone has changes that are not committed' }
        if (-not (Get-Command age -ErrorAction SilentlyContinue)) { throw 'age is not on PATH' }
        $others = Get-Docker ps --format '{{.Names}}'
        if ($others) { throw "stop these first: $($others -join ', ')" }
        if (Get-Docker ps -aq --filter "label=com.docker.compose.project=$Project") { throw "$Project exists: heldout_v7.ps1 wipe" }
        $free = Get-FreeGB
        if ($free -lt $MinFreeGB) { throw "$free GB of RAM are free, $MinFreeGB are needed" }
        if ((Get-Docker image inspect $lockData.image --format '{{.Id}}') -ne $lockData.image_id) { throw "$($lockData.image) is not the image of the lock" }
        Assert-Ollama $lockData
        $model = $lockData.settings.LLM_OLLAMA_MODEL
        [IO.File]::WriteAllText($Started, (Get-Date -Format o))
        Remove-Item $Memory -ErrorAction SilentlyContinue
        # Throwaway passwords, in the environment of this window and in the volume in memory.
        $keys = @('UAT_ADMIN', 'UAT_MANAGER', 'UAT_STAFF')
        $keys += 'HR', 'MANAGER', 'STAFF', 'OTHER', 'LEGAL', 'CEO', 'PAYROLL', 'HIRING', 'INVESTIGATOR', 'CHRO' | ForEach-Object { "V3_$_" }
        $pass = foreach ($key in $keys) {
            Set-Item "env:${key}_PASSWORD" "Ev$([guid]::NewGuid().ToString('N'))!Aa1"
            '-e', "${key}_PASSWORD"
        }
        $log = Start-MemoryLog
        try {
            $env:EVAL_AS_OF_DATE = $Dates[0]
            Invoke-Compose up -d --wait --no-build vault postgres redis
            Invoke-Compose run --rm --no-deps migration
            Invoke-Compose run --rm --no-deps uat-v2-accounts
            Invoke-Compose up -d --wait --no-build --no-deps api worker
            Invoke-Tool $pass 'save-env'
            Invoke-Docker @Box @pass --network "container:$Project-api-1" --entrypoint python $env:DEMO_BACKEND_IMAGE /src/scripts/eval/bootstrap_corpus_v3.py
            Invoke-Compose rm -s -f worker  # the corpus is loaded; its memory is free for the run
            $chunks = Get-Chunks "$Project-postgres-1"
            $want = "$($lockData.chunks.count) $($lockData.chunks.sha256)"
            if ($chunks -ne $want) { throw "the text chunks are not the demo's: $chunks, not $want" }
            "text chunks: as in the demo ($($lockData.chunks.count))"
            Assert-Stack
            Assert-Gpu $model
            Invoke-Docker exec "$Project-vault-1" touch /private/prepared  # `run` asks for it
        } finally { Stop-Job $log; Remove-Job $log }
        Show-Memory
        'READY. The owner closes every AI tool and leaves the laptop. Thinh: heldout_v7.ps1 run'
    }
    'run' {
        $lockData = Read-Lock
        if (Test-Path $Public) { throw "held-out v7 ran already ($Public): it runs once" }
        Assert-Stack
        if (-not (Test-Private 'prepared')) { throw 'prepare did not finish: heldout_v7.ps1 wipe, then prepare' }
        Assert-Ollama $lockData
        $model = $lockData.settings.LLM_OLLAMA_MODEL
        Assert-Gpu $model
        $import = -not (Test-Private 'heldout_v7.yaml')  # a stopped run goes on with the rest
        if ($import) {
            Invoke-Pipe "age -d `"$Book`" | docker $(($Box + $InMemory) -join ' ') -i --network none --entrypoint dd $env:DEMO_BACKEND_IMAGE of=/private/heldout_v7.xlsx status=none"
        }
        # Every run makes the two checks below, also one that goes on: the lock or the set may be wrong.
        $sum = "$(Invoke-Docker exec "$Project-vault-1" sha256sum /private/heldout_v7.xlsx)".Split(' ')[0]
        if ($sum -ne $lockData.sha256) { throw 'the passphrase is wrong, or this is not the workbook of the lock' }
        if ($import) {
            Invoke-Set 'import', '/private/heldout_v7.xlsx', $Set, '--id-prefix', 'HO7-', '--count', $lockData.items
            if ($Code) { throw 'the workbook was not imported: no question was asked' }
        }
        Invoke-Tool @() 'dates', $Set
        $log = Start-MemoryLog
        try {
            foreach ($date in $Dates) {
                $env:EVAL_AS_OF_DATE = $date
                Invoke-Compose up -d --wait --no-build --no-deps --force-recreate api
                Assert-Stack
                Invoke-Set 'run', $Set, '--as-of', $date, '--out', "/private/run-$date.json", '--config', 'demo', '--resume'
                if ($Code) { throw 'stopped: the same command goes on with the questions that have no answer' }
                Assert-Gpu $model
            }
        } finally { Stop-Job $log; Remove-Job $log }
        $gpu = nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
        $report = @(
            "held-out v7, $((Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm')) UTC$(if ($Rehearsal) { ', REHEARSAL' })"
            "scripts $(git -C $Root rev-parse HEAD)"
            "image $($lockData.image) $($lockData.image_id)"
            "workbook sha256 $($lockData.sha256), $($lockData.items) items"
            "$((Get-CimInstance Win32_Processor).Name), $([math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)) GB RAM; $gpu"
            "$(ollama --version); $model $($lockData.model_digest)"
        )
        $report += Show-Memory
        $graded = Invoke-Tool @() 'call', 'grade', $Set, "demo=$(($Dates | ForEach-Object { "/private/run-$_.json" }) -join ',')", '--out', '/private/graded.json'
        $report += $graded
        [IO.File]::WriteAllLines($Public, [string[]]$report)
        $report
        'Done. Next: heldout_v7.ps1 seal'
    }
    'seal' {
        $lockData = Read-Lock
        if (-not (Test-Private 'graded.json')) { throw 'no graded results: heldout_v7.ps1 run' }
        $size = [long]"$(Invoke-Tool @() 'pack')".Trim()
        Invoke-Pipe "docker exec $Project-vault-1 cat /private/results-v7.tar.gz | age -r $($lockData.age_recipient) -o `"$Sealed.part`""
        # age writes a little more than it reads: less means that the pipe was cut
        if ((Get-Item "$Sealed.part").Length -le $size) { Remove-Item "$Sealed.part"; throw 'the sealed file is not whole: seal again' }
        Move-Item -Force "$Sealed.part" $Sealed  # `wipe` takes a file of this name for whole results
        "$Sealed`nsha256 $((Get-FileHash $Sealed -Algorithm SHA256).Hash.ToLower())"
        'Copy it to the USB stick, then: heldout_v7.ps1 wipe'
    }
    'wipe' {
        $lockData = Read-Lock
        if ((Test-Private 'heldout_v7.yaml') -and -not (Test-Path $Sealed) -and -not $Discard) { throw 'the results are not sealed: heldout_v7.ps1 seal (or wipe -Discard, which throws them away)' }
        Invoke-Compose down --remove-orphans  # never with -v: the two volumes are removed by name
        foreach ($volume in "${Project}_private", "${Project}_uploads_data") {
            $type = Get-Docker volume inspect $volume --format '{{.Options.type}}'
            if ($type -eq 'tmpfs') { Invoke-Docker volume rm $volume } elseif ($type) { throw "$volume is not in memory: not removed" }
        }
        ollama stop $lockData.settings.LLM_OLLAMA_MODEL
        $left = @(Get-Docker ps -aq --filter "label=com.docker.compose.project=$Project") + @(Get-Docker volume ls -q --filter "name=$Project")
        if ($left) { throw "left: $($left -join ', ')" }
        "wiped: no container and no volume of $Project is left, and the model is unloaded"
    }
    'fake' {
        if (-not $Rehearsal) { throw 'fake is for -Rehearsal' }
        if (Test-Path $Book) { throw "$Book exists: remove $Dir to rehearse again" }
        New-Item -ItemType Directory -Force $Dir | Out-Null
        $env:DEMO_BACKEND_IMAGE = Invoke-Docker inspect eaka-pilot-api-1 --format '{{.Config.Image}}'
        $plain = "$Dir\heldout_v7.xlsx"
        $wrong = @(if ($WrongDate) { '--wrong-date' })
        $word = Invoke-Docker @Box --network none -v "${Dir}:/out" --entrypoint python $env:DEMO_BACKEND_IMAGE $Tool fake /out/heldout_v7.xlsx @wrong
        [IO.File]::WriteAllText("$Dir\word.txt", $word)
        age -p -o $Book $plain
        if ($LASTEXITCODE) { throw 'age -p failed' }
        age-keygen -o "$Dir\key.txt"
        "workbook sha256 $((Get-FileHash $plain -Algorithm SHA256).Hash.ToLower()), 3 items"
        Remove-Item $plain
    }
    'search' {
        if (-not $Rehearsal) { throw 'search is for -Rehearsal' }
        $word = [IO.File]::ReadAllText("$Dir\word.txt").Trim()
        if ($word.Length -lt 12) { throw 'word.txt holds no word' }
        $since = [datetime]::Parse([IO.File]::ReadAllText($Started))
        $wide = -join ($word.ToCharArray() | ForEach-Object { "$_`0" })
        $latin = [Text.Encoding]::GetEncoding(28591)
        # Never a file of a held-out set, and not the two files that hold the word on purpose.
        $skip = 'C:\dev\eaka-private\heldout-v5\', 'C:\dev\eaka-private\heldout-v6\', 'C:\dev\eaka-private\heldout-v7\'
        $places = "$env:LOCALAPPDATA\Docker\log", "$env:LOCALAPPDATA\Ollama", $env:TEMP, 'C:\dev\eaka-private', $Root,
            "$env:APPDATA\Microsoft\Windows\PowerShell\PSReadLine"
        $hits = @(); $closed = @(); $read = 0
        foreach ($file in Get-ChildItem $places -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -ge $since }) {
            $path = $file.FullName
            if ($path -eq "$Dir\word.txt" -or ($skip | Where-Object { $path.StartsWith($_, 'OrdinalIgnoreCase') })) { continue }
            if ($file.Length -gt 500MB) { $closed += "$path (too large)"; continue }
            try {
                $stream = New-Object IO.FileStream $path, 'Open', 'Read', 'ReadWrite, Delete'
                try { $text = (New-Object IO.StreamReader $stream, $latin).ReadToEnd() } finally { $stream.Dispose() }
            } catch { $closed += $path; continue }
            $read++
            if ($text.Contains($word) -or $text.Contains($wide)) { $hits += $path }
        }
        $volumes = @(Get-Docker volume ls -q --filter "name=$Project")
        "$read files written since prepare were read; $($closed.Count) could not be read:"
        $closed
        if ($hits -or $volumes) { throw "FOUND in: $(($hits + $volumes) -join ', ')" }
        'the word was found nowhere'
    }
}
