# Сборка и распределение Sub-Tracker.exe

Этот документ объединяет инструкции по сборке `.exe`, его распределению
пользователям и чек-лист перед релизом. Адресован разработчику проекта.

---

## 1. Сборка .exe (для разработчика)

### Быстрый старт

```powershell
cd C:\Projects\Sub-Tracker
.\.venv\Scripts\Activate.ps1
.\build.ps1
```

Скрипт `build.ps1`:
- активирует виртуальное окружение `.venv` (если оно ещё не активно);
- устанавливает PyInstaller;
- очищает старые файлы сборки (`build/`, `dist/`);
- собирает `Sub-Tracker.exe` по описанию из `build_exe.spec`.

Сборка занимает 1-2 минуты. Готовый файл — `dist/Sub-Tracker.exe` (~26 МБ).

### Что входит в .exe

Файл содержит весь код приложения (`app/`), миграции (`migrations/`),
`.env.example` и все Python-зависимости (Flask, SQLAlchemy, psycopg2,
openpyxl, reportlab и т.д.) — описание в `build_exe.spec`.

Файл **не содержит**: PostgreSQL (устанавливается пользователем отдельно),
кэш `__pycache__`, историю git.

### Если .exe не собирается

```powershell
# Переустановить PyInstaller
pip install --upgrade pyinstaller

# Проверить остальные зависимости
pip install -r requirements.txt
```

Логи сборки — в `build/Sub-Tracker/warn-Sub-Tracker.txt`.

### Обновление при изменении кода

1. Отредактируйте код в `app/`.
2. Запустите `.\build.ps1` ещё раз.
3. Новый `dist/Sub-Tracker.exe` готов к распределению.

Пользовательские данные хранятся в PostgreSQL и не зависят от пересборки `.exe`.

---

## 2. Установка и запуск (для пользователя)

### Требования

- Windows 7+ (64-bit)
- PostgreSQL 12+ (https://www.postgresql.org/download/windows/)
- Visual C++ Runtime (обычно уже установлен)

### Первоначальная настройка

1. **Установить PostgreSQL** и запомнить пароль пользователя `postgres`.
   Убедиться, что служба `postgresql-x64-*` запущена (Win+R → `services.msc`).

2. **Создать базу данных:**
   ```cmd
   createdb -U postgres subtracker
   ```

3. **Создать файл `.env`** в той же папке, что и `Sub-Tracker.exe`:
   ```
   SECRET_KEY=любая-случайная-строка-минимум-32-символа
   DATABASE_URL=postgresql://postgres:ПАРОЛЬ@localhost:5432/subtracker
   ```
   Через PowerShell:
   ```powershell
   @"
   SECRET_KEY=your-secret-key-here-change-this
   DATABASE_URL=postgresql://postgres:PASSWORD@localhost:5432/subtracker
   "@ | Out-File -Encoding UTF8 '.env'
   ```

4. **Запустить `Sub-Tracker.exe`** (двойной клик). При первом запуске
   приложение проверит PostgreSQL, создаст таблицы и откроет браузер на
   http://127.0.0.1:5000 (может занять 10-30 секунд).

5. На странице входа нажать **Register** и создать учётную запись.

### Файловая структура у пользователя

```
Папка с программой/
├── Sub-Tracker.exe
└── .env
```

Консоль должна оставаться открытой во время работы приложения
(остановка — Ctrl+C или закрытие окна).

### Обновление приложения

1. Заменить старый `Sub-Tracker.exe` новым.
2. `.env` и данные в PostgreSQL остаются без изменений.

---

## 3. Решение проблем

| Проблема | Решение |
|---|---|
| «PostgreSQL не запущен или недоступен» | Открыть `services.msc`, найти `postgresql-x64-*`, статус должен быть Running |
| «Database 'subtracker' не найдена» | `createdb -U postgres subtracker` |
| «Файл .env не найден» | Создать `.env` рядом с `Sub-Tracker.exe` (см. раздел 2, шаг 3) |
| «Не могу подключиться к базе данных» | Проверить пароль в `DATABASE_URL`, статус службы PostgreSQL, порт 5432 (firewall) |
| Приложение долго загружается при первом запуске | Это нормально — создаются таблицы БД (10-30 секунд) |

---

## 4. Чек-лист перед релизом

**Подготовка:**
- [ ] Протестировано локально в браузере, нет ошибок в консоли (F12)
- [ ] `.env.example` актуален
- [ ] Миграции применены (`flask db upgrade`)
- [ ] README.md и документация обновлены

**Сборка:**
- [ ] `.\build.ps1` выполнен без ошибок
- [ ] `dist\Sub-Tracker.exe` создан

**Тестирование .exe:**
- [ ] PostgreSQL запущена, база `subtracker` доступна, `.env` настроен
- [ ] `dist\Sub-Tracker.exe` запускается без ошибок и открывает браузер
- [ ] Регистрация, добавление подписки и экспорт (CSV/Excel/PDF/JSON) работают

**Распределение:**
- [ ] Пользователю передан `Sub-Tracker.exe` + раздел 2 этого документа
- [ ] Указаны требования: Windows 7+ (64-bit), PostgreSQL 12+
