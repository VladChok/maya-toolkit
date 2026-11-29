param([Parameter(Mandatory=$true)][string]$Project,
      [string]$TrialLibrary=(Join-Path $env:LOCALAPPDATA 'VI/Color/trials/P02.2'))
$ErrorActionPreference='Stop'
$source=Get-Item -LiteralPath $Project
if ($source.Extension -ine '.spp' -or $source.PSIsContainer) { throw 'Select a saved Painter .spp project.' }
$app=Join-Path $env:ProgramFiles 'Adobe/Adobe Substance 3D Painter/Adobe Substance 3D Painter.exe'
$pythonRoot=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Adobe/Adobe Substance 3D Painter/python'
$expected=@{
    'plugins/vi_color.py'='6221932291515d53cda66ccdb66bef4166e8e3c732a6cd3bb819f6f23e1d2baa'
    'modules/vi_color_core.py'='bfe4584ed10e167baef73050e0957266c95b9a5547b8f3766b0ed2ffdfa12b46'
}
foreach($item in $expected.GetEnumerator()){
    if ((Get-FileHash -LiteralPath (Join-Path $pythonRoot $item.Key)).Hash -ine $item.Value){throw 'Installed P01.2 foundation differs from the accepted release.'}
}
$session=Join-Path ([IO.Path]::GetTempPath()) ('VI-Color-P022-'+[guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($session) | Out-Null
$copy=Join-Path $session ($source.BaseName+'-Trial.spp')
[IO.File]::Copy($source.FullName,$copy)
$library=Join-Path ([IO.Path]::GetFullPath($TrialLibrary)) 'palette-v1.json'
$original=Join-Path $env:LOCALAPPDATA 'VI/Color/palette-v1.json'
if ([IO.Path]::GetFullPath($original) -ieq $library){throw 'Choose a separate trial library.'}
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($library)) | Out-Null
if (!(Test-Path -LiteralPath $library) -and (Test-Path -LiteralPath $original)){
    $seed=Join-Path ([IO.Path]::GetDirectoryName($library)) ([guid]::NewGuid().ToString('N')+'.tmp')
    try {
        [IO.File]::Copy($original,$seed)
        try {[IO.File]::Move($seed,$library)} catch [IO.IOException] {if (!(Test-Path -LiteralPath $library)){throw}}
    } finally {if ([IO.File]::Exists($seed)){[IO.File]::Delete($seed)}}
}
$priorPath=$env:SUBSTANCE_PAINTER_PLUGINS_PATH
$priorLibrary=$env:VI_COLOR_TRIAL_PALETTE
try {
    $runtime=Join-Path $PSScriptRoot 'runtime'
    $env:SUBSTANCE_PAINTER_PLUGINS_PATH=if($priorPath){"$runtime;$priorPath"}else{$runtime}
    $env:VI_COLOR_TRIAL_PALETTE=$library
    Start-Process -FilePath $app -ArgumentList ('"'+$copy+'"') -WindowStyle Normal
    Write-Output "Trial project: $copy"
    Write-Output "Trial color library: $library"
} finally {
    $env:SUBSTANCE_PAINTER_PLUGINS_PATH=$priorPath
    $env:VI_COLOR_TRIAL_PALETTE=$priorLibrary
}

