"""Автообробка пісень при додаванні в пост: виконавець, обкладинка, коментарі.

Назва пісні не змінюється. Єдиний виняток: якщо в файлі назви взагалі немає,
вона береться з імені завантаженого файлу (інакше в Telegram було б «song1»,
бо файли в черзі перейменовуються).
"""
import hashlib
import io
import os
import threading
from datetime import datetime
from pathlib import Path

import appsettings as A
from applog import get_logger
from poster import BASE, list_queue
from queueutil import QUEUE_LOCK
import frame

log = get_logger()

COVER_EXTS = (".jpg", ".png")
MAX_COVER_BYTES = 8 * 1024 * 1024
MAX_COVER_SIDE = 1000  # px: більше для обкладинки в чаті не потрібно, а файли роздувались би
# Мініатюра для Telegram: бот мусить передати її окремо (thumbnail), інакше Telegram
# часто не показує картинку з mp3 і підставляє знайдену в інтернеті за назвою пісні.
# Вимоги Telegram: JPEG, не більше 320x320 і менше 200 КБ.
THUMB_SIDE = 320
THUMB_MAX = 190 * 1024
THUMB_DIR = BASE / ".thumbs"


# ---------- збережена обкладинка ----------
@frame.once()
def cover_path():
    for ext in COVER_EXTS:
        p = BASE / f"cover{ext}"
        if p.exists():
            return p
    return None


def _kind(data):
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg", ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", ".png"
    return None


def _flat(img):
    """RGB без прозорості (прозорі місця стають чорними, як у плеєрі Telegram)."""
    from PIL import Image

    img.load()
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (0, 0, 0))
        bg.paste(img, mask=img.split()[-1])
        return bg
    return img.convert("RGB")


def remove_cover():
    for ext in COVER_EXTS:
        (BASE / f"cover{ext}").unlink(missing_ok=True)


def save_cover(data):
    """Зберігає обкладинку за замовчуванням. -> (успіх, пояснення)."""
    if not data:
        return False, "файл порожній"
    if len(data) > MAX_COVER_BYTES:
        return False, "файл завеликий (понад 8 МБ)"
    kind = _kind(data)
    if kind is None:
        return False, "потрібен файл JPG або PNG"
    try:
        from PIL import Image

        img = _flat(Image.open(io.BytesIO(data)))
        img.thumbnail((MAX_COVER_SIDE, MAX_COVER_SIDE))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=90, optimize=True)
        data, kind = buf.getvalue(), ("image/jpeg", ".jpg")
        size = f"{img.width}×{img.height}"
    except ImportError:
        size = "розмір не визначено"
    except Exception as e:
        return False, f"не вдалося прочитати зображення: {e}"
    remove_cover()
    tmp = BASE / ".cover.part"
    tmp.write_bytes(data)
    os.replace(tmp, BASE / f"cover{kind[1]}")
    return True, f"обкладинку збережено ({size}, {len(data) // 1024} КБ)"


# ---------- мініатюра для Telegram ----------
def make_thumb(data):
    """Квадратна JPEG-мініатюра до 320x320 і до 200 КБ. None, якщо картинка не читається."""
    try:
        from PIL import Image
    except ImportError:  # без Pillow підійде лише вже маленький JPEG
        return data if _kind(data or b"") == ("image/jpeg", ".jpg") and len(data) <= THUMB_MAX else None
    try:
        img = _flat(Image.open(io.BytesIO(data)))
        w, h = img.size
        side = min(w, h)  # у Telegram мініатюра пісні квадратна: беремо центр
        img = img.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))
        img.thumbnail((THUMB_SIDE, THUMB_SIDE))
        for quality in (90, 82, 74, 66, 58, 50, 40):
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=quality, optimize=True)
            if buf.tell() <= THUMB_MAX:
                return buf.getvalue()
    except Exception:
        return None
    return None


