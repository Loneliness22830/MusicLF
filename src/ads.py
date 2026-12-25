"""Реклама: рекламні пости в канал — одразу або за розкладом.

Текст пишеться простою розміткою (як у Telegram Desktop), а в канал іде HTML:

    [текст](посилання)   слово-посилання: @канал, t.me/канал, https://сайт
    **жирний**  __курсив__  ++підкреслений++  ~~закреслений~~  ||спойлер||  `код`
    > цитата             рядок, що починається з «>»

Кожна реклама — окрема папка ads/<id>/ з ad.json (і картинкою, якщо є).
Планувальник раз на 30 секунд викликає tick(): публікує рекламу, час якої настав,
відкріплює й видаляє її з каналу, коли треба.
"""
import asyncio
import html
import io
import os
import re
import shutil
import threading
from datetime import datetime, timedelta
from pathlib import Path

import botconfig
from applog import get_logger
from fsutil import atomic_write_bytes, atomic_write_text, read_json_safe
from poster import BASE

log = get_logger()

ADS = BASE / "ads"
AD_FILE = "ad.json"
DRAFT_DIR = ADS / "_draft"  # чернетка форми (текст і картинка переживають перезапуск)
DRAFT_FILE = DRAFT_DIR / "draft.json"
FMT = "%Y-%m-%d %H:%M"
STAMP = "%Y-%m-%d %H:%M:%S"

TEXT_LIMIT = 4096  # символів у звичайному повідомленні
CAPTION_LIMIT = 1024  # символів у підписі до картинки
PHOTO_LIMIT = 10 * 1024 ** 2  # Telegram приймає фото до 10 МБ
BUTTONS_MAX = 3
DELETE_LIMIT_H = 48  # бот може видалити своє повідомлення лише протягом 48 годин
DELETE_HOURS = [0, 1, 2, 3, 6, 12, 24, 47]  # «видалити через»
UNPIN_HOURS = [0, 1, 2, 3, 6, 12, 24, 48]  # «відкріпити через»
LATE_LIMIT = timedelta(hours=2)  # запізнилась більше: сама не виходить (програма була вимкнена)
STUCK_AFTER = timedelta(minutes=10)  # «відправляється» довше: відправка обірвалась
DELETE_TRIES = 5
AUTO_TRIES = 3  # збій мережі: стільки разів реклама спробує вийти сама, з інтервалом RETRY_EVERY
RETRY_EVERY = timedelta(minutes=5)
NET_HINTS = ("timeout", "timed out", "network", "connect", "connection", "зачекати", "server", "502", "503", "504")

STATUS = {
    "scheduled": "заплановано",
    "sending": "відправляється",
    "sent": "опубліковано",
    "error": "помилка",
    "missed": "пропущено",
}

KINDS = {  # що зробити з фразою -> (назва, розмітка)
    "link": ("🔗 Посилання", None),
    "b": ("Жирний", "**"),
    "i": ("Курсив", "__"),
    "u": ("Підкреслений", "++"),
    "s": ("Закреслений", "~~"),
    "spoiler": ("Спойлер", "||"),
    "code": ("Моноширинний", "`"),
}

LOCK = threading.RLock()
_ID_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}$")


# =====================================================================
#  Розмітка -> HTML для Telegram
# =====================================================================
LINK_RE = re.compile(r"\[([^\[\]\n]+)\]\(\s*([^()\s]+)\s*\)")
CODE_RE = re.compile(r"`([^`\n]+)`")
# звичайні адреси в тексті: їх не чіпаємо (у https://x.com/__init__ «__» — не курсив)
BARE_URL_RE = re.compile(r"(?i)(?<![\w@/])(?:https?://|tg://|t\.me/|telegram\.me/|www\.)[^\s<>]+")
_URL_PUNCT = ".,;:!?)]}'\"»"


def _url_split(text, m):
    """Адреса з тексту -> (сама адреса, хвіст). Хвіст — розділові знаки в кінці і
    закривальна позначка, якщо адресу обгорнули (**https://x.com**)."""
    url = m.group(0)
    before = text[max(0, m.start() - 2):m.start()]
    while url:
        if len(url) > 2 and url[-2:] in ("**", "__", "~~", "||", "++") and before == url[-2:]:
            url = url[:-2]
        elif url[-1] in _URL_PUNCT:
            url = url[:-1]
        else:
            break
    return url, m.group(0)[len(url):]
_MARKS = [("**", "b"), ("__", "i"), ("++", "u"), ("~~", "s"), ("||", "tg-spoiler")]
_MARK_RES = [
    (re.compile(r"(?<!\w)" + re.escape(m) + r"(?=\S)(.+?)(?<=\S)" + re.escape(m) + r"(?!\w)", re.S), tag)
    for m, tag in _MARKS
]
_PH = "{}"  # заглушка для коду й посилань, поки обробляється решта тексту
_PH_RE = re.compile("(\\d+)")
_TAG_RE = re.compile(r"<(/?)([a-z-]+)(?:\s[^>]*)?>")
_ALLOWED = {"b", "i", "u", "s", "tg-spoiler", "code", "a", "blockquote"}


