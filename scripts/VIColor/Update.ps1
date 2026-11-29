param([switch]$Rollback)
$ErrorActionPreference = 'Stop'
$pythonDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Adobe\Adobe Substance 3D Painter\python'
$target = Join-Path $pythonDir 'plugins\vi_color.py'
$backup = Join-Path $pythonDir 'vi_color_backups\vi_color_P01_1.py.bak'
$release = Join-Path $PSScriptRoot 'vi_color.py'
$before = '9B6F5CCC593D36CF5564F231B7609D679F54D6C2A3AF5B5AEC6F11EDDCE534F9'
$after = '6221932291515D53CDA66CCDB66BEF4166E8E3C732A6CD3BB819F6F23E1D2BAA'
$testedPreview = 'FCB6624C010D929F18A4D415DEB008F5D2B05D8298D901EEB754336A7D2CAC05'
$expectedCore = 'BFE4584ED10E167BAEF73050E0957266C95B9A5547B8F3766B0ED2FFDFA12B46'
function HashOf($path) { (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash }
function RequireClosed {
    if (Get-Process -Name '*Substance*Painter*' -ErrorAction SilentlyContinue) {
        throw 'Save your project and close Substance Painter.'
    }
}
RequireClosed
if ((HashOf (Join-Path $pythonDir 'modules\vi_color_core.py')) -ne $expectedCore) { throw 'Unexpected installed core.' }
$current = HashOf $target
if ($current -notin @($before, $after, $testedPreview)) { throw 'Unknown installed VI Color plugin.' }
if ($Rollback) {
    if ($current -eq $before) { Write-Output 'P01.1 already installed'; return }
    $source = $backup
    $expected = $before
} else {
    if ((HashOf $release) -ne $after) { throw 'Release checksum mismatch.' }
    if (!(Test-Path -LiteralPath $backup)) {
        if ($current -ne $before) { throw 'Missing P01.1 backup.' }
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($backup)) | Out-Null
        [IO.File]::Copy($target, $backup, $false)
    }
    if ((HashOf $backup) -ne $before) { throw 'P01.1 backup checksum mismatch.' }
    if ($current -eq $after) { Write-Output 'P01.2 already installed'; return }
    $source = $release
    $expected = $after
}
if ((HashOf $source) -ne $expected) { throw 'Source checksum mismatch.' }
$staged = Join-Path ([IO.Path]::GetDirectoryName($target)) ([IO.Path]::GetRandomFileName())
try {
    [IO.File]::Copy($source, $staged)
    if ((HashOf $staged) -ne $expected) { throw 'Staging checksum mismatch.' }
    RequireClosed
    if ((HashOf $target) -ne $current) { throw 'Installed plugin changed during update.' }
    # The same-volume replacement is atomic. Keep the verified backup outside plugins.
    $nullString = [System.Management.Automation.Language.NullString]::Value
    [IO.File]::Replace($staged, $target, $nullString)
    if ((HashOf $target) -ne $expected) { throw 'Installed checksum mismatch.' }
    Write-Output "Installed $expected"
} finally {
    if ([IO.File]::Exists($staged)) { [IO.File]::Delete($staged) }
}
