# publish-maya-architect.ps1 - v0.2.3
# Publishes the Maya Architect profile documents to the feature branch.
# Compatible with Windows PowerShell 5.1 and PowerShell 7+. Source is ASCII-only on purpose.
#
# Modes:
#   Plan    (default) read-only: checks repo state and package, prints what would change.
#   Stage   copies documents into the repo (with backup), runs git add, verifies the index. No commit.
#   Publish Stage + explicit confirmation + commit + push (no force) + independent remote verification.
#
# Exit codes: 0 ok / plan / already published, 2 precondition STOP, 3 conflict with local drafts,
#             4 git operation failed (incl. push), 5 post-push verification failed,
#             6 cancelled: wrong confirmation, or no interactive input and no -ConfirmPublish PUBLISH,
#             7 already published but the local checkout has changes (reported, never touched).

[CmdletBinding()]
param(
    [ValidateSet('Plan', 'Stage', 'Publish')]
    [string]$Mode = 'Plan',
    [string]$RepoPath = (Get-Location).Path,
    [string]$PackageDir = $PSScriptRoot,
    [string]$Remote = 'origin',
    [string]$Branch = 'codex/p10-3-fixture-readonly-manager',
    [string]$ExpectedBase = 'afba5b6970b6f6f3b365816a8e616b708944159d',
    [switch]$AllowOverwriteDrafts,
    [string]$BackupRoot = '',
    [string]$ConfirmPublish = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Files = @(
    'docs/roles/MAYA-ARCHITECT.md',
    'docs/roles/MAYA-ARCHITECT-CURRENT-HANDOFF.md',
    'docs/roles/MAYA-ARCHITECT-LESSONS.md',
    'docs/roles/MAYA-ARCHITECT-LAUNCH.md',
    'docs/architecture/MAYA-TOOLKIT-PROJECT-CONTEXT.md'
)
$CommitMessage = 'docs(maya): publish architect profile v0.2'

function Stop-Run([int]$Code, [string]$Message) {
    Write-Host ("STOP [{0}]: {1}" -f $Code, $Message) -ForegroundColor Red
    exit $Code
}

function Quote-Arg([string]$Arg) {
    if ($Arg -eq '') { return '""' }
    if ($Arg -notmatch '[\s"]') { return $Arg }
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('"')
    $slashes = 0
    foreach ($ch in $Arg.ToCharArray()) {
        if ($ch -eq '\') { $slashes++; continue }
        if ($ch -eq '"') { [void]$sb.Append('\' * ($slashes * 2 + 1)); [void]$sb.Append('"'); $slashes = 0; continue }
        if ($slashes -gt 0) { [void]$sb.Append('\' * $slashes); $slashes = 0 }
        [void]$sb.Append($ch)
    }
    if ($slashes -gt 0) { [void]$sb.Append('\' * ($slashes * 2)) }
    [void]$sb.Append('"')
    return $sb.ToString()
}

# Runs git with separated stdout / stderr / exit code. stderr never turns a success into a failure.
function Invoke-Git([string[]]$GitArgs) {
    $all = @('-c', 'core.quotepath=false') + $GitArgs
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'git'
    $psi.WorkingDirectory = $script:RepoFull
    $psi.Arguments = (($all | ForEach-Object { Quote-Arg $_ }) -join ' ')
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    $psi.StandardOutputEncoding = $utf8
    $psi.StandardErrorEncoding = $utf8
    $p = [System.Diagnostics.Process]::Start($psi)
    $outTask = $p.StandardOutput.ReadToEndAsync()
    $errTask = $p.StandardError.ReadToEndAsync()
    $p.WaitForExit()
    $r = New-Object PSObject -Property @{ Code = $p.ExitCode; Out = $outTask.Result; Err = $errTask.Result; Args = ($GitArgs -join ' ') }
    Write-Verbose ("git {0} -> exit {1}`n  stdout: {2}`n  stderr: {3}" -f $r.Args, $r.Code, $r.Out.Trim(), $r.Err.Trim())
    return $r
}

function Git-Ok([string[]]$GitArgs) {
    $r = Invoke-Git $GitArgs
    if ($r.Code -ne 0) { Stop-Run 4 ("git {0} failed (exit {1}): {2}" -f $r.Args, $r.Code, $r.Err.Trim()) }
    return $r.Out
}

function Get-Lines([string]$Text) {
    return @($Text -split "`n" | ForEach-Object { $_.TrimEnd("`r") } | Where-Object { $_ -ne '' })
}

function Get-Sha([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }

function Same-Set([string[]]$A, [string[]]$B) {
    $x = @($A | Sort-Object -Unique); $y = @($B | Sort-Object -Unique)
    if ($x.Count -ne $y.Count) { return $false }
    for ($i = 0; $i -lt $x.Count; $i++) { if ($x[$i] -cne $y[$i]) { return $false } }
    return $true
}

function Full([string]$P) { return [System.IO.Path]::GetFullPath($P).TrimEnd('\', '/') }

function Path-Equal([string]$A, [string]$B) {
    $cmp = [System.StringComparison]::Ordinal
    if ([System.IO.Path]::DirectorySeparatorChar -eq '\') { $cmp = [System.StringComparison]::OrdinalIgnoreCase }
    return [string]::Equals((Full $A), (Full $B), $cmp)
}

function Is-Inside([string]$Child, [string]$Parent) {
    $c = (Full $Child) + [System.IO.Path]::DirectorySeparatorChar
    $p = (Full $Parent) + [System.IO.Path]::DirectorySeparatorChar
    $cmp = [System.StringComparison]::Ordinal
    if ([System.IO.Path]::DirectorySeparatorChar -eq '\') { $cmp = [System.StringComparison]::OrdinalIgnoreCase }
    return $c.StartsWith($p, $cmp)
}

function Repo-File([string]$Rel) { return Join-Path $script:RepoFull ($Rel -replace '/', [System.IO.Path]::DirectorySeparatorChar) }
function Pkg-File([string]$Rel) { return Join-Path $script:PkgFull ($Rel -replace '/', [System.IO.Path]::DirectorySeparatorChar) }

# Blob id the package file would get at this path (honours .gitattributes / autocrlf of the repo).
function Pkg-Blob([string]$Rel) { return (Git-Ok @('hash-object', "--path=$Rel", '--', (Pkg-File $Rel))).Trim() }

function Remote-Has-Package([string]$Ref) {
    foreach ($rel in $Files) {
        $r = Invoke-Git @('rev-parse', '--verify', '--quiet', "${Ref}:$rel")
        if ($r.Code -ne 0) { return $false }
        if ($r.Out.Trim() -ne (Pkg-Blob $rel)) { return $false }
    }
    return $true
}

function Check-Status([string]$Phase, [string[]]$AllowedCodes) {
    $lines = @(Get-Lines (Git-Ok @('status', '--porcelain=v1', '--untracked-files=all')))
    foreach ($line in $lines) {
        if ($line.Length -lt 4) { Stop-Run 2 "[$Phase] unparsable status line: $line" }
        $code = $line.Substring(0, 2); $path = $line.Substring(3)
        if (($AllowedCodes -cnotcontains $code) -or ($Files -cnotcontains $path)) {
            Stop-Run 2 "[$Phase] unexpected repository change: '$line'. Inspect it manually; nothing was modified."
        }
    }
    return $lines
}

# ---------------------------------------------------------------- 0. inputs
if (-not $PackageDir) { Stop-Run 2 'PackageDir is empty.' }
if (-not (Test-Path -LiteralPath $RepoPath -PathType Container)) { Stop-Run 2 "RepoPath not found: $RepoPath" }
$script:RepoFull = Full (Resolve-Path -LiteralPath $RepoPath).Path
$script:PkgFull = Full (Resolve-Path -LiteralPath $PackageDir).Path
if (-not $BackupRoot) { $BackupRoot = Join-Path $script:PkgFull 'backup' }
Write-Host "publish-maya-architect v0.2.3 | mode=$Mode | branch=$Branch" -ForegroundColor Cyan

# ---------------------------------------------------------------- 1. package integrity (manifest)
function Verify-Package([string]$Phase) {
    $manifest = Join-Path $script:PkgFull 'MANIFEST.sha256'
    if (-not (Test-Path -LiteralPath $manifest)) { Stop-Run 2 "[$Phase] missing MANIFEST.sha256 in $script:PkgFull" }
    $listed = @()
    foreach ($line in (Get-Content -LiteralPath $manifest)) {
        if ($line.Trim() -eq '') { continue }
        if ($line -notmatch '^([0-9a-f]{64})  (\S+)$') { Stop-Run 2 "[$Phase] bad manifest line: $line" }
        $hash = $Matches[1]; $rel = $Matches[2]
        $src = Pkg-File $rel
        if (-not (Test-Path -LiteralPath $src -PathType Leaf)) { Stop-Run 2 "[$Phase] package file missing: $rel" }
        if ((Get-Sha $src) -ne $hash) { Stop-Run 2 "[$Phase] package file hash mismatch: $rel" }
        $listed += $rel
    }
    if (-not (Same-Set $listed $Files)) { Stop-Run 2 "[$Phase] manifest file list differs from the expected 5 documents." }
}

# FIX A: index blobs, working-tree bytes and status must all equal the package. Used after staging,
# immediately before commit, and on the commit tree before push.
function Verify-StagedIntegrity([string]$Phase) {
    Verify-Package $Phase
    $staged = @(Get-Lines (Git-Ok @('diff', '--cached', '--name-only')))
    if (-not (Same-Set $staged $Files)) { Stop-Run 2 ("[$Phase] staged set differs from the 5 documents: " + ($staged -join ', ')) }
    [void](Check-Status $Phase @('A '))
    foreach ($rel in $Files) {
        $expected = Pkg-Blob $rel
        $indexBlob = (Git-Ok @('rev-parse', ":$rel")).Trim()
        if ($indexBlob -ne $expected) { Stop-Run 2 "[$Phase] index blob for $rel ($indexBlob) differs from package ($expected). Nothing committed." }
        $wt = Repo-File $rel
        if (-not (Test-Path -LiteralPath $wt -PathType Leaf)) { Stop-Run 2 "[$Phase] working-tree file missing: $rel" }
        if ((Get-Sha $wt) -ne (Get-Sha (Pkg-File $rel))) { Stop-Run 2 "[$Phase] working-tree file differs from package: $rel. Nothing committed." }
    }
}

Verify-Package 'package'
Write-Host 'Package: 5/5 files match MANIFEST.sha256'

# ---------------------------------------------------------------- 2. repository identity and refs
$top = (Git-Ok @('rev-parse', '--show-toplevel')).Trim()
if (-not (Path-Equal $top $script:RepoFull)) { Stop-Run 2 "RepoPath is not the repository root (root is $top)." }
if (Is-Inside $script:PkgFull $script:RepoFull) { Stop-Run 2 'PackageDir must be outside the repository (it would appear as untracked files).' }
if (Is-Inside $BackupRoot $script:RepoFull) { Stop-Run 2 'BackupRoot must be outside the repository.' }

$active = (Git-Ok @('branch', '--show-current')).Trim()
if ($active -cne $Branch) { Stop-Run 2 "Wrong branch: '$active' (expected '$Branch')." }

[void](Git-Ok @('fetch', '--no-tags', $Remote, "+refs/heads/${Branch}:refs/remotes/$Remote/$Branch"))
$head = (Git-Ok @('rev-parse', 'HEAD')).Trim()
$remoteRef = "refs/remotes/$Remote/$Branch"
$remoteHead = (Git-Ok @('rev-parse', $remoteRef)).Trim()
Write-Host "Local HEAD : $head"
Write-Host "Remote HEAD: $remoteHead"

if ($remoteHead -ne $ExpectedBase) {
    if (Remote-Has-Package $remoteRef) {
        if ($head -eq $remoteHead) {
            # FIX B: report the real state of the checkout; never touch it.
            $local = @(Get-Lines (Git-Ok @('status', '--porcelain=v1', '--untracked-files=all')))
            if ($local.Count -eq 0) {
                Write-Host 'ALREADY PUBLISHED / CLEAN: remote contains these exact 5 documents; local HEAD = remote; working tree clean.' -ForegroundColor Green
                exit 0
            }
            Write-Host 'ALREADY PUBLISHED / LOCAL CHANGES: remote contains these exact 5 documents and local HEAD = remote,' -ForegroundColor Yellow
            Write-Host 'but the checkout is NOT clean. Nothing was deleted, reset, stashed or overwritten:' -ForegroundColor Yellow
            foreach ($line in $local) { Write-Host "  $line" }
            exit 7
        }
        Stop-Run 2 'Remote already contains the package, but local HEAD differs from remote. Sync manually first.'
    }
    Stop-Run 2 "Remote HEAD changed from the expected baseline $ExpectedBase. Review new commits before publication."
}
if ($head -ne $ExpectedBase) { Stop-Run 2 "Local HEAD $head is not the expected baseline (local-only commits or different checkout)." }

foreach ($rel in $Files) {
    if ((Invoke-Git @('cat-file', '-e', "HEAD:$rel")).Code -eq 0) { Stop-Run 2 "$rel is already tracked at HEAD; this package only adds new files." }
}
# Package files may be untracked drafts ('??') or already staged by an earlier -Mode Stage ('A ').
[void](Check-Status 'pre' @('??', 'A '))

# ---------------------------------------------------------------- 3. plan
$plan = @()
foreach ($rel in $Files) {
    $dst = Repo-File $rel
    $state = 'NEW'
    if (Test-Path -LiteralPath $dst -PathType Leaf) {
        if ((Get-Sha $dst) -eq (Get-Sha (Pkg-File $rel))) { $state = 'SAME' } else { $state = 'DIFFERENT' }
    } elseif (Test-Path -LiteralPath $dst) { Stop-Run 2 "$rel exists but is not a file." }
    $plan += New-Object PSObject -Property @{ Rel = $rel; State = $state }
}
Write-Host "`nPlanned changes:" -ForegroundColor Cyan
foreach ($item in $plan) { Write-Host ("  {0,-9} {1}" -f $item.State, $item.Rel) }
$conflicts = @($plan | Where-Object { $_.State -eq 'DIFFERENT' })

if ($conflicts.Count -gt 0 -and -not $AllowOverwriteDrafts) {
    $names = ($conflicts | ForEach-Object { $_.Rel }) -join ', '
    if ($Mode -eq 'Plan') { Write-Host "PLAN: would STOP on local drafts that differ: $names" -ForegroundColor Yellow; exit 3 }
    Stop-Run 3 "Local drafts differ from the package: $names. Compare them; rerun with -AllowOverwriteDrafts to back them up and replace."
}
if ($Mode -eq 'Plan') { Write-Host 'PLAN ONLY: nothing was changed.' -ForegroundColor Green; exit 0 }

# ---------------------------------------------------------------- 4. backup + copy
$existing = @($plan | Where-Object { $_.State -ne 'NEW' })
if ($existing.Count -gt 0) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $backupDir = Join-Path $BackupRoot $stamp
    if (Test-Path -LiteralPath $backupDir) { Stop-Run 2 "Backup folder already exists: $backupDir" }
    foreach ($item in $existing) {
        $src = Repo-File $item.Rel
        $bak = Join-Path $backupDir ($item.Rel -replace '/', [System.IO.Path]::DirectorySeparatorChar)
        [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $bak))
        [System.IO.File]::Copy($src, $bak, $false)
        if ((Get-Sha $bak) -ne (Get-Sha $src)) { Stop-Run 2 "Backup verification failed for $($item.Rel)" }
    }
    Write-Host "Backup of $($existing.Count) existing file(s): $backupDir"
}
foreach ($item in $plan) {
    if ($item.State -eq 'SAME') { continue }
    $dst = Repo-File $item.Rel
    [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst))
    [System.IO.File]::Copy((Pkg-File $item.Rel), $dst, $true)
    if ((Get-Sha $dst) -ne (Get-Sha (Pkg-File $item.Rel))) { Stop-Run 2 "Copy verification failed for $($item.Rel)" }
}

# ---------------------------------------------------------------- 5. stage + verify index
[void](Git-Ok (@('add', '--') + $Files))
Verify-StagedIntegrity 'staged'
$check = Invoke-Git @('diff', '--cached', '--check')
if ($check.Code -ne 0) { Stop-Run 2 ("Whitespace check failed:`n" + $check.Out) }
Write-Host "`nSTAGED: 5 files in the index, nothing else changed. Review with: git diff --cached" -ForegroundColor Green
if ($Mode -eq 'Stage') { exit 0 }

# ---------------------------------------------------------------- 6. explicit confirmation
# -ConfirmPublish given (even empty) is the answer: only the exact word PUBLISH continues, nothing else prompts.
# Without it the user is asked interactively. If no interactive input exists (-NonInteractive host),
# the run is CANCELLED (exit 6). Only that specific Read-Host failure maps to CANCELLED; any other error propagates.
function Cancel-Run([string]$Why) {
    Write-Host ("CANCELLED: {0}. Files stay staged locally; nothing committed or pushed." -f $Why) -ForegroundColor Yellow
    exit 6
}
if ($PSBoundParameters.ContainsKey('ConfirmPublish')) {
    if ($ConfirmPublish -cne 'PUBLISH') { Cancel-Run '-ConfirmPublish is not PUBLISH' }
} else {
    $answer = $null
    try {
        $answer = Read-Host 'Type PUBLISH to commit and push these 5 files' -ErrorAction Stop
    } catch {
        $isNoInput = ($_.Exception -is [System.Management.Automation.PSInvalidOperationException]) -and
                     ($_.FullyQualifiedErrorId -like '*ReadHostCommand*')
        if (-not $isNoInput) { throw }
        Cancel-Run 'no interactive input available (use -ConfirmPublish PUBLISH for a non-interactive run)'
    }
    if ($answer -cne 'PUBLISH') { Cancel-Run 'confirmation was not PUBLISH' }
}

# ---------------------------------------------------------------- 7. re-sync before commit/push
if (((Git-Ok @('branch', '--show-current')).Trim()) -cne $Branch) { Stop-Run 2 'Branch changed before commit.' }
[void](Git-Ok @('fetch', '--no-tags', $Remote, "+refs/heads/${Branch}:refs/remotes/$Remote/$Branch"))
if ((Git-Ok @('rev-parse', 'HEAD')).Trim() -ne $ExpectedBase) { Stop-Run 2 'Local HEAD changed before commit.' }
if ((Git-Ok @('rev-parse', $remoteRef)).Trim() -ne $ExpectedBase) { Stop-Run 2 'Remote HEAD changed before commit. Nothing committed; files stay staged.' }
Verify-StagedIntegrity 'pre-commit'

# ---------------------------------------------------------------- 8. commit + push (no force)
[void](Git-Ok @('commit', '-m', $CommitMessage))
$newHead = (Git-Ok @('rev-parse', 'HEAD')).Trim()
if ((Git-Ok @('rev-parse', 'HEAD^')).Trim() -ne $ExpectedBase) { Stop-Run 2 'New commit parent is not the baseline.' }
$changed = @(Get-Lines (Git-Ok @('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD')))
if (-not (Same-Set $changed $Files)) { Stop-Run 2 'Commit contains unexpected paths. It was NOT pushed; inspect it locally.' }
foreach ($rel in $Files) {
    if ((Git-Ok @('rev-parse', "HEAD:$rel")).Trim() -ne (Pkg-Blob $rel)) { Stop-Run 2 "Commit blob for $rel differs from package. It was NOT pushed; inspect it locally." }
}
Write-Host "Committed: $newHead"

$push = Invoke-Git @('push', $Remote, "HEAD:refs/heads/$Branch")
if ($push.Code -ne 0) {
    Stop-Run 4 ("Push failed (exit {0}). Local commit {1} is kept, nothing deleted. git said: {2}" -f $push.Code, $newHead, $push.Err.Trim())
}

# ---------------------------------------------------------------- 9. independent remote verification
$ls = Invoke-Git @('ls-remote', $Remote, "refs/heads/$Branch")
if ($ls.Code -ne 0) { Stop-Run 5 'Push reported success but ls-remote failed; publication NOT confirmed.' }
$lsSha = (($ls.Out.Trim() -split '\s+') | Select-Object -First 1)
if ($lsSha -ne $newHead) { Stop-Run 5 "Remote branch is $lsSha, expected $newHead. Publication NOT confirmed." }
[void](Git-Ok @('fetch', '--no-tags', $Remote, "+refs/heads/${Branch}:refs/remotes/$Remote/$Branch"))
if (-not (Remote-Has-Package $remoteRef)) { Stop-Run 5 'Remote tree does not match the package. Publication NOT confirmed.' }

Write-Host "`nPUBLISHED and verified on remote: $newHead" -ForegroundColor Green
exit 0
