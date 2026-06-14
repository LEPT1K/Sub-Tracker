# ============================================================
# main/routes.py — основные маршруты: дашборд(Главная), список подписок,
# добавление, редактирование, отмена, фиксация оплаты,
# профиль пользователя, импорт/экспорт CSV.
# ============================================================

import csv
import io
import json
import os
from flask import (
    Blueprint, render_template, redirect, url_for,
    flash, request, Response, jsonify, current_app
)
from flask_login import login_required, current_user
from datetime import date, datetime, timedelta
# relativedelta из dateutil правильно добавляет месяцы/годы с учётом
# конца месяца: 31 янв + 1 мес = 28/29 фев, а не ошибка.
from dateutil.relativedelta import relativedelta
from app import db
from app.models import Category, Service, Subscription, Payment, Notification
from app.main.forms import (
    SubscriptionForm, EditSubscriptionForm,
    ProfileForm, ChangePasswordForm, ImportForm, CategoryForm,
    AvatarForm, AppearanceForm
)

main = Blueprint('main', __name__)


def _unread_count() -> int:
    """Вспомогательная функция: количество непрочитанных уведомлений.
    Вызывается в каждом маршруте, чтобы отображать бейдж в навигации.
    """
    return Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()


def _subscription_color(sub: Subscription) -> str:
    """Цвет события календаря/полоски подписки.

    Приоритет: собственный цвет подписки (sub.color) → цвет категории
    сервиса → серый по умолчанию.
    """
    if sub.color:
        return sub.color
    if sub.service and sub.service.category:
        return sub.service.category.color
    return '#6c757d'


# Шаг между датами списаний для каждого периода оплаты.
# timedelta — для недель, relativedelta — для месяцев/лет (учитывает
# разную длину месяцев и високосные годы).
_CYCLE_DELTA = {
    'weekly':    timedelta(weeks=1),
    'monthly':   relativedelta(months=1),
    'quarterly': relativedelta(months=3),
    'yearly':    relativedelta(years=1),
}


def _billing_occurrences(sub: Subscription, range_start: date, range_end: date) -> list[date]:
    """Список дат списаний подписки, попадающих в диапазон [range_start, range_end].

    sub.next_billing_date — дата ОДНОГО известного списания (обычно ближайшего
    будущего). Чтобы показать в календаре и прошлые, и будущие списания,
    сначала отступаем назад с шагом цикла до начала диапазона, затем идём
    вперёд до его конца, собирая все попавшие даты.
    """
    if not sub.next_billing_date:
        return []

    delta = _CYCLE_DELTA.get(sub.billing_cycle, relativedelta(months=1))

    d = sub.next_billing_date
    while d > range_start:
        d -= delta

    occurrences = []
    while d <= range_end:
        if d >= range_start:
            occurrences.append(d)
        d += delta
    return occurrences


@main.route('/api/db-status')
def db_status():
    """Проверка соединения с PostgreSQL для маячка в навбаре.

    Не требует авторизации — маячок виден и на странице входа,
    где БД нужна для самой проверки логина/пароля.
    """
    try:
        db.session.execute(db.text('SELECT 1'))
        return jsonify({'connected': True})
    except Exception:
        # rollback — иначе сессия останется в "сломанном" состоянии
        # и следующий запрос к БД в этом же процессе тоже упадёт.
        db.session.rollback()
        return jsonify({'connected': False}), 503


@main.route('/')
@login_required
def index():
    """Главная страница — дашборд со сводной статистикой."""

    today = date.today()

    # Загружаем только активные подписки текущего пользователя.
    # current_user — объект User из Flask-Login, заполняется автоматически
    # через функцию load_user() в __init__.py.
    active_subs = Subscription.query.filter_by(
        user_id=current_user.id,
        status='active'
    ).all()

    # sum() с генераторным выражением — суммируем monthly_cost_rub каждой подписки.
    # monthly_cost_rub — @property из models.py, нормализует цену к месяцу
    # И переводит в рубли (подписки могут быть в RUB/USD/EUR — иначе сумма
    # на дашборде была бы бессмысленной смесью валют).
    total_monthly = round(sum(s.monthly_cost_rub for s in active_subs), 2)

    # Ближайшие платежи в течение 7 дней (включая сегодня)
    upcoming_7 = [
        s for s in active_subs
        if s.next_billing_date and 0 <= (s.next_billing_date - today).days <= 7
    ]

    # 5 последних добавленных подписок для таблицы "Последние"
    # .desc() — сортировка по убыванию id (чем больше id, тем новее запись)
    recent = Subscription.query.filter_by(
        user_id=current_user.id
    ).order_by(Subscription.id.desc()).limit(5).all()

    return render_template('main/index.html',
        total_monthly=total_monthly,
        active_count=len(active_subs),
        upcoming_7=upcoming_7,
        recent=recent,
        today=today,
        unread_count=_unread_count()
    )