def normalize_url(raw):
    """Посилання, яке зрозуміє Telegram, або None.
    @канал -> https://t.me/канал, t.me/x -> https://t.me/x, сайт.com -> https://сайт.com"""
    u = str(raw or "").strip()
    if not u or any(c.isspace() for c in u):
        return None
    if re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{3,31}", u):
        return "https://t.me/" + u[1:]
    if re.match(r"(?i)^(https?|tg)://[^\s/]", u):
        return u
    if re.match(r"(?i)^(t\.me|telegram\.me|telegram\.dog)/\S+$", u):
        return "https://" + u
    if re.match(r"(?i)^[^\s/@:<>\"']+\.[^\s/@:<>\"'.\d]{2,}(?::\d+)?(/\S*)?$", u):
        return "https://" + u
    return None


def _inline(text, store):
    """Екранує текст і перетворює **, __, ++, ~~, || на теги (код і посилання вже в заглушках)."""
    out = html.escape(text, quote=False)
    for rx, tag in _MARK_RES:
        open_tag = '<span class="tg-spoiler">' if tag == "tg-spoiler" else f"<{tag}>"
        close_tag = "</span>" if tag == "tg-spoiler" else f"</{tag}>"
        prev = None
        while prev != out:  # повторюємо: усередині жирного може бути курсив і навпаки
            prev = out
            out = rx.sub(lambda m: open_tag + m.group(1) + close_tag, out)
    return out


def _quotes(text):
    """Рядки, що починаються з «> », стають цитатою."""
    lines = text.split("\n")
    out, buf = [], []

    def flush():
        if buf:
            out.append("<blockquote>" + "\n".join(buf) + "</blockquote>")
            buf.clear()

    for line in lines:
        m = re.match(r"^&gt; ?(.*)$", line)
        if m:
            buf.append(m.group(1))
        else:
            flush()
            out.append(line)
    flush()
    return "\n".join(out)


def _restore(text, store):
    for _ in range(3):  # посилання може містити код: відновлюємо в кілька проходів
        new = _PH_RE.sub(lambda m: store[int(m.group(1))], text)
        if new == text:
            break
        text = new
    return text


def _balance(htm):
    """Перевіряє, що теги правильно вкладені (Telegram інакше відхилить повідомлення)."""
    stack = []
    for m in _TAG_RE.finditer(htm):
        closing, name = m.group(1) == "/", m.group(2)
        if name == "span":
            name = "tg-spoiler"
        if name not in _ALLOWED:
            return False
        if not closing:
            stack.append(name)
        elif not stack or stack.pop() != name:
            return False
    return not stack


def to_html(src):
    """Розмітка -> (HTML для Telegram, список помилок)."""
    text = str(src or "").replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("", "").replace("", "")
    errors = []
    store = []

    def keep(fragment):
        store.append(fragment)
        return _PH.format(len(store) - 1)

    text = CODE_RE.sub(lambda m: keep("<code>" + html.escape(m.group(1), quote=False) + "</code>"), text)

    def link(m):
        label, raw = m.group(1), m.group(2)
        url = normalize_url(raw)
        if not url:
            errors.append(f"Посилання «{raw}» (на слові «{_plain_label(label)}») не схоже на адресу. "
                          "Підійде @канал, t.me/канал або https://сайт.")
            return keep(_inline(label, store))
        return keep(f'<a href="{html.escape(url, quote=True)}">{_inline(label, store)}</a>')

    text = LINK_RE.sub(link, text)

    def bare(m, text_now):
        core, tail = _url_split(text_now, m)
        return keep(html.escape(core, quote=False)) + tail if core else m.group(0)

    text = BARE_URL_RE.sub(lambda m: bare(m, text), text)
    out = _inline(text, store)
    out = _quotes(out)
    # «> » на початку рядка _inline уже перетворив на &gt; — цитати обробляємо до заміни заглушок
    out = _restore(out, store)
    out = out.strip("\n")
    if not _balance(out):
        errors.append("Оформлення перетинається (наприклад, жирний починається в одному "
                      "місці, а курсив закривається всередині нього). Перевір позначки ** __ ++ ~~ ||.")
    return out, errors


def _plain_label(label):
    return re.sub(r"[*_+~|`]", "", label)


def plain_text(htm):
    """Текст без тегів — так, як його бачить читач."""
    return html.unescape(re.sub(r"<[^>]+>", "", htm or ""))


def tg_len(text):
    """Довжина так, як її рахує Telegram (UTF-16: емодзі = 2)."""
    return len(text.encode("utf-16-le")) // 2


