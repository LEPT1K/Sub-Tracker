# SubTracker — Трекер подписок

Веб-приложение для учёта и анализа личных подписок (Netflix, Spotify, облачные сервисы и т.д.).  
Показывает сколько денег уходит каждый месяц, напоминает о ближайших списаниях и строит графики расходов.

---

## Технологии

| Компонент        | Технология                          |
|------------------|-------------------------------------|
| Backend          | Python 3.13, Flask 3.1              |
| База данных       | PostgreSQL                          |
| ORM              | SQLAlchemy 2.0                      |
| Миграции         | Flask-Migrate (Alembic)             |
| Авторизация      | Flask-Login                         |
| Формы            | Flask-WTF (CSRF-защита)             |
| Frontend         | Bootstrap 5, Bootstrap Icons        |
| Графики          | Chart.js 4                          |
| Excel-экспорт    | openpyxl                            |
| PDF-отчёты       | ReportLab                           |
| Окружение        | python-dotenv                       |

---

## Возможности

- Регистрация и авторизация с безопасным хэшированием паролей (scrypt)
- Добавление, редактирование и отмена подписок
- Поддержка периодов оплаты: еженедельно, ежемесячно, ежеквартально, ежегодно
- Фиксация платежей с автоматическим сдвигом даты следующего списания
- Дашборд: активные подписки, месячные расходы, ближайшие платежи
- Аналитика: круговой график по категориям, топ-5 подписок с переключателем
  периода (месяц/год), единый график истории платежей и прогноза с
  пояснением для пользователя
- Прогноз расходов на 3 / 6 / 12 месяцев вперёд (пунктирная линия на графике)
- Все суммы в аналитике и на дашборде автоматически переводятся в рубли
  по фиксированному курсу (EXCHANGE_RATES_TO_RUB в models.py), чтобы
  подписки в RUB/USD/EUR можно было корректно складывать
- Профиль пользователя: смена имени, email и пароля, статистика аккаунта,
  загрузка аватара, кастомизация акцентного цвета интерфейса
- Календарь платежей (/calendar, FullCalendar.js) — предстоящие списания
  и история платежей цветом категории/подписки
- Категории сервисов: CRUD-страница (/settings/categories) — создание,
  редактирование и удаление своих категорий с иконкой и цветом, выбор
  иконки из встроенного emoji-пикера (без поиска символов в интернете)
- Тёмная тема — переключатель в навигации, выбор сохраняется в localStorage
- Кастомный цвет для каждой подписки — отображается полоской в таблице
  подписок и цветом события в календаре
- Импорт подписок из CSV
- Экспорт подписок: CSV, Excel (.xlsx), PDF-отчёт со сводкой и прогнозом,
  JSON-бэкап (подписки + история платежей)
- Уведомления о событиях (добавление, отмена, оплата)
- Поддержка валют: ₽ RUB, $ USD, € EUR

---

## Структура проекта

```
Sub-Tracker/
├── app/
│   ├── __init__.py          # Фабрика приложения, инициализация расширений
│   ├── config.py            # Настройки (читает из .env)
│   ├── models.py            # 6 таблиц: users, categories, services,
│   │                        #           subscriptions, payments, notifications
│   ├── auth/
│   │   ├── forms.py         # LoginForm, RegisterForm
│   │   └── routes.py        # /auth/login  /auth/register  /auth/logout
│   ├── main/
│   │   ├── forms.py         # SubscriptionForm, EditSubscriptionForm, CategoryForm,
│   │   │                     # ProfileForm, ChangePasswordForm, AvatarForm,
│   │   │                     # AppearanceForm, ImportForm
│   │   └── routes.py        # /  /subscriptions  /add  /edit  /cancel  /mark-paid
│   │                         # /calendar  /calendar/events
│   │                         # /settings/categories  (+ /edit  /delete)
│   │                         # /profile  /import/csv
│   │                         # /export/csv  /export/excel  /export/pdf  /export/json
│   ├── analytics/
│   │   └── routes.py        # /analytics/ — SQL-агрегации, прогноз, данные для Chart.js
│   ├── templates/
│   │   ├── base.html        # Базовый шаблон (навигация, тёмная тема, flash-сообщения)
│   │   ├── auth/            # login.html, register.html
│   │   ├── main/            # index.html, subscriptions.html, calendar.html,
│   │   │                     # categories.html, edit_category.html, add/edit subscription,
│   │   │                     # notifications, profile.html, import_subscriptions.html,
│   │   │                     # _emoji_picker.html (выбор иконки категории)
│   │   └── analytics/       # index.html с графиками (включая прогноз расходов)
│   └── static/
│       ├── css/style.css    # Кастомные стили поверх Bootstrap + тёмная тема
│       ├── js/main.js       # Автозакрытие алертов, confirm-диалоги, переключатель темы
│       └── uploads/avatars/ # Загруженные аватары пользователей (не в git)
├── migrations/              # Alembic-миграции схемы БД
├── docs/
│   ├── USER_GUIDE.md/.docx  # Руководство пользователя
│   ├── BUILD_AND_DEPLOY.md  # Сборка .exe, распределение, чек-лист релиза
│   └── SUGGESTIONS.txt      # Заметки и идеи по проекту
├── .env                     # Переменные окружения (не в git)
├── .env.example             # Шаблон .env без секретов
├── .gitignore
├── requirements.txt
├── run.py                   # Точка входа + CLI-команда flask seed-categories
├── launcher.py              # Точка входа для Sub-Tracker.exe (PyInstaller)
├── console_utils.py         # Обработчик закрытия консоли (Windows) — общий для run.py и launcher.py
├── build.ps1                # Скрипт сборки Sub-Tracker.exe
├── build_exe.spec           # PyInstaller spec для Sub-Tracker.exe
└── README.md
```

