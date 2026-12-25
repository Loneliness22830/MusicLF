"""Картинки, які малює програма (Pillow): питання дня, підсумок тижня, оформлення обкладинок,
колір теми з обкладинки. Шрифти — системні (Windows: Segoe UI / Arial), з кирилицею."""
import colorsys
import io
import os
from datetime import datetime
from functools import lru_cache
from pathlib import Path

FONT_DIRS = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/usr/share/fonts/truetype/dejavu"),
             Path("/Library/Fonts"), Path("/System/Library/Fonts/Supplemental")]
BOLD = ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"]
REGULAR = ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "Arial.ttf"]


@lru_cache(maxsize=32)
def font(size, bold=False):
    from PIL import ImageFont

    for d in FONT_DIRS:
        for name in (BOLD if bold else REGULAR):
            p = d / name
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), size)
                except OSError:
                    pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _rgb(hex_color, default=(124, 92, 255)):
    h = str(hex_color or "").lstrip("#")
    if len(h) != 6:
        return default
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return default


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _gradient(w, h, top, bottom):
    from PIL import Image

    col = Image.new("RGB", (1, h))
    col.putdata([_mix(top, bottom, y / max(1, h - 1)) for y in range(h)])
    return col.resize((w, h))


def _png(img):
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _wrap(draw, text, fnt, width):
    """Перенесення рядків за шириною в пікселях."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _strip_emoji(text):
    """Емодзі без кольорового шрифту малюються квадратиками — прибираємо їх із картинки."""
    return "".join(ch for ch in text if ord(ch) < 0x2190 or 0x2E80 <= ord(ch) < 0xFE00).strip()


# ---------------------------------------------------------------------
#  Питання дня
# ---------------------------------------------------------------------
GENRE_TITLES = {"love": "про кохання", "deep": "щоб задуматись", "music": "про музику", "dream": "про мрії"}


def question_card(text, genre="", accent="#7c5cff", brand="Music L.F.", size=1080):
    """Квадратна картинка з питанням дня. -> PNG байти."""
    from PIL import ImageDraw

    acc = _rgb(accent)
    img = _gradient(size, size, _mix(acc, (12, 12, 20), 0.35), (14, 14, 22))
    d = ImageDraw.Draw(img)
    pad = int(size * 0.09)
    d.text((pad, pad - 30), "“", font=font(int(size * 0.28), True), fill=_mix(acc, (255, 255, 255), 0.35))
    head = "ПИТАННЯ ДНЯ"  # без категорії: вона лише для добору питань
    d.text((pad, int(size * 0.27)), head, font=font(int(size * 0.032), True), fill=_mix(acc, (255, 255, 255), 0.55))
    body = _strip_emoji(text)
    fs = int(size * 0.068)
    while True:
        fnt = font(fs, True)
        lines = _wrap(d, body, fnt, size - 2 * pad)
        if len(lines) * fs * 1.25 <= size * 0.5 or fs <= 30:
            break
        fs -= 4
    y = int(size * 0.34)
    for line in lines:
        d.text((pad, y), line, font=fnt, fill=(248, 248, 252))
        y += int(fs * 1.25)
    foot = font(int(size * 0.03), True)
    d.rounded_rectangle((pad, size - pad - 8, pad + 60, size - pad - 2), radius=3, fill=acc)
    d.text((pad + 76, size - pad - 26), brand, font=foot, fill=(230, 230, 240))
    return _png(img)


# ---------------------------------------------------------------------
#  Підсумок тижня
# ---------------------------------------------------------------------
def week_collage(items, title="Підсумок тижня", subtitle="", accent="#7c5cff", brand="Music L.F.", views=None, chips=None):
    """items: [(байти обкладинки або None, «Виконавець — Назва»)], до 5; views — підписи переглядів на обкладинках;
    chips — [(підпис, число)] унизу. -> PNG 1280×720."""
    from PIL import Image, ImageDraw, ImageOps

    W, H = 1280, 720
    acc = _rgb(accent)
    img = _gradient(W, H, (16, 16, 24), _mix(acc, (16, 16, 24), 0.55))
    d = ImageDraw.Draw(img)
    d.text((64, 52), title, font=font(58, True), fill=(250, 250, 255))
    if subtitle:
        d.text((66, 124), subtitle, font=font(26), fill=(200, 200, 215))
    items = list(items)[:5]
    n = max(1, len(items))
    gap = 28
    side = min(212, (W - 128 - gap * (n - 1)) // n)
    x0 = (W - (side * n + gap * (n - 1))) // 2
    y0 = 210
    for k, (cover, label) in enumerate(items):
        x = x0 + k * (side + gap)
        tile = None
        if cover:
            try:
                tile = ImageOps.fit(Image.open(io.BytesIO(cover)).convert("RGB"), (side, side))
            except Exception:
                tile = None
        if tile is None:
            tile = _gradient(side, side, _mix(acc, (255, 255, 255), 0.2), _mix(acc, (0, 0, 0), 0.4))
            ImageDraw.Draw(tile).text((side // 2 - 18, side // 2 - 34), "♪", font=font(64, True), fill=(255, 255, 255))
        mask = Image.new("L", (side, side), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, side, side), radius=18, fill=255)
        img.paste(tile, (x, y0), mask)
        d.text((x + 4, y0 - 34), f"#{k + 1}", font=font(24, True), fill=_mix(acc, (255, 255, 255), 0.5))
        v = (views or [None] * 5)[k] if views and k < len(views) else ""
        if v:  # перегляди — плашкою на обкладинці
            fv = font(20, True)
            tw = d.textlength(v, font=fv)
            bw, bh = int(tw) + 46, 32
            pill = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            pd = ImageDraw.Draw(pill)
            pd.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=16, fill=(10, 10, 16, 190))
            pd.ellipse((10, 10, 28, 22), outline=(255, 255, 255, 235), width=2)  # «око»
            pd.ellipse((16, 13, 22, 19), fill=(255, 255, 255, 235))
            pd.text((34, 4), v, font=fv, fill=(255, 255, 255, 255))
            img.paste(pill, (x + 10, y0 + side - bh - 10), pill)
        artist, _, song = _strip_emoji(label).partition(" — ")
        lines = _wrap(d, song or artist, font(22, True), side)[:2] + _wrap(d, artist if song else "", font(19), side)[:1]
        y = y0 + side + 14
        for i, line in enumerate(lines):
            d.text((x, y), line, font=font(22, True) if i < len(lines) - (1 if song else 0) else font(19),
                   fill=(245, 245, 250) if i == 0 else (190, 190, 205))
            y += 28
    if chips:  # цифри тижня внизу
        chips = list(chips)[:4]
        ch, cg = 70, 18
        cw = (W - 128 - cg * (len(chips) - 1)) // len(chips)
        cx = 64
        cy = H - 64 - ch + 8
        for label, value in chips:
            d.rounded_rectangle((cx, cy, cx + cw, cy + ch), radius=16, fill=_mix(acc, (16, 16, 24), 0.72),
                                outline=_mix(acc, (255, 255, 255), 0.25), width=1)
            d.text((cx + 18, cy + 6), str(value), font=font(30, True), fill=(250, 250, 255))
            d.text((cx + 18, cy + 42), str(label), font=font(17), fill=(200, 200, 215))
            cx += cw + cg
    if chips:  # унизу цифри — назва каналу вгорі праворуч
        fb = font(24, True)
        bx = W - 64 - int(d.textlength(brand, font=fb))
        d.rounded_rectangle((bx - 76, 78, bx - 16, 84), radius=3, fill=acc)
        d.text((bx, 64), brand, font=fb, fill=(225, 225, 235))
        return _png(img)
    d.rounded_rectangle((64, H - 62, 124, H - 56), radius=3, fill=acc)
    d.text((140, H - 78), brand, font=font(24, True), fill=(225, 225, 235))
    return _png(img)


# ---------------------------------------------------------------------
#  Оформлення обкладинок
# ---------------------------------------------------------------------
COVER_STYLES = {
    "none": "Без змін",
    "frame": "Кільце кольору теми",
    "label": "Назва каналу внизу",
    "season": "Сезонне кільце (зима, весна, літо, осінь, свята)",
}
SEASONS = {  # місяць -> (колір кільця, сезон)
    12: ((120, 180, 235), "winter"), 1: ((120, 180, 235), "winter"), 2: ((120, 180, 235), "winter"),
    3: ((120, 200, 140), "spring"), 4: ((120, 200, 140), "spring"), 5: ((150, 210, 120), "spring"),
    6: ((250, 195, 70), "summer"), 7: ((250, 195, 70), "summer"), 8: ((250, 170, 60), "summer"),
    9: ((235, 140, 60), "autumn"), 10: ((220, 110, 50), "autumn"), 11: ((190, 110, 70), "autumn"),
}
HOLIDAY_FRAMES = {(12, 24): (200, 40, 50), (12, 25): (200, 40, 50), (12, 31): (210, 170, 60), (1, 1): (210, 170, 60),
                  (2, 14): (225, 70, 110), (8, 24): (60, 110, 210), (10, 31): (240, 120, 30)}
HOLIDAY_NAMES = {(12, 25): "Різдво", (12, 31): "Новий рік", (2, 14): "День закоханих", (8, 24): "День Незалежності",
                 (10, 31): "Гелловін"}
SEASON_NAMES = {"winter": "Зима", "spring": "Весна", "summer": "Літо", "autumn": "Осінь"}
_S = 800  # сторона обкладинки
_SS = 3   # згладжування: малюємо втричі більше й зменшуємо


def _ring_layer(color, width, dots=None, flakes=None, seed=0):
    """Кругле кільце по краю (Telegram показує обкладинку пісні кругом) — RGBA-шар 800×800, згладжений.
    Кути поза колом зафарбовані тим самим кольором: у квадратному показі це виглядає як кругла рамка."""
    from PIL import Image, ImageDraw

    big = _S * _SS
    lay = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    w = width * _SS
    d.rectangle((0, 0, big, big), fill=color + (255,))
    d.ellipse((w, w, big - w, big - w), fill=(0, 0, 0, 0))  # прозоре коло всередині
    d.ellipse((w - 3 * _SS, w - 3 * _SS, big - w + 3 * _SS, big - w + 3 * _SS), outline=(255, 255, 255, 70), width=2 * _SS)
    import math
    import random

    c, r = big / 2, big / 2 - w / 2
    if dots:  # святкові вогники по кільцю
        for k in range(dots):
            ang = 2 * math.pi * k / dots
            x, y = c + r * math.cos(ang), c + r * math.sin(ang)
            rr = (5 if k % 2 else 8) * _SS
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 245, 210, 255) if k % 2 else (255, 255, 255, 255))
    if flakes:  # сніжинки по кільцю
        rnd = random.Random(seed)
        for _ in range(flakes):
            ang = rnd.random() * 2 * math.pi
            rad = r + (rnd.random() - .5) * w * .8
            x, y = c + rad * math.cos(ang), c + rad * math.sin(ang)
            rr = rnd.randint(2, 5) * _SS
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 255, 255, 235))
    return lay.resize((_S, _S), Image.LANCZOS)


def style_cover(data, style, accent="#7c5cff", label="Music L.F.", when=None, square=False):
    """Оформлює обкладинку (квадрат 800×800). Telegram показує її кругом, тож рамки — кругле кільце.
    -> JPEG байти; при помилці — оригінал."""
    if not data or style not in COVER_STYLES or style == "none":
        return data
    try:
        from PIL import Image, ImageDraw, ImageOps

        img = ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), (_S, _S)).convert("RGBA")
        acc = _rgb(accent)
        when = when or datetime.now()
        if style == "frame":
            import coverart

            img = coverart.decorate(img, "theme", acc, seed=1, square=square)
        elif style == "label":  # напис усередині кола (кутову смужку Telegram обрізав би)
            text = _strip_emoji(label) or "Music L.F."
            fnt = font(54, True)
            probe = ImageDraw.Draw(img)
            tw = probe.textlength(text, font=fnt)
            pw, ph = min(600, tw + 70), 90
            big = Image.new("RGBA", (_S * _SS, _S * _SS), (0, 0, 0, 0))
            bd = ImageDraw.Draw(big)
            x0, y0 = (_S - pw) / 2 * _SS, 610 * _SS
            bd.rounded_rectangle((x0, y0, x0 + pw * _SS, y0 + ph * _SS), radius=ph * _SS / 2, fill=(12, 12, 18, 200))
            bd.rounded_rectangle((x0, y0, x0 + pw * _SS, y0 + ph * _SS), radius=ph * _SS / 2, outline=acc + (255,), width=3 * _SS)
            img = Image.alpha_composite(img, big.resize((_S, _S), Image.LANCZOS))
            d = ImageDraw.Draw(img)
            while tw > pw - 40 and fnt.size > 20:
                fnt = font(fnt.size - 2, True)
                tw = d.textlength(text, font=fnt)
            d.text(((_S - tw) / 2, 610 + (ph - fnt.size) / 2 - 6), text, font=fnt, fill=(250, 250, 255))
        elif style == "season":  # пора року або свято — деталізоване кільце (coverart.py)
            import coverart

            img = coverart.decorate(img, coverart.kind_for(when), acc, seed=when.year, square=square)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=90)
        return buf.getvalue()
    except Exception:
        return data


def cover_previews(data, accent="#7c5cff", label="Music L.F.", size=240):
    """Як виглядатиме обкладинка в кожному оформленні — для вибору наперед.
    -> [(ключ, назва, підпис, JPEG)] : стилі, а для сезонного — кожна пора року й кожне свято."""
    from PIL import Image, ImageOps

    if not data:  # своєї обкладинки ще немає — показуємо на нейтральному зразку
        g = _gradient(_S, _S, (70, 80, 110), (30, 30, 45))
        buf = io.BytesIO()
        g.save(buf, "JPEG", quality=85)
        data = buf.getvalue()

    def small(raw):
        im = ImageOps.fit(Image.open(io.BytesIO(raw)).convert("RGB"), (size, size), Image.LANCZOS)
        b = io.BytesIO()
        im.save(b, "JPEG", quality=86)
        return b.getvalue()

    y = datetime.now().year
    out = [(k, v, "", small(style_cover(data, k, accent, label) if k != "season" else data)) for k, v in COVER_STYLES.items()
           if k != "season"]
    for season, month in (("winter", 1), ("spring", 4), ("summer", 7), ("autumn", 10)):
        out.append(("season", SEASON_NAMES[season], "сезон", small(style_cover(data, "season", accent, label, datetime(y, month, 15)))))
    for (m, dd), name in HOLIDAY_NAMES.items():
        out.append(("season", name, f"{dd:02d}.{m:02d}", small(style_cover(data, "season", accent, label, datetime(y, m, dd)))))
    return out


# ---------------------------------------------------------------------
#  Колір теми з обкладинки
# ---------------------------------------------------------------------
_DOM = {}


def _dominant_cached(digest, data):
    if digest in _DOM:
        return _DOM[digest]
    _DOM[digest] = _dominant(data)
    if len(_DOM) > 128:
        _DOM.pop(next(iter(_DOM)))
    return _DOM[digest]


def _dominant(data):
    from PIL import Image

    img = Image.open(io.BytesIO(data)).convert("RGB").resize((48, 48))
    pal = img.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
    counts = sorted(pal.getcolors() or [], reverse=True)
    colors = pal.getpalette()[:18]
    best, score = None, -1.0
    for count, idx in counts:
        r, g, b = colors[idx * 3:idx * 3 + 3]
        h, l, s_ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if l < 0.18 or l > 0.85:
            continue  # майже чорне / біле — не акцент
        sc = s_ * 2 + count / 2304
        if sc > score:
            best, score = (h, l, s_), sc
    if best is None:
        return ""
    h, l, s_ = best
    l = min(max(l, 0.42), 0.58)  # читабельний акцент на світлій і темній темі
    s_ = max(s_, 0.45)
    r, g, b = colorsys.hls_to_rgb(h, l, s_)
    return "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))


def dominant_color(data):
    """Найпомітніший насичений колір картинки (#rrggbb) або ""."""
    if not data:
        return ""
    import hashlib

    try:
        return _dominant_cached(hashlib.sha1(data).hexdigest(), data)
    except Exception:
        return ""


# ---------------------------------------------------------------------
#  Запасний спосіб без Pillow: ffmpeg (drawtext)
# ---------------------------------------------------------------------
def _ff_escape_path(p):
    """Шлях для фільтра drawtext: C:/... -> C\\:/... (двокрапка й лапки екрануються)."""
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _font_file(bold=True):
    for d in FONT_DIRS:
        for name in (BOLD if bold else REGULAR):
            p = d / name
            if p.exists():
                return p
    return None


def question_card_ffmpeg(text, genre="", accent="#7c5cff", brand="Music L.F.", size=1080):
    """Та сама картинка питання, але через ffmpeg (коли Pillow недоступний). -> PNG або None без ffmpeg."""
    import subprocess
    import tempfile

    import media

    ff = media.ffmpeg_path()
    if not ff:
        return None
    font = _font_file(True)
    if font is None:
        raise RuntimeError("не знайдено шрифту з кирилицею (Segoe UI / Arial)")
    acc = _rgb(accent)
    top = "0x%02x%02x%02x" % _mix(acc, (12, 12, 20), 0.35)
    body = _strip_emoji(text)
    lines, cur = [], ""
    for w in body.split():  # перенесення за кількістю літер (≈ 19 у рядку при цьому розмірі)
        if len((cur + " " + w).strip()) <= 19:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    head = "ПИТАННЯ ДНЯ"  # без категорії: вона лише для добору питань
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        (tdir / "q.txt").write_text("\n".join(lines), encoding="utf-8")
        (tdir / "h.txt").write_text(head, encoding="utf-8")
        (tdir / "b.txt").write_text(_strip_emoji(brand) or "Music L.F.", encoding="utf-8")
        f = _ff_escape_path(font)
        pad = int(size * 0.09)
        vf = (
            f"drawtext=fontfile='{f}':textfile='{_ff_escape_path(tdir / 'h.txt')}':fontsize={int(size * 0.032)}:"
            f"fontcolor=white@0.7:x={pad}:y={int(size * 0.27)},"
            f"drawtext=fontfile='{f}':textfile='{_ff_escape_path(tdir / 'q.txt')}':fontsize={int(size * 0.066)}:"
            f"line_spacing={int(size * 0.018)}:fontcolor=white:x={pad}:y={int(size * 0.34)},"
            f"drawbox=x={pad}:y={size - pad - 8}:w=60:h=6:color=0x%02x%02x%02x:t=fill," % acc
            + f"drawtext=fontfile='{f}':textfile='{_ff_escape_path(tdir / 'b.txt')}':fontsize={int(size * 0.03)}:"
            f"fontcolor=white@0.9:x={pad + 76}:y={size - pad - 26}"
        )
        out = tdir / "q.png"
        cmd = [ff, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={top}:s={size}x{size}", "-vf", vf,
               "-frames:v", "1", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0 or not out.exists():
            raise RuntimeError("ffmpeg: " + (r.stderr or "")[-200:])
        return out.read_bytes()


# ---------------------------------------------------------------------
#  69. Розклад тижня картинкою (поділитися в каналі чи зберегти)
# ---------------------------------------------------------------------
WD_UA = ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]


def week_schedule(items, accent="#7c5cff", brand="Music L.F.", title="Розклад на тиждень", width=1080, start=None):
    """items: [(datetime, назва)] -> PNG. Дні тижня з часом і піснями; порожні дні — «—»."""
    from PIL import ImageDraw

    acc = _rgb(accent)
    days = {}
    for dt, name in sorted(items):
        days.setdefault(dt.date(), []).append((dt, _strip_emoji(name) or "пост"))
    if not days:
        return None
    first = start or min(days)
    span = [first + __import__("datetime").timedelta(days=k) for k in range(7)]
    rows = sum(max(1, len(days.get(d, []))) for d in span)
    pad, line = 70, 46
    height = pad * 2 + 150 + 7 * 68 + rows * line + 60
    img = _gradient(width, height, _mix(acc, (12, 12, 20), 0.35), (14, 14, 22))
    d = ImageDraw.Draw(img)
    d.text((pad, pad), title.upper(), font=font(40, True), fill=(248, 248, 252))
    d.text((pad, pad + 56), f"{span[0]:%d.%m} – {span[-1]:%d.%m}", font=font(28, False), fill=_mix(acc, (255, 255, 255), 0.55))
    y = pad + 150
    f_day, f_t, f_n = font(30, True), font(28, True), font(28, False)
    for day in span:
        d.text((pad, y), f"{WD_UA[day.weekday()]} · {day:%d.%m}", font=f_day, fill=_mix(acc, (255, 255, 255), 0.45))
        y += 54
        entries = days.get(day) or []
        if not entries:
            d.text((pad + 30, y), "—", font=f_n, fill=(150, 150, 165))
            y += line
        for dt, name in entries:
            d.text((pad + 30, y), f"{dt:%H:%M}", font=f_t, fill=(248, 248, 252))
            nm = name
            while d.textlength(nm, font=f_n) > width - pad * 2 - 140 and len(nm) > 4:
                nm = nm[:-2]
            if nm != name:
                nm = nm.rstrip() + "…"
            d.text((pad + 140, y), nm, font=f_n, fill=(225, 225, 235))
            y += line
        y += 14
    d.rounded_rectangle((pad, height - pad - 8, pad + 60, height - pad - 2), radius=3, fill=acc)
    d.text((pad + 76, height - pad - 28), _strip_emoji(brand), font=font(28, True), fill=(230, 230, 240))
    return _png(img)


# ---------------------------------------------------------------------
#  96. Підсумок місяця картинкою
# ---------------------------------------------------------------------
def month_report(data, accent="#7c5cff", brand="Music L.F.", size=1080):
    """data — з insights.month(). -> PNG 1080×1350 (формат допису в Telegram/Instagram)."""
    from PIL import ImageDraw

    W, H = size, int(size * 1.25)
    acc = _rgb(accent)
    img = _gradient(W, H, _mix(acc, (12, 12, 20), 0.3), (12, 12, 20))
    d = ImageDraw.Draw(img)
    pad = 80
    d.text((pad, pad), "ПІДСУМОК МІСЯЦЯ", font=font(34, True), fill=_mix(acc, (255, 255, 255), 0.55))
    d.text((pad, pad + 50), data["title"], font=font(76, True), fill=(250, 250, 255))
    tiles = [("постів", str(data["posts"]))]
    if data.get("views") is not None:
        tiles.append(("переглядів", f"{data['views']:,}".replace(",", " ")))
    if data.get("subs") is not None:
        tiles.append(("нових підписників", f"{data['subs']:+d}"))
    elif data.get("subs_now") is not None:
        tiles.append(("підписників", str(data["subs_now"])))
    if data.get("best_hour") is not None:
        tiles.append(("найкраща година", f"{data['best_hour']:02d}:00"))
    y = pad + 190
    tw = (W - 2 * pad - 24) // 2
    for i, (label, value) in enumerate(tiles[:4]):
        x = pad + (i % 2) * (tw + 24)
        yy = y + (i // 2) * 170
        d.rounded_rectangle((x, yy, x + tw, yy + 150), radius=24, fill=_mix(acc, (24, 24, 34), 0.82))
        d.text((x + 28, yy + 22), value, font=font(64, True), fill=(250, 250, 255))
        d.text((x + 30, yy + 104), label, font=font(26), fill=(200, 200, 215))
    y += ((len(tiles[:4]) + 1) // 2) * 170 + 30
    if data.get("top"):
        d.text((pad, y), "Найкращі пости", font=font(34, True), fill=(250, 250, 255))
        y += 60
        f_n, f_v = font(30), font(30, True)
        for k, (name, v) in enumerate(data["top"][:5], 1):
            nm = _strip_emoji(name)
            while d.textlength(nm, font=f_n) > W - 2 * pad - 230 and len(nm) > 4:
                nm = nm[:-2]
            if nm != _strip_emoji(name):
                nm = nm.rstrip() + "…"
            d.text((pad, y), f"{k}.", font=f_v, fill=_mix(acc, (255, 255, 255), 0.5))
            d.text((pad + 54, y), nm, font=f_n, fill=(232, 232, 240))
            val = f"{v:,}".replace(",", " ")
            d.text((W - pad - d.textlength(val, font=f_v), y), val, font=f_v, fill=(250, 250, 255))
            y += 54
    elif data.get("artists"):
        d.text((pad, y), "Виконавці місяця", font=font(34, True), fill=(250, 250, 255))
        y += 60
        for a in data["artists"][:3]:
            d.text((pad, y), _strip_emoji(a), font=font(32), fill=(232, 232, 240))
            y += 52
    d.rounded_rectangle((pad, H - pad - 8, pad + 60, H - pad - 2), radius=3, fill=acc)
    d.text((pad + 76, H - pad - 30), _strip_emoji(brand), font=font(30, True), fill=(230, 230, 240))
    return _png(img)
