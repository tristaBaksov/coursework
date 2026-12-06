# Первичная настройка HostMonitor на Windows: venv, зависимости, .env, миграции.
# Запуск из корня проекта: powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 [-Seed]
param([switch]$Seed)
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python 3.10+ не найден. Установите его с https://www.python.org/downloads/ (отметьте Add to PATH)."
}
& python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Требуется Python 3.10 или новее" }

if (-not (Test-Path "venv")) {
    Write-Host "==> Создание виртуального окружения"
    & python -m venv venv
}
Write-Host "==> Установка зависимостей"
& .\venv\Scripts\python.exe -m pip install --upgrade pip | Out-Null
& .\venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Ошибка установки зависимостей" }

if (-not (Test-Path ".env")) {
    Write-Host "==> Создание .env из .env.example"
    $secret = & .\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
    $content = (Get-Content ".env.example" -Encoding UTF8) -replace '^JWT_SECRET=.*', "JWT_SECRET=$secret"
    [System.IO.File]::WriteAllLines((Join-Path $root ".env"), $content, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "!! Проверьте DATABASE_URL в файле .env (логин и пароль PostgreSQL)" -ForegroundColor Yellow
}
New-Item -ItemType Directory -Force -Path logs | Out-Null
$env:PYTHONIOENCODING = "utf-8"

Write-Host "==> Применение миграций"
& .\venv\Scripts\python.exe -m app.db.migrate
if ($LASTEXITCODE -ne 0) { throw "Не удалось применить миграции: проверьте, что PostgreSQL запущен и база создана" }

if ($Seed) {
    Write-Host "==> Загрузка тестовых данных"
    & .\venv\Scripts\python.exe -m app.seed
}
if (-not (Test-Path "frontend\dist\index.html")) {
    Write-Host "!! frontend\dist не найден: соберите интерфейс (cd frontend; npm install; npm run build)" -ForegroundColor Yellow
}
Write-Host "Готово. Запуск: powershell -ExecutionPolicy Bypass -File scripts\run_windows.ps1" -ForegroundColor Green
