# ============================================================
# models.py — описание схемы базы данных.
# Каждый класс = одна таблица в PostgreSQL.
# SQLAlchemy читает эти классы и создаёт/изменяет таблицы через миграции.
#
# ТАБЛИЦЫ:
#   1. users          — аккаунты пользователей
#   2. categories     — категории сервисов (Видео, Музыка, ...)
#   3. services       — сервисы подписок (Netflix, Spotify, ...)
#   4. subscriptions  — подписки пользователей на сервисы
#   5. payments       — история платежей
#   6. notifications  — лог уведомлений
# ============================================================

from app import db                    # Объект SQLAlchemy из __init__.py
from flask_login import UserMixin     # Даёт классу User нужные Flask-Login методы
from werkzeug.security import (
    generate_password_hash,           # Хэширует пароль (bcrypt/scrypt)
    check_password_hash               # Сравнивает пароль с хэшем
)
from datetime import datetime, date


# ==============================================================================
# КУРСЫ ВАЛЮТ ДЛЯ АНАЛИТИКИ
# ==============================================================================
# Подписки могут быть в разных валютах (RUB, USD, EUR). Чтобы суммировать их
# в аналитике (общие расходы, графики, прогноз), все суммы переводятся в рубли
# по этим курсам.
#
# Здесь курсы заданы фиксированными значениями. В реальном проекте их можно
# подгружать с внешнего API (например, api.exchangerate-api.com) и кэшировать
# на час — см. Suggestions.txt, идея [9]. Чтобы обновить курс — поменяйте
# числа ниже.
EXCHANGE_RATES_TO_RUB = {
    'RUB': 1.0,
    'USD': 90.0,
    'EUR': 100.0,
}


# ==============================================================================
# ТАБЛИЦА 1: users
# ==============================================================================
class User(UserMixin, db.Model):
    """Пользователи приложения.

    UserMixin добавляет методы, которых ожидает Flask-Login:
      - is_authenticated → True (пользователь вошёл)
      - is_active        → True (аккаунт активен)
      - is_anonymous     → False
      - get_id()         → str(self.id) (используется для cookie)
    """

    # __tablename__ задаёт явное имя таблицы.
    # Без него SQLAlchemy создал бы имя 'user' — зарезервированное слово в PostgreSQL.
    __tablename__ = 'users'

    # db.Column описывает колонку таблицы.
    # db.Integer — тип данных INTEGER в PostgreSQL.
    # primary_key=True — эта колонка является первичным ключом (уникальный ID).
    # PostgreSQL автоматически делает её SERIAL (автоинкремент).
    id = db.Column(db.Integer, primary_key=True)

    # db.String(80) → VARCHAR(80) в PostgreSQL.
    # unique=True — PostgreSQL создаёт UNIQUE INDEX, гарантируя уникальность.
    # nullable=False → NOT NULL: колонка обязательна для заполнения.
    username = db.Column(db.String(80), unique=True, nullable=False)
    email    = db.Column(db.String(120), unique=True, nullable=False)

    # Храним только хэш пароля, никогда — сам пароль.
    # String(256) достаточно для bcrypt/scrypt хэшей (~60-120 символов).
    password_hash = db.Column(db.String(256), nullable=False)

    # db.DateTime — тип TIMESTAMP в PostgreSQL.
    # default=datetime.utcnow (без скобок!) — функция, вызывается при вставке строки.
    # Если написать datetime.utcnow() — значение вычислится один раз при импорте!
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Путь к файлу аватара относительно app/static/ (например,
    # 'uploads/avatars/user_3.png'). NULL — показываем заглушку
    # с первой буквой имени (см. profile.html).
    avatar_url = db.Column(db.String(255), nullable=True)

    # Акцентный цвет интерфейса (#RRGGBB), выбирается на странице профиля.
    # NULL — используется стандартный цвет Bootstrap (--bs-primary).
    accent_color = db.Column(db.String(7), nullable=True)

    # db.relationship — виртуальная связь, НЕ колонка в таблице.
    # Позволяет делать: user.subscriptions.all() вместо SQL JOIN.
    # backref='user' добавляет обратную ссылку: subscription.user → User объект.
    # lazy='dynamic' → возвращает Query-объект, а не список.
    #   Это важно для больших данных: можно добавлять .filter(), .limit() и т.д.
    # cascade='all, delete-orphan' → при удалении User удаляются все его подписки.
    subscriptions = db.relationship(
        'Subscription', backref='user', lazy='dynamic', cascade='all, delete-orphan'
    )
    notifications = db.relationship(
        'Notification', backref='user', lazy='dynamic', cascade='all, delete-orphan'
    )

    def set_password(self, password: str) -> None:
        """Хэшируем и сохраняем пароль. Вызывать при регистрации и смене пароля."""
        # generate_password_hash использует алгоритм scrypt (по умолчанию в Werkzeug 3.x).
        # Результат: 'scrypt:32768:8:1$salt$hash' — строка ~200+ символов.
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Сравниваем введённый пароль с хэшем из БД. True = пароль верный."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        # __repr__ используется при отладке: print(user) → <User ivan>
        return f'<User {self.username}>'


# ==============================================================================
# ТАБЛИЦА 2: categories
# ==============================================================================
class Category(db.Model):
    """Категории сервисов: Видео, Музыка, Облако и т.д.
    Используется для группировки в аналитике (pie chart по категориям).
    """
    __tablename__ = 'categories'

    id    = db.Column(db.Integer, primary_key=True)
    name  = db.Column(db.String(50), unique=True, nullable=False)
    icon  = db.Column(db.String(10), default='📦')      # Emoji-иконка для UI
    color = db.Column(db.String(7),  default='#6c757d') # HEX-цвет для графиков (#RRGGBB)

    # Один-ко-многим: одна категория → много сервисов.
    # backref='category' → service.category вернёт объект Category.
    services = db.relationship('Service', backref='category', lazy='dynamic')

    def __repr__(self) -> str:
        return f'<Category {self.name}>'


# ==============================================================================
# ТАБЛИЦА 3: services
# ==============================================================================
class Service(db.Model):
    """Сервисы подписок: Netflix, Spotify, Яндекс.Музыка и т.д.
    Разные пользователи могут подписаться на один и тот же сервис.
    """
    __tablename__ = 'services'

    id   = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)

    # ForeignKey('categories.id') создаёт колонку category_id INTEGER
    # с ограничением REFERENCES categories(id).
    # nullable=True — сервис может быть без категории (например, добавлен пользователем вручную).
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=True)

    # Один сервис → много подписок (от разных пользователей)
    subscriptions = db.relationship('Subscription', backref='service', lazy='dynamic')

    def __repr__(self) -> str:
        return f'<Service {self.name}>'