def embedded_cover(song):
    """Картинка, вшита в mp3 (спершу «передня обкладинка»). None, якщо її немає."""
    try:
        from mutagen.id3 import ID3

        frames = ID3(str(song)).getall("APIC")
    except Exception:
        return None
    front = [f for f in frames if getattr(f, "type", None) == 3]
    for f in front + frames:
        data = getattr(f, "data", None)
        if data:
            return data
    return None


POST_COVERS = ("cover.jpg", "cover.png")  # своя обкладинка окремого поста (лежить у його папці)


def post_cover(song):
    """Своя обкладинка поста, до якого належить пісня (файл cover.jpg/png у папці поста) або None."""
    folder = Path(song).parent
    for name in POST_COVERS:
        p = folder / name
        if frame.has(folder, name) is not False and p.is_file():
            return p
    return None


FRAME_MARK = "MLF_FRAME"  # тег у mp3: обкладинку вже оформлено програмою (щоб не накладати рамку двічі)


def styled_cover(raw, s, square=False):
    """Обкладинка з оформленням (кругла рамка — для пісні, бо Telegram показує її кругом; square=True —
    квадратна, для картинок на кшталт підсумку тижня) або як є."""
    style = s.get("cover_style", "none")
    if not raw or style == "none":
        return raw
    try:
        import imagecards

        return imagecards.style_cover(raw, style, s.get("accent", "#7c5cff"), s.get("sig_text") or "Music L.F.", square=square)
    except Exception:
        return raw


def _framed(song):
    try:
        from mutagen.id3 import ID3

        return bool(ID3(str(song)).getall("TXXX:" + FRAME_MARK))
    except Exception:
        return False


def raw_cover(song, s=None):
    """Обкладинка пісні БЕЗ рамки: своя картинка поста, твоя обкладинка (якщо «Ставити мою») або картинка з mp3."""
    s = s or A.load()
    own = post_cover(song)
    if own is not None:
        return own.read_bytes()
    if s.get("tag_auto") and s.get("tag_cover_mode") == "replace":
        cp = cover_path()
        if cp is not None:
            return cp.read_bytes()
    if s.get("tag_auto") and s.get("tag_cover_mode") == "remove":
        return None
    return None if _framed(song) else embedded_cover(song)


def square_cover(song, s=None):
    """Для підсумку тижня: та сама обрана рамка, але квадратна. Без обкладинки — None."""
    s = s or A.load()
    raw = raw_cover(song, s)
    if raw is None:
        return embedded_cover(song)  # оформлену раніше без оригіналу — показуємо як є
    return styled_cover(raw, s, square=True)


def _thumb_source(song, s):
    own = post_cover(song)
    if own is not None:  # обкладинка саме цього поста (надіслана боту) — важливіша за загальну
        return styled_cover(own.read_bytes(), s)
    if s["tag_auto"]:
        if s["tag_cover_mode"] == "remove":
            return None
        if s["tag_cover_mode"] == "replace":
            cp = cover_path()
            if cp is not None:
                return styled_cover(cp.read_bytes(), s)
    emb = embedded_cover(song)  # «не чіпати» або обкладинку не задано: власна картинка пісні —
    if emb and not _framed(song):  # з обраною круглою рамкою (сама картинка в mp3 не міняється)
        return styled_cover(emb, s)
    return emb


def _thumb_key(song, s):
    """(ключ, від чого залежить мініатюра): файл із картинкою, вибране оформлення й пора року."""
    pic = post_cover(song)
    if pic is None and s.get("tag_auto") and s.get("tag_cover_mode") == "replace":
        pic = cover_path()
    src = pic or Path(song)
    st = frame.stat(src)
    style = s.get("cover_style", "none")
    look = [style]
    if style != "none":
        look += [s.get("accent"), s.get("sig_text")]
    if style == "season":
        import coverart

        now = datetime.now()
        look += [coverart.kind_for(now), now.year]
    return "thumb|" + os.path.abspath(src), [st.st_size, st.st_mtime_ns, pic is None and bool(s.get("tag_auto")) and s.get("tag_cover_mode") == "remove"] + look


