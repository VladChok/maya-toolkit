param(
    [Parameter(Mandatory=$true)][string]$LibraryRoot,
    [Parameter(Mandatory=$true)][string]$PythonExe,
    [switch]$Initialize
)
$ErrorActionPreference = 'Stop'
if (-not [System.IO.Path]::IsPathRooted($LibraryRoot)) { throw 'LibraryRoot must be an explicit absolute directory.' }
if (-not [System.IO.Path]::IsPathRooted($PythonExe) -or -not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) { throw 'PythonExe must identify the ordinary desktop CPython executable.' }
if ([System.IO.Path]::GetFileNameWithoutExtension($PythonExe) -in @('maya','mayapy')) { throw 'Do not launch this desktop manager through Maya or mayapy.' }
$repositoryRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
Push-Location -LiteralPath $repositoryRoot
try {
    $desktopArguments = @('-B','-m','toolvault.managed_p13.desktop','--library-root',$LibraryRoot)
    if ($Initialize) { $desktopArguments += '--initialize' }
    & $PythonExe @desktopArguments
    if ($LASTEXITCODE -ne 0) { throw "ToolVault desktop exited with code $LASTEXITCODE" }
} finally {
    Pop-Location
}
