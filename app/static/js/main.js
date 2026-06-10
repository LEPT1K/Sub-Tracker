// ============================================================
// main.js — клиентский JavaScript.
// Подключается в base.html на всех страницах.
// Код выполняется ПОСЛЕ загрузки HTML (скрипт в конце body).
// ============================================================

// DOMContentLoaded — событие, которое срабатывает когда весь HTML
// разобран браузером. Гарантирует, что DOM-элементы уже существуют.
document.addEventListener('DOMContentLoaded', function () {

  // ── 1. Автоматическое закрытие flash-сообщений ────────────
  // Только flash-сообщения имеют класс alert-dismissible (см. base.html).
  // Информационные подсказки на страницах (например, .alert-info на
  // странице импорта) НЕ должны закрываться сами — пользователь должен
  // успеть их прочитать.
  const alerts = document.querySelectorAll('.alert-dismissible');
  alerts.forEach(function (alert) {
    // setTimeout(функция, миллисекунды) — откладывает выполнение на 4 секунды
    setTimeout(function () {
      // bootstrap.Alert.getOrCreateInstance(el).close() — Bootstrap JS API:
      // запускает анимацию исчезновения и удаляет элемент из DOM.
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 4000); // 4000 мс = 4 секунды
  });

  // ── 2. Confirm-диалог для опасных действий ────────────────
  // Ищем все ссылки с атрибутом data-confirm.
  // В шаблоне subscriptions.html: <a data-confirm="Текст?" href="/cancel/1">
  const confirmLinks = document.querySelectorAll('[data-confirm]');
  confirmLinks.forEach(function (link) {
    link.addEventListener('click', function (event) {
      // event.preventDefault() — отменяем стандартный переход по ссылке
      event.preventDefault();
      // dataset.confirm читает атрибут data-confirm из HTML
      const message = link.dataset.confirm;
      // window.confirm() — браузерный диалог OK/Отмена.
      // Возвращает true если пользователь нажал OK.
      if (window.confirm(message)) {
        // Пользователь подтвердил — выполняем переход
        window.location.href = link.href;
      }
      // Если нажал Отмена — ничего не происходит
    });
  });

});
