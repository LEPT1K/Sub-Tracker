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

  // ── 1.5. Переключатель тёмной/светлой темы ────────────────
  // Сохранённую тему уже применили инлайн-скриптом в <head> base.html
  // (до отрисовки страницы, чтобы избежать "мигания" светлой темой).
  // Здесь только обновляем иконку кнопки и обрабатываем клик.
  const themeToggle = document.getElementById('theme-toggle');
  const themeIcon = themeToggle ? themeToggle.querySelector('i') : null;

  function applyThemeIcon(theme) {
    if (!themeIcon) return;
    // Луна — переключиться на тёмную, солнце — вернуться к светлой
    themeIcon.className = theme === 'dark' ? 'bi bi-sun-fill' : 'bi bi-moon-stars-fill';
  }

  applyThemeIcon(document.documentElement.getAttribute('data-bs-theme') === 'dark' ? 'dark' : 'light');

  if (themeToggle) {
    themeToggle.addEventListener('click', function () {
      const isDark = document.documentElement.getAttribute('data-bs-theme') === 'dark';
      const newTheme = isDark ? 'light' : 'dark';

      if (newTheme === 'dark') {
        document.documentElement.setAttribute('data-bs-theme', 'dark');
      } else {
        document.documentElement.removeAttribute('data-bs-theme');
      }
      localStorage.setItem('theme', newTheme);
      applyThemeIcon(newTheme);
    });
  }

  // ── 1.6. Маячок соединения с PostgreSQL ───────────────────
  // Опрашивает /api/db-status и раскрашивает бейдж в навбаре:
  // серый = проверка, зелёный = подключено, красный = нет связи с БД.
  const dbStatus = document.getElementById('db-status');

  function setDbStatus(connected) {
    if (!dbStatus) return;
    if (connected) {
      dbStatus.className = 'badge bg-success ms-auto me-2';
      dbStatus.title = 'PostgreSQL: подключено';
      dbStatus.innerHTML = '<i class="bi bi-database-check"></i>';
    } else {
      dbStatus.className = 'badge bg-danger ms-auto me-2';
      dbStatus.title = 'PostgreSQL: нет соединения с базой данных';
      dbStatus.innerHTML = '<i class="bi bi-database-x"></i>';
    }
  }

  function checkDbStatus() {
    fetch('/api/db-status')
      .then(function (response) {
        return response.json().then(function (data) {
          setDbStatus(response.ok && data.connected === true);
        });
      })
      .catch(function () {
        // Сетевая ошибка / сервер не ответил — считаем БД недоступной
        setDbStatus(false);
      });
  }

  if (dbStatus) {
    checkDbStatus();
    // Повторная проверка каждые 30 секунд — на случай, если служба
    // PostgreSQL упадёт уже после загрузки страницы.
    setInterval(checkDbStatus, 30000);
  }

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
