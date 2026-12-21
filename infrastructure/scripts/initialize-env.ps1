$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$templatePath = Join-Path $projectRoot ".env.example"
$environmentPath = Join-Path $projectRoot ".env"

if (Test-Path $environmentPath) {
    throw "A .env file already exists. It was left unchanged."
}

if (-not (Test-Path $templatePath)) {
    throw "Environment template not found: $templatePath"
}

function New-UrlSafeSecret {
    param([int]$ByteCount)

    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $bytes = New-Object byte[] $ByteCount
        $generator.GetBytes($bytes)
        return [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
    }
    finally {
        $generator.Dispose()
    }
}

$content = Get-Content -Raw $templatePath
$content = $content.Replace(
    "replace-with-a-long-random-secret",
    (New-UrlSafeSecret -ByteCount 50)
)
$content = $content.Replace(
    "replace-with-a-local-database-password",
    (New-UrlSafeSecret -ByteCount 32)
)
Set-Content -Path $environmentPath -Value $content -NoNewline
Write-Output "Created $environmentPath with unique local development secrets."
