# Prepared for separately authorized G4. Never run during I-1.
[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][string]$MayaExe,
 [Parameter(Mandatory=$true)][string]$SystemPython,
 [Parameter(Mandatory=$true)][string]$EvidenceRoot,
 [switch]$FridayAuthorizedG4
)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
if (-not $FridayAuthorizedG4) { throw 'Separate Friday G4 authorization is required.' }
$taskRepo=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$taskMaya=(Resolve-Path -LiteralPath $MayaExe).Path
$taskPython=(Resolve-Path -LiteralPath $SystemPython).Path
if ([IO.Path]::GetFileName($taskMaya) -ne 'maya.exe') { throw 'Expected explicit Maya GUI executable.' }
if ([IO.Path]::GetFileName($taskPython) -match 'maya') { throw 'Prepare store using system Python, not mayapy.' }
if (Test-Path -LiteralPath $EvidenceRoot) { throw 'EvidenceRoot must be new.' }
$taskEvidence=[IO.Path]::GetFullPath($EvidenceRoot)
New-Item -ItemType Directory -Path $taskEvidence | Out-Null
$taskProfile=Join-Path $taskEvidence "TV-EXP01-Профиль ünï '"
$taskTemporary=Join-Path $taskEvidence "TEMP кириллица '"
New-Item -ItemType Directory -Path $taskProfile,$taskTemporary | Out-Null
$taskDefaultProfile=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'maya'
function Get-UserManifest {
 $taskEntries=@()
 if (Test-Path -LiteralPath $taskDefaultProfile) {
  foreach ($taskFile in Get-ChildItem -LiteralPath $taskDefaultProfile -File -Recurse -Force) {
   if (($taskFile.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Review reparse points before G4.' }
   $taskEntries += [ordered]@{name=$taskFile.FullName.Substring($taskDefaultProfile.Length);size=$taskFile.Length;
    mtime=$taskFile.LastWriteTimeUtc.ToString('o');sha256=(Get-FileHash -LiteralPath $taskFile.FullName -Algorithm SHA256).Hash}
  }
 }
 ConvertTo-Json -Depth 4 -InputObject @($taskEntries | Sort-Object {$_.name})
}
$taskBefore=Get-UserManifest
[IO.File]::WriteAllText((Join-Path $taskEvidence 'user-manifest-before.json'),$taskBefore)
$taskKeys='MAYA_APP_DIR','MAYA_MODULE_PATH','MAYA_SHELF_PATH','MAYA_SKIP_USERSETUP_PY','TOOLVAULT_NATIVE_ROOT','TOOLVAULT_NATIVE_STORE_ROOT','TOOLVAULT_NATIVE_STORE_ID','TEMP','TMP'
$taskPrevious=@{}
foreach ($taskKey in $taskKeys) { $taskPrevious[$taskKey]=[Environment]::GetEnvironmentVariable($taskKey,'Process') }
try {
 $env:TEMP=$taskTemporary; $env:TMP=$taskTemporary
 $taskSetup=@'
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from toolvault.core.generation_store import GenerationStore
from tests.test_toolvault_generation_store import synthetic_batch
store=GenerationStore.create()
store.ingest(synthetic_batch())
print(json.dumps(dict(root=str(store.root),store_id=store.store_id)))
'@
 $taskStore=(& $taskPython -I -B -X utf8 -c $taskSetup $taskRepo | ConvertFrom-Json)
 $env:MAYA_APP_DIR=$taskProfile
 $env:MAYA_MODULE_PATH=Join-Path $taskRepo 'maya_module'
 $env:MAYA_SHELF_PATH=Join-Path $taskRepo 'maya_module/shelves'
 $env:MAYA_SKIP_USERSETUP_PY='1'
 $env:TOOLVAULT_NATIVE_ROOT=$taskRepo
 $env:TOOLVAULT_NATIVE_STORE_ROOT=$taskStore.root
 $env:TOOLVAULT_NATIVE_STORE_ID=$taskStore.store_id
 # A visible Maya window is intentional only after explicit G4 authorization.
 $taskGui=Start-Process -FilePath $taskMaya -ArgumentList '-noAutoloadPlugins' -PassThru
 $taskGui.WaitForExit()
} finally {
 foreach ($taskKey in $taskKeys) { [Environment]::SetEnvironmentVariable($taskKey,$taskPrevious[$taskKey],'Process') }
 $taskAfter=Get-UserManifest
 [IO.File]::WriteAllText((Join-Path $taskEvidence 'user-manifest-after.json'),$taskAfter)
 if ($taskBefore -cne $taskAfter) { throw 'User manifest changed: STOP G4; preserve evidence.' }
}
Write-Output 'G4 session ended. Inspect evidence; this script grants no ACCEPT.'
