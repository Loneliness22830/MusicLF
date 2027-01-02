"""Music L.F. — окрема програма (без браузера й без сервера). Запускає її MusicLF-PC.exe або: python native/main.py

Логіка (черга, Telegram, бот, розклад, пісні) — та сама, що у файлах поруч; тут лише вікно, трей і запуск.
"""
import gc
import json
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
T0 = time.time()


def _paths():
    os.chdir(ROOT)
    try:  # .exe щоразу розбирав би всі .py наново — хай зберігає готове. Окремо для кожної версії, щоб старе не прижилось
        import hashlib

        raw = b"".join((ROOT / n).read_bytes() for n in ("files_check.py", "whatsnew.py"))
        sys.pycache_prefix = str(ROOT / "__pycache__" / hashlib.sha1(raw).hexdigest()[:10])
        sys.dont_write_bytecode = False
    except OSError:
        pass
    for p in (str(HERE), str(ROOT)):
        if p not in sys.path:
            sys.path.insert(0, p)
    if (ROOT / "ffmpeg").is_dir():  # ffmpeg з інсталятора — окремо його ставити не треба
        os.environ["PATH"] = str(ROOT / "ffmpeg") + os.pathsep + os.environ.get("PATH", "")
    if sys.stdout is None or sys.stderr is None:  # .exe без чорного вікна: пишемо у файл
        sys.stdout = sys.stderr = open(ROOT / "native.log", "a", encoding="utf-8", buffering=1)
    else:
        for s in (sys.stdout, sys.stderr):  # вивід перенаправлено: кирилиця не має зупиняти запуск
            try:
                s.reconfigure(encoding="utf-8", errors="replace")
            except (AttributeError, ValueError, OSError):
                pass


def gate_name():
    """Одна програма на папку: за цією назвою другий запуск знаходить уже відкриту."""
    import hashlib

    return "musiclf-" + hashlib.sha1(str(ROOT).lower().encode()).hexdigest()[:12]


PID = ROOT / "native.pid"


