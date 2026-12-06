# Запуск HostMonitor на Windows. Адрес по умолчанию: http://127.0.0.1:8000/
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$Reload
)
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))
if (-not (Test-Path ".\venv\Scripts\python.exe")) { throw "Сначала выполните scripts\setup_windows.ps1" }
$env:PYTHONIOENCODING = "utf-8"
$uvicornArgs = @("-m", "uvicorn", "app.main:app", "--host", $BindHost, "--port", "$Port")
if ($Reload) { $uvicornArgs += "--reload" }
Write-Host "HostMonitor: http://${BindHost}:${Port}/  (Ctrl+C - остановить)" -ForegroundColor Green
& .\venv\Scripts\python.exe @uvicornArgs