---

## Схема базы данных

```
users ──────────────────────────────────────────────────────┐
  id, username, email, password_hash, created_at,            │
  avatar_url, accent_color                                    │
                                                             │
categories ──────────┐                                       │
  id, name, icon,    │                                       │
  color              │                                       │
                     ▼                                       │
services ────────────────────────────                        │
  id, name, category_id → categories                         │
          │                                                  │
          ▼                                                  ▼
subscriptions ────────────────────────────────────────────────
  id, user_id → users, service_id → services
  price, currency, billing_cycle
  start_date, next_billing_date, status, notes, color
          │
          ├──────────────────────────────────────────────────┐
          ▼                                                  ▼
payments                                          notifications
  id, subscription_id → subscriptions               id, user_id → users
  amount, currency,                                 subscription_id → subscriptions
  payment_date, status                              type, message, sent_at, is_read
```

---

## Установка и запуск

```bash
# 1. Клонировать репозиторий
git clone <url>
cd Sub-Tracker

# 2. Создать виртуальное окружение
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

# 3. Установить зависимости
pip install -r requirements.txt

# 4. Создать базу данных PostgreSQL
createdb subtracker

# 5. Настроить переменные окружения
cp .env.example .env
# и указать в .env свой SECRET_KEY и DATABASE_URL

# 6. Применить миграции (создать таблицы)
flask db upgrade

# 7. Заполнить категории
flask seed-categories

# 8. Запустить
python run.py
```

Открыть в браузере: **http://127.0.0.1:5000**

---

### Запуск без VS Code (Windows)

**Через командную строку:**
```cmd
cd C:\Projects\Sub-Tracker
.venv\Scripts\activate
python run.py
```

**Через PowerShell:**
```powershell
cd C:\Projects\Sub-Tracker
.\.venv\Scripts\Activate.ps1
python run.py
```

**Двойным кликом** — создать файл `start.bat`:
```batch
@echo off
cd /d C:\Projects\Sub-Tracker
.venv\Scripts\python.exe run.py
pause
```

---

## Переменные окружения (.env)

| Переменная     | Описание                                          | Пример значения                                    |
|----------------|---------------------------------------------------|----------------------------------------------------|
| `SECRET_KEY`   | Секретный ключ для подписи cookies и CSRF-токенов | `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | Строка подключения к БД                           | `postgresql://user:pass@localhost:5432/subtracker` |

---

## CLI-команды

```bash
flask seed-categories          # Заполнить таблицу categories стандартными значениями
flask db migrate -m ""         # Сгенерировать миграцию после изменения models.py
flask db upgrade               # Применить миграции к базе данных
flask db downgrade             # Откатить последнюю миграцию
```

---

## Зависимости

```
flask>=3.1.3
flask-sqlalchemy>=3.1.1
flask-migrate>=4.1.0
flask-login>=0.6.3
flask-wtf>=1.2.2
psycopg2-binary>=2.9.9
python-dotenv>=1.2.2
email-validator>=2.1.0
python-dateutil>=2.9.0
openpyxl>=3.1.5
reportlab>=4.2.5
```