def _same_program(pid):
    """Чи цей процес — справді ця програма (номер міг дістатися чужій)."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.OpenProcess.restype = wintypes.HANDLE
            h = k.OpenProcess(0x1000, False, pid)  # лише запитати назву
            if not h:
                return False
            buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            ok = k.QueryFullProcessImageNameW(wintypes.HANDLE(h), 0, buf, ctypes.byref(n))
            k.CloseHandle(wintypes.HANDLE(h))
            return bool(ok) and os.path.normcase(buf.value) == os.path.normcase(sys.executable)
        return str(HERE / "main.py").encode() in Path(f"/proc/{pid}/cmdline").read_bytes() or b"native/main.py" in Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, ValueError):
        return False


def _alive(probe, wait=6.0):
    """Відкрита копія прочитала наше «покажись»? (вона одразу закриває розмову)"""
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if probe.state() == probe.LocalSocketState.UnconnectedState or probe.waitForDisconnected(200):
            return True
    return False


def _replace_stuck():
    """Попередня копія висить і не відповідає: без цього програма «не відкривалась», доки не перезапустиш ПК.
    -> True, якщо її закрито і можна запускатися."""
    from PySide6.QtWidgets import QMessageBox

    try:
        pid = int(PID.read_text(encoding="ascii"))
    except (OSError, ValueError):
        pid = 0
    known = pid and pid != os.getpid() and _same_program(pid)
    print(f"попередня копія не відповідає (процес {pid})", flush=True)
    box = QMessageBox(QMessageBox.Icon.Warning, "Music L.F.", "Програма вже запущена, але не відповідає.")
    box.setInformativeText("Можна закрити ту копію й відкрити програму заново. Черга, розклад і налаштування збережені на диску."
                           if known else "Зачекай хвилину й відкрий ще раз. Якщо не допоможе — закрий MusicLF-PC.exe в диспетчері завдань (Ctrl+Shift+Esc).")
    again = box.addButton("Закрити й відкрити заново", QMessageBox.ButtonRole.AcceptRole) if known else None
    box.addButton("Зачекати" if known else "Зрозуміло", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if again is None or box.clickedButton() is not again or not _same_program(pid):
        return False
    try:
        os.kill(pid, 15 if sys.platform == "win32" else 9)
    except OSError as e:
        print(f"не вдалося закрити: {e}", flush=True)
        return False
    time.sleep(1.2)
    return True


def _first_run(br):
    """Зовсім нова програма: «Що нового» не показуємо — для людини нове все."""
    if (ROOT / "settings.json").exists() or br.pref("page"):
        return
    import appsettings
    import whatsnew

    appsettings.put(seen_changes=whatsnew.VERSION)
    br.relook()


def _handoff(win, show, hidden, running):
    """Попередня копія тримає вікно й планувальник до першого кадру нової.
    Команда swap сумісна і з випусками, які ще закривались до створення вікна."""
    from PySide6.QtCore import QEventLoop, Qt, QTimer

    if not hidden:
        frame = QEventLoop()
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(frame.quit)
        win.frameSwapped.connect(frame.quit, Qt.ConnectionType.QueuedConnection)
        timeout.start(30000)
        show()
        frame.exec()
        win.frameSwapped.disconnect(frame.quit)
        if not timeout.isActive() or not win.property("screenReady"):
            print("Перезапуск: нове вікно не готове", flush=True)
            return False
        timeout.stop()

    old = running()
    if old is None:
        return True
    if old.write(b"swap") != 4 or (old.bytesToWrite() and not old.waitForBytesWritten(1000)):
        return False
    old.disconnectFromServer()

    # Поки попередня копія завершує публікацію, інтерфейс продовжує малюватися.
    released = QEventLoop()
    timer = QTimer()
    deadline = time.monotonic() + 600

    def poll():
        probe = running()
        if probe is None:
            released.quit()
        else:
            probe.abort()
            if time.monotonic() >= deadline:
                released.exit(1)

    timer.timeout.connect(poll)
    timer.start(150)
    result = released.exec()
    timer.stop()
    return result == 0


def _scale():
    """«Масштаб інтерфейсу» з налаштувань — для всього вікна. Читаємо до створення вікна."""
    try:
        v = int(json.loads((ROOT / "settings.json").read_text(encoding="utf-8")).get("ui_scale", 100))
        if v != 100 and "QT_SCALE_FACTOR" not in os.environ:
            os.environ["QT_SCALE_FACTOR"] = f"{max(60, min(200, v)) / 100:.2f}"
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def _trim():
    """Вікно сховане в трей: віддаємо системі пам'ять, яка зараз не потрібна."""
    gc.collect()
    if sys.platform == "win32":
        try:
            import ctypes

            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetProcessWorkingSetSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
            k.SetProcessWorkingSetSize(k.GetCurrentProcess(), ctypes.c_size_t(-1).value, ctypes.c_size_t(-1).value)
        except Exception:
            pass
    else:
        try:
            import ctypes

            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except Exception:
            pass


