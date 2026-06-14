# ============================================================
# console_utils.py — обработчик закрытия консоли на Windows.
#
# Используется в run.py (dev-сервер) и launcher.py (.exe), чтобы
# процесс завершался сразу при закрытии окна консоли (крестиком),
# а не оставался "призраком" в фоне с открытым портом 5000.
# ============================================================

import os
import sys


def install_close_handler():
    """Завершает процесс по os._exit(0) при закрытии окна консоли.

    Без обработчика Windows посылает CTRL_CLOSE_EVENT, но процесс
    с запущенным Flask-сервером может остаться работать в фоне как
    "осиротевший" процесс, продолжая держать порт 5000.
    """
    if sys.platform != 'win32':
        return

    import ctypes

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
    def handler(event):
        os._exit(0)

    ctypes.windll.kernel32.SetConsoleCtrlHandler(handler, True)
    # Ссылка на объект-обработчик должна жить, иначе сборщик мусора
    # удалит его и Windows будет вызывать освобождённую функцию.
    install_close_handler._handler = handler
