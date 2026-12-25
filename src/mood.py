"""36. Відео під настрій пісні: динамічне відео — до енергійної пісні, спокійне — до спокійної.

Енергія пісні — скільки «ударів» (різких зростань гучності) на секунду в середині пісні.
Рух відео — наскільки сильно змінюються кадри (середня різниця сусідніх кадрів).
Рахується у фоні наперед (по кілька файлів за раз) і кешується; «Пакетно» бере лише вже пораховане.
"""
import re
import subprocess

from applog import get_logger

log = get_logger()
RATE = 4000


def _energy(path):
    import numpy as np

    import audiofix
    import media

    ff = media.ffmpeg_path()
    if not ff:
        return None
    dur = float(audiofix.duration(path) or 0)
    start = max(0.0, dur * 0.25) if dur > 60 else 0.0
    cmd = [ff, "-v", "error", "-ss", f"{start:.1f}", "-t", "60", "-i", str(path), "-ac", "1", "-ar", str(RATE),
           "-f", "s16le", "pipe:1"]
    with media._FF_SLOTS:
        r = subprocess.run(cmd, capture_output=True, timeout=120, creationflags=media.FF_FLAGS)
    if r.returncode != 0 or len(r.stdout) < RATE * 2 * 5:
        return None
    x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64)
    hop = RATE // 20  # 50 мс
    n = len(x) // hop
    env = 10 * np.log10((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1.0)
    low = np.minimum.reduce([env[0:-3], env[1:-2], env[2:-1]])  # найтихіше за попередні 150 мс
    hits = (env[3:] - low) > 3.0
    peaks = int(np.sum(hits[1:] & ~hits[:-1]))  # початки «ударів»: гучність різко зросла на 3 дБ
    return round(peaks / (n * hop / RATE), 3)


def _motion(path):
    import media

    ff = media.ffmpeg_path()
    if not ff:
        return None
    cmd = [ff, "-v", "error", "-t", "20", "-i", str(path), "-an", "-vf",
           "scale=160:-2,fps=5,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
           "-f", "null", "-"]
    with media._FF_SLOTS:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, creationflags=media.FF_FLAGS)
    vals = [float(v) for v in re.findall(r"YAVG=([\d.]+)", r.stdout or "")]
    if not vals:
        return None
    return round(sum(vals[1:] or vals) / len(vals[1:] or vals), 3)


def energy(path, compute=False):
    import memo

    if compute:
        return memo.cached("energy", path, lambda: _energy(path))
    return memo.get("energy", path)


def motion(path, compute=False):
    import memo

    if compute:
        return memo.cached("motion", path, lambda: _motion(path))
    return memo.get("motion", path)


def analyze_ahead(limit=12):
    """Рахує настрій для вільних файлів, яких ще не рахували (по `limit` за раз). -> скільки пораховано."""
    import library

    try:
        videos, songs = library.free_files()
    except Exception:
        return 0
    n = 0
    for item in videos:
        if n >= limit:
            break
        if motion(item["path"]) is None:
            try:
                motion(item["path"], compute=True)
                n += 1
            except Exception as e:
                log.warning("Рух відео %s: %s", item["name"], e)
    for item in songs:
        if n >= limit:
            break
        if item.get("is8d"):
            continue
        if energy(item["path"]) is None:
            try:
                energy(item["path"], compute=True)
                n += 1
            except Exception as e:
                log.warning("Енергія пісні %s: %s", item["name"], e)
    return n


def _rank(value, values):
    """Частка значень, менших за value (0..1)."""
    if not values:
        return 0.5
    return sum(1 for v in values if v < value) / len(values)


class Matcher:
    """Для suggest: знає вже пораховані рух відео й енергію пісень і підбирає пісню за настроєм."""

    def __init__(self, videos, songs):
        self.vm = {v["rel"]: motion(v["path"]) for v in videos}
        self.se = {s["rel"]: energy(s["path"]) for s in songs}
        self.vals_v = sorted(v for v in self.vm.values() if v is not None)
        self.vals_s = sorted(v for v in self.se.values() if v is not None)

    def ready(self):
        return len(self.vals_v) >= 3 and len(self.vals_s) >= 3

    def pick(self, video, candidates):
        """-> (пісня, пояснення) або (None, "")."""
        m = self.vm.get(video["rel"])
        if m is None or not self.ready():
            return None, ""
        target = _rank(m, self.vals_v)
        scored = [(abs(_rank(self.se[s["rel"]], self.vals_s) - target), k, s)
                  for k, s in enumerate(candidates) if self.se.get(s["rel"]) is not None]
        if not scored:
            return None, ""
        diff, _, best = min(scored, key=lambda x: (x[0], x[1]))
        if diff > 0.35:
            return None, ""
        if target >= 0.6:
            why = "настрій: динамічне відео — енергійна пісня"
        elif target <= 0.4:
            why = "настрій: спокійне відео — спокійна пісня"
        else:
            why = "настрій відео й пісні схожий"
        return best, why
