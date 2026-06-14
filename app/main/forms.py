# ============================================================
# main/forms.py — формы для управления подписками, профиля
# и импорта/экспорта.
# ============================================================

from flask_wtf import FlaskForm
# FileField/FileAllowed/FileRequired живут в отдельном модуле flask_wtf.file —
# это обёртки над обычным <input type="file">, которые проверяют
# наличие файла и его расширение.
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import (
    StringField, SelectField, FloatField,
    DateField, TextAreaField, SubmitField,
    PasswordField, BooleanField
)
from wtforms.validators import (
    DataRequired, NumberRange, Optional,
    Email, EqualTo, Length, Regexp, ValidationError
)
# Импортируем модели User и Category — для проверки уникальности
# имени категории и email/имени пользователя в формах.
from app.models import User, Category


class SubscriptionForm(FlaskForm):
    """Форма добавления новой подписки."""

    service_name = StringField('Название сервиса', validators=[
        DataRequired(message='Укажите название сервиса')
    ])

    # SelectField создаёт <select> (выпадающий список).
    # coerce=int — значение поля (id категории) будет преобразовано из строки в int.
    # choices заполняются ДИНАМИЧЕСКИ в маршруте (routes.py), потому что список
    # категорий живёт в БД и меняется. Нельзя задать choices здесь — во время
    # импорта формы БД ещё недоступна.
    category_id = SelectField('Категория', coerce=int, validators=[Optional()])

    # FloatField автоматически конвертирует строку из формы в float.
    # NumberRange(min=0.01) — цена должна быть больше нуля.
    price = FloatField('Цена', validators=[
        DataRequired(),
        NumberRange(min=0.01, message='Цена должна быть больше 0')
    ])

    # Валюта: выпадающий список фиксированных значений
    currency = SelectField('Валюта', choices=[
        ('RUB', '₽ Рубль'),
        ('USD', '$ Доллар'),
        ('EUR', '€ Евро'),
    ], default='RUB')

    # Период оплаты
    billing_cycle = SelectField('Период оплаты', choices=[
        ('weekly',    'Еженедельно'),
        ('monthly',   'Ежемесячно'),
        ('quarterly', 'Ежеквартально'),
        ('yearly',    'Ежегодно'),
    ], default='monthly')

    # DateField ожидает дату в формате YYYY-MM-DD (HTML5 input type="date")
    next_billing_date = DateField('Дата следующего списания', validators=[DataRequired()])

    # TextAreaField — многострочное поле <textarea>
    # Optional() — поле необязательно: пустое значение проходит валидацию
    notes = TextAreaField('Заметки', validators=[Optional()])

    # Собственный цвет подписки. use_custom_color — переключатель: если выключен,
    # color игнорируется и используется цвет категории сервиса (см.
    # _subscription_color в main/routes.py). <input type="color"> всегда
    # отдаёт валидное значение, поэтому отдельный флаг — единственный способ
    # узнать, хочет ли пользователь именно ПЕРЕОПРЕДЕЛИТЬ цвет.
    use_custom_color = BooleanField('Свой цвет для подписки', default=False)

    color = StringField('Цвет', validators=[
        Optional(),
        Regexp(r'^#[0-9A-Fa-f]{6}$', message='Цвет в формате #RRGGBB')
    ], default='#6c757d')

    submit = SubmitField('Сохранить')


class EditSubscriptionForm(SubscriptionForm):
    """Форма редактирования подписки.

    Наследует ВСЕ поля от SubscriptionForm (Python наследование классов)
    и добавляет одно новое поле — статус.
    Переопределяем submit для другого текста кнопки.
    """

    status = SelectField('Статус', choices=[
        ('active',    'Активна'),
        ('paused',    'Приостановлена'),
        ('cancelled', 'Отменена'),
    ])

    submit = SubmitField('Обновить')


