"""Один запит вікна — один погляд на диск. Поки збирається стан вкладки, однакові звернення (той самий файл,
та сама папка, той самий розклад) не повторюються: на Windows з антивірусом кожне коштує помітно, а їх були тисячі.
Поза таким запитом усе працює як раніше, тож дії (час, кошик, публікація) завжди бачать свіжий диск."""
import fnmatch
import functools
import os
import shutil
import threading
import time
from contextlib import contextmanager
from pathlib import Path

_T = threading.local()
_NO = object()
LAZY = {"covers": False}  # native UI switches lazy covers on
# Only speculative visual work uses this gate. Posting, encoding requested
# by the user, the scheduler and Telegram bots do not depend on window focus.
VISUAL_ACTIVE = threading.Event()
VISUAL_ACTIVE.set()


@contextmanager
def shot():
    if getattr(_T, "d", None) is not None:  # уже всередині запиту
        yield
        return
    _T.d = {}
    try:
        yield
    finally:
        _T.d = None


def active():
    return getattr(_T, "d", None) is not None


def mark(name):
    """Позначка для того, хто зробив запит (наприклад, «обкладинки ще готуються»)."""
    if active():
        _T.d[("mark", name)] = True


def marked(name):
    return active() and ("mark", name) in _T.d


def whole(fn):
    """Для функцій, які лише читають і збирають стан вкладки."""
    @functools.wraps(fn)
    def w(*a, **k):
        with shot():
            out = fn(*a, **k)
            if marked("cw") and isinstance(out, dict):
                out["cw"] = True  # щось ще готується у фоні (обкладинки, архів) — вікно допитає
            return out
    return w


def once(copy=None):
    """Усередині запиту — рахувати раз. copy — як віддати копію, якщо результат можуть змінити."""
    def deco(fn):
        @functools.wraps(fn)
        def w(*a, **k):
            d = getattr(_T, "d", None)
            if d is None:
                return fn(*a, **k)
            try:
                key = (fn, a, tuple(sorted(k.items())))
                hit = d.get(key, _NO)
            except TypeError:  # серед аргументів список — такий виклик не запам'ятовується
                return fn(*a, **k)
            if hit is _NO:
                hit = d[key] = fn(*a, **k)
            return copy(hit) if copy else hit
        return w
    return deco


def _list(folder):
    d = getattr(_T, "d", None)
    if d is None:
        return None
    key = ("dir", str(folder))
    if key not in d:
        try:
            with os.scandir(folder) as it:
                d[key] = frozenset(e.name for e in it)
        except OSError:
            d[key] = frozenset()
    return d[key]


def has(folder, name):
    """Чи є файл у папці: True / False, а поза запитом — None (невідомо, дивись сам)."""
    names = _list(folder)
    return None if names is None else name in names


def glob(folder, pattern):
    """Як sorted(Path(folder).glob(pattern)) для простого шаблону в самій папці."""
    names = _list(folder)
    if names is None:
        return sorted(Path(folder).glob(pattern))
    return sorted(Path(folder) / n for n in names if fnmatch.fnmatchcase(n.lower(), pattern))


def stat(path):
    """os.stat; усередині запиту — раз на файл. Немає файлу — OSError, як завжди."""
    d = getattr(_T, "d", None)
    if d is None:
        return os.stat(path)
    key = ("stat", str(path))
    hit = d.get(key, _NO)
    if hit is _NO:
        try:
            hit = os.stat(path)
        except OSError as e:
            hit = e
        d[key] = hit
    if isinstance(hit, OSError):
        raise hit
    return hit


_WHICH = {}


def which(name):
    """shutil.which, який знайдене пам'ятає 5 хв (пошук обходить усі папки з PATH), а відсутнє шукає щоразу."""
    env, now = os.environ.get("PATH"), time.monotonic()
    hit = _WHICH.get(name)
    if hit and hit[1] == env and now - hit[2] < 300:
        return hit[0]
    got = shutil.which(name)
    if got:
        _WHICH[name] = (got, env, now)
    return got
