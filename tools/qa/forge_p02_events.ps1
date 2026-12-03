param([Parameter(Mandatory)][string]$Since,[Parameter(Mandatory)][string]$Until)
$ErrorActionPreference='Stop'
$from=[DateTimeOffset]::Parse($Since).LocalDateTime
$to=[DateTimeOffset]::Parse($Until).LocalDateTime
$rows=@()
foreach ($channel in 'System','Application') {
    try { $events=Get-WinEvent -FilterHashtable @{LogName=$channel;StartTime=$from;EndTime=$to} -ErrorAction Stop }
    catch {
        if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { continue }
        throw
    }
    foreach ($e in $events) {
        $gpu=$channel -eq 'System' -and $e.ProviderName -in 'Display','nvlddmkm','Microsoft-Windows-DxgKrnl','Microsoft-Windows-Resource-Exhaustion-Detector' -and $e.Level -in 1,2,3
        $maya=$channel -eq 'Application' -and $e.Id -in 1000,1001,1002 -and @($e.Properties | Where-Object { [string]$_.Value -match '(?i)maya\.exe|nvoglv64\.dll' }).Count -gt 0
        if ($gpu -or $maya) {
            $rows+=@{utc=$e.TimeCreated.ToUniversalTime().ToString('o');log=$channel;provider=$e.ProviderName;id=$e.Id;record=$e.RecordId}
        }
    }
}
ConvertTo-Json -InputObject @($rows) -Compress
