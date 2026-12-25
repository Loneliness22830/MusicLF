"""Запуск панелі як окремої програми: MusicLF.exe (його збирає build_exe.bat)
або python launcher.py.

Режими:
  (за замовчуванням)  вікно програми + значок у треї. Закриття вікна ховає його
                      в трей, автопублікація працює далі. Повністю вийти можна
                      через трей («Вийти»).
  --browser           старий спосіб: сервер у цьому ж процесі, панель у браузері.
                      Так само запускається, якщо не встановлено pywebview.
  --server            службовий: лише сервер панелі (його запускає вікно).
Параметри: --port 8501, --hidden (стартувати без вікна, лише трей; так запускає
автозапуск), --no-browser (те саме, для старих скриптів).

Файли панелі (panel.py, poster.py та інші .py) лежать поруч як звичайні файли,
тому їх можна змінювати без перезбирання .exe.
"""
import argparse
import importlib
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
TITLE = "Music L.F."
# Версія логіки запуску. Якщо поруч з MusicLF.exe лежить launcher.py з більшою
# версією, exe запускає саме його: оновлення заставки й вікна не потребують
# перезбирання exe (потрібно лише один раз, щоб з'явилась ця можливість).
LAUNCHER_VERSION = 3
HEALTH_WAIT = 20  # скільки секунд чекати, поки сервер скаже «ok», перш ніж відкривати панель

# Запасні сторінки, якщо splash.py не знайдено (старі файли поруч з exe)
LOADING_HTML = """<!doctype html><meta charset="utf-8"><body style="margin:0;background:#0c0e11;
color:#e8eaef;font-family:'Segoe UI',sans-serif;display:flex;align-items:center;
justify-content:center;height:100vh"><div style="text-align:center">
<div style="font-size:54px;color:#a3e635">&#9834;</div>
<div style="font-size:22px;font-weight:600;margin-top:6px">Music L.F.</div>
<div style="color:#8d95a3;margin-top:8px">Запускаю панель…</div></div></body>"""

ERROR_HTML = """<!doctype html><meta charset="utf-8"><body style="margin:0;background:#0c0e11;
color:#e8eaef;font-family:'Segoe UI',sans-serif;display:flex;align-items:center;
justify-content:center;height:100vh"><div style="max-width:560px;text-align:center">
<div style="font-size:42px">&#9888;</div>
<div style="font-size:20px;font-weight:600;margin:8px 0">Панель не запустилась</div>
<div style="color:#8d95a3;line-height:1.6">%s<br>Подробиці дивись у файлі launcher.log
поруч із програмою.</div></div></body>"""


# ---------- заставка ----------
def _splash():
    """splash.py з папки панелі. Імпорт за назвою-рядком навмисно: так PyInstaller
    не вшиває його в exe, і завжди береться свіжий файл поруч."""
    try:
        if str(base_dir()) not in sys.path:
            sys.path.insert(0, str(base_dir()))
        return importlib.import_module("splash")
    except Exception as err:
        print(f"Заставка недоступна: {err}")
        return None


def _look():
    try:
        return importlib.import_module("palette").read_look(base_dir())
    except Exception:
        return {"mode": "light"}


def loading_page(look, port=None):
    sp = _splash()
    if not sp:
        return LOADING_HTML
    try:  # нова заставка знає порт: поки її видно, панель прогрівається у фоні
        return sp.page_html(look, port=port)
    except TypeError:
        return sp.page_html(look)


def error_page(look, message):
    sp = _splash()
    return sp.error_html(look, message) if sp else ERROR_HTML % message


def server_ready(port, timeout=1.5):
    """Streamlit відповідає «ok» на /_stcore/health, коли готовий віддавати сторінку."""
    for path in ("/_stcore/health", "/healthz"):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=timeout) as r:
                if r.status == 200:
                    return True
        except Exception:
            continue
    return False


