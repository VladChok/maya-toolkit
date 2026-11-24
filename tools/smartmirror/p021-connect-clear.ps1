param(
    [ValidateSet('Stage','Activate','Rollback')][string]$Action = 'Stage',
    [string]$ClearRoot = 'E:\CLEAR'
)
$ErrorActionPreference = 'Stop'
$clear = (Resolve-Path -LiteralPath $ClearRoot).Path
$pointer = Join-Path $clear 'clear_working_release.json'
$backup = Join-Path $PSScriptRoot 'p021-pointer.before.json'
$archive = Join-Path $PSScriptRoot 'SmartMirror-P02.1-release.zip'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($archive)
try {
    $entry = $zip.GetEntry('manifest.json')
    if ($null -eq $entry) { throw 'Release archive has no manifest.' }
    $stream = $entry.Open()
    $buffer = [IO.MemoryStream]::new()
    try {
        $stream.CopyTo($buffer)
        $buffer.Position = 0
        $sha = (Get-FileHash -InputStream $buffer).Hash.ToLowerInvariant()
        $manifest = [Text.Encoding]::UTF8.GetString($buffer.ToArray()) | ConvertFrom-Json
    } finally {
        $buffer.Dispose()
        $stream.Dispose()
    }
} finally {
    $zip.Dispose()
}
$base = Get-Content -LiteralPath $backup -Raw | ConvertFrom-Json
$original = [IO.File]::ReadAllBytes($backup)
if ($manifest.commit -cne 'SMART_MIRROR_P02_1' -or $manifest.base_manifest -cne $base.manifest_sha256) {
    throw 'Unexpected Smart Mirror release manifest.'
}
$releaseRoot = Join-Path $clear "releases/clear-smart-mirror-p021-$($sha.Substring(0,12))"
$encoding = [Text.UTF8Encoding]::new($false)
$updated = $encoding.GetBytes((@{
    release_root = $releaseRoot
    state_root = $base.state_root
    manifest_sha256 = $sha
} | ConvertTo-Json -Compress) + [Environment]::NewLine)

function Test-Release([string]$Folder) {
    $installedManifest = Join-Path $Folder 'manifest.json'
    if ((Get-FileHash -LiteralPath $installedManifest).Hash -ine $sha) {
        throw 'Release manifest checksum mismatch.'
    }
    foreach ($item in $manifest.files.PSObject.Properties) {
        if ($item.Name -notmatch '^(SmartMirror|clear)/[a-zA-Z0-9_/.-]+$' -or
            ($item.Name -split '/') -contains '..') { throw 'Invalid release path.' }
        $path = Join-Path $Folder $item.Name
        if ((Get-FileHash -LiteralPath $path).Hash -ine $item.Value) {
            throw "Checksum mismatch for $($item.Name)"
        }
    }
}

if ($Action -eq 'Stage') {
    if (-not (Test-Path -LiteralPath $releaseRoot)) {
        $staging = Join-Path (Split-Path $releaseRoot) ('.smart-mirror-p021-' + [guid]::NewGuid().ToString('N'))
        Expand-Archive -LiteralPath $archive -DestinationPath $staging
        Test-Release $staging
        Move-Item -LiteralPath $staging -Destination $releaseRoot
    }
    Test-Release $releaseRoot
    Write-Output $releaseRoot
    return
}

$current = [IO.File]::ReadAllBytes($pointer)
$currentConfig = $encoding.GetString($current) | ConvertFrom-Json
if ($Action -eq 'Activate') {
    Test-Release $releaseRoot
    if ($currentConfig.manifest_sha256 -ceq $sha -and $currentConfig.release_root -ieq $releaseRoot -and
        $currentConfig.state_root -ieq $base.state_root) { return }
    if ([Convert]::ToBase64String($current) -cne [Convert]::ToBase64String($original)) {
        throw 'Active CLEAR pointer changed after the backup.'
    }
    $next = $updated
} else {
    if ([Convert]::ToBase64String($current) -ceq [Convert]::ToBase64String($original)) { return }
    if ($currentConfig.manifest_sha256 -cne $sha -or $currentConfig.release_root -ine $releaseRoot -or
        $currentConfig.state_root -ine $base.state_root) {
        throw 'Active CLEAR pointer is not the staged P02.1 release.'
    }
    $next = $original
}
$temp = Join-Path $clear ('.smart-mirror-p021-pointer-' + [guid]::NewGuid().ToString('N') + '.tmp')
try {
    [IO.File]::WriteAllBytes($temp,$next)
    if ([Convert]::ToBase64String([IO.File]::ReadAllBytes($pointer)) -cne [Convert]::ToBase64String($current)) {
        throw 'CLEAR pointer changed during the operation.'
    }
    [IO.File]::Replace($temp,$pointer,[NullString]::Value)
} finally {
    if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp }
}
Get-Content -LiteralPath $pointer -Raw
