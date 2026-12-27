"""Текст пісні для «Плеєра»: рядки з часом, коли їх співають.

Шукає за назвою в LRCLIB (lrclib.net — відкрита безкоштовна база, без ключів), і лише тоді, коли відкрито «Текст».
Туди йде тільки назва пісні. Знайдене лежить у папці lyrics, тож удруге інтернет не потрібен.
Прискорені й сповільнені версії: якщо в базі є лише оригінал, час рядків перераховується за довжиною пісні."""
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from applog import get_logger
from poster import BASE

log = get_logger()
API = "https://lrclib.net/api"
FOLDER = "lyrics"
AGAIN = 7 * 86400          # «не знайдено» перевіряємо знову через тиждень
PAUSE = 0.3                # між запитами: так просить документація бази
MAX = 3 * 1024 ** 2

_NET = threading.Lock()
_LAST = {"want": "", "at": 0.0, "until": 0.0}

_FAST = re.compile(r"\b(sped[\s_-]*up|speed(ed)?[\s_-]*up|nightcore|fast(er)?\s+version|прискорен\w*)\b", re.I)
_SLOW = re.compile(r"\b(slowed(\s*(down|\+|and|&|n)?\s*reverb(ed)?)?|slow(er)?\s+version|daycore|сповільнен\w*)\b", re.I)
_JUNK = re.compile(r"\b(8\s?d(\s*audio)?|official|video|audio|music\s+video|lyrics?|lyric\s+video|visuali[sz]er|hd|hq|4k|reverb(ed)?|bass\s*boost(ed)?|"
                   r"remaster(ed)?(\s*\d{4})?|прем'?єра|кліп|текст\s+пісні|офіційн\w*|speed|tiktok(\s+version)?)\b", re.I)
_FEAT = re.compile(r"[(\[]?\s*\b(feat|ft|featuring|prod)\b\.?[^)\]–—-]*[)\]]?", re.I)
_TAG = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_WORD = re.compile(r"<\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?>")


class Offline(Exception):
    pass


# ---------------------------------------------------------------------
#  Назва -> що шукати
# ---------------------------------------------------------------------
def tidy(text):
    t = str(text or "").replace("_", " ").replace("’", "'")
    t = re.sub(r"\S+\.(com|net|org|ua|ru)\b", " ", t, flags=re.I)
    t = re.sub(r"^\s*\d{6,}\s+", "", t)  # номер файлу з сайту на початку
    if " " not in t.strip() and t.count("-") > 1:
        t = t.replace("-", " ")
    for rx in (_FEAT, _FAST, _SLOW, _JUNK):
        t = rx.sub(" ", t)
    t = re.sub(r"[(\[{]\s*[+&,.|/\s-]*\s*[)\]}]", " ", t)  # спорожнілі дужки
    return re.sub(r"\s+", " ", t).strip(" -–—|.,+")


def ask_of(path):
    """Що це за пісня. -> {"parts": [частини назви], "tempo": 1/-1/0, "name": для показу}."""
    import montage
    import songinfo

    tag, chan = songinfo.get(path), montage._channel().lower()
    title, artist = montage._no_channel(tag["t"] or "").strip(), (tag["a"] or "").strip()
    own = bool(title and artist and artist.lower() != chan)
    name = f"{title} - {artist}" if own else montage.old_name(path)
    parts = [tidy(title), tidy(artist)] if own else [tidy(x) for x in re.split(r"\s+[-–—]\s+", name)]
    parts = [x for x in parts if x] or [tidy(name) or name]
    allname = name + " " + montage.old_name(path)
    return {"parts": parts, "tempo": 1 if _FAST.search(allname) else -1 if _SLOW.search(allname) else 0, "name": " - ".join(parts), "d": float(tag["d"] or 0)}


def _words(text):
    t = re.sub(r"[^\w\s]", " ", str(text or "").lower().replace("'", ""))
    return {w for w in t.split() if w}


def _like(a, b):
    """Наскільки два тексти схожі за словами: 0…1."""
    a, b = _words(a), _words(b)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


