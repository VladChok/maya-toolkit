#requires -Version 5.1
<#
.SYNOPSIS
  Collect Maya script candidates into a local ZIP for SOURCE_RECOVERY_I.
.DESCRIPTION
  Offline only. Does NOT execute Maya scripts or upload to GitHub.
  Inspect the ZIP and review.csv before sharing or committing any content.
#>
[CmdletBinding()]
param(
    [string]$MayaRoot = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'maya\2026'),
    [string]$OutputRoot = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'MayaRecoveryIntake')
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $MayaRoot -PathType Container)) {
    throw "Maya folder not found. Set -MayaRoot explicitly."
}
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$bundle = Join-Path $OutputRoot ("maya-source-" + $stamp)
$stage = Join-Path $bundle 'files'
New-Item -ItemType Directory -Force -Path $stage | Out-Null

$roots = @(
    @{ name='scripts'; path=(Join-Path $MayaRoot 'scripts') },
    @{ name='modules'; path=(Join-Path $MayaRoot 'modules') },
    @{ name='shelves'; path=(Join-Path $MayaRoot 'prefs\shelves') },
    @{ name='icons'; path=(Join-Path $MayaRoot 'prefs\icons') }
)
$codeExt = @('.py','.mel','.ogsfx','.hlsl','.glsl','.mod')
$imageExt = @('.png','.svg','.xpm','.ico')
$maxBytes = 2MB
$flags = '(?i)(api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|private[_-]?key|license[_-]?key|serial[_-]?number|C:\\Users\\|[A-Z]:\\Users\\|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})'
$blockedPath = '(?i)(^|[\\/])(__pycache__|site-packages|node_modules|\.git|cache|autosave|backups?|licenses?|keyfiles?|tokens?|secrets?|vendor|third_party)([\\/]|$)'
$blockedName = '(?i)(license|serial|activation|credential|secret|token|password|\.env)'
$rows = New-Object System.Collections.Generic.List[object]

foreach ($root in $roots) {
    if (-not (Test-Path -LiteralPath $root.path -PathType Container)) { continue }
    $prefix = (Get-Item -LiteralPath $root.path).FullName.TrimEnd('\')
    $files = Get-ChildItem -LiteralPath $prefix -Recurse -File -Force -ErrorAction SilentlyContinue
    foreach ($file in $files) {
        $rel = $file.FullName.Substring($prefix.Length).TrimStart('\')
        $key = ($root.name + '/' + $rel.Replace('\','/'))
        $ext = $file.Extension.ToLowerInvariant()
        if (($ext -notin $codeExt) -and (($root.name -ne 'icons') -or ($ext -notin $imageExt))) { continue }

        $reason = ''
        if ($file.FullName -match $blockedPath -or $file.Name -match $blockedName) { $reason='excluded_name_or_directory' }
        elseif (($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { $reason='symlink_or_reparse_point' }
        elseif ($file.Length -gt $maxBytes) { $reason='over_size_limit' }
        elseif ($ext -eq '.mod') { $reason='module_descriptor_requires_manual_path_review' }
        elseif ($root.name -eq 'icons') { $reason='image_asset_requires_rights_review' }
        else {
            try {
                $body = [IO.File]::ReadAllText($file.FullName)
                if ($body -match $flags) { $reason='possible_sensitive_content' }
            } catch { $reason='unreadable_source' }
        }

        $status = if ($reason) { 'HOLD' } else { 'STAGED_REVIEW_REQUIRED' }
        $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        if (-not $reason) {
            $target = Join-Path (Join-Path $stage $root.name) $rel
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item -LiteralPath $file.FullName -Destination $target
        }
        $rows.Add([pscustomobject]@{
            relative_path=$key; sha256=$hash; bytes=$file.Length
            status=$status; reason=$reason
        })
    }
}
$csv = Join-Path $bundle 'review.csv'
$rows | Export-Csv -LiteralPath $csv -NoTypeInformation -Encoding UTF8
$zip = Join-Path $OutputRoot ("maya-source-" + $stamp + ".zip")
Compress-Archive -Path (Join-Path $bundle '*') -DestinationPath $zip -CompressionLevel Optimal
Write-Host "Local ZIP: $zip"
Write-Host ("Candidates: {0}; staged: {1}; held: {2}" -f $rows.Count, @($rows | Where-Object status -eq 'STAGED_REVIEW_REQUIRED').Count, @($rows | Where-Object status -eq 'HOLD').Count)
Write-Host "Review the ZIP manually. Files are not licensed for redistribution merely because they were found."
Write-Host "No GitHub upload occurred."