@main.route('/subscriptions')
@login_required
def subscriptions():
    """Полный список всех подписок пользователя."""

    # Сортировка: сначала активные, внутри — по дате следующего платежа
    all_subs = Subscription.query.filter_by(
        user_id=current_user.id
    ).order_by(Subscription.status, Subscription.next_billing_date).all()

    return render_template('main/subscriptions.html',
        subscriptions=all_subs,
        today=date.today(),
        unread_count=_unread_count()
    )


@main.route('/calendar')
@login_required
def calendar():
    """Страница календаря платежей (FullCalendar.js, события из /calendar/events)."""
    return render_template('main/calendar.html', unread_count=_unread_count())


@main.route('/calendar/events')
@login_required
def calendar_events():
    """JSON-источник событий для FullCalendar.

    FullCalendar сам подставляет параметры ?start=...&end=... — границы
    текущего видимого диапазона (месяц/неделя). Возвращаем для каждой
    подписки её даты списаний, попадающие в этот диапазон, плюс уже
    зафиксированные платежи (история) из таблицы payments.
    """
    start_arg = request.args.get('start')
    end_arg = request.args.get('end')

    # FullCalendar присылает даты в формате ISO с временем (например,
    # '2026-06-01T00:00:00+03:00') — берём только первые 10 символов (YYYY-MM-DD).
    range_start = (
        date.fromisoformat(start_arg[:10]) if start_arg
        else date.today() - relativedelta(months=1)
    )
    range_end = (
        date.fromisoformat(end_arg[:10]) if end_arg
        else date.today() + relativedelta(months=2)
    )

    subs = Subscription.query.filter(
        Subscription.user_id == current_user.id,
        Subscription.status != 'cancelled'
    ).all()

    events = []
    for sub in subs:
        color = _subscription_color(sub)
        icon = sub.service.category.icon if (sub.service and sub.service.category) else '📦'
        service_name = sub.service.name if sub.service else '?'

        for occ_date in _billing_occurrences(sub, range_start, range_end):
            events.append({
                'title': f'{icon} {service_name} · {sub.price} {sub.currency}',
                'start': occ_date.isoformat(),
                'allDay': True,
                'color': color,
                'url': url_for('main.edit_subscription', sub_id=sub.id),
            })

    # Фактические платежи (история) — отдельным цветом, поверх прогнозов
    payments = (
        Payment.query
        .join(Subscription)
        .filter(
            Subscription.user_id == current_user.id,
            Payment.payment_date >= range_start,
            Payment.payment_date <= range_end
        )
        .all()
    )
    for p in payments:
        sub = p.subscription
        service_name = sub.service.name if sub.service else '?'
        events.append({
            'title': f'Оплачено: {service_name} · {p.amount} {p.currency}',
            'start': p.payment_date.isoformat(),
            'allDay': True,
            'color': '#198754',
            'url': url_for('main.edit_subscription', sub_id=sub.id),
        })

    return jsonify(events)


@main.route('/add-subscription', methods=['GET', 'POST'])
@login_required
def add_subscription():
    """Добавление новой подписки."""

    form = SubscriptionForm()

    # Заполняем choices из БД ЗДЕСЬ (не в forms.py), потому что:
    # 1. В момент импорта forms.py БД может быть недоступна
    # 2. Список категорий должен быть актуальным на момент запроса
    categories = Category.query.order_by(Category.name).all()
    form.category_id.choices = (
        [(0, '— Без категории —')] +
        [(c.id, f'{c.icon} {c.name}') for c in categories]
    )

    if form.validate_on_submit():
        # .strip() удаляет пробелы по краям строки
        service_name = form.service_name.data.strip()

        # ilike — case-insensitive LIKE в PostgreSQL: 'netflix' = 'Netflix' = 'NETFLIX'
        service = Service.query.filter(
            Service.name.ilike(service_name)
        ).first()

        # 0 в category_id означает "— Без категории —" (см. форму) → None
        cat_id = form.category_id.data if form.category_id.data != 0 else None

        if not service:
            service = Service(name=service_name, category_id=cat_id)
            db.session.add(service)
            # flush() выполняет SQL INSERT в рамках текущей транзакции,
            # НО не делает commit. Это присваивает service.id, который нам
            # нужен для создания Subscription ниже.
            db.session.flush()
        elif cat_id is not None and service.category_id != cat_id:
            # Сервис уже существует (например, его создал другой пользователь
            # без категории), но в этой форме выбрана категория — обновляем
            # её. Категория хранится на уровне Service (общая для всех
            # пользователей), поэтому такое уточнение видно сразу всем.
            service.category_id = cat_id

        sub = Subscription(
            user_id=current_user.id,
            service_id=service.id,
            price=form.price.data,
            currency=form.currency.data,
            billing_cycle=form.billing_cycle.data,
            next_billing_date=form.next_billing_date.data,
            notes=form.notes.data or None,  # Пустую строку заменяем на NULL
            color=form.color.data if form.use_custom_color.data else None
        )
        db.session.add(sub)
        db.session.flush()  # Нужно для получения sub.id перед созданием Notification

        # Создаём уведомление об этом событии
        db.session.add(Notification(
            user_id=current_user.id,
            subscription_id=sub.id,
            type='subscription_added',
            message=f'Добавлена подписка: {service_name}'
        ))

        # Один commit фиксирует все три объекта атомарно:
        # если что-то пойдёт не так — ни один из них не запишется в БД.
        db.session.commit()

        flash(f'Подписка на "{service_name}" добавлена!', 'success')
        return redirect(url_for('main.subscriptions'))

    return render_template('main/add_subscription.html', form=form)


