"""Міст між вікном (QML) і логікою програми. Кожен запит іде у фоновому потоці, вікно не завмирає."""
import base64
import hashlib
import json
import os
import re
import shutil
import tempfile
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, QObject, QRunnable, Qt, QThreadPool, QUrl, Signal, Slot

from applog import get_logger
from poster import BASE
import frame

log = get_logger()
PREFS = BASE / "native_ui.json"
PLAY = Path(tempfile.gettempdir()) / "musiclf_play"
_PLAY_LOCK = threading.Lock()
READY = ("today", "new", "batch", "files", "queue", "player", "ads", "questions", "moderator", "notes", "history", "settings", "standby")  # вкладки, які вже є в новій програмі
START = time.time()
_FILE = re.compile(r"^/f/([\w-]{8,40})/\w+$")


def local(path):
    return QUrl.fromLocalFile(str(path)).toString()


def _urls(x):
    """Логіка віддає файли як «/f/токен/mp3» (для браузера) — тут потрібні просто шляхи."""
    if isinstance(x, dict):
        return {k: _urls(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_urls(v) for v in x]
    if isinstance(x, str) and x.startswith("/f/"):
        import audioserve

        m = _FILE.match(x.split("?")[0])
        path = audioserve._FILES.get(m.group(1)) if m else None
        return local(path) if path else ""
    return x


def theme():
    import appsettings as A
    import looks
    import palette

    S = A.load()
    win = None
    if S.get("mode_follow"):
        from theme import windows_mode

        win = windows_mode()
    S = dict(S, mode=palette.shown_mode(S, datetime.now(), win))
    dark = S["mode"] == "dark"
    out = dict(looks.tokens(looks.key(S), dark), motion=bool(S.get("ui_motion", True)) and not S.get("lite_mode"), lite=bool(S.get("lite_mode")), performance=S.get("performance_profile", "balanced"))
    if out["font"] == "Segoe UI" and not Path(os.environ.get("WINDIR", "/"), "Fonts", "segoeui.ttf").exists():
        out.update(font="MLF Source", head="MLF Source", label="MLF Source", tagf="MLF Source")
    if S.get("own_accent"):
        out["own"] = True
        old = out["accent"]
        new = palette.effective_accent(S)
        out["link"] = _mix(new, "#ffffff" if dark else "#000000", 0.4 if dark else 0.25)
        for k in ("pick", "meter", "ron"):  # усе, що було кольору стилю, — твоїм кольором
            if out[k] == old:
                out[k] = new
        out.update(accent=new, on=looks.ink_on(new), nacc=new if looks._lum(new) > .16 else _mix(new, "#ffffff", .35))
        out["pickInk"] = looks.ink_on(out["pick"])
        if out["ron"] == new:
            out["ronInk"] = looks.ink_on(new)
    return out


def _mix(a, b, k):
    x, y = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(p + (q - p) * k):02x}" for p, q in zip(x, y))


def _hex(c):
    """rgba(130, 160, 215, .16) -> #AARRGGBB (так кольори розуміє вікно)."""
    m = re.fullmatch(r"rgba\((\d+), (\d+), (\d+), ([\d.]+)\)", c)
    if not m:
        return c
    r, g, b = (int(m.group(i)) for i in (1, 2, 3))
    return f"#{round(float(m.group(4)) * 255):02x}{r:02x}{g:02x}{b:02x}"


def info():
    import appsettings as A
    import botconfig

    S = A.load()
    keys = [k for k in S["menu_order"] if k not in S["hidden_pages"] and k in A.PAGES]
    logo = BASE / "logo.png"
    import whatsnew

    news = [t for _, t in whatsnew.ITEMS] if str(S.get("seen_changes") or "") < whatsnew.VERSION else []
    import onboarding
    import online

    return {"news": news, "upd": online.brief(), "setup": onboarding.needed(), "pages": [{"key": k, "name": A.page_name(k)} for k in keys], "pin": bool(S.get("pin_hash")) and not _PIN["open"],
            "name": str(S.get("tag_artist") or "Music L.F.")[:22], "chan": str(botconfig.channel() or ""),
            "logo": local(logo) if logo.exists() else "", "base": BASE.as_posix(),
            "start": S.get("start_page") if S.get("start_page") in READY else "standby", "memory": bool(S.get("ui_memory", True)), "times": list(S.get("default_times") or [])}


