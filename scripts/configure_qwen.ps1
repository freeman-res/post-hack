param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Model,
    [string]$BaseUrl = 'http://127.0.0.1:11434/v1',
    [ValidateRange(1, 600)]
    [int]$TimeoutSeconds = 120
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $projectRoot '.env'
$newFile = -not (Test-Path -LiteralPath $envPath)

if ($BaseUrl -notmatch '^https?://[^\s]+/v1/?$') {
    throw 'BaseUrl must end in /v1 (for example http://127.0.0.1:11434/v1).'
}
if ($Model -match '[\r\n]') {
    throw 'Model name must be a single line.'
}

if ($newFile) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $secretBytes = New-Object byte[] 48
        $rng.GetBytes($secretBytes)
        $secret = [Convert]::ToBase64String($secretBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
    } finally {
        $rng.Dispose()
    }
    $lines = @(
        'DATABASE_URL=sqlite:///./post_hack.db',
        "SECRET_KEY=$secret",
        'ENVIRONMENT=development'
    )
} else {
    $lines = @(Get-Content -LiteralPath $envPath -Encoding UTF8)
}

$updates = [ordered]@{
    'AI_BASE_URL' = $BaseUrl.TrimEnd('/')
    'AI_MODEL' = $Model
    'AI_TIMEOUT_SECONDS' = [string]$TimeoutSeconds
}
foreach ($key in @($updates.Keys)) {
    $value = $updates[$key]
    $found = $false
    for ($index = 0; $index -lt $lines.Count; $index++) {
        if ($lines[$index] -match "^\s*$key\s*=") {
            $lines[$index] = "$key=$value"
            $found = $true
        }
    }
    if (-not $found) { $lines += "$key=$value" }
}

$encoding = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($envPath, (($lines -join "`n") + "`n"), $encoding)
if ($newFile) {
    Write-Host 'Created .env with a local SQLite database and a random SECRET_KEY.'
} else {
    Write-Host 'Updated only AI_BASE_URL, AI_MODEL and AI_TIMEOUT_SECONDS in the existing .env.'
}
Write-Host "Model: $Model"
Write-Host "Endpoint: $($updates['AI_BASE_URL'])"
Write-Host 'Restart FastAPI to load the updated settings.'