@main.route('/edit-subscription/<int:sub_id>', methods=['GET', 'POST'])
@login_required
def edit_subscription(sub_id):
    """Редактирование существующей подписки.
    <int:sub_id> — параметр URL. Flask автоматически конвертирует его в int.
    """

    # get_or_404 — если объект не найден по PK, возвращает HTTP 404 Not Found
    sub = Subscription.query.get_or_404(sub_id)

    # Проверка владельца: пользователь может редактировать ТОЛЬКО свои подписки.
    # Без этой проверки любой авторизованный пользователь мог бы изменить чужую подписку.
    if sub.user_id != current_user.id:
        flash('Нет доступа к этой подписке.', 'danger')
        return redirect(url_for('main.subscriptions'))

    # Отменённую подписку нельзя редактировать — сначала её нужно
    # восстановить (main.restore_subscription). Проверка на сервере
    # дублирует скрытие кнопки "Редактировать" в шаблоне: даже если
    # пользователь наберёт URL вручную, сюда он не попадёт.
    if sub.status == 'cancelled':
        flash('Отменённую подписку нельзя редактировать. Сначала восстановите её.', 'warning')
        return redirect(url_for('main.subscriptions'))

    # obj=sub — предзаполняет форму данными из объекта sub.
    # WTForms читает атрибуты sub и ставит их как значения полей по умолчанию.
    form = EditSubscriptionForm(obj=sub)

    categories = Category.query.order_by(Category.name).all()
    form.category_id.choices = (
        [(0, '— Без категории —')] +
        [(c.id, f'{c.icon} {c.name}') for c in categories]
    )

    if form.validate_on_submit():
        service_name = form.service_name.data.strip()
        service = Service.query.filter(Service.name.ilike(service_name)).first()

        # 0 в category_id означает "— Без категории —" (см. форму) → None
        cat_id = form.category_id.data if form.category_id.data != 0 else None

        if not service:
            service = Service(name=service_name, category_id=cat_id)
            db.session.add(service)
            db.session.flush()
        elif cat_id is not None and service.category_id != cat_id:
            # См. комментарий в add_subscription — категория хранится
            # на уровне Service и обновляется по выбору из формы.
            service.category_id = cat_id

        # Обновляем поля объекта sub напрямую — SQLAlchemy отслеживает изменения
        # и при commit() выполнит UPDATE subscriptions SET ... WHERE id = sub.id
        sub.service_id        = service.id
        sub.price             = form.price.data
        sub.currency          = form.currency.data
        sub.billing_cycle     = form.billing_cycle.data
        sub.next_billing_date = form.next_billing_date.data
        sub.status            = form.status.data
        sub.notes             = form.notes.data or None
        sub.color             = form.color.data if form.use_custom_color.data else None

        db.session.commit()
        flash('Подписка обновлена.', 'success')
        return redirect(url_for('main.subscriptions'))

    # GET-запрос: вручную заполняем поля, которые obj=sub не покрывает
    if request.method == 'GET':
        form.service_name.data = sub.service.name if sub.service else ''
        if sub.service and sub.service.category_id:
            form.category_id.data = sub.service.category_id
        else:
            form.category_id.data = 0
        # Если у подписки нет своего цвета — показываем переключатель
        # выключенным, а в color picker подставляем цвет категории
        # (чтобы при включении переключателя там не было чёрного по умолчанию).
        form.use_custom_color.data = sub.color is not None
        form.color.data = sub.color or _subscription_color(sub)

    return render_template('main/edit_subscription.html', form=form, sub=sub)


@main.route('/cancel-subscription/<int:sub_id>')
@login_required
def cancel_subscription(sub_id):
    """Отмена подписки — soft delete: меняем статус, данные не удаляем.
    Soft delete важен: сохраняем историю платежей и можно "реактивировать".
    """
    sub = Subscription.query.get_or_404(sub_id)

    if sub.user_id != current_user.id:
        flash('Нет доступа.', 'danger')
        return redirect(url_for('main.subscriptions'))

    sub.status = 'cancelled'

    db.session.add(Notification(
        user_id=current_user.id,
        subscription_id=sub.id,
        type='cancelled',
        message=f'Подписка на "{sub.service.name}" отменена.'
    ))
    db.session.commit()

    flash(f'Подписка на "{sub.service.name}" отменена.', 'warning')
    return redirect(url_for('main.subscriptions'))


