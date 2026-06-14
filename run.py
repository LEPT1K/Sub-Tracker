# ============================================================
# run.py — точка входа в приложение.
# Запускает Flask development server командой: python run.py
# Или через Flask CLI: flask run
# ============================================================

# Импортируем фабрику приложения и объект базы данных из пакета app
from app import create_app, db

# Импортируем все модели — они нужны здесь, чтобы Flask CLI-команда
# seed-categories имела доступ к классу Category
from app.models import User, Category, Service, Subscription, Payment, Notification

# create_app() — "фабрика": создаёт, конфигурирует и возвращает объект Flask
app = create_app()


# @app.cli.command регистрирует кастомную команду Flask CLI.
# Запуск: flask seed-categories
@app.cli.command('seed-categories')
def seed_categories():
    """Заполняет БД стандартными категориями сервисов.
    Запускать один раз после первой миграции: flask seed-categories
    """
    # Список кортежей: (название, emoji, HEX-цвет для графиков)
    defaults = [
        ('Видео',       '🎬', '#e50914'),
        ('Музыка',      '🎵', '#1db954'),
        ('Облако',      '☁️',  '#0078d4'),
        ('Инструменты', '🛠️', '#ff6b35'),
        ('Игры',        '🎮', '#9b59b6'),
        ('Новости',     '📰', '#3498db'),
        ('Другое',      '📦', '#6c757d'),
    ]
    for name, icon, color in defaults:
        # filter_by().first() — возвращает первый объект или None
        # Добавляем категорию только если её ещё нет в БД
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name, icon=icon, color=color))
    # commit() — фиксирует транзакцию, все изменения записываются в БД
    db.session.commit()
    print('Категории добавлены.')


if __name__ == '__main__':
    from console_utils import install_close_handler
    install_close_handler()

    # debug=True включает интерактивный отладчик в браузере при ошибках.
    # НИКОГДА не используй debug=True в продакшне!
    #
    # use_reloader=False — встроенный автоперезапуск Werkzeug запускает
    # сервер в отдельном дочернем процессе. При закрытии окна консоли
    # этот дочерний процесс может остаться работать в фоне как
    # "призрак", держащий порт 5000. После изменений в .py файлах
    # просто перезапустите `python run.py` вручную.
    app.run(debug=True, use_reloader=False)