class ProfileForm(FlaskForm):
    """Форма страницы профиля: смена имени пользователя и email.

    original_username/original_email сохраняются в __init__, чтобы
    отличить «пользователь не менял это поле» от «новое значение
    совпадает с чужим аккаунтом».
    """

    username = StringField('Имя пользователя', validators=[
        DataRequired(message='Введите имя пользователя'),
        Length(min=3, max=80, message='От 3 до 80 символов')
    ])

    email = StringField('Email', validators=[
        DataRequired(message='Введите email'),
        Email(message='Некорректный email')
    ])

    # Имя поля submit_profile (а не просто submit) важно: на странице
    # профиля будет ВТОРАЯ форма (смена пароля) со своей кнопкой.
    # Если назвать обе кнопки одинаково — Flask не сможет понять,
    # какую форму отправил пользователь.
    submit_profile = SubmitField('Сохранить изменения')

    def __init__(self, original_username, original_email, *args, **kwargs):
        # Сначала вызываем конструктор родителя — он заполняет поля
        # данными из request.form (если это POST) или из kwargs (obj=...).
        super().__init__(*args, **kwargs)
        # Запоминаем ТЕКУЩИЕ (на момент открытия формы) значения,
        # чтобы validate_username/validate_email знали, что это «своё».
        self.original_username = original_username
        self.original_email = original_email

    def validate_username(self, field):
        """WTForms автоматически вызывает validate_<имя_поля> при validate_on_submit()."""
        # Если имя не менялось — пропускаем проверку уникальности.
        if field.data != self.original_username:
            if User.query.filter_by(username=field.data).first():
                raise ValidationError('Это имя пользователя уже занято.')

    def validate_email(self, field):
        if field.data != self.original_email:
            if User.query.filter_by(email=field.data).first():
                raise ValidationError('Этот email уже используется другим аккаунтом.')


class ChangePasswordForm(FlaskForm):
    """Форма смены пароля — отдельная форма на той же странице профиля."""

    # Текущий пароль нужен, чтобы случайный человек, получивший доступ
    # к открытой сессии, не мог тихо сменить пароль без знания старого.
    current_password = PasswordField('Текущий пароль', validators=[
        DataRequired(message='Введите текущий пароль')
    ])

    new_password = PasswordField('Новый пароль', validators=[
        DataRequired(message='Введите новый пароль'),
        Length(min=6, message='Минимум 6 символов')
    ])

    # EqualTo('new_password') — проверяет, что это поле совпадает
    # со значением поля new_password (повторный ввод пароля).
    new_password2 = PasswordField('Повторите новый пароль', validators=[
        DataRequired(message='Повторите новый пароль'),
        EqualTo('new_password', message='Пароли не совпадают')
    ])

    submit_password = SubmitField('Изменить пароль')


class AvatarForm(FlaskForm):
    """Форма загрузки изображения профиля (задача [J])."""

    avatar = FileField('Изображение', validators=[
        FileRequired(message='Выберите файл изображения'),
        FileAllowed(['jpg', 'jpeg', 'png', 'gif', 'webp'],
                    message='Допускаются только изображения: jpg, png, gif, webp')
    ])

    submit_avatar = SubmitField('Загрузить аватар')


class AppearanceForm(FlaskForm):
    """Форма кастомизации интерфейса — акцентный цвет (задача [J])."""

    accent_color = StringField('Акцентный цвет', validators=[
        DataRequired(),
        Regexp(r'^#[0-9A-Fa-f]{6}$', message='Цвет в формате #RRGGBB')
    ], default='#0d6efd')

    submit_appearance = SubmitField('Применить')


class CategoryForm(FlaskForm):
    """Форма создания/редактирования пользовательской категории сервисов."""

    name = StringField('Название', validators=[
        DataRequired(message='Укажите название категории'),
        Length(min=1, max=50, message='До 50 символов')
    ])

    # Emoji-иконка категории (например, 🎬). Ограничение по длине совпадает
    # с колонкой categories.icon (String(10)) в models.py.
    icon = StringField('Иконка (emoji)', validators=[
        DataRequired(message='Укажите иконку-эмодзи'),
        Length(max=10, message='До 10 символов')
    ], default='📦')

    # Regexp проверяет формат #RRGGBB — то же ограничение, что и у
    # <input type="color">, который всегда отдаёт значение в этом формате.
    color = StringField('Цвет', validators=[
        DataRequired(message='Выберите цвет'),
        Regexp(r'^#[0-9A-Fa-f]{6}$', message='Цвет в формате #RRGGBB')
    ], default='#6c757d')

    submit = SubmitField('Сохранить')

    def __init__(self, original_name=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # При редактировании сюда передаётся текущее имя категории,
        # чтобы не ругаться на "занятое" имя, если оно не менялось.
        self.original_name = original_name

    def validate_name(self, field):
        if field.data.strip() != self.original_name:
            if Category.query.filter_by(name=field.data.strip()).first():
                raise ValidationError('Категория с таким названием уже существует.')


class ImportForm(FlaskForm):
    """Форма загрузки CSV-файла для массового импорта подписок."""

    file = FileField('CSV-файл', validators=[
        FileRequired(message='Выберите файл для загрузки'),
        # FileAllowed проверяет расширение файла (по имени, без чтения содержимого).
        FileAllowed(['csv'], message='Допускаются только файлы .csv')
    ])

    submit = SubmitField('Импортировать')
