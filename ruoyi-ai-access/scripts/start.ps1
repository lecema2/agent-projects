$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
docker info --format "{{.ServerVersion}}"
if ($LASTEXITCODE -ne 0) { throw "Start Docker Desktop first." }
if (!(Test-Path ".env")) {
    $keys = @("DB_PASSWORD", "MYSQL_ROOT_PASSWORD", "REDIS_PASSWORD", "ALICE_TOKEN", "BOB_TOKEN")
    $lines = foreach ($key in $keys) {
        $bytes = New-Object byte[] 24
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        "$key=" + (($bytes | ForEach-Object { $_.ToString("x2") }) -join "")
    }
    [System.IO.File]::WriteAllLines((Join-Path (Get-Location) ".env"), [string[]]$lines, [System.Text.Encoding]::ASCII)
}
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Compose config invalid" }
docker compose up --build -d --wait --wait-timeout 300 mysql redis app
if ($LASTEXITCODE -ne 0) { throw "Startup failed" }
Write-Host "Knowledge service ready; local credentials are in .env"
