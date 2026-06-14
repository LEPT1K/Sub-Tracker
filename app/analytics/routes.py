# ============================================================
# analytics/routes.py — страница аналитики.
# Здесь выполняются реальные агрегирующие SQL-запросы к PostgreSQL
# и готовятся данные для графиков Chart.js на стороне браузера.
# ============================================================

import json
from flask import Blueprint, render_template
from flask_login import login_required, current_user
from datetime import date, datetime, timedelta
# relativedelta — для корректного прибавления месяцев/лет к дате
# (с учётом разной длины месяцев), используется в прогнозе расходов.
from dateutil.relativedelta import relativedelta
from app import db
from app.models import (
    Category, Service, Subscription, Payment, Notification,
    EXCHANGE_RATES_TO_RUB  # Курсы валют — для перевода сумм в рубли перед суммированием
)

analytics = Blueprint('analytics', __name__)


def _forecast_monthly_totals(active_subs, today, months=12):
    """Прогноз суммарных списаний по месяцам на `months` месяцев вперёд.

    Возвращает dict {'YYYY-MM': сумма}, где ключи — текущий месяц
    и `months - 1` месяцев после него, по порядку.

    Логика: для каждой активной подписки берём её next_billing_date
    и "проигрываем" будущие списания с шагом billing_cycle, пока
    не выйдем за пределы прогнозируемого периода. Каждое попавшее
    в прогноз списание прибавляем к сумме своего месяца.
    """

    # Шаг 1: создаём словарь со всеми месяцами прогноза, заполненными нулями.
    # Так график не будет иметь "дыр", даже если в каком-то месяце
    # списаний не предвидится.
    totals = {}
    cursor = date(today.year, today.month, 1)  # первое число текущего месяца
    for _ in range(months):
        totals[cursor.strftime('%Y-%m')] = 0.0
        cursor += relativedelta(months=1)
    # cursor теперь указывает на первый день месяца ПОСЛЕ периода прогноза —
    # используем его как границу остановки.
    horizon_end = cursor

    # Шаг 2: сопоставляем billing_cycle с шагом даты.
    cycle_delta = {
        'weekly':    timedelta(weeks=1),
        'monthly':   relativedelta(months=1),
        'quarterly': relativedelta(months=3),
        'yearly':    relativedelta(years=1),
    }

    # Шаг 3: для каждой подписки прибавляем её цену к каждому месяцу,
    # в который попадёт списание до конца горизонта прогноза.
    for sub in active_subs:
        if not sub.next_billing_date:
            continue

        delta = cycle_delta.get(sub.billing_cycle, relativedelta(months=1))
        charge_date = sub.next_billing_date
        # Переводим цену в рубли по фиксированному курсу — иначе списания
        # в долларах и рублях складывались бы как одинаковые единицы.
        price = float(sub.price) * EXCHANGE_RATES_TO_RUB.get(sub.currency, 1.0)

        # range(400) — защита от бесконечного цикла на случай некорректных
        # данных (например, delta == 0). 400 шагов с лихвой хватает на
        # любой разумный billing_cycle и горизонт в 12 месяцев.
        for _ in range(400):
            if charge_date >= horizon_end:
                break
            key = charge_date.strftime('%Y-%m')
            if key in totals:
                totals[key] += price
            charge_date += delta

    return totals


