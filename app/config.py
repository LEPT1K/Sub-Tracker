# ============================================================
# config.py — настройки Flask-приложения.
# Все параметры читаются из переменных окружения (файл .env).
# ============================================================

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Класс конфигурации. Flask читает атрибуты этого класса как настройки."""

    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-only-change-in-production')

    # DATABASE_URL — URI подключения к PostgreSQL, задаётся в .env.
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = True
