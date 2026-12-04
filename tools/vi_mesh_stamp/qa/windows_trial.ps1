# Run from an interactive session on the Maya workstation.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Output,
    [string]$MayaBin = 'E:/apps/Maya_2026/Maya2026/bin'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$room = [System.IO.Path]::GetFullPath($Output)
$maya = (Resolve-Path (Join-Path $MayaBin 'maya.exe')).Path
$mayapy = (Resolve-Path (Join-Path $MayaBin 'mayapy.exe')).Path
if (Test-Path -LiteralPath $room) { throw "Use a new results directory: $room" }
New-Item -ItemType Directory -Path $room | Out-Null
Push-Location $root
try {
    $revision = git rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw "Could not identify the checkout" }
    $changes = @(git status --porcelain)
    $offlineLog = Join-Path $room 'offline.txt'
    $exactLog = Join-Path $room 'native.txt'
    $guiLog = Join-Path $room 'viewport.txt'
    & py -3 -B -m unittest discover -s tests -p test_vi_mesh_stamp.py -v *> $offlineLog
    $offline = $LASTEXITCODE
    # Keep user paths out of the shell command line. Python owns process isolation.
    & py -3 -B tools/vi_mesh_stamp/qa/trial.py --mayapy $mayapy --output (Join-Path $room 'exact') *> $exactLog
    $exact = $LASTEXITCODE
    & py -3 -B -m tools.vi_mesh_stamp.qa.gui --maya $maya --output (Join-Path $room 'gui') *> $guiLog
    $gui = $LASTEXITCODE
    $video = Test-Path -LiteralPath (Join-Path $room 'gui/brush.mp4')
    $result = [ordered]@{ commit = "$revision"; local_changes = $changes; offline_exit = $offline;
        exact_forge_exit = $exact; gui_exit = $gui; video = $video }
    $result | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $room 'run.json')
    $result | Format-List
    if ($offline -ne 0 -or $exact -ne 0 -or $gui -ne 0 -or !$video) { exit 1 }
} finally {
    Pop-Location
}