def leftovers(src):
    """Позначки, які лишились без пари (найчастіше: забули закрити **)."""
    src = str(src or "")
    src = CODE_RE.sub("x", src)  # код і адреси — як звичайне слово, щоб **`код`** лишався парним
    src = LINK_RE.sub(lambda m: m.group(1), src)
    src = BARE_URL_RE.sub(lambda m: "x" + _url_split(m.string, m)[1], src)
    flat = plain_text(to_html(src)[0])
    out = []
    for m, _ in _MARKS:
        if m == "++":
            continue  # C++ і подібне — звичайний текст
        # «2**3» чи «snake__case» (усередині слова) — не позначка, а частина тексту
        rx = r"(?<!\w)" + re.escape(m) + r"|" + re.escape(m) + r"(?!\w)"
        if re.search(rx, flat):
            out.append(m)
    return out


def links(src):
    """Посилання в тексті: [(підпис, адреса, нормальна адреса або None, початок, кінець)]."""
    return [
        (m.group(1), m.group(2), normalize_url(m.group(2)), m.start(), m.end())
        for m in LINK_RE.finditer(str(src or ""))
    ]


def unwrap_link(src, index):
    """Прибирає посилання номер index, лишаючи сам текст."""
    found = links(src)
    if not 0 <= index < len(found):
        return src
    label, _, _, a, b = found[index]
    return src[:a] + label + src[b:]


def _protected(src):
    """Ділянки, всередині яких не можна нічого обгортати (адреси посилань і код)."""
    spans = [(m.start(), m.end()) for m in CODE_RE.finditer(src)]
    for m in LINK_RE.finditer(src):
        spans.append((m.start(2) - 1, m.end()))  # «(адреса)»
    return spans


def find_phrase(src, phrase, whole_links=False):
    """Де фраза трапляється в тексті (без адрес посилань і коду). Спершу точний збіг,
    якщо нема — без урахування регістру."""
    src, phrase = str(src or ""), str(phrase or "").strip()
    if not phrase:
        return []
    spans = _protected(src)
    if whole_links:
        spans += [(m.start(), m.end()) for m in LINK_RE.finditer(src)]

    def free(a, b):
        return all(b <= s or a >= e for s, e in spans)

    for hay, needle in ((src, phrase), (src.lower(), phrase.lower())):
        out, i = [], hay.find(needle)
        while i != -1:
            if free(i, i + len(needle)):
                out.append(i)
            i = hay.find(needle, i + len(needle))
        if out:
            return out
    return []


def wrap(src, phrase, kind, url="", which="first"):
    """Оформлює фразу в тексті. -> (новий текст, скільки замінено, помилка)."""
    src = str(src or "")
    phrase = str(phrase or "").strip()
    if not phrase:
        return src, 0, "Впиши слово або фразу з тексту."
    if kind not in KINDS:
        return src, 0, "Невідомий вид оформлення."
    if kind == "link":
        if "\n" in phrase or "[" in phrase or "]" in phrase:
            return src, 0, "Посиланням можна зробити фразу в одному рядку, без дужок [ ]."
        norm = normalize_url(url)
        if not norm:
            return src, 0, "Вкажи, куди веде посилання: @канал, t.me/канал або https://сайт."
    elif kind == "code" and ("`" in phrase or "\n" in phrase):
        return src, 0, "Моноширинним можна зробити фразу в одному рядку без знака `."
    hits = find_phrase(src, phrase, whole_links=(kind == "link"))
    if not hits:
        return src, 0, f"Фразу «{phrase}» не знайдено в тексті (або вона вже є посиланням)."
    if which != "all":
        hits = hits[:1]
    n = len(phrase)
    for i in reversed(hits):
        found = src[i:i + n]  # зберігаємо регістр, як у тексті
        if kind == "link":
            new = f"[{found}]({url.strip()})"
        else:
            mark = KINDS[kind][1]
            new = f"{mark}{found}{mark}"
        src = src[:i] + new + src[i + n:]
    return src, len(hits), ""


# =====================================================================
#  Перевірка реклами перед відправкою
# =====================================================================
def norm_buttons(rows):
    """[{text, url}] -> (кнопки з нормальними адресами, помилки). Порожні рядки пропускаються."""
    out, errors = [], []
    for i, b in enumerate(rows or []):
        text = " ".join(str((b or {}).get("text", "")).split())  # напис в один рядок
        url = str((b or {}).get("url", "")).strip()
        if not text and not url:
            continue
        if not text:
            errors.append(f"Кнопка {i + 1}: впиши напис на кнопці.")
            continue
        norm = normalize_url(url)
        if not norm:
            errors.append(f"Кнопка «{text}»: посилання має бути @канал, t.me/канал або https://сайт.")
            continue
        out.append({"text": text[:64], "url": norm})
    return out[:BUTTONS_MAX], errors


