# SubTracker — Трекер подписок

Веб-приложение для учёта и анализа личных подписок (Netflix, Spotify, облачные сервисы и т.д.).  
Показывает сколько денег уходит каждый месяц, напоминает о ближайших списаниях и строит графики расходов.

---

## Технологии

| Компонент        | Технология                          |
|------------------|-------------------------------------|
| Backend          | Python 3.13, Flask 3.1              |
| База данных       | PostgreSQL (SQLite для разработки)  |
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
- Аналитика: круговой график по категориям, топ-5 подписок, история платежей
- Прогноз расходов на 3 / 6 / 12 месяцев вперёд (пунктирная линия на графике)
- Все суммы в аналитике и на дашборде автоматически переводятся в рубли
  по фиксированному курсу (EXCHANGE_RATES_TO_RUB в models.py), чтобы
  подписки в RUB/USD/EUR можно было корректно складывать
- Профиль пользователя: смена имени, email и пароля, статистика аккаунта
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
│   │   ├── forms.py         # SubscriptionForm, EditSubscriptionForm,
│   │   │                     # ProfileForm, ChangePasswordForm, ImportForm
│   │   └── routes.py        # /  /subscriptions  /add  /edit  /cancel  /mark-paid
│   │                         # /profile  /import/csv
│   │                         # /export/csv  /export/excel  /export/pdf  /export/json
│   ├── analytics/
│   │   └── routes.py        # /analytics/ — SQL-агрегации, прогноз, данные для Chart.js
│   ├── templates/
│   │   ├── base.html        # Базовый шаблон (навигация, flash-сообщения)
│   │   ├── auth/            # login.html, register.html
│   │   ├── main/            # index.html, subscriptions.html, add/edit, notifications,
│   │   │                     # profile.html, import_subscriptions.html
│   │   └── analytics/       # index.html с графиками (включая прогноз расходов)
│   └── static/
│       ├── css/style.css    # Кастомные стили поверх Bootstrap
│       └── js/main.js       # Автозакрытие алертов, confirm-диалоги
├── migrations/              # Alembic-миграции схемы БД
├── .env                     # Переменные окружения (не в git)
├── .gitignore
├── requirements.txt
├── run.py                   # Точка входа + CLI-команда flask seed-categories
└── README.md
```

---

## Схема базы данных

```
users ──────────────────────────────────────────────────────┐
  id, username, email, password_hash, created_at             │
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
  start_date, next_billing_date, status, notes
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

### Быстрый старт (SQLite — без установки PostgreSQL)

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

# 4. Настроить переменные окружения
# Скопировать .env.example в .env и заполнить (или отредактировать .env напрямую)
# DATABASE_URL=sqlite:///subtracker.db  ← уже установлено по умолчанию

# 5. Применить миграции (создать таблицы)
flask db migrate -m "initial"
flask db upgrade

# 6. Заполнить категории
flask seed-categories

# 7. Запустить
python run.py
```

Открыть в браузере: **http://127.0.0.1:5000**

---

### Продакшн-запуск с PostgreSQL

```bash
# 1. Создать базу данных
createdb subtracker

# 2. Изменить DATABASE_URL в .env
DATABASE_URL=postgresql://postgres:ВАШ_ПАРОЛЬ@localhost:5432/subtracker

# 3. Применить миграции
flask db upgrade

# 4. Заполнить категории (если ещё не делали)
flask seed-categories

# 5. Запустить
python run.py
```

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
flask seed-categories   # Заполнить таблицу categories стандартными значениями
flask db migrate -m ""  # Сгенерировать миграцию после изменения models.py
flask db upgrade        # Применить миграции к базе данных
flask db downgrade      # Откатить последнюю миграцию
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