@main.route('/restore-subscription/<int:sub_id>')
@login_required
def restore_subscription(sub_id):
    """Возврат отменённой подписки в статус 'active'."""
    sub = Subscription.query.get_or_404(sub_id)

    if sub.user_id != current_user.id:
        flash('Нет доступа.', 'danger')
        return redirect(url_for('main.subscriptions'))

    sub.status = 'active'

    db.session.add(Notification(
        user_id=current_user.id,
        subscription_id=sub.id,
        type='subscription_restored',
        message=f'Подписка на "{sub.service.name}" восстановлена.'
    ))
    db.session.commit()

    flash(f'Подписка на "{sub.service.name}" восстановлена.', 'success')
    return redirect(url_for('main.subscriptions'))


@main.route('/delete-subscription/<int:sub_id>')
@login_required
def delete_subscription(sub_id):
    """Полное (безвозвратное) удаление подписки — в отличие от
    cancel_subscription это НЕ soft delete: строка удаляется из БД.

    cascade='all, delete-orphan' на Subscription.payments и
    Subscription.notifications (models.py) гарантирует, что вместе
    с подпиской удалятся и связанные платежи/уведомления — иначе
    в payments/notifications остались бы "осиротевшие" строки
    с несуществующим subscription_id.
    """
    sub = Subscription.query.get_or_404(sub_id)

    if sub.user_id != current_user.id:
        flash('Нет доступа.', 'danger')
        return redirect(url_for('main.subscriptions'))

    service_name = sub.service.name if sub.service else '?'

    db.session.delete(sub)
    db.session.commit()

    flash(f'Подписка на "{service_name}" полностью удалена.', 'danger')
    return redirect(url_for('main.subscriptions'))


@main.route('/mark-paid/<int:sub_id>')
@login_required
def mark_paid(sub_id):
    """Фиксирует платёж и сдвигает дату следующего списания на один период."""
    sub = Subscription.query.get_or_404(sub_id)

    if sub.user_id != current_user.id:
        flash('Нет доступа.', 'danger')
        return redirect(url_for('main.subscriptions'))

    # Создаём запись в таблице payments
    db.session.add(Payment(
        subscription_id=sub.id,
        amount=sub.price,
        currency=sub.currency,
        payment_date=date.today(),
        status='paid'
    ))

    # Сдвигаем дату следующего списания на один цикл вперёд.
    # relativedelta обрабатывает граничные случаи:
    # 31 марта + 1 месяц = 30 апреля (не ошибка переполнения).
    base = sub.next_billing_date or date.today()
    cycle_delta = {
        'weekly':    timedelta(weeks=1),
        'monthly':   relativedelta(months=1),
        'quarterly': relativedelta(months=3),
        'yearly':    relativedelta(years=1),
    }
    # .get() с timedelta(days=30) как fallback для неизвестных значений
    sub.next_billing_date = base + cycle_delta.get(sub.billing_cycle, timedelta(days=30))

    db.session.add(Notification(
        user_id=current_user.id,
        subscription_id=sub.id,
        type='payment_recorded',
        message=f'Платёж {sub.price} {sub.currency} за "{sub.service.name}" зафиксирован.'
    ))

    db.session.commit()
    flash(f'Платёж зафиксирован. Следующее списание: {sub.next_billing_date}', 'success')
    return redirect(url_for('main.subscriptions'))


@main.route('/notifications')
@login_required
def notifications():
    """Страница уведомлений — показывает все и помечает их как прочитанные."""

    notifs = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.sent_at.desc()).all()

    # Помечаем все непрочитанные как прочитанные
    Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).update({'is_read': True})
    db.session.commit()

    return render_template('main/notifications.html',
        notifications=notifs,
        unread_count=0
    )


@main.route('/settings/categories', methods=['GET', 'POST'])
@login_required
def manage_categories():
    """Список категорий + форма создания новой (CRUD, задача [11])."""

    form = CategoryForm()

    if form.validate_on_submit():
        category = Category(
            name=form.name.data.strip(),
            icon=form.icon.data.strip(),
            color=form.color.data
        )
        db.session.add(category)
        db.session.commit()
        flash(f'Категория "{category.name}" создана.', 'success')
        return redirect(url_for('main.manage_categories'))

    categories = Category.query.order_by(Category.name).all()

    return render_template('main/categories.html',
        form=form,
        categories=categories,
        unread_count=_unread_count()
    )


