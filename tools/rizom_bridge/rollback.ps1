param([Parameter(Mandatory)][string]$Target)
$ErrorActionPreference='Stop'
$manifest=Get-Content (Join-Path $PSScriptRoot 'manifest.json') -Raw | ConvertFrom-Json
$root=Join-Path ([IO.Path]::GetTempPath()) ('rizom-rollback-'+[Guid]::NewGuid().ToString('N'))
$to=Join-Path $root 'P021'
$names=@('RizomUVBridge.py','link_worker.py')
Expand-Archive -LiteralPath (Join-Path $PSScriptRoot 'p02.1-rollback.zip') -DestinationPath $to
foreach ($name in $names) {
    if ((Get-FileHash -LiteralPath (Join-Path $to $name)).Hash -ne $manifest.rollback_p02_1.$name) {
        throw "Rollback SHA-256 mismatch for $name"
    }
    if ((Get-FileHash -LiteralPath (Join-Path $Target $name)).Hash -ne $manifest.files.$name) {
        throw "Unexpected installed SHA-256 for $name"
    }
}
$changed=[ordered]@{}
try {
    foreach ($name in $names) {
        $path=Join-Path $Target $name
        $tmp=Join-Path $Target ('.rizom-'+[Guid]::NewGuid().ToString('N')+'.tmp')
        $displaced=Join-Path $root ('displaced-'+[Guid]::NewGuid().ToString('N')+'.py')
        try {
            Copy-Item -LiteralPath (Join-Path $to $name) -Destination $tmp
            [IO.File]::Replace($tmp,$path,$displaced)
            $changed[$path]=$displaced
            if ((Get-FileHash -LiteralPath $path).Hash -ne (Get-FileHash -LiteralPath (Join-Path $to $name)).Hash) {
                throw "Installed SHA-256 mismatch for $name"
            }
        } finally {
            if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp }
        }
    }
} catch {
    foreach ($path in $changed.Keys) {
        $failed=Join-Path $root ('failed-'+[Guid]::NewGuid().ToString('N')+'.py')
        [IO.File]::Replace($changed[$path],$path,$failed)
    }
    throw
}
foreach ($name in $names) { Get-FileHash -LiteralPath (Join-Path $Target $name) }
