# Windows PowerShell 5.1 validation driver for publish-maya-architect.ps1 (v0.2.2).
# ASCII-only. Uses a synthetic repository and a LOCAL bare remote inside $WorkRoot. Never touches GitHub.
#
# Usage (Windows PowerShell 5.1):
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File tests\run-ps51-validation.ps1 -WorkRoot <empty temp folder>
# The package folder is the parent of this tests\ folder. The work folder must be outside any repository.

param([Parameter(Mandatory = $true)][string]$WorkRoot)
$ErrorActionPreference = 'Stop'
$Pkg = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $Pkg 'publish-maya-architect.ps1'
$Branch = 'codex/p10-3-fixture-readonly-manager'
$Files = @('docs/roles/MAYA-ARCHITECT.md', 'docs/roles/MAYA-ARCHITECT-CURRENT-HANDOFF.md', 'docs/roles/MAYA-ARCHITECT-LESSONS.md',
           'docs/roles/MAYA-ARCHITECT-LAUNCH.md', 'docs/architecture/MAYA-TOOLKIT-PROJECT-CONTEXT.md')
$env:GIT_AUTHOR_NAME = 'test'; $env:GIT_AUTHOR_EMAIL = 'test@example.invalid'
$env:GIT_COMMITTER_NAME = 'test'; $env:GIT_COMMITTER_EMAIL = 'test@example.invalid'
$Results = New-Object System.Collections.ArrayList

function G([string]$Dir, [string[]]$A) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'git'; $psi.WorkingDirectory = $Dir; $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
    $psi.Arguments = (($A | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' ')
    $p = [System.Diagnostics.Process]::Start($psi); $o = $p.StandardOutput.ReadToEndAsync(); $e = $p.StandardError.ReadToEndAsync(); $p.WaitForExit()
    if ($p.ExitCode -ne 0) { throw "git $($psi.Arguments) failed: $($e.Result)" }
    return $o.Result.Trim()
}

function Setup([string]$Name) {
    $root = Join-Path $WorkRoot $Name
    New-Item -ItemType Directory -Path $root | Out-Null
    $origin = Join-Path $root 'origin.git'; $seed = Join-Path $root 'seed'; $repo = Join-Path $root 'repo'
    New-Item -ItemType Directory -Path $origin, $seed | Out-Null
    [void](G $origin @('init', '-q', '--bare'))
    [void](G $seed @('init', '-q', '-b', $Branch))
    New-Item -ItemType Directory -Path (Join-Path $seed 'docs\toolvault') | Out-Null
    [System.IO.File]::WriteAllText((Join-Path $seed 'docs\toolvault\ARCHITECTURE-OVERVIEW.md'), "# overview`n")
    [void](G $seed @('add', '-A')); [void](G $seed @('commit', '-qm', 'baseline'))
    [void](G $seed @('push', '-q', $origin, $Branch))
    [void](G $root @('clone', '-q', '-b', $Branch, $origin, $repo))
    return New-Object PSObject -Property @{ Root = $root; Origin = $origin; Repo = $repo; Base = (G $repo @('rev-parse', 'HEAD')); Backup = (Join-Path $root 'backup') }
}

function Run($Case, [string]$Mode, [string[]]$Extra) {
    $args2 = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', $Script, '-Mode', $Mode, '-RepoPath', $Case.Repo,
               '-PackageDir', $Pkg, '-BackupRoot', $Case.Backup, '-ExpectedBase', $Case.Base) + $Extra
    # Child stderr must not become a terminating NativeCommandError in PS 5.1 (same trap the publish script avoids).
    $saved = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $out = & powershell.exe @args2 2>&1 | ForEach-Object { "$_" } | Out-String; $code = $LASTEXITCODE }
    finally { $ErrorActionPreference = $saved }
    return New-Object PSObject -Property @{ Code = $code; Out = $out }
}

function Check([string]$Name, $R, [int]$Code, [string]$Pattern, [scriptblock]$Extra) {
    $ok = ($R.Code -eq $Code) -and ($R.Out -match $Pattern)
    if ($ok -and $Extra) { try { $ok = [bool](& $Extra) } catch { $ok = $false; Write-Host ('    check error: ' + $_.Exception.Message) } }
    $verdict = 'FAIL'; if ($ok) { $verdict = 'PASS' }
    [void]$Results.Add(('{0} | {1} | exit={2} (expected {3})' -f $verdict, $Name, $R.Code, $Code))
    Write-Host ('=== [{0}] {1} (exit {2})' -f $verdict, $Name, $R.Code)
    ($R.Out -split "`n" | Select-Object -Last 8) | ForEach-Object { Write-Host ('    ' + $_.TrimEnd()) }
}