@main.route('/settings/categories/<int:cat_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_category(cat_id):
    """Редактирование категории."""
    category = Category.query.get_or_404(cat_id)

    form = CategoryForm(category.name, obj=category)

    if form.validate_on_submit():
        category.name = form.name.data.strip()
        category.icon = form.icon.data.strip()
        category.color = form.color.data
        db.session.commit()
        flash(f'Категория "{category.name}" обновлена.', 'success')
        return redirect(url_for('main.manage_categories'))

    return render_template('main/edit_category.html', form=form, category=category)


@main.route('/settings/categories/<int:cat_id>/delete')
@login_required
def delete_category(cat_id):
    """Удаление категории. Сервисы, привязанные к ней, остаются
    без категории (category_id = NULL) — сами подписки не трогаем.
    """
    category = Category.query.get_or_404(cat_id)

    # category.services — lazy='dynamic' (backref из Service.category_id)
    for service in category.services:
        service.category_id = None

    name = category.name
    db.session.delete(category)
    db.session.commit()

    flash(f'Категория "{name}" удалена.', 'warning')
    return redirect(url_for('main.manage_categories'))


@main.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """Страница профиля: смена имени/email, смена пароля, аватар,
    кастомизация интерфейса + статистика аккаунта.

    На странице несколько независимых форм (Profile/Password/Avatar/Appearance).
    Каждая форма имеет свою кнопку submit_*, поэтому по данным запроса легко
    понять, какую форму отправил пользователь.
    """

    # current_user.username/email — значения ДО возможного изменения.
    # Передаём их в ProfileForm, чтобы валидаторы validate_username/
    # validate_email знали, что считать «своим», а не чужим занятым значением.
    profile_form = ProfileForm(
        current_user.username, current_user.email,
        obj=current_user  # obj=... — предзаполняет поля текущими данными пользователя
    )
    password_form = ChangePasswordForm()
    avatar_form = AvatarForm()
    appearance_form = AppearanceForm()

    # ── Обработка формы профиля ──────────────────────────────────────────
    # profile_form.submit_profile.data == True только если нажата
    # именно кнопка "Сохранить изменения" (input name="submit_profile").
    if profile_form.submit_profile.data and profile_form.validate_on_submit():
        current_user.username = profile_form.username.data.strip()
        current_user.email = profile_form.email.data.strip()
        db.session.commit()
        flash('Профиль обновлён.', 'success')
        # redirect после успешного POST (паттерн Post/Redirect/Get) —
        # защищает от повторной отправки формы при обновлении страницы.
        return redirect(url_for('main.profile'))

    # ── Обработка формы смены пароля ─────────────────────────────────────
    if password_form.submit_password.data and password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            flash('Текущий пароль указан неверно.', 'danger')
        else:
            current_user.set_password(password_form.new_password.data)
            db.session.commit()
            flash('Пароль успешно изменён.', 'success')
        return redirect(url_for('main.profile'))

    # ── Обработка загрузки аватара ────────────────────────────────────────
    if avatar_form.submit_avatar.data and avatar_form.validate_on_submit():
        file = avatar_form.avatar.data
        ext = os.path.splitext(file.filename)[1].lower()

        upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'avatars')
        os.makedirs(upload_dir, exist_ok=True)

        # Удаляем старые файлы аватара этого пользователя (могли быть с другим
        # расширением), чтобы не копились "осиротевшие" файлы при замене.
        for old in os.listdir(upload_dir):
            if os.path.splitext(old)[0] == f'user_{current_user.id}':
                os.remove(os.path.join(upload_dir, old))

        filename = f'user_{current_user.id}{ext}'
        file.save(os.path.join(upload_dir, filename))

        current_user.avatar_url = f'uploads/avatars/{filename}'
        db.session.commit()
        flash('Аватар обновлён.', 'success')
        return redirect(url_for('main.profile'))

    # ── Обработка кастомизации интерфейса (акцентный цвет) ────────────────
    if appearance_form.submit_appearance.data and appearance_form.validate_on_submit():
        current_user.accent_color = appearance_form.accent_color.data
        db.session.commit()
        flash('Оформление обновлено.', 'success')
        return redirect(url_for('main.profile'))

    # GET: подставляем текущий акцентный цвет (или цвет Bootstrap по умолчанию)
    if request.method == 'GET':
        appearance_form.accent_color.data = current_user.accent_color or '#0d6efd'

    # ── Статистика аккаунта (для блока "О моём аккаунте") ────────────────
    # current_user.subscriptions — lazy='dynamic', поэтому .count() выполняет
    # SELECT COUNT(*) на стороне БД, а не загружает все строки в Python.
    total_subs = current_user.subscriptions.count()
    active_subs_count = current_user.subscriptions.filter_by(status='active').count()
    # (datetime.utcnow() - created_at).days — количество полных дней с регистрации.
    days_registered = (datetime.utcnow() - current_user.created_at).days

    return render_template('main/profile.html',
        profile_form=profile_form,
        password_form=password_form,
        avatar_form=avatar_form,
        appearance_form=appearance_form,
        total_subs=total_subs,
        active_subs_count=active_subs_count,
        days_registered=days_registered,
        unread_count=_unread_count()
    )