def thumb_ready(song, settings=None):
    """-> (чи вже відомо, шлях до готової мініатюри або None). Нічого не малює — для списків у вікні."""
    import memo

    try:
        key, sig = _thumb_key(song, settings or A.load())
    except OSError:
        return True, None  # файлу вже немає
    hit = memo.raw(key)
    if not hit or hit.get("s") != sig:
        return False, None
    if not hit["f"]:
        return True, None
    path = THUMB_DIR / hit["f"]
    has = frame.has(THUMB_DIR, hit["f"])
    return (True, path) if (path.exists() if has is None else has) else (False, None)


def thumb_file(song, settings=None):
    """Шлях до JPEG-мініатюри для цієї пісні (готується один раз і кешується) або None.
    replace + задана обкладинка -> твоя обкладинка; remove -> без картинки;
    інакше -> картинка з самого mp3."""
    s = settings or A.load()
    ready, path = thumb_ready(song, s)
    if ready:
        return path
    try:
        import memo

        key, sig = _thumb_key(song, s)
        data = _thumb_source(song, s)
        if not data:
            with open(song, "rb") as f:  # файл читається, отже обкладинки справді немає (а не «зайнято антивірусом»)
                f.read(1)
            memo.raw_put(key, {"s": sig, "f": ""})
            return None
        path = THUMB_DIR / f"{hashlib.sha1(data).hexdigest()[:20]}.jpg"
        if not path.exists():
            thumb = make_thumb(data)
            if not thumb:
                return None
            THUMB_DIR.mkdir(exist_ok=True)
            tmp = path.with_name(f"{path.stem}.{threading.get_ident()}.part")
            tmp.write_bytes(thumb)
            os.replace(tmp, path)
            _prune_thumbs()
        memo.raw_put(key, {"s": sig, "f": path.name})
        return path
    except Exception:
        return None  # мініатюра ніколи не заважає самій публікації