# ---------------------------------------------------------------------
#  Дії самого вікна: стан системи в меню, пауза, PIN
# ---------------------------------------------------------------------
_PIN = {"n": 0, "wait": 0.0, "open": False}


def _pin(data):
    import appsettings as A
    import secretbox

    left = _PIN["wait"] - time.time()
    if left > 0:
        return {"ok": True, "open": False, "wait": int(left) + 1, "text": f"Забагато спроб. Зачекай {int(left) + 1} с"}
    if secretbox.pin_ok(str(data.get("pin") or ""), A.load().get("pin_hash")):
        _PIN.update(n=0, open=True)
        return {"ok": True, "open": True}
    _PIN["n"] += 1
    if _PIN["n"] >= 5:
        _PIN.update(n=0, wait=time.time() + 60)
        return {"ok": True, "open": False, "wait": 60, "text": "Забагато спроб. Зачекай 60 с"}
    n = 5 - _PIN["n"]
    return {"ok": True, "open": False, "text": f"PIN не той. Лишилось спроб: {n}"}


def _ago(seconds):
    m = int(seconds // 60)
    d, h, m = m // 1440, m // 60 % 24, m % 60
    return f"{d} дн. {h} год" if d else f"{h} год {m} хв" if h else f"{m} хв" if m else "менше хвилини"


@frame.whole
def rail():
    import ads
    import applog
    import appsettings as A
    import scheduler
    import tg_schedule
    from poster import list_queue

    S, now = A.load(), datetime.now()
    q = list_queue()
    tg = tg_schedule.list_scheduled()
    if S["paused"]:
        plan = ("пауза до кінця дня" if S["paused_until"] else "на паузі", "warn")
    elif scheduler.is_running():
        plan = ("працює", "good")
    elif scheduler.other_instance():
        plan = ("у старій програмі", "warn")
    elif time.time() - START < 20:
        plan = ("запускається", "")
    else:
        plan = ("вимкнено", "bad")
    rows = [["Планувальник", *plan], ["У черзі", len(q), ""]]
    when = [d for f in q for d in [scheduler.get_schedule(f)] if d] + [d for _, d, _ in tg if d and d >= now]
    if when:
        d = min(when)
        days = (d.date() - now.date()).days
        name = "сьогодні" if days == 0 else "завтра" if days == 1 else f"{d:%d.%m}"
        rows.append(["Далі", f"{name} о {d:%H:%M}", "bad" if d < now else ""])
    if tg:
        rows.append(["У Telegram", len(tg), ""])
    bad_ads, wait_ads = len(ads.attention()), len(ads.upcoming())
    if bad_ads:
        rows.append(["Реклама не вийшла", bad_ads, "bad"])
    rows.append(["Програма працює", _ago(time.time() - START), ""])
    return {"ok": True, "rows": rows, "paused": bool(S["paused"]),
            "counts": {"queue": len(q) + len(tg), "ads": wait_ads},
            "bad": {"queue": any(scheduler.get_error(f) for f in q), "ads": bool(bad_ads)},
            "events": [list(e) for e in applog.today_events(4)]}


def _app(data):
    op = data.get("op")
    if op == "pin":
        return _pin(data)
    if op == "pause_today":
        import scheduler

        scheduler.pause_today()
    elif op == "news_seen":
        import appsettings as A
        import whatsnew

        A.put(seen_changes=whatsnew.VERSION)
        return {"ok": True}
    elif op == "resume":
        import appsettings as A

        A.put(paused=False, paused_until="")
    return rail()


def _service(name):
    if name == "app":
        return _app
    if name == "sb":
        import standbystudio

        def state(data):
            out = standbystudio.handle(data)
            if (out.get("status") or {}).get("t") == "Вимкнено" and time.time() - START < 20:
                out["status"] = {"k": "ok", "t": "Запуск", "tip": "Програма щойно відкрилась"}
            return out

        return state
    if name == "qs":
        import queuestudio
        import tg_schedule

        queuestudio.TG_OK["ok"] = bool(tg_schedule.status()[0])

        def queue(data):
            if data.get("urls"):  # перетягнуті файли
                data["paths"] = [u.toLocalFile() for u in map(QUrl, data.pop("urls")) if u.isLocalFile()]
            return queuestudio.dropped(data) if data.get("op") in ("drop", "make") else queuestudio.handle(data)

        return queue
    if name == "td":
        import queuestudio
        import tg_schedule
        import todaystudio

        def today(data):
            if data.get("op") != "progress":
                queuestudio.TG_OK["ok"] = bool(tg_schedule.status()[0])
            return todaystudio.handle(data)

        return today
    if name == "bs":
        import batchstudio
        import tg_schedule

        batchstudio.TG_OK["ok"] = bool(tg_schedule.status()[0])
        return batchstudio.handle
    if name == "fv":
        import filesview

        return filesview.handle
    if name == "pl":
        import playerstudio

        return playerstudio.handle
    if name == "ly":
        import lyrics

        return lyrics.handle
    if name == "md":
        import moderator

        return moderator.handle
    if name == "nt":
        import notes

        return notes.handle
    if name == "hs":
        import historystudio
        import tg_schedule

        historystudio.TG_OK["ok"] = bool(tg_schedule.status()[0])
        return historystudio.handle
    if name == "as":
        import adstudio
        import tg_schedule

        adstudio.TG_OK["ok"] = bool(tg_schedule.status()[0])

        def ads_(data):
            if data.get("op") == "photo":  # картинка — обраний, перетягнутий чи вставлений файл
                paths = data.get("paths") or [u.toLocalFile() for u in map(QUrl, data.get("urls") or []) if u.isLocalFile()]
                p = Path(paths[0]) if paths else None
                if p is None or not p.is_file() or p.stat().st_size > 60 * 1024 ** 2:
                    return {"ok": False, "msg": "Картинку не додано: файл не відкрився або завеликий."}
                data = {"op": "photo", "data": base64.b64encode(p.read_bytes()).decode()}
            return adstudio.handle(data)

        return ads_
    if name == "ob":
        import onboarding

        return onboarding.handle
    if name == "un":
        import undo

        return undo.handle
    if name == "up":
        import online

        return online.handle
    if name == "qd":
        import questionstudio

        def daily(data):
            paths = data.pop("paths", None)
            if paths and data.get("op") == "act" and data.get("a") == "q_bg_load":
                p = Path(paths[0])
                if not p.is_file() or p.stat().st_size > 25 * 1024 ** 2:
                    return {"ok":False,"msg":"Файл не відкрився або перевищує 25 МБ."}
                data["data"] = base64.b64encode(p.read_bytes()).decode()
            return questionstudio.handle(data)

        return daily
    if name == "ss":
        import settingsstudio

        settingsstudio.CTX["native"] = True

        def settings(data):
            paths = data.pop("paths", None)
            if paths:  # картинка, архів оновлення чи копія — обраний файл
                p = Path(paths[0])
                if not p.is_file() or p.stat().st_size > (25 if data.get("a")=="q_bg_load" else 120) * 1024 ** 2:
                    return {"ok": False, "msg": "Файл не відкрився або завеликий."}
                data["data"] = base64.b64encode(p.read_bytes()).decode()
            r = settingsstudio.handle(data)
            if r.get("pin_ok"):  # PIN щойно поставив сам господар — вікно не замикаємо
                _PIN["open"] = True
            return r

        return settings
    if name == "np":
        import newstudio

        def new(data):
            if data.get("urls"):  # перетягнуті файли приходять адресами file:///…
                data["paths"] = [u.toLocalFile() for u in map(QUrl, data.pop("urls")) if u.isLocalFile()]
            return newstudio.handle(data)

        return new
    raise KeyError(name)


class _Job(QRunnable):
    def __init__(self, bridge, rid, name, payload):
        super().__init__()
        self.args = bridge, rid, name, payload

    def run(self):
        bridge, rid, name, payload = self.args
        data, t0 = {}, time.monotonic()
        try:
            data = json.loads(payload)
            if _locked() and data.get("op") != "pin":
                out = {"ok": False}
            elif name == "media" and data.get("op") == "prepare":
                out = {"ok": True, "url": bridge.play(data.get("url", "")) if bridge.media_current(data) else ""}
            else:
                out = _urls(_service(name)(data))
                if (name == "ss" and data.get("op") in ("set", "reset", "act")) or (name == "ob" and data.get("op") in ("use", "finish", "channel")) or (name == "up" and data.get("op") in ("check", "later")):
                    bridge.lookAsked.emit()  # колір, тема, меню могли змінитись
        except Exception as e:
            log.warning("Вікно: дія «%s» не вдалася — %s", data.get("op"), e)
            traceback.print_exc()
            out = {"ok": False, "msg": f"Не вдалося: {e}"}
        took = time.monotonic() - t0
        if took > 1.5 and data.get("op") in ("state", "post", "covers", "overview"):
            print(f"{datetime.now():%d.%m %H:%M:%S} повільно: {name}/{data['op']} — {took:.1f} с", flush=True)
        try:
            bridge.answer.emit(rid, json.dumps(out, ensure_ascii=False, default=str))
        except RuntimeError:
            pass  # програма саме закривається


class _Later(QRunnable):
    def __init__(self, bridge, fn, done):
        super().__init__()
        self.args = bridge, fn, done

    def run(self):
        bridge, fn, done = self.args
        try:
            out = fn()
        except Exception:
            log.exception("Вікно: фонова робота не вдалася")
            return
        try:
            if done:
                bridge.ran.emit(done, out)
        except RuntimeError:
            pass  # програма саме закривається


def _locked():
    import appsettings as A

    return bool(A.load().get("pin_hash")) and not _PIN["open"]


class Bridge(QObject):
    answer = Signal(str, str)
    shownChanged = Signal()
    themeChanged = Signal()
    infoChanged = Signal()
    openPage = Signal(str)
    hideAsked = Signal()
    quitAsked = Signal()
    notice = Signal(str, str)
    engineReady = Signal()
    filesPicked = Signal(str)
    lookAsked = Signal()
    ran = Signal(object, object)
    restartAsked = Signal()
    restartReady = Signal()
    restartingChanged = Signal()
    updateFound = Signal(str)
    mediaKey = Signal(str)
    mediaKeysChanged = Signal()

    def __init__(self):
        super().__init__()
        self._restarting = False
        self._wave_meter = None
        self._wave_available = True
        from mediakeys import MediaKeys
        self._media_keys = MediaKeys(self.mediaKey.emit)
        self._registered_media = []
        self._shown, self._theme, self._info, self._looks = True, theme(), info(), 0
        self.ran.connect(lambda done, out: done(out), Qt.ConnectionType.QueuedConnection)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(5)  # довга дія (стиснення, відправка) не тримає за собою прості запити
        self._pool.setExpiryTimeout(20000)
        # Slow media preparation must not occupy the UI/data workers.
        self._media_pool = QThreadPool(self)
        self._media_pool.setMaxThreadCount(1)
        self._media_pool.setExpiryTimeout(10000)
        self._media_guard = threading.Lock()
        self._latest_media = {}
        self._lock, self._saving = threading.Lock(), None
        self.lookAsked.connect(self.look, Qt.ConnectionType.QueuedConnection)
        try:
            self._prefs = json.loads(PREFS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._prefs = {}

        frame.LAZY["covers"] = True  # список не чекає, поки намалюються обкладинки
        frame.VISUAL_ACTIVE.clear()

    @Slot(bool)
    def setVisualActive(self, active):
        if active:
            frame.VISUAL_ACTIVE.set()
        else:
            frame.VISUAL_ACTIVE.clear()

    @Property("QVariantList", notify=mediaKeysChanged)
    def registeredMediaKeys(self):
        return self._registered_media

    @Slot(bool)
    def setMediaKeysActive(self, on):
        keys = self._media_keys.set_active(on)
        if keys != self._registered_media:
            self._registered_media = keys
            self.mediaKeysChanged.emit()

    def busy(self):
        """Чи довго триває якась дія з вікна (створення поста, відправка) — короткі запити не рахуються."""
        for _ in range(4):
            if not self._pool.activeThreadCount():
                return False
            time.sleep(0.12)
        return True

    def later(self, fn, done=None):
        """fn — у фоні, done(результат) — у вікні. Вікно тим часом не чекає диска."""
        self._pool.start(_Later(self, fn, done))

    def look(self):
        """Перечитати кольори й меню у фоні (після налаштувань і раз на пів хвилини — тема може мінятись сама)."""
        self._looks += 1
        n = self._looks
        self.later(lambda: (theme(), info()), lambda r: self._looked(*r) if n == self._looks else None)

    @Slot()
    def relook(self):
        """Те саме, але одразу."""
        self._looks += 1
        self._looked(theme(), info())

    def _looked(self, t, i):
        if t != self._theme:
            self._theme = t
            self._icon = None
            self.themeChanged.emit()
        if i != self._info:
            self._info = i
            self.infoChanged.emit()

    @Property(bool, constant=True)
    def keepQuality(self):
        return bool(os.environ.get("MLF_KEEPQ"))

    @Property("QVariant", notify=themeChanged)
    def theme(self):
        return self._theme

    @Property("QVariant", notify=infoChanged)
    def info(self):
        return self._info

    def _get_shown(self):
        return self._shown

    def set_shown(self, v):
        if v != self._shown:
            self._shown = v
            self.shownChanged.emit()

    shown = Property(bool, _get_shown, notify=shownChanged)

    @Slot(str, str, str)
    def call(self, rid, name, payload):
        if name == "media":
            try:
                data = json.loads(payload)
                owner = data.get("owner")
                if owner:
                    with self._media_guard:
                        self._latest_media[owner] = data.get("nonce")
            except (ValueError, AttributeError):
                pass
            self._media_pool.start(_Job(self, rid, name, payload))
        else:
            self._pool.start(_Job(self, rid, name, payload))

    def media_current(self, data):
        owner = data.get("owner")
        with self._media_guard:
            return not owner or self._latest_media.get(owner) == data.get("nonce")

    @Slot(result=str)
    def pasteText(self):
        """Текст із буфера — для кнопки «Вставити» біля токена."""
        from PySide6.QtGui import QGuiApplication

        return QGuiApplication.clipboard().text().strip()[:200]

    @Slot(str)
    def pickColor(self, start):
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog

        d = QColorDialog(QColor(start))
        d.setWindowTitle("Свій колір")
        d.colorSelected.connect(lambda c: self.filesPicked.emit(json.dumps([c.name()])))
        d.finished.connect(lambda _: (d.deleteLater(), setattr(self, "_dlg", None)))
        self._dlg = d
        d.open()

    def picture(self):
        """Значок програми в кольорах стилю (вікно, трей, панель завдань). -> QPixmap 256×256"""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap

        if getattr(self, "_icon", None) is None:
            t = self._theme
            pix = QPixmap(str(Path(__file__).parent / "icon.png")) if t["look"] == "brut" and not t.get("own") else QPixmap()
            if pix.isNull():
                n = 256
                pix = QPixmap(n, n)
                pix.fill(QColor(0, 0, 0, 0))
                p = QPainter(pix)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                g = QLinearGradient(0, 0, n, n)
                a = QColor(t["accent"])
                if t["look"] == "pulse" and not t.get("own"):
                    g.setColorAt(0, QColor(t["pulseStart"]))
                    g.setColorAt(1, QColor(t["pulseEnd"]))
                    bar = QColor(t["on"])
                elif t["look"] in ("neon", "orbit", "future"):  # темний значок зі світними стовпчиками
                    g.setColorAt(0, QColor(t["nhot"]))
                    g.setColorAt(1, QColor(t["nbg"]))
                    bar = a
                else:
                    g.setColorAt(0, a.lighter(116))
                    g.setColorAt(1, QColor(t["accent2"]) if t["look"] in ("ocean", "dusk", "glass") else a.darker(108))
                    bar = QColor(t["on"])
                p.setBrush(g)
                p.setPen(QPen(bar, 8) if t["look"] in ("neon", "orbit") else QPen(QColor(0, 0, 0, 0), 0))
                r = 62 * min(1.2, t["rk"])
                p.drawRoundedRect(QRectF(10, 10, n - 20, n - 20), r, r)
                p.setPen(QPen(QColor(0, 0, 0, 0), 0))
                p.setBrush(bar)
                for i, h in enumerate((70, 124, 94, 48)):
                    p.drawRoundedRect(QRectF(58 + i * 38, (n - h) / 2, 26, h), 13 * min(1, t["rk"]), 13 * min(1, t["rk"]))
                p.end()
            self._icon = pix
        return self._icon

    @Property(str, notify=themeChanged)
    def iconUrl(self):
        import base64

        from PySide6.QtCore import QBuffer, QByteArray

        raw = QByteArray()
        buf = QBuffer(raw)
        buf.open(QBuffer.OpenModeFlag.WriteOnly)
        self.picture().save(buf, "PNG")
        return "data:image/png;base64," + base64.b64encode(bytes(raw)).decode()

    def set_restarting(self, on):
        if on != self._restarting:
            self._restarting = on
            self.restartingChanged.emit()

    restarting = Property(bool, lambda self: self._restarting, set_restarting, notify=restartingChanged)

    @Slot()
    def restart(self):
        self.restartAsked.emit()

    @Slot(str)
    def copy(self, text):
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.clipboard().setText(text)

    @Slot(str)
    def web(self, url):
        """Посилання — у браузері чи Telegram (лише https:// і tg://)."""
        if re.match(r"(https://|tg://)", url or ""):
            from PySide6.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl(url))

    @Slot(result=QObject)
    def waveOutput(self):
        """Create lazily; older Qt or non-FFmpeg backends may remain static."""
        if self._wave_meter is None and self._wave_available:
            try:
                from wavemeter import WaveMeter

                self._wave_meter = WaveMeter(self)
            except (ImportError, AttributeError, OSError):
                self._wave_available = False
        return self._wave_meter.output if self._wave_meter is not None else None

    @Slot(bool)
    def waveActive(self, active):
        if active:
            self.waveOutput()
        if self._wave_meter is not None:
            self._wave_meter.set_enabled(active)

    @Slot()
    def waveReset(self):
        if self._wave_meter is not None:
            self._wave_meter.reset()

    @Slot(result="QVariantList")
    def waveLevels(self):
        return self._wave_meter.levels() if self._wave_meter is not None else [0., 0., 0., 0.]

    @Slot(result="QVariantList")
    def waveSpectrum(self):
        return self._wave_meter.spectrum() if self._wave_meter is not None else [0.] * 24

    @Slot(str, result=str)
    def play(self, url):
        """Prepare a local media copy in the worker pool, never on QML's UI thread.
        Publishing/moving the original must not conflict with Windows media locks.
        Serialize copies and publish complete files atomically."""
        if not url:
            return ""
        src = Path(QUrl(url).toLocalFile()).resolve()
        if not src.is_file() or BASE.resolve() not in src.parents:
            return ""
        try:
            st = src.stat()
            if st.st_size > 80 * 1024 ** 2:
                return local(src)
            with _PLAY_LOCK:
                PLAY.mkdir(exist_ok=True)
                dest = PLAY / f"{hashlib.md5(f'{src}|{st.st_mtime_ns}|{st.st_size}'.encode()).hexdigest()[:16]}{src.suffix.lower()}"
                if dest.is_file() and dest.stat().st_size == st.st_size:
                    return local(dest)
                # Do not let another player see a partly copied file.
                with tempfile.NamedTemporaryFile(dir=PLAY, prefix=".prepare-", suffix=".tmp", delete=False) as f:
                    tmp = Path(f.name)
                try:
                    shutil.copyfile(src, tmp)
                    if tmp.stat().st_size != st.st_size:
                        return local(src) if src.is_file() else ""
                    os.replace(tmp, dest)
                finally:
                    tmp.unlink(missing_ok=True)
                # Limit disk cache, without removing the copy being returned.
                entries = []
                for old in PLAY.iterdir():
                    if old.name.startswith(".prepare-"):
                        try:
                            if time.time()-old.stat().st_mtime>86400:
                                old.unlink(missing_ok=True)
                        except OSError:
                            pass
                    elif old != dest:
                        try:
                            if old.is_file():
                                entries.append((old.stat().st_mtime_ns, old))
                        except OSError:
                            pass
                for _, old in sorted(entries, key=lambda x: x[0])[:-7]:
                    try:
                        old.unlink()
                    except OSError:
                        pass  # currently playing (Windows)
                return local(dest)
        except OSError:
            return local(src) if src.is_file() else ""

    @Slot(str, result=str)
    def file(self, path):
        """Шлях до відео поста -> адреса для програвача (лише файли з папки програми)."""
        p = Path(path).resolve()
        return local(p) if p.is_file() and BASE.resolve() in p.parents else ""

    @Slot(result=str)
    def clipPhoto(self):
        """Картинка з буфера обміну (скриншот, «Копіювати зображення») -> тимчасовий файл або порожньо."""
        from PySide6.QtGui import QGuiApplication

        clip = QGuiApplication.clipboard()
        img = clip.image()
        if clip.mimeData().hasText() and not clip.mimeData().hasUrls():
            return ""  # звичайний текст (Word кладе поруч ще й картинку)
        if img.isNull():
            files = [u.toLocalFile() for u in clip.mimeData().urls() if u.isLocalFile()]
            return files[0] if files and Path(files[0]).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".heic") else ""
        PLAY.mkdir(exist_ok=True)
        path = PLAY / "clip.png"
        return str(path) if img.save(str(path), "PNG") else ""

    @Slot(str)
    def pickFiles(self, kind):
        """Звичайне вікно Windows «Відкрити»: kind — "media" (відео й пісні), "image" (картинка), "zip", "json", "backup"."""
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QFileDialog

        image = kind == "image"
        start = self.pref("dir_image" if image else "dir")
        d = QFileDialog(None, "Картинка" if image else "Файли для поста", start if start and Path(start).is_dir() else str(BASE))
        d.setFileMode(QFileDialog.FileMode.ExistingFile if kind != "media" else QFileDialog.FileMode.ExistingFiles)
        d.setNameFilters(["Картинки (*.jpg *.jpeg *.png *.webp *.bmp)"] if image else ["Архів оновлення (*.zip)"] if kind == "zip" else
                         ["Налаштування (*.json)"] if kind == "json" else ["Копія програми (*.zip *.mlfbak)"] if kind == "backup" else ["Відео та пісні (*.mp4 *.mp3)", "Відео (*.mp4)", "Пісні (*.mp3)"])
        d.setWindowModality(Qt.WindowModality.ApplicationModal)
        d.winId()
        win = next((w for w in QGuiApplication.topLevelWindows() if w.title() == "Music L.F."), None)
        if win and d.windowHandle():
            d.windowHandle().setTransientParent(win)

        def got(files):
            if files:
                self.setPref("dir_image" if image else "dir", str(Path(files[0]).parent))
                self.filesPicked.emit(json.dumps(files, ensure_ascii=False))

        d.filesSelected.connect(got)
        d.finished.connect(lambda _: (d.deleteLater(), setattr(self, "_dlg", None)))
        self._dlg = d  # щоб Python не прибрав вікно, поки воно відкрите
        d.open()

    @Slot(str, result=str)
    def pref(self, key):
        return self._prefs.get(key, "")

    @Slot(str, str)
    def setPref(self, key, value):
        if self._prefs.get(key) == value:
            return
        with self._lock:
            self._prefs[key] = value
            if self._saving is None:  # на диск — за мить і у фоні: перехід між вкладками його не чекає
                self._saving = threading.Timer(0.4, self.savePrefs)
                self._saving.daemon = True
                self._saving.start()

    def savePrefs(self):
        with self._lock:
            if self._saving is None:
                return
            self._saving = None
            text = json.dumps(self._prefs, ensure_ascii=False)
            try:
                tmp = PREFS.with_suffix(".tmp")
                tmp.write_text(text, encoding="utf-8")
                os.replace(tmp, PREFS)
            except OSError:
                pass

    @Slot()
    def hideWindow(self):
        self.hideAsked.emit()

    @Slot()
    def quit(self):
        self.quitAsked.emit()
