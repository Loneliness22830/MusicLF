"""29. Дублікати за звуком: та сама пісня з іншою назвою, бітрейтом чи тишею на початку.

Відбиток — «ритм гучності» перших 2 хвилин (енергія вікнами по 0,25 с кожні 0,05 с, лише зміни). Дві пісні однакові, якщо
їхні відбитки збігаються з якимось зсувом (до ±12 с). 8D-версію з оригіналом дублікатом не вважаємо.
Відбитки кешуються (memo «afp»), тож повторний пошук швидкий.
"""
import subprocess

from applog import get_logger

log = get_logger()
RATE = 4000  # Гц — досить для ритму, і декодування швидке
WIN, HOP = 1000, 200  # вікно 0,25 с із кроком 0,05 с: зсув на частку кадру не заважає
SECONDS = 120
MAX_LAG = 240  # кроків = 12 с
THRESHOLD = 0.6  # різні пісні дають ~0,1–0,2, та сама в іншому файлі — понад 0,9


def _compute(path):
    import numpy as np

    import media

    ff = media.ffmpeg_path()
    if not ff:
        raise RuntimeError("потрібен ffmpeg")
    cmd = [ff, "-v", "error", "-t", str(SECONDS), "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"]
    with media._FF_SLOTS:
        r = subprocess.run(cmd, capture_output=True, timeout=120, creationflags=media.FF_FLAGS)
    if r.returncode != 0 or len(r.stdout) < RATE * 2 * 10:
        return None
    x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64)
    c = np.concatenate([[0.0], np.cumsum(x * x)])
    n = (len(x) - WIN) // HOP
    idx = np.arange(n) * HOP
    env = np.log(np.sqrt((c[idx + WIN] - c[idx]) / WIN + 1.0))
    d = np.diff(env)
    d = np.clip((d - d.mean()) / (d.std() + 1e-6), -4, 4)
    import base64

    return base64.b64encode(np.round(d * 30).astype(np.int8).tobytes()).decode()  # компактно для кешу


def _arr(fp):
    import base64

    import numpy as np

    return np.frombuffer(base64.b64decode(fp), dtype=np.int8).astype(np.float32)


def fingerprint(path):
    import memo

    try:
        return memo.cached("afp", path, lambda: _compute(path))
    except Exception as e:
        log.warning("Відбиток %s: %s", path, e)
        return None


def similarity(a, b):
    """Найкраща кореляція двох відбитків зі зсувом до ±12 с (0..1)."""
    import numpy as np

    if not a or not b:
        return 0.0
    x, y = (_arr(a), _arr(b)) if isinstance(a, str) else (np.asarray(a, np.float32), np.asarray(b, np.float32))
    n = len(x) + len(y)
    cc = np.fft.irfft(np.fft.rfft(x, n) * np.conj(np.fft.rfft(y, n)), n)
    best = 0.0
    for lag in range(-MAX_LAG, MAX_LAG + 1):
        if lag >= 0:
            m = min(len(x) - lag, len(y))
            xa, ya = x[lag:lag + m], y[:m]
        else:
            m = min(len(x), len(y) + lag)
            xa, ya = x[:m], y[-lag:-lag + m]
        if m < 600:  # хоча б 30 с спільного
            continue
        den = float(np.sqrt((xa * xa).sum() * (ya * ya).sum()))
        if den:
            best = max(best, float(cc[lag]) / den)
    return best


LAST = {"groups": None, "when": None}  # результат останнього пошуку (для сторінки «Пакетно»)


def run(on_step=None):
    """Пошук у папці music. -> текст для повідомлення; групи — у LAST."""
    from datetime import datetime

    import library

    library.invalidate()
    songs = library.scan()["songs"]
    groups = find(songs, on_step)
    LAST.update(groups=[[s["rel"] for s in g] for g in groups], when=datetime.now())
    extra = sum(len(g) - 1 for g in groups)
    return f"однакових за звуком: груп {len(groups)}, зайвих файлів {extra}" if groups else "однакових за звуком пісень не знайдено"


def find(songs, on_step=None):
    """songs: елементи library.scan()["songs"]. -> [[пісня, пісня, …], …] групи однакових за звуком."""
    prints = []
    for i, s in enumerate(songs, 1):
        if on_step and i % 10 == 0:
            on_step(f"слухаю пісні: {i}/{len(songs)}")
        fp = fingerprint(s["path"])
        if fp:
            prints.append((s, fp))
    parent = {id(s): s for s, _ in prints}
    group = {id(s): id(s) for s, _ in prints}

    def root(k):
        while group[k] != k:
            group[k] = group[group[k]]
            k = group[k]
        return k

    for i in range(len(prints)):
        si, fi = prints[i]
        for j in range(i + 1, len(prints)):
            sj, fj = prints[j]
            if bool(si.get("is8d")) != bool(sj.get("is8d")):
                continue  # 8D і оригінал — це пара, а не дубль
            di, dj = si.get("dur") or 0, sj.get("dur") or 0
            if di and dj and abs(di - dj) > 15:
                continue
            if similarity(fi, fj) >= THRESHOLD:
                group[root(id(sj))] = root(id(si))
    out = {}
    for k in parent:
        out.setdefault(root(k), []).append(parent[k])
    res = [sorted(g, key=lambda s: (-(s.get("size") or 0), s["name"])) for g in out.values() if len(g) > 1]
    return res
