param(
    [Parameter(Mandatory)][string]$MayaExe,
    [Parameter(Mandatory)][string]$EvidenceDir,
    [string]$ClearRelease,
    [switch]$VerifyInstalledClearSource,
    [double]$Scale=1
)
$ErrorActionPreference = 'Stop'
$EvidenceDir = [IO.Path]::GetFullPath($EvidenceDir)
$info = [Diagnostics.ProcessStartInfo]::new()
$info.FileName = (Resolve-Path -LiteralPath $MayaExe).Path
$info.UseShellExecute = $false
$info.WorkingDirectory = $PSScriptRoot
$profile = Join-Path $EvidenceDir "profile-$Scale"
$prefs = Join-Path $profile '2026/prefs'
New-Item -ItemType Directory -Force $prefs | Out-Null
Set-Content (Join-Path $prefs 'MayaInterfaceScalingConfig') @("interfaceScalingMode 1", "interfaceScalingValue $($Scale.ToString([cultureinfo]::InvariantCulture))") -Encoding ascii
$info.Environment['MAYA_APP_DIR'] = $profile
$info.Environment['MAYA_SKIP_USERSETUP_PY'] = '1'
$info.Environment['MAYA_SCRIPT_PATH'] = ''
$info.Environment['MAYA_MODULE_PATH'] = ''

$info.Environment['UV_P02_WORK'] = $EvidenceDir
$info.Environment['UV_P02_QA'] = $PSScriptRoot
if ($ClearRelease) { $info.Environment['UV_P02_CLEAR'] = (Resolve-Path -LiteralPath $ClearRelease).Path }
if ($VerifyInstalledClearSource) { $info.Environment['UV_P02_VERIFY_INSTALLED'] = '1' }
$info.Environment['UV_P02_SCALE'] = "$Scale"
$qa = (Join-Path $PSScriptRoot 'gui.py').Replace('\','/')
$info.ArgumentList.Add('-noAutoloadPlugins')
$info.ArgumentList.Add('-command')
$info.ArgumentList.Add(('python("exec(compile(open(''{0}'', encoding=''utf-8-sig'').read(), ''{0}'', ''exec''))")' -f $qa))
[Diagnostics.Process]::Start($info).Id