@main.route('/export/csv')
@login_required
def export_csv():
    """Экспорт всех подписок текущего пользователя в CSV-файл."""

    # Подписки вместе со связанными сервисом/категорией — чтобы не делать
    # лишних SQL-запросов внутри цикла (sub.service и sub.service.category
    # подгрузятся лениво при первом обращении, но это нормально для
    # небольшого личного списка подписок).
    subs = Subscription.query.filter_by(user_id=current_user.id)\
        .order_by(Subscription.id).all()

    # io.StringIO — «файл в памяти»: csv.writer пишет в него так же,
    # как писал бы в обычный открытый файл на диске.
    output = io.StringIO()
    writer = csv.writer(output)

    # Заголовок столбцов — он же ожидаемый формат для импорта обратно.
    writer.writerow([
        'service_name', 'category', 'price', 'currency',
        'billing_cycle', 'next_billing_date', 'status', 'notes'
    ])

    for sub in subs:
        writer.writerow([
            sub.service.name if sub.service else '',
            sub.service.category.name if sub.service and sub.service.category else '',
            sub.price,
            sub.currency,
            sub.billing_cycle,
            sub.next_billing_date.isoformat() if sub.next_billing_date else '',
            sub.status,
            sub.notes or ''
        ])

    # '﻿' — UTF-8 BOM (byte order mark). Без него Excel на Windows
    # открывает кириллицу в CSV как набор «кракозябр».
    csv_data = '﻿' + output.getvalue()

    # Response с заголовком Content-Disposition: attachment заставляет
    # браузер не отображать файл, а сразу предложить его сохранить.
    return Response(
        csv_data,
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=subscriptions.csv'}
    )


@main.route('/import/csv', methods=['GET', 'POST'])
@login_required
def import_csv():
    """Импорт подписок из CSV-файла того же формата, что и export_csv."""

    form = ImportForm()

    if form.validate_on_submit():
        # form.file.data — объект werkzeug.FileStorage (загруженный файл).
        # .stream.read() читает байты, .decode('utf-8-sig') убирает
        # BOM, если он есть (файл мог быть экспортирован нашей же кнопкой).
        raw_text = form.file.data.stream.read().decode('utf-8-sig')

        # csv.DictReader превращает каждую строку в словарь
        # {'service_name': 'Netflix', 'price': '599', ...},
        # используя первую строку файла как ключи.
        reader = csv.DictReader(io.StringIO(raw_text))

        # Допустимые значения для полей с ограниченным набором вариантов.
        # Если в CSV встретится что-то другое — подставляем значение по умолчанию.
        valid_cycles = {'weekly', 'monthly', 'quarterly', 'yearly'}
        valid_currencies = {'RUB', 'USD', 'EUR'}
        valid_statuses = {'active', 'paused', 'cancelled'}

        imported = 0
        skipped = 0
        errors = []  # Тексты ошибок по конкретным строкам — покажем пользователю

        # enumerate(reader, start=2) — нумерация строк начинается с 2,
        # т.к. строка 1 — это заголовок столбцов.
        for row_num, row in enumerate(reader, start=2):
            try:
                service_name = (row.get('service_name') or '').strip()
                if not service_name:
                    raise ValueError('пустое название сервиса')

                price = float(row.get('price', '0').replace(',', '.'))
                if price <= 0:
                    raise ValueError('цена должна быть больше 0')

                next_billing_date = datetime.strptime(
                    (row.get('next_billing_date') or '').strip(), '%Y-%m-%d'
                ).date()

                currency = (row.get('currency') or 'RUB').strip().upper()
                if currency not in valid_currencies:
                    currency = 'RUB'

                billing_cycle = (row.get('billing_cycle') or 'monthly').strip().lower()
                if billing_cycle not in valid_cycles:
                    billing_cycle = 'monthly'

                status = (row.get('status') or 'active').strip().lower()
                if status not in valid_statuses:
                    status = 'active'

                notes = (row.get('notes') or '').strip() or None
                category_name = (row.get('category') or '').strip()

                # Находим сервис по имени (без учёта регистра) или создаём новый.
                service = Service.query.filter(Service.name.ilike(service_name)).first()
                if not service:
                    category = None
                    if category_name:
                        category = Category.query.filter(
                            Category.name.ilike(category_name)
                        ).first()
                    service = Service(
                        name=service_name,
                        category_id=category.id if category else None
                    )
                    db.session.add(service)
                    db.session.flush()  # получаем service.id для Subscription ниже

                db.session.add(Subscription(
                    user_id=current_user.id,
                    service_id=service.id,
                    price=price,
                    currency=currency,
                    billing_cycle=billing_cycle,
                    next_billing_date=next_billing_date,
                    status=status,
                    notes=notes
                ))
                imported += 1

            except (KeyError, ValueError, AttributeError) as e:
                # Строка с ошибкой просто пропускается — остальные импортируются.
                skipped += 1
                errors.append(f'строка {row_num}: {e}')

        db.session.commit()

        if imported:
            flash(f'Импортировано подписок: {imported}.', 'success')
        if skipped:
            # ', '.join(errors[:5]) — показываем не больше 5 ошибок,
            # чтобы flash-сообщение не растягивалось на весь экран.
            flash(
                f'Пропущено строк: {skipped} ({", ".join(errors[:5])}).',
                'warning'
            )
        if not imported and not skipped:
            flash('Файл не содержит строк с данными.', 'info')

        return redirect(url_for('main.subscriptions'))

    return render_template('main/import_subscriptions.html',
        form=form,
        unread_count=_unread_count()
    )


