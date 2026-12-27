"""Оновлення з інтернету: раз на день програма читає сторінку на GitHub і, якщо там є новіша версія, пропонує її.

Сама вона нічого не завантажує й не ставить: лише після «Оновити». Опис версії підписано ключем автора, тож
чужий файл не пройде, навіть якщо хтось дістанеться до сторінки. Після встановлення нова версія перевіряється,
і якщо вона не запускається, повертаються попередні файли.
"""
import base64
import hashlib
import http.client
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import appsettings as A
from applog import get_logger
from poster import BASE, QUEUE

log = get_logger()
REPO = "Loneliness22830/MusicLF"
SITE = f"https://raw.githubusercontent.com/{REPO}/main/"
PAGE = f"https://github.com/{REPO}/releases/latest"  # тут лежить повний інсталятор
# відкриті ключі, якими перевіряється підпис (закритого в програмі немає)
KEYS = [int(
    "aef112c158520e4abcd05f259181daa17b267df14d5a1d22c0da8713ac63014214fa5b748ffa80c2820de844f7cf798a425944dade37d8654263d0a6e0072b99"
    "0a7eed843f6782a8ac459f832969a9f80b5e449a4655a2ecb3750d672d1460dd64c7ce78fde0d49ece12904b85fa8d5245450b31c33fa2c8acfd0d1d4112812c"
    "2af70bd2ef05bafe8b7287714619c314b5de9fad3e49f757ccfd91870b0543aa847d1c787491c3aa696a9fc2c5c6e3b89a11ea285ab1e4ccad16e37c0f3bd04d"
    "76a12e3965d7f7a4fa8151c5b7095599fe425980dcd32b3dc502b0206da65cedc7c880f15611046006dc9f6dd3a3494c6618adc5c8be42588eb5bb45113717e3"
    "7f9c0a0a69b0183c88b9b08d81d741b1fcca627e9b882b2aaae7e951e04d0d1be5af6736b8e9d527d891c7c9f174a801346fd38298e8fa4f73564214c7166fd0"
    "6475a02e81d9616499d41006184f9f9f04be881ca7cb27f3028827aff453454ff14b40b3a8ef6dce8e6e7d7a6a3cb42beb45d2d1def049dfca845e08e09ef30d", 16)]
VER_RE = re.compile(r"\d{4}-\d\d-\d\d[a-z]?")
MAX_ZIP = 30 * 1024 ** 2
EVERY = timedelta(hours=20)
LATER = timedelta(days=3)

ST = {"stage": "", "pct": 0, "why": "", "setup": False, "stop": False}  # stage: "", load, wait, test, ready, done, error
_LOCK = threading.Lock()
_DO = {"restart": None, "busy": None}


class _Stop(Exception):
    """Людина натиснула «Скасувати» — до заміни файлів це завжди можна."""


class UpdateError(RuntimeError):
    """setup=True — цій версії потрібен новий інсталятор, а не лише файли."""

    def __init__(self, text, setup=False):
        super().__init__(text)
        self.setup = setup


# ---------------------------------------------------------------------
#  Сторінка з версіями
# ---------------------------------------------------------------------
def signed(data, sig, keys=None):
    """Підпис RSA (PKCS#1 v1.5, SHA-256) одним із відкритих ключів."""
    info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(data).digest()
    for n in keys or KEYS:
        size = (n.bit_length() + 7) // 8
        if len(sig) != size:
            continue
        want = b"\x00\x01" + b"\xff" * (size - len(info) - 3) + b"\x00" + info
        if pow(int.from_bytes(sig, "big"), 65537, n).to_bytes(size, "big") == want:
            return True
    return False


def _get(name, limit, step=None):
    """Файл зі сторінки програми. Адреса сталася ще в коді, переадресацій не слухаємо."""
    from tgbot_lite import _ssl

    u = urlsplit(SITE + name)
    con = (http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=20, context=_ssl()) if u.scheme == "https"
           else http.client.HTTPConnection(u.hostname, u.port, timeout=20))
    try:
        con.request("GET", u.path, headers={"User-Agent": "MusicLF", "Cache-Control": "no-cache"})
        r = con.getresponse()
        if r.status == 404:
            raise UpdateError("На сторінці оновлень поки нічого немає.")
        if r.status != 200:
            raise UpdateError(f"GitHub зараз не відповідає (код {r.status}). Спробуй пізніше.")
        out, n = [], 0
        while True:
            part = r.read(65536)
            if not part:
                break
            out.append(part)
            n += len(part)
            if n > limit:
                raise UpdateError("Файл оновлення завеликий, завантаження зупинено.")
            if step:
                step(n)
        return b"".join(out)
    except (OSError, http.client.HTTPException) as e:
        log.info("Оновлення: немає зв'язку з GitHub — %s", e)
        raise UpdateError("Немає зв'язку з GitHub. Перевір інтернет і спробуй ще раз.") from None
    finally:
        con.close()