def check(source, has_photo=False, buttons=()):
    """-> (HTML, довжина, ліміт, помилки, попередження)."""
    htm, errors = to_html(source)
    length = tg_len(plain_text(htm))
    limit = CAPTION_LIMIT if has_photo else TEXT_LIMIT
    warnings = []
    if not plain_text(htm).strip() and not has_photo:
        errors.append("Текст порожній.")
    if length > limit:
        if has_photo:
            errors.append(f"З картинкою текст може бути до {limit} символів, а зараз {length}. "
                          "Скороти текст або прибери картинку.")
        else:
            errors.append(f"Текст задовгий: {length} із {limit} символів.")
    _, berr = norm_buttons(buttons)
    errors += berr
    left = leftovers(source)
    if left:
        warnings.append("Без пари: " + ", ".join(left) + " — такі позначки підуть у канал як звичайні символи.")
    return htm, length, limit, errors, warnings


# =====================================================================
#  Збереження
# =====================================================================
def new_id():
    return datetime.now().strftime("%Y%m%d-%H%M%S-") + os.urandom(2).hex()


def folder(ad_id):
    if not _ID_RE.match(str(ad_id or "")):
        raise ValueError(f"неправильний номер реклами: {ad_id!r}")
    return ADS / ad_id


def _clean(ad):
    """Повний набір полів зі значеннями за замовчуванням."""
    base = {
        "id": "", "created": "", "source": "", "note": "", "photo": "", "buttons": [],
        "preview": False, "silent": False, "pin": False, "unpin_after_h": 0, "delete_after_h": 0,
        "when": "", "status": "scheduled", "sending_since": "", "sent_at": "", "message_id": 0,
        "chat": "", "pinned": False, "unpin_at": "", "unpinned_at": "", "delete_at": "",
        "deleted_at": "", "delete_tries": 0, "error": "", "warning": "", "target": "main",
        "retry_at": "", "auto_tries": 0,
        "client": "", "price": "", "paid": False, "views": 0, "views_at": "",  # замовлення й перегляди
    }
    if isinstance(ad, dict):
        for k, v in ad.items():
            if k in base and isinstance(v, type(base[k])) and isinstance(v, bool) == isinstance(base[k], bool):
                base[k] = v
    base["buttons"] = [
        {"text": b["text"], "url": b["url"]} for b in base["buttons"]
        if isinstance(b, dict) and isinstance(b.get("text"), str) and isinstance(b.get("url"), str)
    ][:BUTTONS_MAX]
    if base["status"] not in STATUS:
        base["status"] = "error"
    if base["target"] not in ("main", "test"):
        base["target"] = "main"
    return base


def load(ad_id):
    try:
        f = folder(ad_id) / AD_FILE
    except ValueError:
        return None
    if not f.is_file():
        return None
    data = read_json_safe(f, default={})
    if not isinstance(data, dict) or not data:
        return None
    ad = _clean(data)
    ad["id"] = ad_id
    return ad


def save(ad):
    import json

    ad = _clean(ad)
    d = folder(ad["id"])
    d.mkdir(parents=True, exist_ok=True)
    atomic_write_text(d / AD_FILE, json.dumps(ad, ensure_ascii=False, indent=2))
    return ad


_CACHE = {"sig": None, "ads": []}


def _sig():
    """Підпис стану папки ads: зміниться, щойно зміниться будь-який ad.json."""
    sig = []
    for d in ADS.iterdir():
        if d.is_dir() and _ID_RE.match(d.name):
            try:
                sig.append((d.name, (d / AD_FILE).stat().st_mtime_ns))
            except OSError:
                sig.append((d.name, 0))
    return tuple(sorted(sig))


def all_ads():
    """Усі рекламні пости, від найновіших. Читає з диску лише те, що змінилося."""
    if not ADS.is_dir():
        return []
    with LOCK:
        sig = _sig()
        if sig != _CACHE["sig"]:
            out = []
            for name, _ in sig:
                ad = load(name)
                if ad:
                    out.append(ad)
            out.sort(key=lambda a: a["id"], reverse=True)
            _CACHE.update(sig=sig, ads=out)
        return [dict(a) for a in _CACHE["ads"]]


def parse_dt(value):
    try:
        return datetime.strptime(value, STAMP)
    except (TypeError, ValueError):
        try:
            return datetime.strptime(value, FMT)
        except (TypeError, ValueError):
            return None


def when(ad):
    return parse_dt(ad["when"])


def photo_path(ad):
    if not ad.get("photo"):
        return None
    p = folder(ad["id"]) / ad["photo"]
    return p if p.is_file() else None


def title(ad, n=60):
    """Перший непорожній рядок тексту — для списків."""
    text = plain_text(to_html(ad["source"])[0])
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line if len(line) <= n else line[: n - 1].rstrip() + "…"
    return "Картинка без тексту" if ad.get("photo") else "Без тексту"