def _delegate(argv):
    """Запускає новіший launcher.py, що лежить поруч з exe (див. LAUNCHER_VERSION)."""
    if not FROZEN or os.environ.get("MLF_LIVE") == "1":
        return None
    live = base_dir() / "launcher.py"
    try:
        m = re.search(r"^LAUNCHER_VERSION\s*=\s*(\d+)", live.read_text(encoding="utf-8"), re.M)
        if not m or int(m.group(1)) <= LAUNCHER_VERSION:
            return None
        os.environ["MLF_LIVE"] = "1"
        spec = importlib.util.spec_from_file_location("launcher_live", live)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.main(argv)
    except Exception as err:
        print(f"Новіший launcher.py не запустився, працюю вбудованим: {err}")
        os.environ.pop("MLF_LIVE", None)
        return None


# ---------- базові речі ----------
def base_dir():
    """Папка панелі: поруч з .exe (або з цим файлом, якщо запущено через Python)."""
    return Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent


def port_busy(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_port(port, timeout=90, alive=lambda: True):
    """Чекає, поки порт почне слухати. False, якщо не дочекались або сервер помер."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if port_busy(port):
            return True
        if not alive():
            return False
        time.sleep(0.4)
    return False


def control_port(port):
    """Порт для звернення «покажи вікно»: так другий запуск піднімає перший."""
    return port + 10000


PAGE_RE = re.compile(r"^[a-z_]{2,20}$")
TRAY_PAGES = [("◐ Сьогодні", "today"), ("📋 Черга", "queue"), ("➕ Новий пост", "new"), ("📦 Пакетно", "batch"),
              ("♫ Плеєр", "player"), ("⚙ Налаштування", "settings")]


def page_url(url, page=None):
    """Адреса панелі, що відкривається одразу на потрібній сторінці."""
    return f"{url}/?page={page}" if page and PAGE_RE.match(page) else url


def notify_running(port, page=None):
    """Просить уже запущену програму показати своє вікно (і, якщо задано, сторінку). True — відгукнулась."""
    msg = b"show" + (b":" + page.encode() if page and PAGE_RE.match(page) else b"")
    try:
        with socket.create_connection(("127.0.0.1", control_port(port)), timeout=1) as c:
            c.sendall(msg)
        return True
    except OSError:
        return False


def start_control_listener(port, on_show):
    try:
        srv = socket.socket()
        srv.bind(("127.0.0.1", control_port(port)))
        srv.listen(5)
    except OSError:
        return None

    def loop():
        while True:
            try:
                conn, _ = srv.accept()
            except OSError:
                return
            with conn:
                try:
                    data = conn.recv(64)
                    if data.startswith(b"show"):
                        page = data[5:].decode("ascii", "ignore") if data[4:5] == b":" else None
                        on_show(page if page and PAGE_RE.match(page) else None)
                except OSError:
                    pass

    threading.Thread(target=loop, daemon=True).start()
    return srv


def make_icon(size=256):
    """Значок програми (для вікна, трею та .exe): нота на лаймовому квадраті."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64
    ink = (12, 14, 17, 255)
    d.rounded_rectangle((2 * s, 2 * s, 62 * s, 62 * s), radius=14 * s, fill=(163, 230, 53, 255))
    d.ellipse((17 * s, 37 * s, 33 * s, 50 * s), fill=ink)
    d.rectangle((29 * s, 14 * s, 33 * s, 44 * s), fill=ink)
    d.polygon([(33 * s, 14 * s), (47 * s, 20 * s), (47 * s, 29 * s), (33 * s, 23 * s)], fill=ink)
    return img


def _deps():
    """Ніколи не викликається. Потрібна лише для PyInstaller: panel.py та інші
    файли він не аналізує, тому все, що вони імпортують, перелічено тут."""
    import aiogram  # noqa: F401
    import aiohttp  # noqa: F401
    import colorsys  # noqa: F401  (palette.py, заставка й кольори теми)
    import csv  # noqa: F401
    import html  # noqa: F401  (splash.py)
    import ctypes  # noqa: F401
    import hachoir  # noqa: F401
    import logging.handlers  # noqa: F401
    import mutagen  # noqa: F401
    import mutagen.id3  # noqa: F401
    import mutagen.mp3  # noqa: F401
    import PIL  # noqa: F401
    import PIL.Image  # noqa: F401  (картинки реклами й обкладинки)
    import pystray  # noqa: F401
    import secrets  # noqa: F401
    import shutil  # noqa: F401
    import telethon  # noqa: F401
    import tempfile  # noqa: F401
    import webview  # noqa: F401
    import zipfile  # noqa: F401


# ---------- сервер ----------
def server_cmd(port):
    if FROZEN:
        return [sys.executable, "--server", "--port", str(port)]
    return [sys.executable, str(Path(__file__).resolve()), "--server", "--port", str(port)]


def start_server(port, base):
    """Запускає сервер панелі окремим процесом без вікна."""
    log = open(base / "launcher.log", "a", encoding="utf-8")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    return subprocess.Popen(
        server_cmd(port), cwd=str(base), stdin=subprocess.DEVNULL,
        stdout=log, stderr=log, creationflags=flags,
    )


def run_server(port, base):
    """Streamlit із panel.py. Повертає код завершення."""
    panel = base / "panel.py"
    from streamlit.web import cli as stcli

    sys.argv = [
        "streamlit", "run", str(panel),
        "--server.headless=true",
        f"--server.port={port}",
        "--browser.gatherUsageStats=false",
        "--client.toolbarMode=minimal",  # без меню Streamlit: вигляд програми
        "--global.developmentMode=false",  # без цього збірка .exe не стартує
    ]
    try:  # доступ з телефону (Wi-Fi) — лише якщо ввімкнено й поставлено PIN; інакше тільки цей ПК
        import lan

        sys.argv += lan.server_args(base)
    except Exception:
        sys.argv.append("--server.address=localhost")
    return stcli.main()


# ---------- режим браузера (запасний) ----------
def run_browser(args, base):
    url = page_url(f"http://localhost:{args.port}", getattr(args, "page", None))
    quiet = args.hidden or args.no_browser
    if port_busy(args.port):
        print(f"Панель уже запущена: {url}")
        if not quiet:
            webbrowser.open(url)
        return 0
    if not quiet:
        opened = False
        sp = _splash()
        if sp is not None:  # одразу відкриваємо заставку: вона сама перейде в панель, коли сервер буде готовий
            try:
                page = Path(tempfile.gettempdir()) / "musiclf_start.html"
                page.write_text(sp.browser_html(_look(), url), encoding="utf-8")
                opened = webbrowser.open(page.as_uri())
            except Exception as err:
                print(f"Заставку не відкрито: {err}")
        if not opened:
            threading.Thread(
                target=lambda: wait_port(args.port) and webbrowser.open(url), daemon=True
            ).start()
    return run_server(args.port, base)


# ---------- режим вікна ----------
def _make_tray(on_show, on_quit, on_mini=None, mini_on=lambda: False):
    try:
        import pystray
    except ImportError:
        return None
    import desktop

    base = base_dir()

    def opener(page):
        return lambda icon, item: on_show(page)

    def toggle_pause(icon, item):
        try:
            desktop.toggle_pause()
        except Exception:
            pass
        icon.update_menu()

    sep = getattr(pystray.Menu, "SEPARATOR", None)
    items = [
        # 85: жива інформація прямо в меню трею (оновлюється раз на пів хвилини)
        pystray.MenuItem(lambda item: desktop.next_post_text(base), lambda icon, item: on_show("today"), enabled=True),
        pystray.MenuItem(lambda item: "▶ Зняти паузу" if desktop.paused() else "🌙 Пауза на сьогодні", toggle_pause),
        sep,
        pystray.MenuItem("Відкрити панель", lambda icon, item: on_show(), default=True),
        *[pystray.MenuItem(label, opener(page)) for label, page in TRAY_PAGES],
        sep,
        (pystray.MenuItem("Маленьке вікно поверх усіх", lambda icon, item: on_mini(), checked=lambda item: mini_on())
         if on_mini else None),
        pystray.MenuItem("Вийти (зупинить автопублікацію)", lambda icon, item: on_quit()),
    ]
    menu = pystray.Menu(*[i for i in items if i is not None])
    icon = pystray.Icon("MusicLF", make_icon(64), TITLE, menu)
    icon.run_detached()

    def refresh():  # меню з живою інформацією + 86: сповіщення Windows про нові події
        watcher = desktop.EventWatcher()
        while True:
            time.sleep(30)
            try:
                icon.update_menu()
            except Exception:
                pass
            try:
                note = desktop.notify_text(watcher.new())
                if note and desktop.notify_enabled():
                    icon.notify(note[1], note[0])
            except Exception:
                pass

    threading.Thread(target=refresh, daemon=True, name="mlf-tray").start()
    return icon


def run_desktop(args, base):
    import webview

    port = args.port
    url = f"http://localhost:{port}"
    hidden = args.hidden or args.no_browser
    child = None
    viewer_only = False

    if port_busy(port):
        if notify_running(port, getattr(args, "page", None)):  # програма вже працює: піднімаємо її вікно
            return 0
        viewer_only = True  # сервер запущено окремо (наприклад, start_panel.bat): лише вікно
    else:
        child = start_server(port, base)

    look = _look()
    sp = _splash()
    bg = sp.colors(look)["bg"] if sp else "#0c0e11"
    import desktop

    geom = {"width": 1280, "height": 860, **desktop.load_geometry(base, desktop.screens_of(webview))}  # 87
    opts = dict(html=loading_page(look, None if viewer_only else port), min_size=(960, 640), hidden=hidden and not viewer_only, **geom)
    try:  # колір вікна = колір заставки: без білого спалаху під час переходу в панель
        window = webview.create_window(TITLE, background_color=bg, **opts)
    except TypeError:  # дуже стара версія pywebview
        window = webview.create_window(TITLE, **opts)
    state = {"quit": False, "tray": None, "failed": False, "hidden": bool(opts["hidden"]), "mini": None}

    def _remember_size(width, height):
        desktop.save_geometry(base, width=width, height=height)

    def _remember_pos(x, y):
        desktop.save_geometry(base, x=x, y=y)

    for ev, fn in (("resized", _remember_size), ("moved", _remember_pos)):
        try:
            getattr(window.events, ev).__iadd__(fn)
        except Exception:
            pass

    def mini_toggle():
        """88: маленьке вікно поверх усіх — наступний пост і скільки до нього."""
        m = state["mini"]
        if m is not None:
            state["mini"] = None
            try:
                m.destroy()
            except Exception:
                pass
            return
        try:
            m = webview.create_window("Наступний пост", page_url(url, "mini"), width=340, height=170, on_top=True,
                                      resizable=True, min_size=(260, 140))
        except TypeError:
            m = webview.create_window("Наступний пост", page_url(url, "mini"), width=340, height=170, on_top=True)
        state["mini"] = m
        try:
            m.events.closed += lambda: state.update(mini=None)
        except Exception:
            pass

    def toggle_main():
        """90: Ctrl+Alt+M — показати або сховати вікно."""
        if state["hidden"]:
            show()
        else:
            state["hidden"] = True
            window.hide()

    def show(page=None):
        state["hidden"] = False
        window.show()
        if page:
            try:
                window.load_url(page_url(url, page))
            except Exception:
                pass

    def quit_app():
        state["quit"] = True
        try:
            window.hide()  # вікно зникає одразу, а зупинка йде вже непомітно
        except Exception:
            pass
        tray = state["tray"]
        if tray is not None:
            try:
                tray.stop()
            except Exception:
                pass
        window.destroy()

    def on_closing():
        # хрестик ховає вікно в трей: автопублікація має працювати далі
        if state["quit"] or state["failed"] or state["tray"] is None:
            return True
        state["hidden"] = True
        window.hide()
        return False

    window.events.closing += on_closing
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True  # кнопки «Завантажити» (журнал, копія налаштувань)
    except Exception:
        pass

    def step(i, text, pct):
        """Оновлює кроки й смужку на заставці (якщо вона вже намальована)."""
        try:
            window.evaluate_js(f"window.mlfStep && mlfStep({i}, {json.dumps(text)}, {pct})")
        except Exception:
            pass

    def boot():
        alive = (lambda: child.poll() is None) if child else (lambda: True)
        step(0, "Запускаю сервер панелі…", 14)
        deadline, pct = time.time() + 90, 14
        while time.time() < deadline and not port_busy(port):
            if not alive():
                break
            time.sleep(0.4)
            pct = min(42, pct + 1.2)  # смужка повзе, поки сервер прокидається
            step(0, None, round(pct))
        if not port_busy(port):
            # лишаємо повідомлення на екрані: хрестик тепер закриває вікно по-справжньому
            state["failed"] = True
            window.load_html(error_page(look, "Сервер панелі не відповів."))
            return
        step(1, "Завантажую модулі й планувальник…", 58)
        end = time.time() + HEALTH_WAIT
        while time.time() < end and alive() and not server_ready(port):
            time.sleep(0.3)
        step(2, "Відкриваю панель…", 86)
        target = page_url(url, getattr(args, "page", None))
        handed = False
        try:  # заставка сама перейде в панель, щойно прогрів закінчиться (без «порожнього» кадру між ними)
            if window.evaluate_js("typeof window.mlfGo === 'function'"):
                window.evaluate_js(f"mlfGo({json.dumps(target)})")
                handed = True
        except Exception:
            handed = False
        if not handed:
            window.load_url(target)
        while child and not state["quit"]:  # «Вимкнути панель» у налаштуваннях зупиняє сервер
            if child.poll() is not None:
                quit_app()
                return
            time.sleep(1)

    if not viewer_only:
        state["tray"] = _make_tray(show, quit_app, on_mini=mini_toggle, mini_on=lambda: state["mini"] is not None)
        start_control_listener(port, show)
        try:
            desktop.global_hotkey(toggle_main)
        except Exception:
            pass
    try:
        webview.start(boot)
    finally:
        tray = state["tray"]
        if tray is not None:
            try:
                tray.stop()
            except Exception:
                pass
        stop_child(child)
    return 0


def stop_child(child, wait=3):
    """Швидко зупиняє сервер разом із його ffmpeg (усе дерево процесів), не чекаючи фонових задач:
    недороблене (стиснення, перетворення в inbox) програма продовжить при наступному запуску."""
    if child is None or child.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], capture_output=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            pass
    if child.poll() is None:
        child.terminate()
    try:
        child.wait(wait)
    except subprocess.TimeoutExpired:
        child.kill()


