"""Оновлення програми з архіву (zip із файлами, які треба замінити) — з копією старих файлів
і кнопкою «Відкотити». Файли верхнього рівня (.py .txt .bat .spec .pyd) і папка native (вікно нової програми);
налаштування й ключі не чіпаються."""
import io
import json
import re
import shutil
import zipfile
from datetime import datetime

from poster import BASE

UPDATES = BASE / "updates"
NAME_RE = re.compile(r"^(?:[A-Za-z0-9_\-. ]+\.(?:py|txt|bat|spec|pyd)"
                     r"|native/qmldir|native/(?:fonts/)?[A-Za-z0-9_\-][A-Za-z0-9_\-.]*\.(?:py|qml|js|txt|spec|qsb|frag|vert|png|bmp|ico|ttf))$")
PROTECTED = {"credentials.json", "settings.json", "state.json", "notes.json", "moderation.json", "moderation_log.json", "tg_config.py"}
MAX_FILES = 300
MAX_BYTES = 30 * 1024 ** 2
KEEP = 10


class Same(ValueError):
    """Усе з цього архіву вже стоїть — це не помилка."""


def _changed(files):
    """Лише те, чого ще немає або що відрізняється."""
    return [(n, raw) for n, raw in files if not (BASE / n).is_file() or (BASE / n).read_bytes() != raw]


def _check(z):
    """[(ім'я, байти)] з архіву або ValueError з поясненням."""
    infos = [i for i in z.infolist() if not i.is_dir()]
    if not infos:
        raise ValueError("архів порожній")
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_BYTES:
        raise ValueError("архів завеликий для оновлення")
    out, skipped = [], []
    for i in infos:
        parts = i.filename.replace("\\", "/").split("/")
        # файли в одній папці всередині архіву теж годяться; native/… — зі своїм шляхом
        name = "/".join(parts[parts.index("native"):]) if "native" in parts[:-1] else parts[-1]
        if name in PROTECTED or not NAME_RE.match(name) or ".." in i.filename:
            skipped.append(i.filename)
            continue
        out.append((name, z.read(i)))
    names = [n for n, _ in out]
    if len(set(names)) != len(names):
        raise ValueError("в архіві однакові назви файлів у різних папках")
    for name, data in out:
        if name.endswith(".py"):
            try:
                compile(data.decode("utf-8"), name, "exec")
            except (SyntaxError, UnicodeDecodeError) as e:
                raise ValueError(f"файл {name} пошкоджений ({e}) — оновлення не застосовано") from e
    if not out:
        raise ValueError("в архіві немає файлів програми (.py, .txt, .bat)")
    return out, skipped


def preview(data):
    """Що зробить оновлення: (замінить, додасть, пропустить) — списки назв."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files, skipped = _check(z)
    files = _changed(files)
    replace = [n for n, _ in files if (BASE / n).exists()]
    add = [n for n, _ in files if not (BASE / n).exists()]
    return replace, add, skipped


def apply(data, now=None):
    """Застосовує оновлення. Спершу — копія старих файлів у updates/<час>. -> (назва копії, кількість замінених)."""
    from fsutil import atomic_write_bytes

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files, _ = _check(z)
    files = _changed(files)
    if not files:
        raise Same("усі ці файли вже встановлені")
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
    slot = UPDATES / stamp
    slot.mkdir(parents=True, exist_ok=True)
    added = []
    for name, _ in files:
        cur = BASE / name
        if cur.exists():
            (slot / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cur, slot / name)
        else:
            added.append(name)
    (slot / "_update.json").write_text(json.dumps({"files": [n for n, _ in files], "added": added},
                                                  ensure_ascii=False), encoding="utf-8")
    try:
        for name, raw in files:
            (BASE / name).parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(BASE / name, raw)
    except OSError:
        rollback(stamp)  # половина старих файлів і половина нових — гірше, ніж нічого
        raise
    for old in backups()[KEEP:]:
        shutil.rmtree(UPDATES / old["slot"], ignore_errors=True)
    return stamp, len(files)


def backups():
    """Копії до оновлень, від найновішої: [{"slot", "files", "added"}]."""
    out = []
    if not UPDATES.is_dir():
        return out
    for d in sorted(UPDATES.iterdir(), reverse=True):
        meta = d / "_update.json"
        if d.is_dir() and meta.exists():
            try:
                info = json.loads(meta.read_text(encoding="utf-8"))
            except ValueError:
                continue
            out.append({"slot": d.name, "files": info.get("files", []), "added": info.get("added", [])})
    return out


def rollback(slot):
    """Повертає файли, якими були до оновлення slot (нові файли з того оновлення прибирає). -> скільки."""
    from fsutil import atomic_write_bytes

    d = UPDATES / slot
    meta = json.loads((d / "_update.json").read_text(encoding="utf-8"))
    n = 0
    for name in meta.get("files", []):
        old = d / name
        if old.exists():
            atomic_write_bytes(BASE / name, old.read_bytes())
            n += 1
    for name in meta.get("added", []):
        if NAME_RE.match(name):
            (BASE / name).unlink(missing_ok=True)
            n += 1
    shutil.rmtree(d, ignore_errors=True)
    return n


# Файли старої програми (сторінка в браузері). Новому вікну вони не потрібні, а архів оновлення вміє лише додавати.
GONE = ("ads_page.py", "adstudio_ui.py", "audiofp.py", "batchstudio_ui.py", "historystudio_ui.py", "hotkeys.py", "importer.py",
        "launcher.py", "library_page.py", "lockscreen.py", "new_page.py", "panel.py", "player_page.py", "playerbar.py", "progress.py",
        "queuestudio_ui.py", "settings_page.py", "settingsstudio_ui.py", "setup_page.py", "soundpick.py", "splash.py",
        "standbystudio_ui.py", "target_ui.py", "today_page.py", "tours.py")


def sweep(now=None):
    """Прибирає GONE з папки програми в копію останнього оновлення: «Відкотити» поверне і їх. -> скільки прибрано."""
    from fsutil import atomic_write_bytes

    old = [n for n in GONE if (BASE / n).is_file()]
    if not old:
        return 0
    last = backups()
    slot = UPDATES / (last[0]["slot"] if last else (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S"))
    slot.mkdir(parents=True, exist_ok=True)
    info = {"files": last[0]["files"], "added": last[0]["added"]} if last else {"files": [], "added": []}
    for n in old:
        if not (slot / n).exists():
            shutil.copy2(BASE / n, slot / n)
    info["files"] = list(dict.fromkeys(info["files"] + old))
    atomic_write_bytes(slot / "_update.json", json.dumps(info, ensure_ascii=False).encode("utf-8"))
    for n in old:  # копія вже записана — тепер можна прибирати
        (BASE / n).unlink(missing_ok=True)
    return len(old)
