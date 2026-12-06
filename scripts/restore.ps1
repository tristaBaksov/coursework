# Восстановление БД HostMonitor из резервной копии (Windows).
# Пример: powershell -ExecutionPolicy Bypass -File scripts\restore.ps1 -File backups\hostmonitor_20261101_120000.dump
param(
    [Parameter(Mandatory = $true)][string]$File,
    [string]$DatabaseUrl = $env:DATABASE_URL
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $File)) { throw "Файл не найден: $File" }
if (-not $DatabaseUrl) {
    $envFile = Join-Path $PSScriptRoot "..\.env"
    $line = Get-Content $envFile -Encoding UTF8 | Where-Object { $_ -match '^DATABASE_URL=' } | Select-Object -First 1
    if (-not $line) { throw "Не задан DATABASE_URL" }
    $DatabaseUrl = $line.Substring("DATABASE_URL=".Length)
}
& pg_restore --clean --if-exists --no-owner --no-privileges --single-transaction "--dbname=$DatabaseUrl" $File
if ($LASTEXITCODE -ne 0) { throw "pg_restore завершился с кодом $LASTEXITCODE" }
Write-Host "База восстановлена из $File"
