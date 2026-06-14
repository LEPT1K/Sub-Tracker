# build.ps1 — Скрипт для сборки Sub-Tracker.exe

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Sub-Tracker: Сборка .exe" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan

# Проверяем активировано ли виртуальное окружение
if (-not $env:VIRTUAL_ENV) {
    Write-Host "`n[1] Активирую виртуальное окружение..." -ForegroundColor Yellow
    & .\.venv\Scripts\Activate.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Ошибка при активации .venv" -ForegroundColor Red
        exit 1
    }
    Write-Host "Окружение активировано" -ForegroundColor Green
} else {
    Write-Host "`nОкружение уже активировано" -ForegroundColor Green
}

# Устанавливаем PyInstaller
Write-Host "`n[2] Установка PyInstaller..." -ForegroundColor Yellow
pip install --quiet pyinstaller 2>&1 | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "PyInstaller установлен" -ForegroundColor Green
} else {
    Write-Host "Ошибка при установке PyInstaller" -ForegroundColor Red
    exit 1
}

# Очищаем старые артефакты сборки
Write-Host "`n[3] Очистка старых файлов сборки..." -ForegroundColor Yellow
if (Test-Path ".\build") {
    Remove-Item -Recurse -Force ".\build" -ErrorAction SilentlyContinue
}
if (Test-Path ".\dist") {
    Remove-Item -Recurse -Force ".\dist" -ErrorAction SilentlyContinue
}
Write-Host "Очистка завершена" -ForegroundColor Green

# Собираем .exe по описанию из build_exe.spec
Write-Host "`n[4] Сборка Sub-Tracker.exe..." -ForegroundColor Yellow
Write-Host "   Это может занять 1-2 минуты..." -ForegroundColor Gray

pyinstaller build_exe.spec --noconfirm

if ($LASTEXITCODE -eq 0) {
    Write-Host "`nСборка завершена успешно!" -ForegroundColor Green

    # Кладём .env.example рядом с .exe — без него launcher.py требует
    # создать .env, но образец для копирования взять было неоткуда.
    Copy-Item ".\.env.example" ".\dist\.env.example" -Force

    Write-Host "`n.exe файл находится в:" -ForegroundColor Cyan
    Write-Host "   $(Get-Item '.\dist\Sub-Tracker.exe' | Select-Object -ExpandProperty FullName)" -ForegroundColor White
    Write-Host "`nРазмер: " -NoNewline
    $size = (Get-Item ".\dist\Sub-Tracker.exe").Length / 1MB
    Write-Host "$([Math]::Round($size, 1)) МБ" -ForegroundColor White
} else {
    Write-Host "`nОшибка при сборке" -ForegroundColor Red
    exit 1
}

Write-Host "`nГотово! Скопируйте файл Sub-Tracker.exe и .env.example из папки dist/ на машины пользователей." -ForegroundColor Green
