"""Фонові задачі панелі (стиснення відео тощо): кнопка не «вішає» сторінку, а результат
з'являється повідомленням, коли задача закінчиться."""
import threading
import time

from applog import get_logger

log = get_logger()
_LOCK = threading.Lock()
JOBS = {}  # ключ -> {"label", "state": run/ok/error, "text", "t0", "t1", "seen"}


def _pending():
    import appsettings as A

    data = A.load_state().get("jobs_pending")
    return dict(data) if isinstance(data, dict) else {}


def _set_pending(key, spec):
    """Задачі, які треба продовжити, якщо програму закрили посеред роботи (spec None — прибрати)."""
    import appsettings as A

    with _LOCK:
        data = _pending()
        if spec is None:
            data.pop(key, None)
        else:
            data[key] = spec
        A.put_state(jobs_pending=data)


def start(key, label, fn, resume=None):
    """Запускає fn() у фоні. fn повертає текст результату (або кидає помилку). False — така вже йде.
    resume: {"kind": "compress", "path": ..., "crf": ...} — як продовжити після перезапуску програми."""
    with _LOCK:
        if JOBS.get(key, {}).get("state") == "run":
            return False
        JOBS[key] = {"label": label, "state": "run", "text": "", "t0": time.time(), "t1": None, "seen": False}
    if resume:
        _set_pending(key, dict(resume, label=label))

    def run():
        try:
            text = fn() or "готово"
            state = "ok"
        except Exception as e:
            text, state = str(e), "error"
            log.warning("Фонова задача «%s»: %s", label, e)
        if resume:
            _set_pending(key, None)
        with _LOCK:
            JOBS[key].update(state=state, text=text, t1=time.time())

    threading.Thread(target=run, name=f"mlf-job-{key}", daemon=True).start()
    return True


def busy(key):
    return JOBS.get(key, {}).get("state") == "run"


def busy_prefix(suffix):
    """Чи йде якась задача, ключ якої закінчується на suffix (напр. назва папки поста)."""
    return any(k.endswith(suffix) and j["state"] == "run" for k, j in JOBS.items())


def active():
    return [j for j in JOBS.values() if j["state"] == "run"]


def finished():
    """Щойно закінчені задачі (кожна повертається один раз): [(стан, підпис, текст)]."""
    out = []
    now = time.time()
    with _LOCK:
        for j in JOBS.values():
            if j["state"] != "run" and not j["seen"]:
                j["seen"] = True
                out.append((j["state"], j["label"], j["text"]))
        for k in [k for k, j in JOBS.items() if j["seen"] and j["t1"] and now - j["t1"] > 3600]:
            del JOBS[k]  # давно показані — прибираємо, щоб список не ріс
    return out


def render(st):
    """Повідомлення про задачі, що закінчились, і рядок «у фоні: …», поки щось іде."""
    for state, label, text in finished():
        if state == "ok":
            st.toast(f"✅ {label}: {text}")
        else:
            st.error(f"❌ {label}: {text}")
    running = active()
    if running:
        st.caption("⏳ У фоні: " + ", ".join(j["label"] for j in running))


def compress_job(path, crf=28):
    """Тіло задачі «стиснути відео» (однакове для кнопки й для продовження після перезапуску)."""
    import media

    old, new = media.compress_video(path, crf=crf)
    try:
        import library

        library.invalidate()
    except Exception:
        pass
    if new < old:
        return f"{old / 1024 ** 2:.1f} МБ → {new / 1024 ** 2:.1f} МБ"
    return "стиснення не зменшило файл — лишив оригінал"


def resume_pending():
    """Після запуску: продовжує задачі, перервані закриттям програми. -> скільки продовжено."""
    from pathlib import Path

    n = 0
    for key, spec in _pending().items():
        path = Path(spec.get("path", ""))
        if spec.get("kind") != "compress" or not path.is_file():
            _set_pending(key, None)
            continue
        for tmp in path.parent.glob(path.stem + ".compressing.tmp.*"):  # недороблений файл від минулого разу
            tmp.unlink(missing_ok=True)
        label = (spec.get("label") or "Стиснення відео") + " (продовження)"
        if start(key, label, lambda p=path, c=int(spec.get("crf", 28)): compress_job(p, c), resume=spec):
            n += 1
    if n:
        log.info("Продовжено фонових задач після перезапуску: %s", n)
    return n


class Runner:
    """Одна довга дія вікна: що робиться (job: назва й крок) і чим закінчилось (msg). fn(step) -> (вид, текст[, дані])."""

    def __init__(self, page):
        self.page, self.job, self.msg = page, None, None
        self._lock = threading.Lock()

    def start(self, label, fn):
        with self._lock:
            if self.job:
                return "Уже щось роблю — зачекай."
            self.job, self.msg = {"label": label, "step": "Починаю…", "t0": time.time()}, None

        def step(text):
            with self._lock:
                if self.job:
                    self.job["step"] = str(text)

        def run():
            try:
                kind, text, *more = fn(step)
            except Exception as e:
                log.exception("%s: %s", self.page, label)
                kind, text, more = "error", f"{label}: не вдалося — {e}", []
            with self._lock:
                self.job, self.msg = None, dict(more[0] if more else {}, kind=kind, text=text, t=time.time())

        threading.Thread(target=run, name="mlf-page-job", daemon=True).start()
        return ""

    def state(self):
        with self._lock:
            return {"job": dict(self.job) if self.job else None, "msg": dict(self.msg) if self.msg else None}
