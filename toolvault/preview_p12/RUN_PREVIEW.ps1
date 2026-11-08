param([string]$Python, [int]$Port = 0)
$ErrorActionPreference = 'Stop'
if (-not $Python) {
    $previewCandidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe')
    )
    $Python = $previewCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (-not $Python -or -not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw 'Pass -Python with the absolute path to ordinary CPython 3.11+ (not Maya/mayapy). No packages are required.'
}
if ([IO.Path]::GetFileName($Python) -match '^(maya|mayapy)(\.exe)?$') {
    throw 'This preview uses ordinary CPython only. Do not launch Maya or mayapy.'
}
& $Python -I -B (Join-Path $PSScriptRoot 'serve.py') --port $Port --open-browser
exit $LASTEXITCODE
