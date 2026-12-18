# Eval on a rented GPU VM, the owner's side (docs/ops/cloud-eval.md). Needs age, tar, scp on PATH.
#   push -Vm <ssh alias, root on the VM: eaka-gpu-root> -Recipient <age1 key printed by `vm.sh key` on the VM>
#        the corpus v3 dev set, the same set typed without diacritics, and their locks,
#        encrypted to the VM's own key, to its tmpfs
#   pull -Vm <ssh alias, root on the VM: eaka-gpu-root> -Identity <the owner's age key file>
#        the results `vm.sh seal` encrypted to the owner, decrypted into -Out
#        (-Sealed results-v6.tar.gz.age: held-out v6's, from `vm.sh seal6`)
param(
    [Parameter(Mandatory)][ValidateSet('push', 'pull')][string]$Action,
    [Parameter(Mandatory)][string]$Vm,
    [string]$Recipient,
    [string]$Identity,
    [string]$Private = 'C:\dev\eaka-private\corpus-v3-dev',
    [string]$Out = "C:\dev\eaka-private\cloud-eval\$(Get-Date -Format yyyy-MM-dd)",
    [ValidateSet('results.tar.gz.age', 'results-v6.tar.gz.age')][string]$Sealed = 'results.tar.gz.age'
)
$ErrorActionPreference = 'Stop'
function Invoke-Native { $exe, $rest = $args; & $exe @rest; if ($LASTEXITCODE) { throw "$exe failed ($LASTEXITCODE)" } }

if ($Action -eq 'push') {
    if ($Recipient -notmatch '^age1[0-9a-z]{58}$') { throw '-Recipient: the age1 key that vm.sh key printed on the VM' }
    $tar = Join-Path $Private 'cloud-push.tar'
    try {
        Invoke-Native tar -cf $tar -C $Private corpus_v3_dev.yaml corpus_v3_dev.lock corpus_v3_dev_nodiac.yaml corpus_v3_dev_nodiac.lock
        Invoke-Native age -r $Recipient -o "$tar.age" $tar
        Invoke-Native scp "$tar.age" "${Vm}:/dev/shm/eaka/private.tar.age"
    } finally {
        Remove-Item $tar, "$tar.age" -ErrorAction SilentlyContinue
    }
    'pushed: the dev sets, readable only with the VM key'
} else {
    if (-not $Identity -or -not (Test-Path $Identity)) { throw '-Identity: the owner''s age key file' }
    New-Item -ItemType Directory -Force $Out | Out-Null
    $copy = Join-Path $Out $Sealed  # PowerShell names ignore case: not $sealed
    Invoke-Native scp "${Vm}:/dev/shm/eaka/$Sealed" $copy
    Invoke-Native age -d -i $Identity -o "$Out\results.tar.gz" $copy
    Invoke-Native tar -xzf "$Out\results.tar.gz" -C $Out
    Remove-Item "$Out\results.tar.gz", $copy
    "results in $Out (age checks integrity on decryption)"
}