def _prune_thumbs(keep=900):
    try:
        files = sorted(THUMB_DIR.glob("*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[keep:]:
            old.unlink(missing_ok=True)
    except OSError:
        pass


def prepare_for_send(song):
    """Перед публікацією: ще раз застосовує налаштування до пісні (якщо її додали
    до того, як задали обкладинку, чи не через панель) і готує мініатюру.
    -> шлях до мініатюри або None. Помилки не зупиняють публікацію."""
    s = A.load()
    try:  # не MP3 всередині / зламаний заголовок -> Telegram показав би пісню як файл
        import audiofix

        audiofix.ensure(song)
    except Exception as e:
        log.warning("Перевірка пісні %s: %s", Path(song).name, e)
    if s["tag_auto"]:
        process(song, None, s)
    return thumb_file(song, s)


# ---------- обробка одного файлу ----------
def _title_from_name(name):
    import names

    return names.clean(Path(name).stem)


def process(path, original_name=None, settings=None):
    """Застосовує налаштування до mp3. -> (що змінено: список, помилка або None).
    Файл при помилці не пошкоджується: теги записуються однією операцією в кінці."""
    s = settings or A.load()
    fixed, fix_err = None, None
    try:  # спершу — щоб це справді був MP3, який Telegram покаже як музику
        import audiofix

        fixed, fix_err = audiofix.ensure(path)
    except Exception as e:
        fix_err = f"«{Path(path).name}»: не вдалося перевірити ({e})"
    polished = ""
    try:  # 25–26: гучність і тиша (лише якщо увімкнено; один раз на файл)
        import audiopolish

        polished = audiopolish.polish(path, s)
    except Exception as e:
        fix_err = fix_err or f"«{Path(path).name}»: гучність не вирівняно ({str(e)[:120]})"
    if polished:
        fixed = (fixed + "; " if fixed else "") + polished
    if not s["tag_auto"]:
        return ([fixed] if fixed else []), fix_err
    try:
        import audiofix

        kind = audiofix.container(path)
    except Exception:
        kind = "?"
    if kind not in ("mp3", "?"):
        # Не MP3 усередині (і перекодувати не вдалося): тег ID3 на початку такого файлу
        # зламав би його остаточно — Telegram показав би пісню як файл. Тож не чіпаємо.
        return ([fixed] if fixed else []), fix_err or f"«{Path(path).name}»: усередині не MP3 — теги не змінено"
    changes = [fixed] if fixed else []
    try:
        from mutagen.id3 import APIC, ID3, TIT2, TPE1, TPE2, ID3NoHeaderError
        try:
            from mutagen.id3 import TXXX
        except ImportError:  # дуже стара mutagen — без позначки
            TXXX = None

        try:
            tags = ID3(str(path))
        except ID3NoHeaderError:
            tags = ID3()

        if original_name:
            has_title = any(str(t).strip() for fr in tags.getall("TIT2") for t in fr.text)
            if not has_title and _title_from_name(original_name):
                tags.add(TIT2(encoding=1, text=[_title_from_name(original_name)]))
                changes.append("назву взято з імені файлу")

        artist = s["tag_artist"].strip()
        if s["tag_artist_on"] and artist:
            for frame in ("TPE1", "TPE2"):
                tags.delall(frame)
            tags.add(TPE1(encoding=1, text=[artist]))
            tags.add(TPE2(encoding=1, text=[artist]))
            changes.append(f"виконавець → {artist}")

        if s["tag_clear_comment"] and tags.getall("COMM"):
            tags.delall("COMM")
            changes.append("коментарі прибрано")

        mode = s["tag_cover_mode"]
        own = post_cover(path)
        if own is not None or (mode == "replace" and cover_path() is not None):
            src = own if own is not None else cover_path()
            raw = src.read_bytes()
            data = styled_cover(raw, s)
            mime = "image/jpeg" if data is not raw or src.suffix != ".png" else "image/png"
            tags.delall("APIC")
            tags.add(APIC(encoding=0, mime=mime, type=3, desc="Cover", data=data))
            if TXXX is not None:
                tags.delall("TXXX:" + FRAME_MARK)
            if TXXX is not None and data is not raw:
                tags.add(TXXX(encoding=1, desc=FRAME_MARK, text=[s.get("cover_style", "")]))
            changes.append("обкладинка поста" if own is not None else "обкладинку замінено")
        elif mode == "remove" and tags.getall("APIC"):
            tags.delall("APIC")
            changes.append("обкладинку прибрано")

        if changes and changes != [fixed]:
            tags.save(str(path), v2_version=3)
        return changes, fix_err
    except Exception as e:
        return [], f"{Path(path).name}: {e}"


def process_queue():
    """Застосовує налаштування до всіх пісень, що вже стоять у черзі.
    -> (скільки файлів змінено, список помилок)."""
    s = dict(A.load(), tag_auto=True)
    changed, errors = 0, []
    with QUEUE_LOCK:
        for folder in list_queue():
            for song in sorted(folder.glob("*.mp3")):
                changes, err = process(song, None, s)
                if err:
                    errors.append(f"пост {folder.name}, {err}")
                elif changes:
                    changed += 1
    return changed, errors


def describe(settings=None):
    """Короткий опис того, що буде зроблено з піснею (для підказок у панелі)."""
    s = settings or A.load()
    if not s["tag_auto"]:
        return ""
    parts = []
    if s["tag_artist_on"] and s["tag_artist"].strip():
        parts.append(f"виконавець → «{s['tag_artist'].strip()}»")
    mode = s["tag_cover_mode"]
    if mode == "replace":
        parts.append("обкладинка → твоя" if cover_path() else "обкладинку не задано (Налаштування → Пісні)")
    elif mode == "remove":
        parts.append("обкладинка буде прибрана")
    if s["tag_clear_comment"]:
        parts.append("коментарі будуть прибрані")
    if not parts:
        return ""
    return "Пісні оброблятимуться автоматично: " + ", ".join(parts) + ". Назва не змінюється."
