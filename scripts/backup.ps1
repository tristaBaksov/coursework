# Резервная копия БД HostMonitor (Windows). Требуется pg_dump в PATH (каталог PostgreSQL\bin).
# Пример: powershell -ExecutionPolicy Bypass -File scripts\backup.ps1 -KeepDays 14
# Планировщик заданий (ежедневно в 02:30):
#   schtasks /Create /TN "HostMonitor Backup" /SC DAILY /ST 02:30 /RU SYSTEM ^
#     /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\hostmonitor\scripts\backup.ps1"
param(
    [string]$BackupDir = (Join-Path $PSScriptRoot "..\backups"),
    [int]$KeepDays = 14,
    [string]$DatabaseUrl = $env:DATABASE_URL
)
$ErrorActionPreference = "Stop"
if (-not $DatabaseUrl) {
    $envFile = Join-Path $PSScriptRoot "..\.env"
    $line = Get-Content $envFile -Encoding UTF8 | Where-Object { $_ -match '^DATABASE_URL=' } | Select-Object -First 1
    if (-not $line) { throw "Не задан DATABASE_URL" }
    $DatabaseUrl = $line.Substring("DATABASE_URL=".Length)
}
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$file = Join-Path $BackupDir ("hostmonitor_{0}.dump" -f (Get-Date -Format "yyyyMMdd_HHmmss"))
& pg_dump --format=custom --no-owner --no-privileges "--file=$file" $DatabaseUrl
if ($LASTEXITCODE -ne 0) { throw "pg_dump завершился с кодом $LASTEXITCODE" }
Write-Host ("Создана резервная копия: {0} ({1:N0} КБ)" -f $file, ((Get-Item $file).Length / 1KB))
Get-ChildItem $BackupDir -Filter "hostmonitor_*.dump" |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$KeepDays) } |
    ForEach-Object { Remove-Item $_.FullName -Confirm:$false; Write-Host "Удалена старая копия: $($_.Name)" }