def prepare_photo(data):
    """Байти картинки -> (байти, розширення) у форматі, який приймає Telegram.
    JPEG/PNG лишаються як є; інше (WEBP, HEIC через Pillow тощо) і завеликі
    файли перетворюються на JPEG. ValueError, якщо це не картинка."""
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        fmt = (img.format or "").upper()
        img.load()
    except Exception as e:
        raise ValueError("це не схоже на картинку") from e
    w, h = img.size
    if w < 1 or h < 1 or max(w, h) / max(1, min(w, h)) > 20:
        raise ValueError("картинка надто витягнута (Telegram приймає співвідношення сторін до 20:1)")
    if fmt in ("JPEG", "PNG") and len(data) <= PHOTO_LIMIT and w + h <= 10000:
        return data, "jpg" if fmt == "JPEG" else "png"
    if img.mode not in ("RGB", "L"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        try:
            bg.paste(img.convert("RGBA"), mask=img.convert("RGBA").split()[-1])
        except Exception:
            bg.paste(img.convert("RGB"))
        img = bg
    scale = min(1.0, 5000 / (w + h), 2560 / max(w, h)) if (w + h > 10000 or len(data) > PHOTO_LIMIT) else 1.0
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=90, optimize=True)
    return buf.getvalue(), "jpg"


def store(fields, photo_src=None, ad_id=None, sending=False):
    """Створює нову рекламу (ad_id=None) або оновлює заплановану.
    photo_src: шлях до картинки (з чернетки або з іншої реклами), None — без картинки.
    sending=True: одразу позначає «відправляється» (кнопка «Опублікувати зараз»),
    щоб планувальник не взяв ту саму рекламу паралельно.
    -> реклама або ValueError з поясненням."""
    with LOCK:
        if ad_id:
            ad = load(ad_id)
            if not ad:
                raise ValueError("Цієї реклами вже немає.")
            if ad["status"] not in ("scheduled", "error", "missed"):
                raise ValueError("Ця реклама вже опублікована або саме відправляється — змінити її не можна.")
        else:
            ad = _clean({"id": new_id(), "created": datetime.now().strftime(STAMP)})
        for k in ("source", "note", "preview", "silent", "pin", "unpin_after_h", "delete_after_h", "when", "target",
                  "client", "price", "paid"):
            if k in fields:
                ad[k] = fields[k]
        if "buttons" in fields:
            ad["buttons"], _ = norm_buttons(fields["buttons"])
        ad["delete_after_h"] = int(ad["delete_after_h"]) if int(ad["delete_after_h"]) in DELETE_HOURS else 0
        ad["unpin_after_h"] = int(ad["unpin_after_h"]) if int(ad["unpin_after_h"]) in UNPIN_HOURS else 0
        d = folder(ad["id"])
        d.mkdir(parents=True, exist_ok=True)
        old = photo_path(ad)
        src = Path(photo_src) if photo_src else None
        if src and src.is_file():
            if not (old and src.resolve() == old.resolve()):
                dest = d / ("photo" + src.suffix.lower())
                tmp = d / ("_new" + src.suffix.lower())
                shutil.copyfile(src, tmp)
                if old:
                    old.unlink(missing_ok=True)
                tmp.replace(dest)
                ad["photo"] = dest.name
        else:
            if old:
                old.unlink(missing_ok=True)
            ad["photo"] = ""
        ad["status"] = "sending" if sending else "scheduled"
        ad["sending_since"] = datetime.now().strftime(STAMP) if sending else ""
        ad["error"] = ""
        ad["warning"] = ""
        ad["retry_at"] = ""  # змінив вручну — автоповтори починаються спочатку
        ad["auto_tries"] = 0
        return save(ad)


def price_num(ad):
    """Сума з поля «ціна» (там може бути «500», «1 200 грн», «12,5»). -> float, 0 якщо не вказано."""
    raw = re.sub(r"[^\d,.]", "", str(ad.get("price") or "")).replace(",", ".")
    try:
        return float(raw.strip(".")) if raw.strip(".") else 0.0
    except ValueError:
        return 0.0


def set_meta(ad_id, **fields):
    """Замовник, ціна, оплата, нотатка — змінюються за будь-якого стану (і після публікації)."""
    with LOCK:
        ad = load(ad_id)
        if not ad:
            raise ValueError("Цієї реклами вже немає.")
        for k in ("client", "price", "note"):
            if k in fields:
                ad[k] = " ".join(str(fields[k] or "").split())[:300 if k == "note" else 80]
        if "paid" in fields:
            ad["paid"] = bool(fields["paid"])
        return save(ad)


def remove(ad_id):
    """Прибирає рекламу з панелі в кошик (7 днів можна відновити); з каналу — ні. Ту, що відправляється, не чіпає."""
    with LOCK:
        ad = load(ad_id)
        if ad and ad["status"] == "sending":
            raise ValueError("Реклама саме відправляється, спробуй за хвилину.")
        path = folder(ad_id)
        if not path.exists():
            return
        try:
            import trash

            label = " ".join(str((ad or {}).get("note") or (ad or {}).get("source") or ad_id).split())[:60]
            trash.put_ad(path, label)
        except OSError:
            shutil.rmtree(path, ignore_errors=True)


