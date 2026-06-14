# ============================================================
# auth/routes.py — маршруты авторизации: вход, регистрация, выход.
# ============================================================

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.models import User
from app.auth.forms import LoginForm, RegisterForm

# Blueprint — способ разбить Flask-приложение на независимые модули.
# 'auth' — уникальное имя blueprint. Используется в url_for('auth.login').
# __name__ = 'app.auth.routes' — Flask ищет шаблоны относительно этого модуля.
auth = Blueprint('auth', __name__)


# @auth.route регистрирует маршрут внутри blueprint 'auth'.
# После app.register_blueprint(auth, url_prefix='/auth')
# этот маршрут будет доступен по адресу /auth/login
# methods=['GET', 'POST'] — принимаем и GET (показать форму), и POST (обработать форму)
@auth.route('/login', methods=['GET', 'POST'])
def login():
    """Страница входа в систему."""

    # current_user — специальный объект Flask-Login.
    # is_authenticated → True, если пользователь уже вошёл.
    # Если вошёл — нет смысла снова показывать форму входа.
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    # Создаём экземпляр формы.
    # Flask-WTF автоматически читает данные из request.form (POST)
    # или создаёт пустую форму (GET).
    form = LoginForm()

    # validate_on_submit() возвращает True ТОЛЬКО если:
    #   1. Запрос является POST (форма была отправлена)
    #   2. ВСЕ валидаторы всех полей прошли без ошибок
    if form.validate_on_submit():

        # Ищем пользователя в БД по email.
        # filter_by() — эквивалент WHERE email = '...' в SQL.
        # .first() — возвращает первую найденную запись или None.
        user = User.query.filter_by(email=form.email.data).first()

        # Двойная проверка безопасности:
        # 1. Пользователь с таким email существует
        # 2. Введённый пароль совпадает с хэшем в БД
        # Намеренно не уточняем "email не найден" или "неверный пароль" —
        # это помешало бы злоумышленнику перебирать email-адреса.
        if user is None or not user.check_password(form.password.data):
            flash('Неверный email или пароль.', 'danger')
            return redirect(url_for('auth.login'))

        # login_user() записывает id пользователя в зашифрованный сессионный cookie.
        # remember=True → cookie сохраняется после закрытия браузера (30 дней).
        # remember=False → cookie удаляется при закрытии браузера.
        login_user(user, remember=form.remember_me.data)
        flash(f'Добро пожаловать, {user.username}!', 'success')

        # Если пользователь пытался открыть защищённую страницу, был перенаправлен
        # на /auth/login?next=/subscriptions — после входа возвращаем его туда.
        # request.args.get() читает параметры из URL (?key=value).
        next_page = request.args.get('next')
        return redirect(next_page or url_for('main.index'))

    # GET-запрос или форма с ошибками → показываем шаблон с формой
    return render_template('auth/login.html', form=form)


@auth.route('/register', methods=['GET', 'POST'])
def register():
    """Страница регистрации нового пользователя."""

    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = RegisterForm()

    if form.validate_on_submit():
        # Создаём новый объект User (пока не сохранён в БД)
        user = User(
            username=form.username.data,
            email=form.email.data
        )
        # set_password() хэширует пароль и сохраняет в user.password_hash.
        # Мы НИКОГДА не сохраняем пароль открытым текстом.
        user.set_password(form.password.data)

        # db.session — текущая транзакция PostgreSQL.
        # add() добавляет объект в транзакцию (в памяти, ещё не в БД).
        db.session.add(user)
        # commit() фиксирует транзакцию: выполняет INSERT INTO users(...) VALUES(...)
        # и записывает данные на диск.
        db.session.commit()

        flash('Регистрация успешна! Теперь войдите в систему.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html', form=form)


@auth.route('/logout')
# @login_required — декоратор Flask-Login. Если пользователь НЕ авторизован,
# перенаправляет на login_manager.login_view ('auth.login').
@login_required
def logout():
    """Выход из системы."""
    # logout_user() удаляет запись о пользователе из сессии:
    # очищает зашифрованный cookie в браузере.
    logout_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('auth.login'))