# ==============================================================================
# ТАБЛИЦА 4: subscriptions
# ==============================================================================
class Subscription(db.Model):
    """Подписки пользователей на сервисы — центральная таблица приложения."""
    __tablename__ = 'subscriptions'

    id = db.Column(db.Integer, primary_key=True)

    # Внешний ключ: к какому пользователю принадлежит подписка
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    # Внешний ключ: на какой сервис оформлена подписка
    service_id = db.Column(db.Integer, db.ForeignKey('services.id'), nullable=False)

    # db.Numeric(10, 2) → NUMERIC(10,2) в PostgreSQL.
    # Точный числовой тип специально для денег.
    # Float НЕ используем: 0.1 + 0.2 = 0.30000000000000004 (ошибки округления).
    # Numeric(10, 2) = максимум 10 цифр всего, 2 после запятой (до 99 999 999.99).
    price    = db.Column(db.Numeric(10, 2), nullable=False)
    currency = db.Column(db.String(3), default='RUB')  # ISO 4217: RUB, USD, EUR

    # Период оплаты. Хранится строкой для простоты (альтернатива — Enum).
    # Допустимые значения: 'weekly', 'monthly', 'quarterly', 'yearly'
    billing_cycle = db.Column(db.String(20), default='monthly')

    # date.today (без скобок) — функция-ссылка. SQLAlchemy вызывает её
    # при создании каждой новой строки. Если написать date.today() — значение
    # вычислится один раз при запуске сервера и будет одинаковым для всех строк!
    start_date        = db.Column(db.Date, nullable=False, default=date.today)
    next_billing_date = db.Column(db.Date, nullable=False)

    # Статус подписки:
    #   'active'    — активна, списания идут
    #   'paused'    — приостановлена (не считается в расходах)
    #   'cancelled' — отменена (soft delete: данные остаются в БД)
    status = db.Column(db.String(20), default='active')

    # db.Text — TEXT в PostgreSQL, неограниченная строка. Для заметок.
    notes = db.Column(db.Text, nullable=True)

    # Собственный цвет подписки (#RRGGBB), nullable — необязательное поле.
    # Если не задан, используется цвет категории сервиса (см. _subscription_color
    # в main/routes.py). Применяется как полоска/фон строки в таблице подписок
    # и как цвет события в календаре платежей.
    color = db.Column(db.String(7), nullable=True)

    # Связи с платежами и уведомлениями
    payments = db.relationship(
        'Payment', backref='subscription', lazy='dynamic', cascade='all, delete-orphan'
    )
    notifications = db.relationship(
        'Notification', backref='subscription', lazy='dynamic', cascade='all, delete-orphan'
    )

    @property
    def monthly_cost(self) -> float:
        """Вычисляемое свойство: нормализует стоимость к месячной.

        @property означает, что это не метод (не пишем sub.monthly_cost()),
        а атрибут (пишем sub.monthly_cost). Python автоматически вызывает функцию.

        4.33 ≈ 52 недели / 12 месяцев = среднее число недель в месяце.
        """
        price = float(self.price)  # Конвертируем Decimal → float для вычислений
        conversion = {
            'weekly':    price * 4.33,   # 1 нед. платёж → ×4.33 = месяц
            'monthly':   price,           # Уже месячная — без изменений
            'quarterly': price / 3,       # 1 платёж за квартал → ÷3 = месяц
            'yearly':    price / 12,      # 1 платёж в год → ÷12 = месяц
        }
        return round(conversion.get(self.billing_cycle, price), 2)

    @property
    def monthly_cost_rub(self) -> float:
        """monthly_cost, переведённый в рубли по EXCHANGE_RATES_TO_RUB.

        Используется везде, где суммируются РАЗНЫЕ подписки (аналитика,
        прогноз) — иначе при сложении, например, "$9.99" и "599 ₽"
        получилось бы бессмысленное число.
        """
        rate = EXCHANGE_RATES_TO_RUB.get(self.currency, 1.0)
        return round(self.monthly_cost * rate, 2)

    @property
    def cycle_label(self) -> str:
        """Короткое человекочитаемое название цикла для отображения в UI."""
        labels = {
            'weekly':    'нед.',
            'monthly':   'мес.',
            'quarterly': 'кварт.',
            'yearly':    'год',
        }
        return labels.get(self.billing_cycle, self.billing_cycle)

    def __repr__(self) -> str:
        return f'<Subscription id={self.id} user_id={self.user_id}>'