@analytics.route('/')
@login_required
def index():
    """Страница аналитики: метрики, графики, ближайшие платежи."""

    today = date.today()
    uid = current_user.id  # Короткий псевдоним — используется во всех запросах

    # ─── МЕТРИКИ ────────────────────────────────────────────────────────────
    # Загружаем все активные подписки пользователя одним запросом.
    # Используем список (не Query), т.к. нам нужны Python-вычисления через @property.
    active_subs = Subscription.query.filter_by(
        user_id=uid, status='active'
    ).all()

    # Суммируем нормализованную месячную стоимость через @property monthly_cost_rub.
    # Подписки могут быть в разных валютах (RUB/USD/EUR) — monthly_cost_rub
    # переводит каждую в рубли по EXCHANGE_RATES_TO_RUB, поэтому сумма имеет смысл.
    total_monthly = round(sum(s.monthly_cost_rub for s in active_subs), 2)
    total_yearly  = round(total_monthly * 12, 2)
    avg_per_sub   = round(total_monthly / len(active_subs), 2) if active_subs else 0.0

    # ─── ДАННЫЕ ДЛЯ DONUT-CHART: расходы по категориям ─────────────────────
    # Группируем активные подписки по категории прямо в Python, а не SQL —
    # т.к. перед суммированием каждую подписку нужно перевести в рубли через
    # monthly_cost_rub (SQL-сумма по Subscription.price смешала бы валюты).
    cat_totals = {}  # {(имя_категории, цвет): сумма_в_рублях}
    no_cat_total = 0.0

    for sub in active_subs:
        if sub.service and sub.service.category:
            cat = sub.service.category
            key = (cat.name, cat.color)
            cat_totals[key] = cat_totals.get(key, 0.0) + sub.monthly_cost_rub
        else:
            no_cat_total += sub.monthly_cost_rub

    # Формируем параллельные списки для Chart.js (labels и values должны совпадать по индексу)
    pie_labels = [name  for (name, color) in cat_totals.keys()]
    pie_values = [round(total, 2) for total in cat_totals.values()]
    pie_colors = [color for (name, color) in cat_totals.keys()]

    if no_cat_total > 0:
        pie_labels.append('Без категории')
        pie_values.append(round(no_cat_total, 2))
        pie_colors.append('#6c757d')

    # ─── ДАННЫЕ ДЛЯ BAR-CHART: топ-5 самых дорогих подписок ─────────────────
    # sorted() — встроенная Python-сортировка.
    # key=lambda s: s.monthly_cost_rub — сортируем по месячной цене в рублях,
    # иначе подписка в USD могла бы оказаться "дешевле" подписки в RUB
    # только из-за разницы валют, а не реальной стоимости.
    # reverse=True — от дорогих к дешёвым.
    # [:5] — срезаем первые 5 элементов.
    top5 = sorted(active_subs, key=lambda s: s.monthly_cost_rub, reverse=True)[:5]

    bar_labels = [s.service.name if s.service else '?' for s in top5]
    # Месячные и годовые суммы — для переключателя периода на графике.
    bar_values_monthly = [s.monthly_cost_rub for s in top5]
    bar_values_yearly = [round(v * 12, 2) for v in bar_values_monthly]
    bar_colors = []
    for s in top5:
        # Берём цвет категории сервиса, или серый по умолчанию
        if s.service and s.service.category:
            bar_colors.append(s.service.category.color)
        else:
            bar_colors.append('#6c757d')

    # ─── ИСТОРИЯ ПЛАТЕЖЕЙ ─────────────────────────────────────────────────────
    # Загружаем все платежи пользователя одним запросом и группируем по
    # месяцу в Python — так можно перевести каждый платёж в рубли через
    # Payment.currency перед суммированием (SQL SUM() смешал бы валюты).
    # Это также избавляет от SQL-функций, специфичных для СУБД
    # (date_trunc в PostgreSQL vs strftime в SQLite).
    payment_rows = db.session.query(Payment)\
        .join(Subscription, Subscription.id == Payment.subscription_id)\
        .filter(Subscription.user_id == uid)\
        .order_by(Payment.payment_date)\
        .all()

    # Обычный dict сохраняет порядок вставки ключей (Python 3.7+),
    # а payment_rows уже отсортированы по дате — значит ключи 'YYYY-MM'
    # окажутся в хронологическом порядке.
    history_totals = {}
    for p in payment_rows:
        key = p.payment_date.strftime('%Y-%m')
        rate = EXCHANGE_RATES_TO_RUB.get(p.currency, 1.0)
        history_totals[key] = history_totals.get(key, 0.0) + float(p.amount) * rate

    # ─── БЛИЖАЙШИЕ ПЛАТЕЖИ (следующие 30 дней) ───────────────────────────────
    upcoming = Subscription.query.filter(
        Subscription.user_id == uid,
        Subscription.status  == 'active',
        Subscription.next_billing_date >= today,
        Subscription.next_billing_date <= today + timedelta(days=30)
    ).order_by(Subscription.next_billing_date).all()

    # ─── ПРОГНОЗ РАСХОДОВ (следующие 12 месяцев, включая текущий) ────────────
    # _forecast_monthly_totals возвращает dict {'YYYY-MM': сумма},
    # упорядоченный от текущего месяца к будущим (Python 3.7+ сохраняет
    # порядок вставки ключей в обычном dict).
    forecast_totals = _forecast_monthly_totals(active_subs, today, months=12)

    # Суммы за 3 / 6 / 12 месяцев — для карточек над графиком.
    # list(forecast_totals.values())[:N] — первые N значений словаря.
    all_forecast_values = list(forecast_totals.values())
    forecast_3  = round(sum(all_forecast_values[:3]),  2)
    forecast_6  = round(sum(all_forecast_values[:6]),  2)
    forecast_12 = round(sum(all_forecast_values[:12]), 2)

    # ─── ОБЪЕДИНЕНИЕ ИСТОРИИ И ПРОГНОЗА В ОДИН LINE CHART ────────────────────
    # Общая ось X — непрерывный диапазон месяцев: HISTORY_MONTHS месяцев до
    # текущего, сам текущий месяц и 11 месяцев прогноза вперёд. Благодаря
    # непрерывности на графике видно и прошлое (фактические платежи), и
    # будущее (прогноз), без разрывов и без повтора текущего месяца на оси X.
    HISTORY_MONTHS = 6

    range_start = date(today.year, today.month, 1) - relativedelta(months=HISTORY_MONTHS)
    month_keys = []
    cursor = range_start
    for _ in range(HISTORY_MONTHS + 12):
        month_keys.append(cursor.strftime('%Y-%m'))
        cursor += relativedelta(months=1)

    combined_labels = [datetime.strptime(k, '%Y-%m').strftime('%b %Y') for k in month_keys]
    current_idx = HISTORY_MONTHS  # индекс текущего месяца в month_keys

    # Один dataset рисует сплошную линию (фактические платежи), второй —
    # пунктирную (прогноз). Текущий месяц присутствует в обоих массивах —
    # это точка соединения, в которой пунктир визуально продолжает сплошную линию.
    history_dataset = []
    forecast_dataset = []
    for i, key in enumerate(month_keys):
        if i <= current_idx:
            # Прошлые месяцы и текущий — фактические платежи (0, если их не было)
            history_dataset.append(round(history_totals.get(key, 0.0), 2))
        else:
            history_dataset.append(None)

        if i < current_idx:
            forecast_dataset.append(None)
        elif i == current_idx:
            # Текущий месяц — повторяем фактическое значение как старт пунктира
            forecast_dataset.append(round(history_totals.get(key, 0.0), 2))
        else:
            forecast_dataset.append(round(forecast_totals.get(key, 0.0), 2))

    # ─── ПЕРЕДАЧА ДАННЫХ В ШАБЛОН ─────────────────────────────────────────────
    # json.dumps() сериализует Python list → JSON-строку: ['a', 'b'] → '["a", "b"]'
    # Это нужно для безопасной вставки данных в JavaScript внутри HTML-шаблона.
    # Без json.dumps() можно получить XSS-уязвимость или SyntaxError в JS.
    return render_template('analytics/index.html',
        # Метрики
        total_monthly=total_monthly,
        total_yearly=total_yearly,
        avg_per_sub=avg_per_sub,
        active_count=len(active_subs),
        # Donut chart данные (JSON-строки)
        pie_labels=json.dumps(pie_labels),
        pie_values=json.dumps(pie_values),
        pie_colors=json.dumps(pie_colors),
        # Bar chart данные (переключатель периода: месяц / год)
        bar_labels=json.dumps(bar_labels),
        bar_values_monthly=json.dumps(bar_values_monthly),
        bar_values_yearly=json.dumps(bar_values_yearly),
        bar_colors=json.dumps(bar_colors),
        # Line chart данные (история + прогноз на одном графике)
        combined_labels=json.dumps(combined_labels),
        history_dataset=json.dumps(history_dataset),
        forecast_dataset=json.dumps(forecast_dataset),
        # Карточки прогноза расходов
        forecast_3=forecast_3,
        forecast_6=forecast_6,
        forecast_12=forecast_12,
        # Таблица
        upcoming=upcoming,
        today=today,
        # Курсы валют (без RUB) — для информационной подсказки в шаблоне,
        # объясняющей, по какому курсу подписки в USD/EUR пересчитаны в рубли.
        exchange_rates={k: v for k, v in EXCHANGE_RATES_TO_RUB.items() if k != 'RUB'},
        unread_count=Notification.query.filter_by(user_id=uid, is_read=False).count()
    )
