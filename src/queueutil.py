"""Безпечні операції з чергою (queue/).

Панель і планувальник працюють в одному процесі й одночасно перейменовують
папки черги. Щоб перенумерація не «підсунула» планувальнику інший пост, усі
перейменування проходять через спільне блокування QUEUE_LOCK.
"""
import os
import threading
import time

from poster import QUEUE, list_queue
import frame

QUEUE_LOCK = threading.RLock()
_TMP = "renum_"


def next_free_name():
    """Шлях для нового поста в кінці черги (наприклад queue/006)."""
    with QUEUE_LOCK:
        nums = [int(f.name) for f in list_queue()]
        return QUEUE / f"{max(nums, default=0) + 1:03d}"


def rename_retry(src, dst, tries=10, delay=0.1):
    """Перейменування з кількома спробами: у Windows папку на мить тримає антивірус,
    індексатор чи програвач, і перша спроба падає з PermissionError."""
    last = None
    for _ in range(tries):
        try:
            os.rename(src, dst)
            return dst
        except PermissionError as e:
            last = e
            time.sleep(delay)
    raise last


def renumber_queue(order=None):
    """Перенумеровує чергу: 001, 002, 003... без пропусків. order — потрібний порядок (post_uid постів;
    решта — після них у своєму порядку). Якщо якусь папку перейменувати
    не вдалося (зайнята), уже перейменовані повертаються назад — порядок черги не ламається,
    просто номери лишаються з пропуском до наступного разу. -> True, якщо перенумеровано."""
    with QUEUE_LOCK:
        QUEUE.mkdir(exist_ok=True)
        # залишки перенумерації, яку перервало закриття програми (у тому ж порядку)
        for p in sorted(QUEUE.glob(_TMP + "*")):
            if p.is_dir():
                try:
                    rename_retry(p, next_free_name())
                except OSError:
                    pass
        folders = list_queue()
        if order:
            place = {uid: i for i, uid in enumerate(order)}
            folders.sort(key=lambda f: place.get(post_uid(f), len(place)))
        wanted = [f"{i:03d}" for i in range(1, len(folders) + 1)]
        if [f.name for f in folders] == wanted:
            return True
        done = []  # (старий шлях, тимчасовий)
        try:
            for i, f in enumerate(folders):
                t = f.with_name(f"{_TMP}{i:04d}")
                rename_retry(f, t)
                done.append((f, t))
        except OSError as e:
            for old, t in reversed(done):  # відкат: як було
                try:
                    rename_retry(t, old)
                except OSError:
                    pass
            _log_warning(f"Перенумерація черги відкладена: папку зайнято ({e})")
            return False
        for (_, t), name in zip(done, wanted):
            try:
                rename_retry(t, QUEUE / name)
            except OSError as e:  # майже неможливо (папка щойно була вільна); наступний виклик доробить
                _log_warning(f"Перенумерація: {t.name} -> {name}: {e}")
        return True


def _log_warning(text):
    try:
        from applog import get_logger

        get_logger().warning(text)
    except Exception:
        pass


def claim(folder):
    """Позначає пост як «відправляється» (перейменовує в sending_*), щоб його
    не зачепила перенумерація. OSError, якщо папки вже немає."""
    with QUEUE_LOCK:
        claimed = QUEUE / f"sending_{folder.name}"
        n = 1
        while claimed.exists():
            claimed = QUEUE / f"sending_{folder.name}_{n}"
            n += 1
        rename_retry(folder, claimed)
        return claimed


def release(claimed):
    """Повертає зайнятий пост у кінець черги. Повертає новий шлях;
    None, якщо папки вже немає; саму claimed, якщо перейменувати не вдалося."""
    with QUEUE_LOCK:
        if not claimed.exists():
            return None
        dest = next_free_name()
        try:
            rename_retry(claimed, dest)
            return dest
        except OSError:
            return claimed


UID_FILE = ".post_id"


@frame.once()
def post_uid(folder):
    """Постійний ідентифікатор поста: не змінюється, коли змінюється номер.
    Панель і бот прив'язують до нього кнопки, щоб клік не потрапив по сусідньому
    посту. Зберігається у файлі .post_id всередині папки поста (раніше брався
    час створення папки, але в Windows два пости, створені в ту саму мить,
    могли отримати однаковий час, а в Linux він змінювався при перейменуванні)."""
    marker = folder / UID_FILE
    try:
        value = marker.read_text(encoding="ascii").strip()
        if value:
            return value
    except OSError:
        pass
    with QUEUE_LOCK:
        try:  # інший потік міг створити його, поки ми чекали
            value = marker.read_text(encoding="ascii").strip()
            if value:
                return value
        except OSError:
            pass
        value = os.urandom(6).hex()  # os є в будь-якій збірці exe (secrets — не завжди)
        try:
            marker.write_text(value, encoding="ascii")
        except OSError:
            st = folder.stat()  # папка лише для читання: запасний варіант
            birth = getattr(st, "st_birthtime", None)
            return str(birth if birth is not None else st.st_ctime_ns)
        return value


def find_by_uid(uid):
    for f in list_queue():
        try:
            if post_uid(f) == uid:
                return f
        except OSError:
            pass
    return None


# ---------- куди публікувати пост: основний канал чи тестовий ----------
TARGET_FILE = "target.txt"
TARGETS = ("main", "test")


@frame.once()
def get_target(folder):
    """'test' — пост іде в тестовий канал; 'main' — в основний (за замовчуванням)."""
    if frame.has(folder, TARGET_FILE) is False:
        return "main"
    try:
        value = (folder / TARGET_FILE).read_text(encoding="utf-8").strip()
    except OSError:
        return "main"
    return value if value in TARGETS else "main"


def set_target(folder, target):
    path = folder / TARGET_FILE
    if target == "test":
        path.write_text("test", encoding="utf-8")
    else:
        path.unlink(missing_ok=True)
