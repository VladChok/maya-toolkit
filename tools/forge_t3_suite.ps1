[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [ValidateSet('A','B','C','D','E')][string[]]$Cases = @('A','B','C','D','E'),
    [ValidateRange(1,99)][int]$Attempt = 1
)

$ErrorActionPreference = 'Stop'
$launcher = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../Start-FORGE-V1.cmd')).Path
$root = [IO.Path]::GetFullPath($OutputDirectory)
[IO.Directory]::CreateDirectory($root) | Out-Null
$failed = @()
foreach ($case in $Cases) {
    $label = "$case-$Attempt"
    $sessionDir = Join-Path $root $label
    if (Test-Path -LiteralPath $sessionDir) { throw "Use a new session directory: $sessionDir" }
    $job = Start-Job -ScriptBlock {
        param($entry,$folder,$runDir,$hostLog)
        & $entry start --root $folder --session $runDir *> $hostLog
        if ($LASTEXITCODE -ne 0) { throw "Private Maya launcher exit $LASTEXITCODE" }
    } -ArgumentList $launcher,$root,$sessionDir,(Join-Path $root "$label-host.log")
    $success = $false
    try {
        & $launcher t3-test --scenario $case --root $root --session $sessionDir *> (Join-Path $root "$label-client.log")
        $success = ($LASTEXITCODE -eq 0)
    } finally {
        if (-not $success -and (Test-Path -LiteralPath (Join-Path $sessionDir 'p04-port.json')) -and
                -not (Test-Path -LiteralPath (Join-Path $sessionDir 'launch.json'))) {
            & $launcher stop --root $root --session $sessionDir
        }
        if (-not (Wait-Job $job -Timeout 100)) { throw "Await private Maya closure before continuing: $sessionDir" }
        $success = $success -and $job.State -eq 'Completed'
        Remove-Job $job
    }
    if ($success) { Write-Output "$label PASS" } else { $failed += $label; Write-Output "$label HOLD" }
}
if ($failed.Count) { throw ('Incomplete cases: '+($failed -join ', ')) }
