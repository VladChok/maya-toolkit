[CmdletBinding()]
param([Parameter(Mandatory)][string]$Suite,[Parameter(Mandatory)][string]$Historical)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Suite).Path
$prior = Get-Item -LiteralPath (Join-Path $Historical 'launch.json')
$owned = (Get-Content -LiteralPath $prior.FullName -Raw | ConvertFrom-Json).owned_pid
$from = $prior.LastWriteTime.AddMinutes(-6)
$until = $prior.LastWriteTime.AddMinutes(1)
# Verify availability before treating an empty event query as an empty result.
$null = Get-WinEvent -ListLog Application
$null = Get-WinEvent -ListLog System
function Read-Window($filter) {
    try { Get-WinEvent -FilterHashtable $filter -ErrorAction Stop }
    catch { if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') { throw } }
}
$app = @()
foreach ($e in (Read-Window @{LogName='Application';Id=1000,1001;StartTime=$from;EndTime=$until})) {
    $v = @($e.Properties | ForEach-Object Value)
    if ($e.Id -eq 1000 -and $v[0] -eq 'maya.exe' -and [Convert]::ToInt32($v[8],16) -eq $owned) {
        $app += @{utc=$e.TimeCreated.ToUniversalTime().ToString('o');event=$e.Id;record=$e.RecordId;app=$v[0];
                 version=$v[1];module=$v[3];module_version=$v[4];exception=$v[6];offset=$v[7];pid=$owned}
    } elseif ($e.Id -eq 1001 -and $v[5] -eq 'maya.exe' -and $v[8] -eq 'nvoglv64.dll' -and $v[12] -eq 'c0000409') {
        $app += @{utc=$e.TimeCreated.ToUniversalTime().ToString('o');event=$e.Id;record=$e.RecordId;type=$v[2];
                 app=$v[5];version=$v[6];module=$v[8];module_version=$v[9];offset=$v[11];exception=$v[12];additional_data=$v[13]}
    }
}
if ($app.Count -ne 2) {throw 'Historical Application Error and WER pair unavailable'}
ConvertTo-Json -InputObject $app -Depth 4 | Set-Content -LiteralPath (Join-Path $root 'windows-events.json') -Encoding utf8
$system = @(Read-Window @{LogName='System';StartTime=$from;EndTime=$until} | Where-Object {
    $_.ProviderName -in 'Display','nvlddmkm','Microsoft-Windows-Resource-Exhaustion-Detector'
} | ForEach-Object { @{provider=$_.ProviderName;utc=$_.TimeCreated.ToUniversalTime().ToString('o');id=$_.Id} })
ConvertTo-Json -InputObject $system -Depth 4 | Set-Content -LiteralPath (Join-Path $root 'windows-system.json') -Encoding utf8
$results = @()
foreach ($fixture in (Get-ChildItem -LiteralPath $root -Directory)) {
    $entered = Join-Path $fixture.FullName 'GO.json'
    $exited = Join-Path $fixture.FullName 'launch.json'
    if (-not (Test-Path -LiteralPath $entered) -or -not (Test-Path -LiteralPath $exited)) { continue }
    $child = (Get-Content -LiteralPath $entered -Raw | ConvertFrom-Json).child_pid
    $start = (Get-Item -LiteralPath $entered).LastWriteTime.AddSeconds(-2)
    $end = (Get-Item -LiteralPath $exited).LastWriteTime.AddSeconds(2)
    $faults = @(foreach ($event in (Read-Window @{LogName='Application';Id=1000;StartTime=$start;EndTime=$end})) {
        $v = @($event.Properties | ForEach-Object Value)
        if ($v[0] -eq 'maya.exe' -and [Convert]::ToInt32($v[8],16) -eq $child) {
            @{id=$event.Id;module=$v[3];exception=$v[6];offset=$v[7];utc=$event.TimeCreated.ToUniversalTime().ToString('o')}
        }
    })
    $display = @(Read-Window @{LogName='System';Id=4101;StartTime=$start;EndTime=$end} |
        Where-Object ProviderName -eq 'Display' | ForEach-Object {$_.TimeCreated.ToUniversalTime().ToString('o')})
    $results += @{fixture=$fixture.Name;pid=$child;start=$start.ToUniversalTime().ToString('o');
                  end=$end.ToUniversalTime().ToString('o');maya_application_errors=$faults;display_resets=$display}
}
ConvertTo-Json -InputObject $results -Depth 6 | Set-Content -LiteralPath (Join-Path $root 'events-during-qa.json') -Encoding utf8
Write-Output ('Event windows: '+$results.Count)
