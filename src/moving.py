"""Перенесення даних у нову папку програми (крок інсталятора «Перенести дані зі старої папки»).

Копіюється все, крім самої програми: токен, налаштування, черга, пісні, відео, реклама, архів. Стара папка лишається
як була, але публікація в ній вимикається (файл moved.json і пауза), щоб той самий пост не вийшов двічі.
"""
import fnmatch
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

MARK = "moved.json"
KEEP = {"tg_config.py"}  # ключі Telegram — це дані, хоч і .py
PROGRAM_DIRS = {"native", "_internal", "pc_files", "pc_build", "ffmpeg", "build", "dist", "installer", "updates", "venv", ".venv", ".git", ".idea", ".vscode",
                ".streamlit", ".thumbs", "temp_8d", "__pycache__", ".ruff_cache"}
PROGRAM_FILES = ("*.py", "*.pyc", "*.pyd", "*.dll", "*.spec", "*.bat", "*.iss", "*.exe", "*.lnk", "*.lock", "*.log", "*.log.*", "*.part", "*.tmp", "readme.txt",
                 "requirements*.txt", "icon.ico", "icon.png", "native_check.txt", "native_adopt.txt", ".files_ok", MARK, "unins*.dat", "unins*.msg")


class MoveError(RuntimeError):
    """code: 2 — стара програма ще працює, 3 — мало місця, 4 — не та папка, 1 — решта."""

    def __init__(self, text, code=1):
        super().__init__(text)
        self.code = code


def is_program(name, folder=False):
    """Чи це частина програми (а не дані людини) — для файлу або папки верхнього рівня."""
    low = name.lower()
    if folder:
        return low in PROGRAM_DIRS
    if low in KEEP:
        return False
    if low.endswith(".zip"):  # старі архіви оновлень не потрібні, а повні копії — потрібні
        return not low.startswith("musiclf-backup")
    return any(fnmatch.fnmatchcase(low, p) for p in PROGRAM_FILES)


def has_data(folder):
    f = Path(folder)
    return any((f / n).exists() for n in ("credentials.json", "settings.json", "queue", "done"))


def scan(old, new=None, archive=True):
    """[(відносний шлях, розмір)] — усе, що треба перенести."""
    old, out = Path(old).resolve(), []
    new = Path(new).resolve() if new else None
    for top in sorted(old.iterdir()):
        if top.is_dir():
            if is_program(top.name, True) or top.is_symlink() or (not archive and top.name.lower() == "done"):
                continue
            for root, dirs, files in os.walk(top):
                here = Path(root)
                dirs[:] = [d for d in dirs if d != "__pycache__" and (here / d).resolve() != new]
                if here.resolve() == new:
                    dirs[:], files = [], []
                for n in files:
                    p = here / n
                    if not n.lower().endswith((".part", ".tmp")):
                        try:
                            out.append((p.relative_to(old), p.stat().st_size))
                        except OSError:
                            pass
                if not files and not dirs and here != new:
                    out.append((here.relative_to(old), None))  # порожня папка (напр. video) теж потрібна
        elif not is_program(top.name):
            out.append((top.relative_to(old), top.stat().st_size))
    return out


def busy(old):
    """Чи ще працює програма зі старої папки (тримає свій scheduler.lock)."""
    lock = Path(old) / "scheduler.lock"
    if not lock.exists():
        return False
    try:
        with open(lock, "a+") as f:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        return False
    except OSError:
        return True


