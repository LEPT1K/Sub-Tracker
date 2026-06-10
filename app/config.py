# ============================================================
# config.py — настройки Flask-приложения.
# Все параметры читаются из переменных окружения (файл .env).
# ============================================================

import os
from dotenv import load_dotenv  # Библиотека для чтения .env файла

# load_dotenv() читает файл .env и загружает переменные в os.environ.
# Если .env не найден — ничего страшного, берутся системные переменные.
load_dotenv()


class Config:
    """Класс конфигурации. Flask читает атрибуты этого класса как настройки."""

    # SECRET_KEY — секретная строка для подписи данных.
    # Flask использует её для:
    #   1. Подписи session cookie (браузер не может подделать сессию)
    #   2. Генерации CSRF-токенов (защита форм от атак)
    # os.getenv(name, default) — возвращает значение переменной или default
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-only-change-in-production')

    # URI подключения к базе данных.
    # SQLAlchemy использует эту строку для подключения к PostgreSQL.
    # Формат: postgresql://пользователь:пароль@хост:порт/база
    # Пример: postgresql://postgres:secret@localhost:5432/subtracker
    SQLALCHEMY_DATABASE_URI = os.getenv(
        'DATABASE_URL',
        'postgresql://postgres:password@localhost:5432/subtracker'
    )

    # Отключаем устаревшую систему отслеживания изменений объектов SQLAlchemy.
    # При True SQLAlchemy эмитирует предупреждения и тратит лишнюю память.
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Flask-WTF автоматически добавляет CSRF-защиту во все формы.
    # Явно указываем True для документации — это значение по умолчанию.
    WTF_CSRF_ENABLED = True