function PkgBlob($Case, [string]$Rel) { return G $Case.Repo @('hash-object', "--path=$Rel", '--', (Join-Path $Pkg ($Rel -replace '/', '\'))) }
function Status($Case) { return G $Case.Repo @('status', '--porcelain=v1', '--untracked-files=all') }
function RemoteHead($Case) { return G $Case.Origin @('rev-parse', $Branch) }

if (Test-Path -LiteralPath $WorkRoot) { if (@(Get-ChildItem -LiteralPath $WorkRoot -Force).Count -gt 0) { throw 'WorkRoot must be empty.' } }
else { New-Item -ItemType Directory -Path $WorkRoot | Out-Null }
Write-Host ("PowerShell {0} {1} | {2}" -f $PSVersionTable.PSVersion, $PSVersionTable.PSEdition, (G $WorkRoot @('--version')))

# W1-W3: Plan, Stage, staged paths and content, no commit/push
$c = Setup 'w1'
$r = Run $c 'Plan' @(); Check 'W1 Plan on clean checkout' $r 0 'PLAN ONLY' { (Status $c) -eq '' }
$r = Run $c 'Stage' @(); Check 'W2 Stage' $r 0 'STAGED: 5 files' { $true }
$r = New-Object PSObject -Property @{ Code = 0; Out = 'verified' }
Check 'W3 staged paths = 5 authorized, index blobs = package, no commit, no push' $r 0 'verified' {
    $staged = @((G $c.Repo @('diff', '--cached', '--name-only')) -split "`n" | ForEach-Object { $_.Trim() } | Sort-Object)
    $blobsOk = $true
    foreach ($f in $Files) { if ((G $c.Repo @('rev-parse', ":$f")) -ne (PkgBlob $c $f)) { $blobsOk = $false } }
    ((($staged -join ',') -eq (($Files | Sort-Object) -join ',')) -and $blobsOk -and ((G $c.Repo @('rev-parse', 'HEAD')) -eq $c.Base) -and ((RemoteHead $c) -eq $c.Base))
}

# W4: differing local draft -> STOP untouched; explicit overwrite -> verified backup
$c = Setup 'w4'
$draft = Join-Path $c.Repo 'docs\roles\MAYA-ARCHITECT.md'
New-Item -ItemType Directory -Path (Split-Path $draft) | Out-Null
[System.IO.File]::WriteAllText($draft, "my v0.1 draft`n")
$r = Run $c 'Stage' @(); Check 'W4a differing draft -> STOP 3, draft untouched, nothing staged' $r 3 'Local drafts differ' {
    ([System.IO.File]::ReadAllText($draft) -eq "my v0.1 draft`n") -and ((G $c.Repo @('diff', '--cached', '--name-only')) -eq '') }
$r = Run $c 'Stage' @('-AllowOverwriteDrafts'); Check 'W4b explicit overwrite -> backup holds original, file = package, no commit' $r 0 'Backup of 1' {
    $bak = @(Get-ChildItem -LiteralPath $c.Backup -Recurse -Filter 'MAYA-ARCHITECT.md')
    ($bak.Count -eq 1) -and ([System.IO.File]::ReadAllText($bak[0].FullName) -eq "my v0.1 draft`n") -and
    ((Get-FileHash $draft).Hash -eq (Get-FileHash (Join-Path $Pkg 'docs\roles\MAYA-ARCHITECT.md')).Hash) -and ((G $c.Repo @('rev-parse', 'HEAD')) -eq $c.Base) }

# W5: cancel at confirmation -> nothing committed
$c = Setup 'w5'
$r = Run $c 'Publish' @('-ConfirmPublish', 'no-thanks')
# -NonInteractive makes Read-Host fail closed; either way nothing may be committed or pushed.
Check 'W5 Publish without valid confirmation -> no commit, no push' $r $r.Code '.' { ($r.Code -ne 0) -and ((G $c.Repo @('rev-parse', 'HEAD')) -eq $c.Base) -and ((RemoteHead $c) -eq $c.Base) }

# W6-W8: LOCAL bare remote only - push stderr handling, remote verification, already-published states
$c = Setup 'w6'
$r = Run $c 'Publish' @('-ConfirmPublish', 'PUBLISH', '-Verbose')
Check 'W6 Publish to LOCAL bare remote: push stderr not an error, remote verified' $r 0 'PUBLISHED and verified' {
    ($r.Out -match 'git push .* -> exit 0') -and ((RemoteHead $c) -eq (G $c.Repo @('rev-parse', 'HEAD'))) }
$r = Run $c 'Plan' @(); Check 'W7 rerun -> ALREADY PUBLISHED / CLEAN' $r 0 'ALREADY PUBLISHED / CLEAN' { (Status $c) -eq '' }
[System.IO.File]::WriteAllText((Join-Path $c.Repo 'notes-local.txt'), "scratch`n")
$r = Run $c 'Plan' @(); Check 'W8 rerun with untracked file -> ALREADY PUBLISHED / LOCAL CHANGES (7), file kept' $r 7 'LOCAL CHANGES' {
    (Test-Path -LiteralPath (Join-Path $c.Repo 'notes-local.txt')) -and ($r.Out -notmatch '/ CLEAN') }

Write-Host ''
$pass = @($Results | Where-Object { $_ -like 'PASS*' }).Count
Write-Host ("SUMMARY ({0}/{1} PASS)" -f $pass, $Results.Count)
$Results | ForEach-Object { Write-Host $_ }
exit ($Results.Count - $pass)
