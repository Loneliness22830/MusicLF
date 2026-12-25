"""Службові запуски MusicLF-PC.exe від інсталятора: перенести дані, автозапуск, закрити програму. Без головного вікна.

--adopt "папка" [--no-archive] [--quiet]   скопіювати дані зі старої папки (код виходу — moving.MoveError.code)
--autostart on|off                          автозапуск разом із Windows
--quit                                      попросити відкриту програму закритись
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLAGS = ("--adopt", "--autostart", "--quit")


def _arg(name):
    i = sys.argv.index(name)
    return sys.argv[i + 1] if i + 1 < len(sys.argv) else ""


def _say(text):
    (ROOT / "native_adopt.txt").write_text(text, encoding="utf-8")


def _autostart(old=None):
    """Увімкнути автозапуск цієї програми. old — лише якщо зараз запускається стара з тієї папки."""
    import appsettings as A
    import autostart
    import settingsstudio

    if not autostart.supported():
        return False
    if old is not None:
        try:
            text = autostart.script_path().read_text(encoding="utf-16").lower()
        except (OSError, UnicodeError):
            return False
        if str(old).rstrip("\\/").lower() + "\\" not in text:
            return False
    autostart.enable(str(ROOT / settingsstudio.ANCHOR[True]), A.load()["open_browser"])
    return True


def adopt():
    import time

    import moving

    old, quiet, box = Path(_arg("--adopt").strip().strip('"')), "--quiet" in sys.argv, None
    if not quiet:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication, QProgressDialog

        app = QApplication(sys.argv[:1])
        app.setWindowIcon(QIcon(str(ROOT / "native" / "icon.png")))
        box = QProgressDialog("Рахую файли…", "Скасувати", 0, 1000)
        box.setWindowTitle("Music L.F.: перенесення даних")
        box.setWindowModality(Qt.WindowModality.ApplicationModal)
        box.setMinimumWidth(460)
        box.setMinimumDuration(0)
        box.setAutoClose(False)
        box.setAutoReset(False)
        box.show()
        app.processEvents()
    last = [0.0]

    def step(done, total, name):
        if box is None:
            return True
        now = time.time()
        if now - last[0] > 0.05 or done >= total:
            last[0] = now
            box.setLabelText(f"Копіюю дані: {done / 1024 ** 2:,.0f} із {total / 1024 ** 2:,.0f} МБ\n{name[:60]}".replace(",", " "))
            box.setValue(int(1000 * done / total) if total else 1000)
            app.processEvents()
        return not box.wasCanceled()

    try:
        r = moving.adopt(old, ROOT, "--no-archive" not in sys.argv, step)
        try:
            _autostart(old)
        except Exception:
            pass  # автозапуск можна ввімкнути в налаштуваннях
        _say(f"Перенесено файлів: {r['files']}.")
        return 0
    except moving.MoveError as e:
        _say(str(e))
        return e.code
    except Exception as e:
        _say(f"Не вдалося перенести дані: {e}")
        return 1


def autostart_switch():
    import autostart

    try:
        if _arg("--autostart") == "on":
            return 0 if _autostart() else 1
        # видалення програми: прибираємо лише свій автозапуск, чужий не чіпаємо
        text = autostart.script_path().read_text(encoding="utf-16").lower() if autostart.supported() else ""
        if str(Path(sys.executable)).lower() in text:
            autostart.disable()
        return 0
    except Exception as e:
        _say(str(e))
        return 1


def quit_running():
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtNetwork import QLocalSocket

    import main

    app = QCoreApplication(sys.argv[:1])
    s = QLocalSocket()
    s.connectToServer(main.gate_name())
    if s.waitForConnected(500):
        s.write(b"quit")
        s.waitForBytesWritten(500)
        s.waitForDisconnected(3000)
    del app
    return 0


def run():
    code = adopt() if "--adopt" in sys.argv else autostart_switch() if "--autostart" in sys.argv else quit_running()
    if sys.stdout:
        sys.stdout.flush()
    os._exit(code)
