"""
launcher.py — точка входа для .exe файла.
Запускает Flask-приложение в текущем процессе (без отдельного .venv).
"""

import os
import sys
import time
import socket
import threading
import webbrowser
from pathlib import Path

from console_utils import install_close_handler


def check_postgres_connection(host='localhost', port=5432):
    """Проверяет, доступен ли PostgreSQL"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except OSError:
        return False


def main():
    install_close_handler()

    # Папка с .env и пользовательскими файлами:
    # - обычный запуск скрипта — папка проекта;
    # - собранный .exe — папка, где лежит сам Sub-Tracker.exe
    #   (а не временная папка распаковки PyInstaller).
    if getattr(sys, 'frozen', False):
        app_dir = Path(sys.executable).parent
    else:
        app_dir = Path(__file__).parent.absolute()

    print("=" * 60)
    print("Sub-Tracker - Трекер подписок")
    print("=" * 60)

    # Проверяем PostgreSQL
    print("\n[1/2] Проверка PostgreSQL...")
    if not check_postgres_connection():
        print("PostgreSQL не запущен или недоступен на localhost:5432")
        print("\nУбедитесь, что:")
        print("  1. PostgreSQL установлен (https://www.postgresql.org/download/windows/)")
        print("  2. Служба postgresql запущена (Services -> postgresql-x64-18)")
        print("  3. База данных 'subtracker' создана (createdb subtracker)")
        print("  4. Файл .env настроен с DATABASE_URL")
        input("\n[Enter для выхода]")
        sys.exit(1)
    print("PostgreSQL доступен")

    # Проверяем .env
    print("\n[2/2] Проверка конфигурации...")
    env_file = app_dir / '.env'
    if not env_file.exists():
        print("Файл .env не найден!")
        print(f"   Скопируйте {app_dir / '.env.example'} в {env_file}")
        print("   и задайте SECRET_KEY и DATABASE_URL")
        input("\n[Enter для выхода]")
        sys.exit(1)
    print("Конфигурация готова")

    # python-dotenv ищет .env в текущей рабочей директории —
    # переходим в папку с .exe (или со скриптом) до создания приложения.
    os.chdir(app_dir)

    from app import create_app, db
    from app.models import User, Category, Service, Subscription, Payment, Notification  # noqa: F401

    app = create_app()

    # Создаём таблицы БД при первом запуске, если их ещё нет.
    with app.app_context():
        db.create_all()

    # Запускаем Flask
    print("\n" + "=" * 60)
    print("Запуск приложения...")
    print("=" * 60)
    print("\nПриложение будет доступно по адресу:")
    print("  http://127.0.0.1:5000")
    print("\nДля остановки приложения нажмите Ctrl+C")
    print("-" * 60)

    # Открываем браузер через 2 секунды (даём серверу время на запуск)
    def open_browser():
        time.sleep(2)
        try:
            webbrowser.open('http://127.0.0.1:5000')
        except Exception:
            pass

    threading.Thread(target=open_browser, daemon=True).start()

    try:
        app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        print("\n\n[Приложение остановлено пользователем]")


if __name__ == '__main__':
    main()