@main.route('/export/json')
@login_required
def export_json():
    """Полный JSON-бэкап всех подписок и платежей текущего пользователя.

    В отличие от export_csv (только подписки, формат для повторного
    импорта), этот файл содержит ВСЁ — включая историю платежей —
    и предназначен для резервного копирования / переноса данных.
    """

    # .order_by(Subscription.id) — стабильный порядок, удобно для diff'ов между бэкапами
    subs = Subscription.query.filter_by(user_id=current_user.id)\
        .order_by(Subscription.id).all()

    data = {
        # isoformat() + 'Z' — время в UTC в формате ISO 8601 (как ожидают большинство JSON API)
        'exported_at': datetime.utcnow().isoformat() + 'Z',
        'user': {
            'username': current_user.username,
            'email': current_user.email,
        },
        'subscriptions': []
    }

    for sub in subs:
        data['subscriptions'].append({
            'service_name': sub.service.name if sub.service else None,
            'category': sub.service.category.name if sub.service and sub.service.category else None,
            'price': float(sub.price),          # Decimal не сериализуется в JSON напрямую
            'currency': sub.currency,
            'billing_cycle': sub.billing_cycle,
            'start_date': sub.start_date.isoformat() if sub.start_date else None,
            'next_billing_date': sub.next_billing_date.isoformat() if sub.next_billing_date else None,
            'status': sub.status,
            'notes': sub.notes,
            # sub.payments — lazy='dynamic', поэтому .order_by().all() выполняет отдельный SELECT
            'payments': [
                {
                    'amount': float(p.amount),
                    'currency': p.currency,
                    'payment_date': p.payment_date.isoformat(),
                    'status': p.status,
                }
                for p in sub.payments.order_by(Payment.payment_date).all()
            ]
        })

    # ensure_ascii=False — кириллица сохраняется как есть, а не как \uXXXX-escape.
    # indent=2 — человекочитаемое форматирование (это бэкап, его может открыть и человек).
    json_data = json.dumps(data, ensure_ascii=False, indent=2)

    return Response(
        json_data,
        mimetype='application/json',
        headers={'Content-Disposition': 'attachment; filename=subtracker_backup.json'}
    )


@main.route('/export/excel')
@login_required
def export_excel():
    """Экспорт подписок в Excel (.xlsx) с оформлением заголовков."""

    # Импортируем openpyxl здесь, а не в начале файла — он нужен только
    # для этого маршрута, и так не замедляет запуск приложения.
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    subs = Subscription.query.filter_by(user_id=current_user.id)\
        .order_by(Subscription.status, Subscription.next_billing_date).all()

    wb = Workbook()
    ws = wb.active
    ws.title = 'Подписки'

    headers = [
        'Сервис', 'Категория', 'Цена', 'Валюта',
        'Период', 'Следующее списание', 'Статус', 'Заметки'
    ]
    ws.append(headers)

    # Оформление заголовка: белый жирный текст на синем фоне
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='0D6EFD')
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')

    # Человекочитаемые подписи — как в шаблонах, а не сырые коды из БД
    cycle_labels = {
        'weekly': 'Еженедельно', 'monthly': 'Ежемесячно',
        'quarterly': 'Ежеквартально', 'yearly': 'Ежегодно'
    }
    status_labels = {'active': 'Активна', 'paused': 'Пауза', 'cancelled': 'Отменена'}

    for sub in subs:
        ws.append([
            sub.service.name if sub.service else '',
            sub.service.category.name if sub.service and sub.service.category else '',
            float(sub.price),
            sub.currency,
            cycle_labels.get(sub.billing_cycle, sub.billing_cycle),
            sub.next_billing_date.strftime('%d.%m.%Y') if sub.next_billing_date else '',
            status_labels.get(sub.status, sub.status),
            sub.notes or ''
        ])

    # Фиксированная ширина столбцов — без неё Excel показывает '#####'
    # для длинных значений (особенно дат и заметок).
    column_widths = [22, 18, 10, 8, 16, 18, 12, 40]
    for i, width in enumerate(column_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    # io.BytesIO — «файл в памяти» для бинарных данных (в отличие от
    # io.StringIO для текстового CSV). wb.save() пишет в него xlsx как в файл.
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)  # курсор в начало — иначе .read() вернёт пустую строку

    return Response(
        output.read(),
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=subscriptions.xlsx'}
    )