def after_restore(ad_id):
    """95. Відновлена з кошика реклама, час якої вже минув, не публікується сама — стає «пропущено»."""
    with LOCK:
        ad = load(ad_id)
        if ad and ad["status"] == "scheduled":
            due = when(ad)
            if due is not None and due <= datetime.now():
                ad.update(status="missed", error="Відновлено з кошика, а час уже минув — признач новий.")
                save(ad)


# =====================================================================
#  Чернетка форми
# =====================================================================
def load_draft():
    data = read_json_safe(DRAFT_FILE)
    return data if isinstance(data, dict) else {}


def save_draft(data):
    import json

    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_text(DRAFT_FILE, json.dumps(data, ensure_ascii=False, indent=2))


def save_draft_photo(data):
    """Зберігає картинку з форми в чернетку. -> шлях або ValueError."""
    blob, ext = prepare_photo(data)
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    for old in DRAFT_DIR.glob("photo.*"):
        old.unlink(missing_ok=True)
    dest = DRAFT_DIR / f"photo.{ext}"
    atomic_write_bytes(dest, blob)
    return dest


def clear_draft_photo():
    for old in DRAFT_DIR.glob("photo.*") if DRAFT_DIR.is_dir() else []:
        old.unlink(missing_ok=True)


def draft_photo_copy(src):
    """Кладе в чернетку копію картинки існуючої реклами (щоб правки не чіпали оригінал)."""
    src = Path(src)
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    clear_draft_photo()
    dest = DRAFT_DIR / ("photo" + src.suffix.lower())
    shutil.copyfile(src, dest)
    return dest


# =====================================================================
#  Відправка в Telegram
# =====================================================================
def message_link(chat, message_id):
    """Посилання на повідомлення в каналі (публічному чи приватному)."""
    if not message_id:
        return ""
    c = str(chat or "")
    if c.startswith("@"):
        return f"https://t.me/{c[1:]}/{message_id}"
    if c.startswith("-100") and c[4:].isdigit():
        return f"https://t.me/c/{c[4:]}/{message_id}"
    return ""


def _preview_kw(show):
    try:
        from aiogram.types import LinkPreviewOptions

        return {"link_preview_options": LinkPreviewOptions(is_disabled=not show)}
    except ImportError:  # старий aiogram
        return {"disable_web_page_preview": not show}


def _keyboard(buttons):
    if not buttons:
        return None
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=b["text"], url=b["url"])] for b in buttons]
    )


async def _send_async(ad):
    """Надсилає рекламу. -> (message_id, chat, закріплено, попередження)."""
    from aiogram.types import FSInputFile

    import sender

    chat = botconfig.target_channel(ad["target"])  # ValueError, якщо тестовий канал не вказано
    body, errors = to_html(ad["source"])
    if errors:
        raise ValueError(errors[0])
    photo = photo_path(ad)
    if ad["photo"] and not photo:
        raise ValueError("Картинку реклами не знайдено на диску.")
    kw = {"reply_markup": _keyboard(ad["buttons"]), "disable_notification": ad["silent"]}
    bot = sender._make_bot()
    warning = ""
    pinned = False
    try:
        if photo:
            msg = await sender._retry(
                lambda: bot.send_photo(
                    chat, FSInputFile(photo), caption=body or None, parse_mode="HTML" if body else None, **kw
                ),
                "реклама",
            )
        else:
            msg = await sender._retry(
                lambda: bot.send_message(chat, body, parse_mode="HTML", **_preview_kw(ad["preview"]), **kw),
                "реклама",
            )
        mid = int(getattr(msg, "message_id", 0) or 0)
        if ad["pin"] and mid:
            try:
                await bot.pin_chat_message(chat, mid, disable_notification=ad["silent"])
                pinned = True
            except Exception as e:
                warning = f"Не вдалося закріпити: {e}. Боту потрібне право «Редагувати повідомлення»."
    finally:
        await bot.session.close()
    return mid, chat, pinned, warning


async def _call_async(method, *args, **kw):
    import sender

    bot = sender._make_bot()
    try:
        return await getattr(bot, method)(*args, **kw)
    finally:
        await bot.session.close()