# ---------------------------------------------------------------------
#  База
# ---------------------------------------------------------------------
def _get(path, **q):
    import tgbot_lite
    import whatsnew

    now = time.monotonic()
    if now < _LAST["until"]:
        raise Offline("База текстів просить трохи зачекати. Спробуй за хвилину.")
    time.sleep(max(0.0, PAUSE - (now - _LAST["at"])))
    url = f"{API}/{path}" + ("?" + urllib.parse.urlencode(q) if q else "")
    req = urllib.request.Request(url, headers={"User-Agent": f"MusicLF {whatsnew.VERSION} (https://github.com/Loneliness22830/MusicLF)", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=12, context=tgbot_lite._ssl()) as r:
            return json.loads(r.read(MAX).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code in (429, 503):
            try:
                wait = float(e.headers.get("Retry-After") or 60)
            except ValueError:
                wait = 60.0
            _LAST["until"] = time.monotonic() + min(600.0, max(5.0, wait))
            raise Offline("База текстів зараз перевантажена. Спробуй за хвилину.") from None
        raise Offline("База текстів відповіла помилкою. Спробуй пізніше.") from None
    except (OSError, ValueError):
        raise Offline("Немає зв'язку з базою текстів. Перевір інтернет.") from None
    finally:
        _LAST["at"] = time.monotonic()


def _good(rec):
    return isinstance(rec, dict) and rec.get("id") is not None and (rec.get("syncedLyrics") or rec.get("plainLyrics") or rec.get("instrumental"))


def score(rec, ask):
    """Наскільки запис підходить. Порядок «назва - виконавець» буває різний, тож пробуємо обидва."""
    t, a, parts = rec.get("trackName") or rec.get("name") or "", rec.get("artistName") or "", ask["parts"]
    ct, ca = tidy(t), tidy(a)
    if len(parts) > 1:
        pairs = [(parts[0], parts[1]), (parts[1], parts[0]), (parts[0], " ".join(parts[1:])), (" ".join(parts[1:]), parts[0])]
        name = max(.6 * _like(ct, x) + .4 * _like(ca, y) if _like(ct, x) >= .3 else 0 for x, y in pairs)
    else:  # лише назва: виконавець, якщо він є в назві, теж рахується
        name = max(.85 * _like(ct, parts[0]), _like(ct + " " + ca, parts[0]))
    s = name * 100 + (12 if rec.get("syncedLyrics") else 0)
    d, own, fast = float(rec.get("duration") or 0), ask["d"], 1 if _FAST.search(t) else -1 if _SLOW.search(t) else 0
    if own and d:
        if abs(own - d) <= 3:
            s += 18
        elif ask["tempo"] and fast == 0 and (.6 <= own / d <= .97 if ask["tempo"] > 0 else 1.03 <= own / d <= 1.6):
            s += 8 - abs(own / d - (.8 if ask["tempo"] > 0 else 1.18)) * 20
        else:
            s -= min(22, abs(own - d) * .8)
    if fast != ask["tempo"]:
        s -= 4 if fast == 0 else 14
    return s, name


def find(ask, text=""):
    """[запис], від найкращого. Кілька різних запитів, бо назви у файлах бувають різні."""
    p, seen = ask["parts"], {}
    if text:
        plan = [dict(q=text)]
    elif len(p) > 1:
        plan = [dict(track_name=p[0], artist_name=p[1]), dict(track_name=p[1], artist_name=p[0]), dict(q=" ".join(p[:2]))]
    else:
        plan = [dict(q=p[0])]
        w = p[0].split()
        if len(w) > 2:
            plan.append(dict(track_name=" ".join(w[-2:]), artist_name=" ".join(w[:-2])))
    for q in plan:
        if _LAST["want"] != ask.get("token", _LAST["want"]):
            raise InterruptedError
        for r in _get("search", **q) or []:
            if _good(r):
                seen.setdefault(r["id"], r)
        best = max((score(r, ask)[0] for r in seen.values()), default=0)
        if best >= 112:  # назва, виконавець, довжина й час рядків збіглись — далі не шукаємо
            break
    return sorted(seen.values(), key=lambda r: -score(r, ask)[0])


# ---------------------------------------------------------------------
#  Текст -> рядки з часом
# ---------------------------------------------------------------------
def parse(text, k=1.0):
    """LRC -> [[секунда, рядок]]. Порожній рядок — музика без слів."""
    rows, shift = [], 0.0
    for line in str(text or "").splitlines()[:3000]:
        m = re.fullmatch(r"\s*\[offset:\s*([+-]?\d+)\s*\]\s*", line, re.I)
        if m:
            shift = int(m.group(1)) / 1000
            continue
        times = _TAG.findall(line)
        if not times:
            continue
        words = re.sub(r"\s+", " ", _WORD.sub("", _TAG.sub("", line))).strip()[:300]
        for mm, ss, fr in times:
            rows.append([max(0.0, int(mm) * 60 + int(ss) + (int(fr) / 10 ** len(fr) if fr else 0) - shift) * k, words])
    rows.sort(key=lambda r: r[0])
    out = []
    for i, (t, w) in enumerate(rows):
        if not w or w in ("♪", "♫", "♪♪"):
            nxt = rows[i + 1][0] if i + 1 < len(rows) else t + 99
            if nxt - t < 4 or (out and not out[-1][1]):  # коротка пауза — не окремий рядок
                continue
            w = ""
        out.append([round(t, 2), w])
    if not any(w for _, w in out):
        return []
    if out[0][0] > 4 and out[0][1]:
        out.insert(0, [0.0, ""])
    return out


def _tempo(rec, ask):
    """Множник часу: для прискореної пісні, коли в базі лише оригінал."""
    d, own = float(rec.get("duration") or 0), ask["d"]
    t = rec.get("trackName") or ""
    if not (d and own and ask["tempo"]) or _FAST.search(t) or _SLOW.search(t):
        return 1.0
    k = own / d
    return k if (.55 <= k < .985 if ask["tempo"] > 0 else 1.015 < k <= 1.8) else 1.0


# ---------------------------------------------------------------------
#  Пам'ять: по файлу на пісню
# ---------------------------------------------------------------------
def _file(ask):
    # 8D і звичайна версія мають однакову довжину й назву — текст у них спільний
    key = "|".join(sorted(x.lower() for x in ask["parts"])) + f"|{ask['tempo']}|{round(ask['d'] / 4)}"
    return BASE / FOLDER / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")


def _read(f):
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(f, d):
    try:
        f.parent.mkdir(exist_ok=True)
        tmp = f.with_name(f".{threading.get_ident()}_{f.name}.part")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(f)
    except OSError as e:
        log.warning("Текст пісні не збережено: %s", e.strerror)


def _slim(r, ask):
    return {"id": r["id"], "t": str(r.get("trackName") or r.get("name") or "")[:120], "a": str(r.get("artistName") or "")[:120], "d": float(r.get("duration") or 0),
            "s": bool(r.get("syncedLyrics")), "i": bool(r.get("instrumental")), "k": _tempo(r, ask),
            "text": str(r.get("syncedLyrics") or r.get("plainLyrics") or "")[:60000]}


def view(d, ask, path):
    """Те, що показує вікно."""
    base = {"ok": True, "p": str(path), "ask": ask["name"], "shift": float(d.get("shift") or 0), "list": [{k: r[k] for k in ("id", "t", "a", "d", "s")} for r in d.get("list") or []]}
    r = d.get("own") or next((x for x in d.get("list") or [] if x["id"] == d.get("id")), None)
    if r is None:
        return dict(base, st="none")
    if r.get("i") and not r["text"]:
        return dict(base, st="music", id=r["id"], t=r["t"], a=r["a"])
    lines = parse(r["text"], r.get("k") or 1.0)
    plain = [] if lines else [re.sub(r"^\s*\[[^\]]*\]\s*", "", x).strip()[:300] for x in r["text"].splitlines()[:1500]]
    return dict(base, st="text", id=r["id"], t=r["t"], a=r["a"], own=bool(d.get("own")), sync=bool(lines), lines=lines or [[0, x] for x in plain],
                fit=abs((r.get("k") or 1.0) - 1) > .01, loose=bool(lines and r["d"] and ask["d"] and (r.get("k") or 1.0) == 1.0 and abs(r["d"] - ask["d"]) > 4))


def handle(data):
    path = Path(str(data.get("p", ""))).resolve()
    if BASE.resolve() not in path.parents or path.suffix.lower() != ".mp3" or not path.is_file():
        return {"ok": True, "st": "gone", "p": str(data.get("p", "")), "list": [], "shift": 0, "ask": ""}
    ask = ask_of(path)
    f = _file(ask)
    d, op = _read(f), data.get("op")
    if op == "shift":  # підігнати час
        d["shift"] = max(-30.0, min(30.0, round(float(data.get("v") or 0), 2)))
        _write(f, d)
        return {"ok": True, "p": str(path), "shift": d["shift"]}
    if op == "pick":
        if any(r["id"] == data.get("id") for r in d.get("list") or []):
            d.update(id=data["id"], own=None, shift=0)
            _write(f, d)
        return view(d, ask, path)
    if op == "own":  # свій текст; порожній — повернутись до знайденого
        text = str(data.get("text") or "").strip()[:60000]
        d.update(own={"id": 0, "t": ask["name"], "a": "", "d": 0, "s": bool(_TAG.search(text)), "i": False, "k": 1.0, "text": text} if text else None, shift=0)
        _write(f, d)
        return view(d, ask, path)
    if op == "raw":  # для правки
        r = d.get("own") or next((x for x in d.get("list") or [] if x["id"] == d.get("id")), None)
        return {"ok": True, "p": str(path), "text": r["text"] if r else ""}
    text = str(data.get("q") or "").strip()[:200]
    if op == "find" or not d or (not d.get("own") and not d.get("list") and time.time() - float(d.get("at") or 0) > AGAIN):
        token = f"{path}|{time.monotonic()}"
        _LAST["want"] = ask["token"] = token  # перемкнули пісню — старий пошук кидаємо
        try:
            with _NET:
                if _LAST["want"] != token:
                    raise InterruptedError
                rows = find(ask, text)
        except InterruptedError:
            return {"ok": True, "st": "skip", "p": str(path), "list": [], "shift": 0, "ask": ask["name"]}
        except Offline as e:
            old = view(d, ask, path)
            return old if old["st"] == "text" and op != "find" else dict(old, st="offline", why=str(e))
        rows = rows[:12]
        best = rows[0] if rows and (text or score(rows[0], ask)[1] >= .55) else None  # несхоже не підставляємо, лише пропонуємо
        d = {"at": time.time(), "list": [_slim(r, ask) for r in rows], "id": best["id"] if best else None, "shift": 0, "own": None}
        _write(f, d)
        log.info("Текст пісні «%s»: %s", ask["name"], "знайдено" if best else "не знайдено")
    return view(d, ask, path)
