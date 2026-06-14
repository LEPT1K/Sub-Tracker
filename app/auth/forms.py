# ============================================================
# auth/forms.py — формы для страниц входа и регистрации.
# Flask-WTF оборачивает WTForms и добавляет CSRF-защиту автоматически.
# ============================================================

from flask_wtf import FlaskForm  # Базовый класс формы с CSRF-токеном

# Типы полей формы:
from wtforms import StringField, PasswordField, BooleanField, SubmitField

# Validators — функции-валидаторы, проверяют значение поля при отправке:
from wtforms.validators import (
    DataRequired,   # Поле не должно быть пустым
    Email,          # Значение должно быть корректным email-адресом
    Length,         # Ограничение минимальной/максимальной длины строки
    EqualTo,        # Значение должно совпадать с другим полем
    ValidationError # Исключение для кастомных ошибок валидации
)
from app.models import User   # Нужен для проверки уникальности логина/email


class LoginForm(FlaskForm):
    """Форма входа в систему."""

    # StringField создаёт <input type="text">
    # label='Email' — подпись поля в HTML
    # validators=[...] — список проверок, выполняемых при validate_on_submit()
    email = StringField('Email', validators=[
        DataRequired(message='Введите email'),
        Email(message='Некорректный формат email')
    ])

    # PasswordField создаёт <input type="password"> (символы скрыты)
    password = PasswordField('Пароль', validators=[
        DataRequired(message='Введите пароль')
    ])

    # BooleanField создаёт <input type="checkbox">
    # default=False — по умолчанию не отмечен
    remember_me = BooleanField('Запомнить меня', default=False)

    # SubmitField создаёт <input type="submit"> — кнопку отправки формы
    submit = SubmitField('Войти')


class RegisterForm(FlaskForm):
    """Форма регистрации нового пользователя."""

    username = StringField('Имя пользователя', validators=[
        DataRequired(),
        # Length проверяет длину строки. min/max — границы включительно.
        Length(min=3, max=80, message='От 3 до 80 символов')
    ])

    email = StringField('Email', validators=[
        DataRequired(),
        Email(message='Введите корректный email')
    ])

    password = PasswordField('Пароль', validators=[
        DataRequired(),
        Length(min=6, message='Минимум 6 символов')
    ])

    # EqualTo('password') — это поле обязано совпасть с полем password.
    # Используется для подтверждения пароля.
    password2 = PasswordField('Повторите пароль', validators=[
        DataRequired(),
        EqualTo('password', message='Пароли должны совпадать')
    ])

    submit = SubmitField('Зарегистрироваться')

    # Методы validate_<имя_поля> вызываются автоматически при form.validate().
    # Flask-WTF обнаруживает их по именам и добавляет к стандартным валидаторам.
    # field.data содержит введённое пользователем значение.

    def validate_username(self, field):
        """Проверяем: не занят ли уже такой логин."""
        if User.query.filter_by(username=field.data).first():
            # ValidationError передаёт сообщение в form.errors и показывает в шаблоне
            raise ValidationError('Это имя пользователя уже занято.')

    def validate_email(self, field):
        """Проверяем: не зарегистрирован ли уже такой email."""
        if User.query.filter_by(email=field.data).first():
            raise ValidationError('Этот email уже используется.')