def _run(coro):
    """Запускає асинхронну відправку з будь-якого потоку (і з того, де вже крутиться цикл)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    box = {}

    def go():
        try:
            box["r"] = asyncio.run(coro)
        except BaseException as e:  # noqa: BLE001 — передаємо помилку у викликаючий потік
            box["e"] = e

    t = threading.Thread(target=go)
    t.start()
    t.join()
    if "e" in box:
        raise box["e"]
    return box.get("r")


def _claim(ad_id, now):
    """Позначає рекламу як «відправляється». -> реклама або None (уже хтось відправляє/відправив)."""
    with LOCK:
        ad = load(ad_id)
        if not ad or ad["status"] not in ("scheduled", "error", "missed"):
            return None
        ad["status"] = "sending"
        ad["sending_since"] = now.strftime(STAMP)
        return save(ad)


def publish(ad_id, now=None, claimed=False):
    """Публікує рекламу зараз. claimed=True: її вже позначено «відправляється» (store(sending=True)).
    -> (успіх, пояснення)."""
    now = now or datetime.now()
    if not botconfig.is_configured():
        if claimed:
            with LOCK:
                cur = load(ad_id)
                if cur and cur["status"] == "sending":
                    cur.update(status="error", error=f"{botconfig.problem()}: Налаштування → Бот і канал")
                    save(cur)
        return False, f"{botconfig.problem()}: Налаштування → Бот і канал"
    if claimed:
        ad = load(ad_id)
        ad = ad if ad and ad["status"] == "sending" else None
    else:
        ad = _claim(ad_id, now)
    if not ad:
        cur = load(ad_id)
        if not cur:
            return False, "Цієї реклами вже немає."
        return False, f"Реклама вже {STATUS[cur['status']]}."
    try:
        mid, chat, pinned, warning = _run(_send_async(ad))
    except Exception as e:
        msg = str(e) or type(e).__name__
        transient = isinstance(e, (OSError, TimeoutError)) or any(h in (msg + type(e).__name__).lower() for h in NET_HINTS)
        with LOCK:
            ad = load(ad_id) or ad
            ad["status"] = "error"
            ad["error"] = msg
            ad["sending_since"] = ""
            if transient and ad["auto_tries"] < AUTO_TRIES:  # збій мережі — сама спробує ще раз за кілька хвилин
                ad["auto_tries"] += 1
                ad["retry_at"] = (datetime.now() + RETRY_EVERY).strftime(STAMP)
            else:
                ad["retry_at"] = ""
            save(ad)
        log.error("Рекламу %s не опубліковано: %s%s", ad_id, msg, " (повтор за 5 хв)" if ad["retry_at"] else "")
        return False, msg
    sent = datetime.now()
    with LOCK:
        ad = load(ad_id) or ad
        ad.update(
            status="sent", sent_at=sent.strftime(STAMP), message_id=mid, chat=str(chat),
            pinned=pinned, error="", warning=warning, sending_since="", retry_at="", auto_tries=0,
        )
        if ad["delete_after_h"]:
            ad["delete_at"] = (sent + timedelta(hours=ad["delete_after_h"])).strftime(STAMP)
        if pinned and ad["unpin_after_h"]:
            ad["unpin_at"] = (sent + timedelta(hours=ad["unpin_after_h"])).strftime(STAMP)
        save(ad)
    log.info("Рекламу %s опубліковано (повідомлення %s)", ad_id, mid)
    return True, warning or "Опубліковано."


def delete_from_channel(ad_id):
    """Прибирає опубліковану рекламу з каналу. -> (успіх, пояснення)."""
    ad = load(ad_id)
    if not ad or ad["status"] != "sent" or not ad["message_id"]:
        return False, "Ця реклама не опублікована."
    if ad["deleted_at"]:
        return True, "Уже видалено."
    chat = int(ad["chat"]) if ad["chat"].lstrip("-").isdigit() else ad["chat"]
    try:
        _run(_call_async("delete_message", chat, ad["message_id"]))
    except Exception as e:
        msg = str(e) or type(e).__name__
        sent = parse_dt(ad["sent_at"])
        if sent and datetime.now() - sent >= timedelta(hours=DELETE_LIMIT_H):
            msg = f"бот може видалити повідомлення лише протягом {DELETE_LIMIT_H} годин — прибери його вручну ({msg})"
        with LOCK:
            cur = load(ad_id) or ad
            cur["delete_tries"] += 1
            cur["warning"] = f"Не вдалося видалити з каналу: {msg}"
            save(cur)
        return False, msg
    with LOCK:
        cur = load(ad_id) or ad
        cur.update(deleted_at=datetime.now().strftime(STAMP), delete_at="", pinned=False, warning="")
        save(cur)
    log.info("Рекламу %s прибрано з каналу", ad_id)
    return True, "Прибрано з каналу."


def unpin(ad_id):
    ad = load(ad_id)
    if not ad or not ad["pinned"]:
        return False, "Реклама не закріплена."
    chat = int(ad["chat"]) if ad["chat"].lstrip("-").isdigit() else ad["chat"]
    try:
        _run(_call_async("unpin_chat_message", chat, message_id=ad["message_id"]))
    except Exception as e:
        msg = str(e) or type(e).__name__
        with LOCK:
            cur = load(ad_id) or ad
            cur.update(warning=f"Не вдалося відкріпити: {msg}", unpin_at="")
            save(cur)
        return False, msg
    with LOCK:
        cur = load(ad_id) or ad
        cur.update(pinned=False, unpin_at="", unpinned_at=datetime.now().strftime(STAMP))
        save(cur)
    return True, "Відкріплено."


def tick(now=None):
    """Викликає планувальник: публікує те, що настало, відкріплює й видаляє.
    -> список подій [(вид, реклама, пояснення)] для сповіщень."""
    now = now or datetime.now()
    events = []
    if not ADS.is_dir() or not botconfig.is_configured():
        return events
    for ad in sorted(all_ads(), key=lambda a: a["when"] or a["id"]):
        try:
            st = ad["status"]
            if st == "sending":
                since = parse_dt(ad["sending_since"])
                if since and now - since > STUCK_AFTER:
                    with LOCK:
                        cur = load(ad["id"])
                        if cur and cur["status"] == "sending":
                            cur.update(status="error", error="Відправка обірвалась (програму закрили?). "
                                       "Перевір канал: якщо реклами там немає — опублікуй ще раз.")
                            save(cur)
                            events.append(("error", cur, cur["error"]))
            elif st == "scheduled":
                due = when(ad)
                if due is None or due > now:
                    continue
                if now - due > LATE_LIMIT:
                    with LOCK:
                        cur = load(ad["id"])
                        if cur and cur["status"] == "scheduled":
                            cur.update(status="missed", error=f"Час {due:%d.%m %H:%M} минув, поки програма "
                                       "була вимкнена. Опублікуй вручну або признач новий час.")
                            save(cur)
                            events.append(("missed", cur, cur["error"]))
                    continue
                ok, msg = publish(ad["id"], now)
                cur = load(ad["id"]) or ad
                events.append(("sent" if ok else ("retry" if cur.get("retry_at") else "error"), cur, msg))
            elif st == "error" and ad["retry_at"]:
                retry = parse_dt(ad["retry_at"])
                if retry and retry <= now:
                    ok, msg = publish(ad["id"], now)
                    cur = load(ad["id"]) or ad
                    events.append(("sent" if ok else ("retry" if cur.get("retry_at") else "error"), cur, msg))
            elif st == "sent" and not ad["deleted_at"]:
                unpin_at = parse_dt(ad["unpin_at"])
                if ad["pinned"] and unpin_at and unpin_at <= now:
                    unpin(ad["id"])
                    ad = load(ad["id"]) or ad
                delete_at = parse_dt(ad["delete_at"])
                if delete_at and delete_at <= now and ad["delete_tries"] < DELETE_TRIES:
                    ok, msg = delete_from_channel(ad["id"])
                    cur = load(ad["id"]) or ad
                    if ok:
                        events.append(("deleted", cur, msg))
                    elif cur["delete_tries"] >= DELETE_TRIES or "48" in msg:
                        with LOCK:
                            cur["delete_tries"] = DELETE_TRIES
                            cur["delete_at"] = ""
                            save(cur)
                        events.append(("delete_failed", cur, msg))
        except Exception as e:  # одна зламана реклама не зупиняє решту
            log.exception("Реклама %s: %s", ad.get("id"), e)
    return events


def upcoming(now=None):
    """Заплановані (від найближчої)."""
    items = [a for a in all_ads() if a["status"] == "scheduled"]
    items.sort(key=lambda a: a["when"] or "")
    return items


def attention():
    """Ті, що потребують уваги: помилка, пропущено."""
    return [a for a in all_ads() if a["status"] in ("error", "missed", "sending")]


def sent(limit=None):
    items = [a for a in all_ads() if a["status"] == "sent"]
    items.sort(key=lambda a: a["sent_at"], reverse=True)
    return items[:limit] if limit else items


# Заготовки рекламних постів
AD_TEMPLATES = {
    "📢 Підпишись на канал": (
        "🎧 **[Назва каналу](@канал)** — [про що канал одним реченням]\n\n"
        "✨ [Перевага 1]\n✨ [Перевага 2]\n✨ [Перевага 3]\n\n"
        "👉 Підписуйся: @канал"
    ),
    "🎁 Розіграш": (
        "🎁 **РОЗІГРАШ** 🎁\n\n"
        "Розігруємо [що саме] серед підписників!\n\n"
        "Умови:\n1️⃣ Підписатися на [@канал](@канал)\n2️⃣ Поставити реакцію під цим постом\n\n"
        "⏰ Підсумки — [дата]. Удачі! 🍀"
    ),
    "🔥 Знижка / акція": (
        "🔥 **−[N]% на [товар чи послугу]** 🔥\n\n"
        "Тільки до [дата]!\n\n"
        "🛒 Замовити: [сайт.com](сайт.com)\n"
        "🎟 Промокод: `[ПРОМОКОД]`"
    ),
    "🎵 Новий реліз": (
        "🎵 **Новий трек!**\n\n"
        "[Виконавець] — **[Назва]**\n\n"
        "> [Рядок, що чіпляє]\n\n"
        "▶️ Слухати: [посилання](https://…)"
    ),
    "🤝 Взаємний піар": (
        "💫 Друзі, рекомендуємо канал **[Назва](@канал)**!\n\n"
        "[Чому варто підписатися — 1–2 речення]\n\n"
        "📌 @канал"
    ),
    "📅 Анонс події": (
        "📅 **[Назва події]**\n\n"
        "🗓 [Дата] о [час]\n📍 [Місце або «онлайн»]\n\n"
        "[Коротко, що буде]\n\n"
        "🎟 Деталі: [посилання](https://…)"
    ),
}
