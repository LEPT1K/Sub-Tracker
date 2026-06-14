# ============================================================
# app/__init__.py — инициализация Flask-приложения.
# Здесь применяется паттерн "Application Factory" (фабрика приложений):
# вместо глобального app = Flask(__name__) мы используем функцию create_app().
# Это позволяет создавать несколько экземпляров (например, один для тестов,
# другой для продакшна) с разными настройками.
# ============================================================

from flask import Flask
from flask_sqlalchemy import SQLAlchemy   # ORM для работы с PostgreSQL
from flask_migrate import Migrate         # Инструмент миграций схемы БД
from flask_login import LoginManager      # Управление сессиями пользователей

# Создаём объекты расширений БЕЗ привязки к конкретному приложению.
# Привязка происходит позже через .init_app(app) внутри create_app().
# Это необходимо, чтобы модели (models.py) могли импортировать db
# без циклических зависимостей.
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()


def create_app():
    """Фабрика: создаёт, конфигурирует и возвращает экземпляр Flask."""

    # Flask(__name__) создаёт приложение.
    # __name__ = 'app' — Flask использует его для нахождения
    # папки templates/ и static/ относительно пакета.
    app = Flask(__name__)

    # Загружаем конфигурацию из класса Config в config.py.
    # Это устанавливает app.config['SECRET_KEY'], app.config['SQLALCHEMY_DATABASE_URI'] и т.д.
    app.config.from_object('app.config.Config')

    # Привязываем каждое расширение к нашему приложению.
    # До вызова init_app() расширения "пустые" — они не знают о нашем app.
    db.init_app(app)               # SQLAlchemy теперь знает о БД из config
    migrate.init_app(app, db)      # Migrate знает о БД и моделях для миграций
    login_manager.init_app(app)    # LoginManager может читать/писать сессии

    # Если неавторизованный пользователь попытается зайти на страницу
    # с декоратором @login_required — Flask-Login перенаправит его на этот маршрут.
    # Формат: 'blueprint_name.function_name'
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Войдите, чтобы получить доступ к этой странице.'
    # Категория flash-сообщения (Bootstrap класс: warning = жёлтый)
    login_manager.login_message_category = 'warning'

    # Импортируем models.py, чтобы SQLAlchemy "увидел" все классы таблиц.
    # Без этого импорта Flask-Migrate не знает о существовании таблиц
    # и не сможет создать миграции.
    # noqa: F401 — подавляет предупреждение линтера "импорт не используется"
    from app import models  # noqa: F401

    # Регистрируем Blueprint'ы — независимые модули маршрутов.
    # url_prefix добавляет префикс ко всем маршрутам blueprint'а.
    from app.auth.routes import auth
    from app.main.routes import main
    from app.analytics.routes import analytics

    app.register_blueprint(auth, url_prefix='/auth')
    # /auth/login, /auth/register, /auth/logout

    app.register_blueprint(main)
    # /, /subscriptions, /add-subscription, /edit-subscription/<id>, ...

    app.register_blueprint(analytics, url_prefix='/analytics')
    # /analytics/

    # Jinja-фильтр для кастомизации интерфейса [J]: переводит "#RRGGBB"
    # в "R, G, B" — нужно для CSS-переменной --bs-primary-rgb в base.html
    # (Bootstrap использует её в rgba()-выражениях для теней, hover-эффектов и т.д.)
    @app.template_filter('hex_to_rgb')
    def hex_to_rgb(value: str) -> str:
        value = value.lstrip('#')
        r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
        return f'{r}, {g}, {b}'

    return app


# Flask-Login вызывает эту функцию при КАЖДОМ запросе к защищённой странице.
# Она берёт user_id из зашифрованного cookie сессии и возвращает объект User.
# Если пользователь не найден — возвращает None (сессия инвалидируется).
@login_manager.user_loader
def load_user(user_id):
    # Ленивый импорт внутри функции — избегаем circular import:
    # __init__.py ← models.py ← __init__.py
    from app.models import User
    # db.session.get() — современный эквивалент User.query.get().
    # Принимает класс модели и первичный ключ (приводим к int из строки cookie).
    return db.session.get(User, int(user_id))