# ---------- точка входу ----------
def main(argv=None):
    delegated = _delegate(argv)
    if delegated is not None:
        return delegated
    ap = argparse.ArgumentParser(description="Music L.F.: панель керування каналом")
    ap.add_argument("--port", type=int, default=8501)
    ap.add_argument("--hidden", action="store_true", help="стартувати без вікна, лише трей")
    ap.add_argument("--no-browser", action="store_true", help="те саме, що --hidden")
    ap.add_argument("--browser", action="store_true", help="відкрити в браузері, а не у вікні")
    ap.add_argument("--server", action="store_true", help="службовий режим: лише сервер")
    ap.add_argument("--page", default=None, help="відкрити одразу цю сторінку: queue, batch, new, settings…")
    args = ap.parse_args(argv)

    base = base_dir()
    os.chdir(base)
    sys.path.insert(0, str(base))

    if sys.stdout is None or sys.stderr is None:  # збірка без консолі: пишемо в файл
        sys.stdout = sys.stderr = open(base / "launcher.log", "a", encoding="utf-8")

    if not (base / "panel.py").exists():
        print(f"Не знайдено {base / 'panel.py'}. Поклади MusicLF.exe в одну папку з panel.py.")
        return 1

    if args.server:
        return run_server(args.port, base)
    if args.browser:
        return run_browser(args, base)
    try:
        import webview  # noqa: F401
    except ImportError:
        print("pywebview не встановлено: відкриваю панель у браузері.")
        return run_browser(args, base)
    return run_desktop(args, base)


if __name__ == "__main__":
    sys.exit(main())