def feed():
    """Опис найновішої версії: {"version", "file", "size", "sha256", "needs", "news": [{"v", "items"}]}."""
    raw = _get("latest.json", 512 * 1024)
    try:
        box = json.loads(raw)
        text, sig = box["data"], base64.b64decode(box["sig"], validate=True)
        if not signed(text.encode("utf-8"), sig):
            raise UpdateError("Підпис оновлення не збігається, тому його не прийнято.")
        d = json.loads(text)
        out = {"version": str(d["version"]), "file": str(d["file"]), "size": int(d["size"]), "sha256": str(d["sha256"]).lower(),
               "needs": [str(x) for x in d.get("needs") or []],
               "news": [{"v": str(x["v"]), "items": [str(t) for t in x["items"]][:20]} for x in (d.get("news") or [])[:40]]}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise UpdateError("Опис оновлення пошкоджений. Спробуй пізніше.") from None
    if not VER_RE.fullmatch(out["version"]) or not re.fullmatch(r"updates/[\w-]+(?:\.[\w-]+)*\.zip", out["file"]) or not 0 < out["size"] <= MAX_ZIP:
        raise UpdateError("Опис оновлення пошкоджений. Спробуй пізніше.")
    return out


def installed():
    """Версія файлів на диску (після оновлення й до перезапуску в пам'яті ще стара)."""
    try:
        m = re.search(r'VERSION = "([^"]+)"', (BASE / "whatsnew.py").read_text(encoding="utf-8"))
        return m.group(1) if m else ""
    except OSError:
        return ""


# ---------------------------------------------------------------------
#  Що знаємо зараз
# ---------------------------------------------------------------------
def _mem():
    d = A.load_state().get("update")
    return dict(d) if isinstance(d, dict) else {}


def _put(**kw):
    with _LOCK:
        d = _mem()
        d.update(kw)
        A.put_state(update=d)
        return d


def _time(text):
    try:
        return datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def fresh():
    """Знайдена новіша версія або None."""
    n, cur = _mem().get("new"), installed()
    return n if isinstance(n, dict) and cur and str(n.get("version") or "") > cur else None


def check():
    """Питає GitHub про нову версію. -> знайдена версія або None."""
    d, cur = feed(), installed()
    now = datetime.now().isoformat(timespec="seconds")
    if not cur or d["version"] <= cur:
        _put(at=now, new=None)
        return None
    items = [t for x in d["news"] if x["v"] > cur for t in x["items"]]
    _put(at=now, new={"version": d["version"], "size": d["size"], "items": items[:20]})
    return fresh()


def brief():
    """Для вікна: {"version", "show"} — чи є нова версія й чи час про неї нагадати."""
    n = fresh()
    if not n:
        return None
    m = _mem()
    wait = _time(m.get("later")) if m.get("later_v") == n["version"] else None
    return {"version": n["version"], "show": not (wait and datetime.now() < wait)}


def nice(version):
    """2026-12-25d -> 25.12.2026 (d)"""
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)([a-z]?)", version or "")
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)}" + (f" ({m.group(4)})" if m.group(4) else "") if m else version


def view():
    n, at, now = fresh(), _time(_mem().get("at")), datetime.now()
    when = "" if at is None else f"сьогодні о {at:%H:%M}" if at.date() == now.date() else f"{at:%d.%m} о {at:%H:%M}"
    return {"ok": True, "cur": nice(installed()), "checked": when,
            "new": {"version": nice(n["version"]), "mb": f"{max(0.1, n['size'] / 1024 ** 2):.1f}".replace(".", ","), "items": n["items"]} if n else None,
            "stage": ST["stage"], "pct": ST["pct"], "why": ST["why"], "setup": ST["setup"], "page": PAGE}


# ---------------------------------------------------------------------
#  Встановлення
# ---------------------------------------------------------------------
def _working():
    """Чи програма саме чимось зайнята (пост виходить, відео стискається) — тоді з перезапуском чекаємо."""
    if any(p.is_dir() for p in QUEUE.glob("sending_*")):
        return True
    m = sys.modules
    if any(getattr(m.get(n), "JOB", {}).get("job") for n in ("queuestudio", "historystudio", "adstudio", "settingsstudio")):
        return True
    if "batchstudio" in m and m["batchstudio"].STATE["job"] or "jobs" in m and m["jobs"].active():
        return True
    try:
        import ads

        if any(a["status"] == "sending" for a in ads.all_ads()):
            return True
    except Exception:
        pass
    return bool(_DO["busy"] and _DO["busy"]())


def working():
    """Чи робиться щось, що не можна обривати (пост виходить, відео стискається). Для перезапуску."""
    return _working()


def _quiet(stage, minutes=30):
    end = time.time() + minutes * 60
    while _working():
        ST.update(stage=stage)
        _go()
        if time.time() > end:
            return False
        time.sleep(1)
    return True


def _go():
    if ST["stop"]:
        raise _Stop