@main.route('/export/pdf')
@login_required
def export_pdf():
    """PDF-отчёт: сводка по расходам, прогноз и таблица активных подписок."""

    # Импортируем reportlab здесь же — по аналогии с openpyxl выше.
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    # _forecast_monthly_totals уже учитывает курсы валют (EXCHANGE_RATES_TO_RUB)
    from app.analytics.routes import _forecast_monthly_totals

    # ── Регистрация шрифта с поддержкой кириллицы ───────────────────────────
    # Встроенные шрифты ReportLab (Helvetica и т.д.) не содержат кириллицу —
    # русский текст отобразился бы как пустые квадраты. Регистрируем TTF-шрифт
    # с кириллицей: Arial на Windows, DejaVu Sans как запасной вариант на Linux.
    font_name, font_bold = 'Helvetica', 'Helvetica-Bold'
    font_candidates = [
        ('C:/Windows/Fonts/arial.ttf', 'C:/Windows/Fonts/arialbd.ttf'),
        ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
         '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    ]
    for regular_path, bold_path in font_candidates:
        if os.path.exists(regular_path) and os.path.exists(bold_path):
            pdfmetrics.registerFont(TTFont('Cyrillic', regular_path))
            pdfmetrics.registerFont(TTFont('Cyrillic-Bold', bold_path))
            font_name, font_bold = 'Cyrillic', 'Cyrillic-Bold'
            break

    today = date.today()
    active_subs = Subscription.query.filter_by(
        user_id=current_user.id, status='active'
    ).all()

    total_monthly = round(sum(s.monthly_cost_rub for s in active_subs), 2)
    total_yearly = round(total_monthly * 12, 2)

    forecast_totals = _forecast_monthly_totals(active_subs, today, months=12)
    forecast_values = list(forecast_totals.values())
    forecast_3 = round(sum(forecast_values[:3]), 2)
    forecast_6 = round(sum(forecast_values[:6]), 2)
    forecast_12 = round(sum(forecast_values[:12]), 2)

    # getSampleStyleSheet() — готовый набор стилей абзацев (Title, Heading2, Normal).
    # Переключаем шрифт у используемых стилей на наш кириллический.
    styles = getSampleStyleSheet()
    styles['Title'].fontName = font_bold
    styles['Heading2'].fontName = font_bold
    styles['Normal'].fontName = font_name

    elements = []
    elements.append(Paragraph('Отчёт по подпискам SubTracker', styles['Title']))
    elements.append(Paragraph(f'Пользователь: {current_user.username}', styles['Normal']))
    elements.append(Paragraph(f'Дата формирования: {today.strftime("%d.%m.%Y")}', styles['Normal']))
    elements.append(Spacer(1, 0.5 * cm))

    # ── Таблица "Сводка" ─────────────────────────────────────────────────────
    elements.append(Paragraph('Сводка', styles['Heading2']))
    summary_data = [
        ['Показатель', 'Значение'],
        ['Активных подписок', str(len(active_subs))],
        ['Расходы в месяц', f'{total_monthly:.2f} ₽'],
        ['Расходы в год', f'{total_yearly:.2f} ₽'],
        ['Прогноз на 3 месяца', f'{forecast_3:.2f} ₽'],
        ['Прогноз на 6 месяцев', f'{forecast_6:.2f} ₽'],
        ['Прогноз на 12 месяцев', f'{forecast_12:.2f} ₽'],
    ]
    summary_table = Table(summary_data, colWidths=[8 * cm, 6 * cm])
    summary_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTNAME', (0, 0), (-1, 0), font_bold),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0D6EFD')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')]),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 0.8 * cm))

    # ── Таблица "Активные подписки" ─────────────────────────────────────────
    elements.append(Paragraph('Активные подписки', styles['Heading2']))
    cycle_labels = {
        'weekly': 'Еженедельно', 'monthly': 'Ежемесячно',
        'quarterly': 'Ежеквартально', 'yearly': 'Ежегодно'
    }
    sub_data = [['Сервис', 'Категория', 'Цена', 'Период', 'Следующий платёж']]
    for sub in sorted(active_subs, key=lambda s: s.next_billing_date or date.max):
        sub_data.append([
            sub.service.name if sub.service else '',
            sub.service.category.name if sub.service and sub.service.category else '—',
            f'{sub.price} {sub.currency}',
            cycle_labels.get(sub.billing_cycle, sub.billing_cycle),
            sub.next_billing_date.strftime('%d.%m.%Y') if sub.next_billing_date else '—',
        ])

    if len(sub_data) == 1:
        sub_data.append(['Нет активных подписок', '', '', '', ''])

    sub_table = Table(sub_data, colWidths=[4.5 * cm, 3.5 * cm, 3 * cm, 3.5 * cm, 4 * cm])
    sub_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTNAME', (0, 0), (-1, 0), font_bold),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0D6EFD')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')]),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(sub_table)

    # SimpleDocTemplate.build() рендерит все elements в PDF, записывая в buffer.
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm)
    doc.build(elements)
    buffer.seek(0)

    return Response(
        buffer.read(),
        mimetype='application/pdf',
        headers={'Content-Disposition': 'attachment; filename=subtracker_report.pdf'}
    )
