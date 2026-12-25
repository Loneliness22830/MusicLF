"""Безпечна робота з файлами: атомарний запис і стійке читання JSON."""
import json
import os
import tempfile
import time
from pathlib import Path


def atomic_write_text(path, text, encoding="utf-8"):
    """Спочатку пише у тимчасовий файл, потім підміняє цільовий одним кроком.
    Тому читач ніколи не побачить наполовину записаний файл."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".part")
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="") as f:
            f.write(text)
        last_error = None
        for _ in range(8):  # у Windows файл може бути на мить зайнятий читачем
            try:
                os.replace(tmp, path)
                return
            except PermissionError as e:
                last_error = e
                time.sleep(0.05)
        raise last_error
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def atomic_write_bytes(path, data):
    """Як atomic_write_text, але для двійкових файлів (зображення тощо)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        last_error = None
        for _ in range(8):
            try:
                os.replace(tmp, path)
                return
            except PermissionError as e:
                last_error = e
                time.sleep(0.05)
        raise last_error
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


_LAST_GOOD = {}


def read_json_safe(path, default=None):
    """Читає JSON. Якщо файл тимчасово недоступний або пошкоджений, повертає
    останнє вдале значення, а не порожній результат (важливо для паузи)."""
    path = Path(path)
    fallback = {} if default is None else default
    for attempt in range(6):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            _LAST_GOOD[str(path)] = data
            return data
        except FileNotFoundError:
            return fallback
        except (PermissionError, OSError):
            if str(path) in _LAST_GOOD:
                return _LAST_GOOD[str(path)]
            time.sleep(0.05)  # у Windows файл на мить зайнятий (запис, антивірус) — пробуємо ще
        except ValueError:
            if str(path) in _LAST_GOOD:
                return _LAST_GOOD[str(path)]
            if attempt < 2:
                time.sleep(0.05)
                continue
            _keep_broken(path)  # файл справді зіпсований: зберігаємо копію, щоб нічого не загубити
            return fallback
    return _LAST_GOOD.get(str(path), fallback)


def _keep_broken(path):
    """Копія пошкодженого JSON (settings.broken.json), перш ніж програма запише новий."""
    try:
        dest = path.with_name(path.stem + ".broken" + path.suffix)
        if not dest.exists():
            dest.write_bytes(path.read_bytes())
    except OSError:
        pass