def _dark_title(window, color, dark):
    """Рядок заголовка Windows — у кольорі програми, а не білий."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        h, dwm = ctypes.c_void_p(int(window.winId())), ctypes.windll.dwmapi
        on = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # 19 — старі збірки Windows 10
            if dwm.DwmSetWindowAttribute(h, attr, ctypes.byref(on), 4) == 0:
                break
        bgr = ctypes.c_int(color.red() | color.green() << 8 | color.blue() << 16)
        dwm.DwmSetWindowAttribute(h, 35, ctypes.byref(bgr), 4)  # Windows 11: точний колір
    except Exception:
        pass


def _old_bytecode():
    """Готовий код попередніх версій більше не потрібен."""
    import shutil

    keep = Path(sys.pycache_prefix or "").name
    if keep:
        for d in (ROOT / "__pycache__").iterdir():
            if d.is_dir() and d.name != keep:
                shutil.rmtree(d, ignore_errors=True)


def _start_engine(notice, ready):
    """Планувальник і чат з ботом — у фоні, щоб вікно з'явилось одразу. Якщо ще працює стара програма,
    пости публікує вона; щойно її закриють — беремо роботу на себе. Двічі той самий пост не вийде."""
    from applog import get_logger

    log = get_logger()
    try:
        import scheduler
        import tg_schedule
        import moving
        from poster import renumber_queue

        to = moving.moved_to()
        if to:  # дані вже в іншій папці — двічі той самий пост не вийде
            time.sleep(2)
            log.warning("Програму перенесено в %s — тут публікація вимкнена", to)
            notice.emit(f"Програму перенесено в {to}. Тут пости не виходять, відкривай нову.", "warn")
            return
        told = False
        while not scheduler.start_background():
            if not told:
                told = True
                time.sleep(2)
                notice.emit("Стара програма ще працює — пости публікує вона. Закрий її (і в треї), і ця продовжить сама.", "warn")
            time.sleep(10)
        scheduler._PROC_LOCK["other"] = False
        if told:
            log.info("Стару програму закрито — публікує нова")
            notice.emit("Стару програму закрито. Тепер пости публікує ця.", "")
        renumber_queue()
        ready.emit()
        try:
            import account

            account.remember()  # дані для входу — для всього ПК: у новій папці вводити знову не треба
        except Exception:
            log.exception("Дані для входу не запам'яталися")
        import chatbot

        chatbot.start_background()
        import moderator

        moderator.start_background()
        tg_schedule.archive_past()
        _old_bytecode()
        import updater

        n = updater.sweep()
        if n:
            log.info("Файли старої програми прибрано: %s", n)
    except Exception:
        log.exception("Нова програма: планувальник не запустився")


def _check():
    """MusicLF-PC.exe --check: чи все потрібне потрапило у збірку (без вікна). Результат — у native_check.txt."""
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")
    out = []
    try:
        from PySide6.QtCore import QUrl
        from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
        from PySide6.QtWidgets import QApplication

        app = QApplication(sys.argv[:1])
        import bridge as B

        engine, br = QQmlApplicationEngine(), B.Bridge()
        engine.rootContext().setContextProperty("backend", br)
        engine.addImportPath(str(HERE))
        for f in ("Main", "Rail", "TopNav", "SysBox", "Logo", "Backdrop", "Card", "LookCard", "Cities", "Lyrics", "Standby", "Globe", "Crown", "Beams", "Queue", "Today", "New", "Batch", "Files", "Player", "PlayerFocus", "Deck", "SoundLab", "History", "Notes", "Moderator", "Stats", "Ads", "Settings", "Knob", "Extra", "News", "Update", "Setup", "Soon", "Lock", "Sound", "Video"):
            c = QQmlComponent(engine, QUrl.fromLocalFile(str(HERE / f"{f}.qml")))
            if not c.isReady():
                out.append(c.errorString().strip())
        for m in ("scheduler", "chatbot", "tg_schedule", "queuestudio", "standbystudio", "todaystudio", "newstudio", "batchstudio", "filesview", "playerstudio", "historystudio", "notes", "moderator", "adstudio", "settingsstudio", "moving", "account", "tglogin", "onboarding", "online", "updater", "undo", "quickpost", "montage", "looks", "lyrics", "frame", "archive", "songinfo", "service", "wavemeter", "tagger", "numpy", "telethon", "ssl"):
            try:
                __import__(m)
            except Exception as e:
                out.append(f"{m}: {type(e).__name__}: {e}")
        del app
    except Exception as e:
        out.append(f"{type(e).__name__}: {e}")
    (ROOT / "native_check.txt").write_text(("OK" if not out else "\n".join(out)) + "\n", encoding="utf-8")
    sys.stdout.flush()
    os._exit(1 if out else 0)


def main():
    _paths()
    import tgbot_lite

    tgbot_lite.install()  # легка заміна aiogram — до першого імпорту sender
    _scale()
    if "--check" in sys.argv:
        _check()
    import service

    if any(f in sys.argv for f in service.FLAGS):
        service.run()
    os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false;qt.text.font.db=false")
    from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
    from PySide6.QtGui import QAction, QColor, QFont, QFontDatabase, QGuiApplication, QIcon, QSurfaceFormat
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

    if sys.platform != "win32":
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        QSurfaceFormat.setDefaultFormat(fmt)
    else:
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MusicLF.PC")  # свій значок на панелі завдань
        except Exception:
            pass
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Music L.F.")
    app.setQuitOnLastWindowClosed(False)

    # одна програма на папку: другий запуск просто показує вже відкрите вікно
    name = gate_name()

    def running():
        s = QLocalSocket()
        s.connectToServer(name)
        return s if s.waitForConnected(400) else None

    probe = running()
    replacing = probe is not None and "--again" in sys.argv
    if replacing:
        probe.abort()
        probe = None
    want = sys.argv[sys.argv.index("--page") + 1] if "--page" in sys.argv[:-1] else ""  # ярлик на сторінку
    if probe is not None:
        if "--hidden" not in sys.argv:
            probe.write(f"page:{want}".encode() if want else b"hide" if "--hide" in sys.argv else b"show")
            probe.waitForBytesWritten(400)
            if not _alive(probe) and "--hide" not in sys.argv and _replace_stuck():
                probe.abort()
                probe = None
        if probe is not None:
            return 0
    gate = QLocalServer()

    def claim():
        # Не прибираємо сокет живої програми, навіть якщо паралельно запустили ярлик.
        if not gate.listen(name):
            other = running()
            if other is not None:
                other.abort()
                return False
            QLocalServer.removeServer(name)
            if not gate.listen(name):
                return False
        try:
            PID.write_text(str(os.getpid()), encoding="ascii")
        except OSError:
            pass
        return True

    if not replacing and not claim():
        return 1

    for f in sorted((HERE / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    app.setFont(QFont("Manrope", 10))
    QQuickWindow.setTextRenderType(QQuickWindow.TextRenderType.NativeTextRendering)

    import bridge as B
    import desktop

    br = B.Bridge()
    has_tray = QSystemTrayIcon.isSystemTrayAvailable() or bool(os.environ.get("MLF_TRAY"))
    hidden = "--hidden" in sys.argv and has_tray
    br.set_shown(not hidden)
    br.set_restarting(replacing)
    _first_run(br)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", br)
    engine.addImportPath(str(HERE))
    engine.load(QUrl.fromLocalFile(str(HERE / "Main.qml")))
    if not engine.rootObjects():
        print("Вікно не відкрилось — дивись помилки вище")
        return 1
    win = engine.rootObjects()[0]
    win.setPersistentGraphics(False)
    win.setPersistentSceneGraph(False)  # сховане вікно не тримає пам'ять відеокарти

    icon = QIcon(br.picture())
    app.setWindowIcon(icon)

    # розмір і місце вікна — як минулого разу (окремо від старої програми)
    g = {"width": 1360, "height": 860}
    try:
        g.update(json.loads(br.pref("geom") or "{}"))
    except ValueError:
        pass
    area = [s.availableGeometry() for s in app.screens()]
    win.resize(int(min(g["width"], area[0].width())), int(min(g["height"], area[0].height() - 48)))
    if "x" in g and any(a.adjusted(-40, -10, -160, -80).contains(int(g["x"]), int(g["y"])) for a in area):
        win.setPosition(int(g["x"]), int(g["y"]))
    else:
        a = area[0]
        win.setPosition(a.x() + (a.width() - win.width()) // 2, a.y() + max(36, (a.height() - win.height()) // 2))

    def save_geom():
        if win.visibility() == win.Visibility.Windowed:
            br.setPref("geom", json.dumps({"width": win.width(), "height": win.height(), "x": win.x(), "y": win.y(), "max": False}))
        elif win.visibility() == win.Visibility.Maximized:
            old = json.loads(br.pref("geom") or "{}")
            br.setPref("geom", json.dumps(dict(old, max=True)))

    def _title():
        t = br._theme
        side = QColor(t["side"])
        if side.alpha() < 255:  # напівпрозоре меню — беремо колір, який справді видно
            bg, k = QColor(t["bg"]), side.alphaF()
            side = QColor(*(round(x * k + y * (1 - k)) for x, y in ((side.red(), bg.red()), (side.green(), bg.green()), (side.blue(), bg.blue()))))
        return side, side.lightnessF() < .5

    def show():
        br.set_shown(True)
        _dark_title(win, *_title())
        if json.loads(br.pref("geom") or "{}").get("max") and not win.isVisible():
            win.showMaximized()
        else:
            win.show()
        win.raise_()
        win.requestActivate()

    def hide():
        # Hide before leaving focus. Otherwise the regular list and rail can
        # start incubating delegates immediately before being destroyed again.
        focused = bool(win.property("playerFocusActive"))
        was_maximized = focused and win.property("beforeFullscreen") == win.Visibility.Maximized.value
        if not focused:
            save_geom()
        win.hide()
        br.set_shown(False)
        if focused:
            # Pre-fullscreen geometry was saved by QML; set state while
            # hidden so reopening does not flash an extra normal window.
            win.setWindowState(Qt.WindowState.WindowMaximized if was_maximized else Qt.WindowState.WindowNoState)
        QTimer.singleShot(1200, lambda: None if br.shown else (win.releaseResources(), engine.collectGarbage(), engine.trimComponentCache(), _trim()))
        if has_tray and not br.pref("tray_hint"):
            br.setPref("tray_hint", "1")
            tray.showMessage("Music L.F. працює далі", "Вікно сховано біля годинника. Пости виходять за розкладом. "
                             "Вимкнути зовсім — «⏻» у меню програми.", icon, 6000)

    if replacing:
        if want:
            br.openPage.emit(want)
        win.contentItem().setEnabled(False)
        if not _handoff(win, show, hidden, running) or not claim():
            return 1
        win.contentItem().setEnabled(True)
        br.set_restarting(False)

    tray = QSystemTrayIcon(icon)
    menu = QMenu()
    act_next = QAction("…")
    act_next.setEnabled(False)
    act_pause = QAction("Пауза на сьогодні")
    act_open, act_quit, act_again = QAction("Відкрити"), QAction("Вийти (зупинить автопублікацію)"), QAction("Перезапустити")
    menu.addAction(act_next)
    menu.addSeparator()
    menu.addAction(act_open)
    menu.addAction(act_pause)
    menu.addSeparator()
    menu.addAction(act_again)
    menu.addAction(act_quit)

    def fill_menu():
        act_next.setText(desktop.next_post_text(ROOT))
        act_pause.setText("Зняти паузу" if desktop.paused() else "Пауза на сьогодні")

    def leave():
        save_geom()
        win.hide()
        tray.hide()
        QTimer.singleShot(0, app.quit)

    menu.aboutToShow.connect(fill_menu)
    act_open.triggered.connect(show)
    act_pause.triggered.connect(desktop.toggle_pause)
    act_quit.triggered.connect(leave)
    act_again.triggered.connect(br.restart)
    tray.setContextMenu(menu)
    tray.setToolTip("Music L.F.")
    tray.activated.connect(lambda r: show() if r in (tray.ActivationReason.Trigger, tray.ActivationReason.DoubleClick) else None)
    tray.show()

    br.hideAsked.connect(lambda: hide() if has_tray else leave())
    br.quitAsked.connect(leave)

    again = {"proc": None, "wait": False, "t": 0.0}

    def restart():
        """Перезапуск без закриття: нова копія завантажується у фоні, ця тим часом на екрані й працює далі.
        Коли нова готова, вона каже «swap» — і лише тоді ця закривається. Не вийшло — ця просто лишається."""
        if again["proc"] or again["wait"]:
            return
        import online

        def ready():  # пост виходить чи відео стискається — не обриваємо
            told = False
            while online.working():
                if not told:
                    told = True
                    br.notice.emit("Зараз щось робиться. Перезапущу програму, щойно закінчиться.", "")
                time.sleep(1)
            br.restartReady.emit()

        again["wait"] = True
        threading.Thread(target=ready, name="mlf-restart", daemon=True).start()

    def spawn():
        import subprocess

        again["wait"] = False
        save_geom()
        br.set_restarting(True)
        br.savePrefs()
        cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(HERE / "main.py")]
        env = {k: v for k, v in os.environ.items() if k != "QT_SCALE_FACTOR"}
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        page = str(json.loads(br.pref("page") or '""') or "")
        try:
            again["proc"] = subprocess.Popen(cmd + ["--again"] + (["--page", page] if page else []) + ([] if br.shown else ["--hidden"]), cwd=str(ROOT), env=env, close_fds=True)
        except OSError as e:
            return stay(f"Не вдалося перезапустити: {e}. Програма працює далі.")
        again["t"] = time.monotonic()
        guard.start(500)

    def stay(why):
        import online

        guard.stop()
        again["swap"] = False
        again["proc"] = None
        if online.ST["stage"] == "done":
            # Закрити вікно прогресу. Повторити перезапуск можна з меню.
            online.ST.update(stage="")
        br.set_restarting(False)
        br.notice.emit(why, "error")

    def check():
        p = again["proc"]
        if p and p.poll() is not None:
            stay("Нова копія програми не запустилась. Ця працює далі.")
        elif p and time.monotonic() - again["t"] > 90 and not again.get("swap"):
            p.kill()
            stay("Перезапуск триває надто довго, тому його скасовано. Програма працює далі.")

    guard = QTimer()
    guard.timeout.connect(check)

    def swap():
        """Нова копія готова. Якщо саме зараз виходить пост — спершу хай вийде."""
        import online

        proc = again["proc"]
        if proc is None or again.get("swap"):
            return
        again["swap"] = True

        def finish(_):
            if proc is again["proc"] and proc.poll() is None:
                leave()

        # Окремий потік: br.busy() сам чекає, доки спорожніє пул запитів.
        def worker():
            while proc.poll() is None and online.working():
                time.sleep(0.5)
            br.ran.emit(finish, None)

        threading.Thread(target=worker, name="mlf-swap", daemon=True).start()

    br.restartReady.connect(spawn)
    br.restartAsked.connect(restart)

    def knock():
        con = gate.nextPendingConnection()
        con.waitForReadyRead(300)
        word = bytes(con.readAll())
        con.close()
        if not word:  # нова копія лише перевіряла, чи ця ще працює
            return
        if word == b"swap":
            return swap()
        if word == b"quit":  # інсталятор оновлює програму
            return leave()
        hide() if word == b"hide" and has_tray else show()
        if word.startswith(b"page:"):
            br.openPage.emit(word[5:].decode("utf-8", "ignore"))

    gate.newConnection.connect(knock)

    # Ctrl+Alt+M — показати / сховати з будь-якої програми
    class Relay(QObject):
        hit = Signal()

    relay = Relay()
    relay.hit.connect(lambda: hide() if win.isVisible() and win.isActive() else show())
    try:
        desktop.global_hotkey(relay.hit.emit)
    except Exception:
        pass

    # сповіщення Windows: пост вийшов або щось не вийшло
    watch = {"w": None}

    def events():  # журнал читається у фоні: вікно не чекає диска
        if watch["w"] is None:
            watch["w"] = desktop.EventWatcher()
            return None
        note = desktop.notify_text(watch["w"].new())
        return note if note and desktop.notify_enabled() else None

    def every():
        br.later(events, lambda note: note and tray.showMessage(note[0], note[1], icon, 7000))
        br.look()

    beat = QTimer()
    beat.timeout.connect(every)

    def new_look():
        """Стиль чи тему змінено: рядок заголовка й значки — у ті самі кольори."""
        nonlocal icon
        _dark_title(win, *_title())
        icon = QIcon(br.picture())
        app.setWindowIcon(icon)
        win.setIcon(icon)
        tray.setIcon(icon)

    br.themeChanged.connect(new_look)
    beat.start(30000)

    def new_version(version):
        br.look()
        if not br.shown:
            tray.showMessage("Є нова версія Music L.F.", "Відкрий програму, щоб побачити, що змінилось, і оновити.", icon, 8000)

    br.updateFound.connect(new_version)
    try:
        import online

        online.watch(br.updateFound.emit, lambda t: br.notice.emit(t, ""), br.restartAsked.emit, br.busy)
    except Exception:
        print("Перевірка оновлень не запустилась", flush=True)
    threading.Thread(target=_start_engine, args=(br.notice, br.engineReady), name="mlf-boot", daemon=True).start()
    if not replacing and not hidden:
        show()
    if not replacing and want:
        br.openPage.emit(want)
    print(f"вікно за {time.time() - T0:.1f} с", flush=True)
    app._keep = (engine, br, tray, menu, gate, beat, relay, guard)  # щоб Python не прибрав їх раніше
    code = app.exec()
    br.savePrefs()
    try:
        import memo

        memo.flush()
    except Exception:
        pass
    import logging

    logging.shutdown()
    sys.stdout.flush()
    os._exit(code)  # фонові потоки (планувальник, бот) — демони, чекати їх не треба


if __name__ == "__main__":
    sys.exit(main())