def _write(path, obj):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def adopt(old, new, archive=True, progress=None):
    """Копіює дані old → new. progress(зроблено байтів, усього байтів, назва) повертає False — скасувати.
    -> {"files": n, "bytes": b}. Поки все не скопійовано, стара папка не змінюється."""
    old, new = Path(old), Path(new)
    if not old.is_dir() or not has_data(old):
        raise MoveError(f"У папці {old} немає даних Music L.F.", 4)
    if old.resolve() == new.resolve():
        raise MoveError("Це та сама папка — переносити нічого не треба.", 4)
    went = moved_to(old)
    if went and Path(went) != new.resolve():  # у старій папці вже не свіжі дані, а жива копія — деінде
        raise MoveError(f"З цієї папки все вже перенесено в {went}. Обери ту папку.", 4)
    if busy(old):
        raise MoveError("Стара програма ще працює. Закрий її, також біля годинника, і повтори.", 2)
    # токен — останнім: поки його немає, нова папка вважається порожньою і перенесення можна повторити
    items = sorted(scan(old, new, archive), key=lambda x: str(x[0]) == "credentials.json")
    total = sum(s or 0 for _, s in items)
    new.mkdir(parents=True, exist_ok=True)

    def same(a, b):
        try:
            x, y = a.stat(), b.stat()
            return x.st_size == y.st_size and abs(x.st_mtime - y.st_mtime) < 2.5
        except OSError:
            return False

    todo = sum(s or 0 for r, s in items if s and not same(old / r, new / r))
    free = shutil.disk_usage(new).free
    if free < todo + 300 * 1024 ** 2:
        raise MoveError(f"Замало місця: треба {todo / 1024 ** 3:.1f} ГБ, а вільно {free / 1024 ** 3:.1f} ГБ.", 3)
    done, n, bad = 0, 0, []
    for rel, size in items:
        src, dst = old / rel, new / rel
        if progress and progress(done, total, rel.name) is False:
            raise MoveError("Перенесення скасовано. Стара папка не змінилась.", 5)
        try:
            if size is None:
                dst.mkdir(parents=True, exist_ok=True)
                continue
            if not same(src, dst):
                dst.parent.mkdir(parents=True, exist_ok=True)
                part = dst.with_name(dst.name + ".part")
                shutil.copy2(src, part)
                if part.stat().st_size != src.stat().st_size:
                    raise OSError("файл скопіювався не повністю")
                os.replace(part, dst)
            n += 1
        except OSError as e:
            bad.append(f"{rel}: {e.strerror or e}")
        done += size or 0
    if progress:
        progress(total, total, "")
    if bad:
        raise MoveError(f"Не скопіювалось файлів: {len(bad)}. Перший: {bad[0]}", 1)
    _repoint(old, new)
    _retire(old, new)
    return {"files": n, "bytes": total}


def _repoint(old, new):
    """Якщо в налаштуваннях записано шлях усередині старої папки — тепер він у новій."""
    f = new / "settings.json"
    try:
        s = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    a, hit = str(old).rstrip("\\/"), False
    try:  # паузу в старій папці поставили ми самі під час минулого перенесення — тут вона не потрібна
        if s.get("paused") and json.loads((old / MARK).read_text(encoding="utf-8")).get("paused") is False:
            s["paused"], hit = False, True
    except (OSError, ValueError, AttributeError):
        pass
    for k, v in s.items() if isinstance(s, dict) else ():
        if isinstance(v, str) and v.lower().startswith(a.lower()) and v[len(a):len(a) + 1] in ("", "\\", "/"):
            s[k], hit = str(new) + v[len(a):], True
    if hit:
        _write(f, s)


def _retire(old, new):
    """Стара копія більше не публікує: позначка для свіжих файлів програми і пауза — для старіших."""
    f = old / "settings.json"
    try:
        s = json.loads(f.read_text(encoding="utf-8"))
        was = json.loads((old / MARK).read_text(encoding="utf-8")).get("paused") if (old / MARK).exists() else bool(s.get("paused"))
    except (OSError, ValueError, AttributeError):
        s, was = None, False
    try:
        _write(old / MARK, {"to": str(Path(new).resolve()), "at": datetime.now().isoformat(timespec="seconds"), "paused": bool(was)})
    except OSError as e:
        raise MoveError(f"Дані скопійовано, але стару програму не вдалося вимкнути ({e}). Не запускай її, інакше пости вийдуть двічі.", 1) from e
    try:
        if isinstance(s, dict):
            s.update(paused=True, paused_until="")
            _write(f, s)
    except OSError:
        pass


def moved_to(base=None):
    """Куди переїхала програма з цієї папки, або "" (не переїжджала чи нову копію вже видалено)."""
    if base is None:
        from poster import BASE as base
    try:
        to = Path(json.loads((Path(base) / MARK).read_text(encoding="utf-8"))["to"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return str(to) if (to / "poster.py").exists() and to.resolve() != Path(base).resolve() else ""