# ==============================================================================
# ТАБЛИЦА 5: payments
# ==============================================================================
class Payment(db.Model):
    """История фактических платежей по подпискам.
    Запись создаётся, когда пользователь нажимает "Оплачено" в интерфейсе.
    """
    __tablename__ = 'payments'

    id = db.Column(db.Integer, primary_key=True)

    # К какой подписке относится платёж
    subscription_id = db.Column(db.Integer, db.ForeignKey('subscriptions.id'), nullable=False)

    amount   = db.Column(db.Numeric(10, 2), nullable=False)  # Сумма платежа
    currency = db.Column(db.String(3), default='RUB')
    payment_date = db.Column(db.Date, nullable=False, default=date.today)

    # paid = оплачен, failed = ошибка оплаты, pending = ожидание
    status = db.Column(db.String(20), default='paid')
    notes  = db.Column(db.Text, nullable=True)

    def __repr__(self) -> str:
        return f'<Payment {self.amount} {self.currency} @ {self.payment_date}>'


# ==============================================================================
# ТАБЛИЦА 6: notifications
# ==============================================================================
class Notification(db.Model):
    """Лог уведомлений пользователя.
    Создаётся автоматически при добавлении/отмене подписки или оплате.
    В будущем можно расширить до email/push-уведомлений.
    """
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)

    # К какому пользователю адресовано уведомление
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    # К какой подписке относится (nullable=True — может быть общее уведомление)
    subscription_id = db.Column(db.Integer, db.ForeignKey('subscriptions.id'), nullable=True)

    # Тип уведомления для программной обработки:
    #   'subscription_added' | 'cancelled' | 'payment_recorded' | 'billing_reminder'
    type    = db.Column(db.String(50), default='billing_reminder')
    message = db.Column(db.Text, nullable=False)                    # Текст для UI
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)       # Время создания
    is_read = db.Column(db.Boolean, default=False)                  # Прочитано ли

    def __repr__(self) -> str:
        return f'<Notification type={self.type} user_id={self.user_id}>'
