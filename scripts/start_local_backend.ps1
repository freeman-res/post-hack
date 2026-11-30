$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pgDir = Join-Path $projectRoot '.local_pg'
$pgCtl = 'C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe'
$python = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $pgDir)) { throw 'Local PostgreSQL cluster is missing.' }
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot '.env'))) { throw '.env is missing.' }

Set-Location -LiteralPath $projectRoot
$postgresAvailable = $false
$probe = [System.Net.Sockets.TcpClient]::new()
try {
    $probe.Connect('127.0.0.1', 55443)
    $postgresAvailable = $true
} catch [System.Net.Sockets.SocketException] {
    $postgresAvailable = $false
} finally {
    $probe.Dispose()
}
if (-not $postgresAvailable) {
    & $pgCtl -D $pgDir -o '-h 127.0.0.1 -p 55443' -l (Join-Path $pgDir 'server.log') start
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL could not start.' }
}

Write-Host 'PostgreSQL: 127.0.0.1:55443 (post_hack_demo)'
Write-Host 'FastAPI: http://127.0.0.1:8000/docs'
Write-Host 'Press Ctrl+C to stop FastAPI.'
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