def _loaded(n, size):
    _go()
    ST.update(pct=min(100, int(100 * n / size)))


def _starts():
    """Чи запускається нова версія: окремий запуск без вікна, який відкриває всі сторінки й модулі."""
    out = BASE / "native_check.txt"
    out.unlink(missing_ok=True)
    cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(BASE / "native" / "main.py")]
    env = {k: v for k, v in os.environ.items() if k != "QT_SCALE_FACTOR"}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    try:
        subprocess.run(cmd + ["--check"], cwd=str(BASE), env=env, timeout=180, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    try:
        text = out.read_text(encoding="utf-8").strip()
    except OSError:
        return "перевірка не завершилась"
    return "" if text == "OK" else text


def _install():
    import updater

    d = feed()
    if d["version"] <= installed():
        _put(new=None)
        raise UpdateError("Найновіша версія вже встановлена.")
    if any(importlib.util.find_spec(x) is None for x in d["needs"]):
        raise UpdateError("Для цієї версії потрібен новий інсталятор. Завантаж його й постав поверх, усі дані лишаться.", setup=True)
    raw = _get(d["file"], d["size"], lambda n: _loaded(n, d["size"]))
    if len(raw) != d["size"] or hashlib.sha256(raw).hexdigest() != d["sha256"]:
        raise UpdateError("Файл завантажився не повністю. Спробуй ще раз.")
    if not _quiet("wait"):
        raise UpdateError("Програма досі публікує або обробляє відео. Спробуй оновити, коли вона закінчить.")
    with _LOCK:
        _go()
        ST.update(stage="test")
    try:
        slot, n = updater.apply(raw)
    except ValueError as e:
        raise UpdateError(f"Це оновлення не підходить: {e}") from None
    except OSError as e:
        raise UpdateError(f"Файли не замінилися, лишилась попередня версія ({e.strerror or e}).") from None
    bad = _starts()
    if bad:
        log.error("Оновлення %s не пройшло перевірку: %s", d["version"], bad[:1500])
        updater.rollback(slot)
        raise UpdateError("Нова версія не пройшла перевірку на цьому комп'ютері. Повернуто попередню, нічого не втрачено.")
    A.put(seen_changes=d["version"])  # список змін людина щойно бачила
    _put(new=None, done=d["version"])
    log.info("Програму оновлено до %s (файлів: %s)", d["version"], n)


def _work():
    try:
        _install()
    except _Stop:
        ST.update(stage="", stop=False)
        return
    except UpdateError as e:
        ST.update(stage="error", why=str(e), setup=e.setup)
        return
    except Exception as e:
        log.exception("Оновлення не встановилося")
        ST.update(stage="error", why=f"Не вдалося оновити: {e}", setup=False)
        return
    _quiet("ready")  # поки йшла перевірка, міг настати час поста
    ST.update(stage="done", why="")
    time.sleep(1.6)  # щоб людина встигла побачити «Готово»
    if _DO["restart"]:
        _DO["restart"]()


def begin():
    with _LOCK:
        if ST["stage"] in ("load", "wait", "test", "ready", "done"):
            return
        ST.update(stage="load", pct=0, why="", setup=False, stop=False)
    threading.Thread(target=_work, name="mlf-update", daemon=True).start()


def later():
    n = fresh()
    if n:
        _put(later=(datetime.now() + LATER).isoformat(timespec="seconds"), later_v=n["version"])


def handle(data):
    op = data.get("op")
    if op == "check":
        try:
            found = check()
        except UpdateError as e:
            return dict(view(), ok=False, msg=str(e))
        return dict(view(), **({} if found else {"note": "У тебе найновіша версія."}))
    if op == "start":
        begin()
    elif op == "later":
        later()
    elif op == "stop":
        with _LOCK:
            if ST["stage"] in ("load", "wait"):
                ST.update(stop=True)
    elif op == "clear" and ST["stage"] == "error":
        ST.update(stage="", why="", setup=False)
    return view()


# ---------------------------------------------------------------------
#  Раз на день
# ---------------------------------------------------------------------
def _due():
    at = _time(_mem().get("at"))
    now = datetime.now()
    return at is None or now - at > EVERY or at > now


def watch(found, notice, restart, busy=None):
    """Фон: після запуску й далі раз на день. found(версія) — знайшли нову, notice(текст) — підсумок оновлення."""
    _DO.update(restart=restart, busy=busy)

    def loop():
        done = _mem().get("done")
        if done:
            _put(done="")
            time.sleep(2.5)
            if done == installed():
                notice(f"Програму оновлено до версії {nice(done)}")
        time.sleep(12)
        while True:
            try:
                if A.load()["upd_check"] and not ST["stage"] and _due():
                    if check():
                        found(fresh()["version"])
            except UpdateError as e:
                log.info("Перевірка оновлень: %s", e)
            except Exception:
                log.exception("Перевірка оновлень не вдалася")
            time.sleep(1800)

    threading.Thread(target=loop, name="mlf-updates", daemon=True).start()
