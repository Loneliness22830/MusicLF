"""Деталізовані круглі рамки для обкладинок пісень (Telegram показує обкладинку кругом).

decorate(img, kind, accent, seed) -> RGBA 800×800. Малюється втричі більшим і зменшується, щоб краї були гладкі.
Види: theme (кольору теми), winter, spring, summer, autumn, christmas, newyear, valentine, independence, halloween.
Лише Pillow — без додаткових бібліотек.
"""
import io
import math
import random
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter

S = 800
K = 3            # згладжування
BIG = S * K
RING = 66        # товщина кільця (на 800)

KINDS = {
    "theme": "Кільце кольору теми", "winter": "Зима", "spring": "Весна", "summer": "Літо", "autumn": "Осінь",
    "christmas": "Різдво", "newyear": "Новий рік", "valentine": "День закоханих", "independence": "День Незалежності",
    "halloween": "Гелловін",
}
HOLIDAYS = {(12, 24): "christmas", (12, 25): "christmas", (12, 31): "newyear", (1, 1): "newyear",
            (2, 14): "valentine", (8, 24): "independence", (10, 31): "halloween"}
SEASON_OF = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
             6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}


import threading

_SHAPE = {"sq": False}      # квадратна рамка (для підсумку тижня) замість круглої
_SHAPE_LOCK = threading.Lock()


def _hole(d, inset, **kw):
    """Внутрішній край рамки: коло або квадрат із заокругленими кутами."""
    box = (inset, inset, BIG - inset, BIG - inset)
    if _SHAPE["sq"]:
        d.rounded_rectangle(box, radius=26 * K, **kw)
    else:
        d.ellipse(box, **kw)


def _full_box():
    """Коробка для «пирогів»: у квадраті — більша, щоб покрити й кути."""
    return (-BIG // 2, -BIG // 2, BIG + BIG // 2, BIG + BIG // 2) if _SHAPE["sq"] else (0, 0, BIG, BIG)


def kind_for(when):
    return HOLIDAYS.get((when.month, when.day)) or SEASON_OF[when.month]


# --------------------------------------------------------------------- база
def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _ring(colors, angular=False, width=RING):
    """Кільце з градієнтом: radial — від зовнішнього краю до внутрішнього; angular — по колу (colors по черзі)."""
    lay = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    w = width * K
    if angular:
        n = 240
        for i in range(n):
            t = i / n * len(colors)
            a, b = colors[int(t) % len(colors)], colors[(int(t) + 1) % len(colors)]
            c = _mix(a, b, t - int(t))
            d.pieslice(_full_box(), i * 360 / n - 90 - .6, (i + 1) * 360 / n - 90 + .6, fill=c + (255,))
    else:
        steps = 40
        for i in range(steps):
            t = i / (steps - 1)
            seg = t * (len(colors) - 1)
            c = _mix(colors[int(seg)], colors[min(len(colors) - 1, int(seg) + 1)], seg - int(seg))
            o = i * w / steps
            if _SHAPE["sq"]:
                d.rectangle((o, o, BIG - o, BIG - o), fill=c + (255,))
            else:
                d.ellipse((o, o, BIG - o, BIG - o), fill=c + (255,))
    # кути поза колом — колір зовнішнього краю (у квадратному показі виглядає як кругла рамка на тлі)
    if not _SHAPE["sq"]:
        corner = Image.new("RGBA", (BIG, BIG), colors[0] + (255,))
        m = Image.new("L", (BIG, BIG), 255)
        ImageDraw.Draw(m).ellipse((0, 0, BIG, BIG), fill=0)
        lay.paste(corner, (0, 0), m)
    hole = Image.new("L", (BIG, BIG), 0)
    _hole(ImageDraw.Draw(hole), w, fill=255)
    lay.paste((0, 0, 0, 0), (0, 0), hole)
    d = ImageDraw.Draw(lay)
    _hole(d, w, outline=(255, 255, 255, 110), width=2 * K)        # тонка світла лінія всередині
    if _SHAPE["sq"]:
        d.rectangle((K * 4, K * 4, BIG - K * 4, BIG - K * 4), outline=(255, 255, 255, 60), width=K * 2)
    else:
        d.ellipse((K * 4, K * 4, BIG - K * 4, BIG - K * 4), outline=(255, 255, 255, 60), width=K * 2)  # і по зовнішньому краю
    return lay


def _shadow_in(lay, width=RING):
    """М'яка тінь усередину від кільця — рамка «лежить» над картинкою."""
    sh = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    w = width * K
    _hole(ImageDraw.Draw(sh), w - 6 * K, outline=(0, 0, 0, 120), width=12 * K)
    sh = sh.filter(ImageFilter.GaussianBlur(10 * K))
    hole = Image.new("L", (BIG, BIG), 0)
    _hole(ImageDraw.Draw(hole), w, fill=255)
    out = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    out.paste(sh, (0, 0), hole)
    return Image.alpha_composite(out, lay)


def _polar(r, ang):
    """Точка на рамці: у колі — на колі радіуса r; у квадраті — там, де промінь під кутом ang перетинає квадрат «радіуса» r."""
    c = BIG / 2
    if _SHAPE["sq"]:
        k = max(abs(math.cos(ang)), abs(math.sin(ang))) or 1
        return c + r * math.cos(ang) / k, c + r * math.sin(ang) / k
    return c + r * math.cos(ang), c + r * math.sin(ang)


def _rmid(width=RING):
    return BIG / 2 - width * K / 2


def _rot(pts, ang, cx, cy):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


# --------------------------------------------------------------------- мотиви
def _snowflake(d, x, y, r, col=(255, 255, 255, 240), wdt=None):
    wdt = wdt or max(K, int(r / 7))
    for k in range(6):
        a = k * math.pi / 3
        ex, ey = x + r * math.cos(a), y + r * math.sin(a)
        d.line((x, y, ex, ey), fill=col, width=wdt)
        for f in (.45, .7):
            bx, by = x + r * f * math.cos(a), y + r * f * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.pi / 4
                d.line((bx, by, bx + r * .28 * math.cos(b), by + r * .28 * math.sin(b)), fill=col, width=wdt)
    d.ellipse((x - wdt, y - wdt, x + wdt, y + wdt), fill=col)


def _flower(d, x, y, r, petal, center=(255, 214, 90, 255), ang=0):
    for k in range(5):
        a = ang + k * 2 * math.pi / 5
        px, py = x + r * .55 * math.cos(a), y + r * .55 * math.sin(a)
        pts = _rot([(math.cos(t) * r * .55, math.sin(t) * r * .32) for t in (i * math.pi / 10 for i in range(20))], a, px, py)
        d.polygon(pts, fill=petal)
    d.ellipse((x - r * .28, y - r * .28, x + r * .28, y + r * .28), fill=center)


def _leaf(d, x, y, r, col, ang, vein=None):
    pts = []
    for i in range(21):
        t = i / 20
        pts.append((r * (t * 2 - 1), r * .45 * math.sin(math.pi * t)))
    for i in range(21):
        t = 1 - i / 20
        pts.append((r * (t * 2 - 1), -r * .45 * math.sin(math.pi * t)))
    d.polygon(_rot(pts, ang, x, y), fill=col)
    if vein:
        a, b = _rot([(-r, 0), (r * .9, 0)], ang, x, y)
        d.line((a, b), fill=vein, width=max(K, int(r / 12)))


def _maple(d, x, y, r, col, ang):
    base = [(0, -1), (.18, -.55), (.55, -.75), (.42, -.3), (.95, -.25), (.62, .05), (.78, .35), (.25, .25), (.12, .62),
            (0, .5), (-.12, .62), (-.25, .25), (-.78, .35), (-.62, .05), (-.95, -.25), (-.42, -.3), (-.55, -.75), (-.18, -.55)]
    d.polygon(_rot([(px * r, py * r) for px, py in base], ang, x, y), fill=col)
    a, b = _rot([(0, .5 * r), (0, 1.05 * r)], ang, x, y)
    d.line((a, b), fill=col, width=max(K, int(r / 9)))


def _heart(d, x, y, r, col, ang=0):
    pts = [(r * 16 * math.sin(t) ** 3 / 17, -r * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 17)
           for t in (i * 2 * math.pi / 60 for i in range(60))]
    d.polygon(_rot(pts, ang, x, y), fill=col)


def _star(d, x, y, r, col, ang=-math.pi / 2, points=5, inner=.45):
    pts = []
    for i in range(points * 2):
        rr = r if i % 2 == 0 else r * inner
        a = ang + i * math.pi / points
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=col)


def _sparkle(d, x, y, r, col=(255, 255, 255, 230)):
    _star(d, x, y, r, col, ang=0, points=4, inner=.22)


def _bulb(d, x, y, r, col, ang):
    body = _rot([(math.cos(t) * r * .62, math.sin(t) * r) for t in (i * 2 * math.pi / 30 for i in range(30))], ang, x, y + 0)
    glow = Image.new("RGBA", (int(r * 6), int(r * 6)), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((r * 1.5, r * 1.5, r * 4.5, r * 4.5), fill=col[:3] + (110,))
    d.polygon(body, fill=col)
    hx, hy = _rot([(-r * .2, -r * .35)], ang, x, y)[0]
    d.ellipse((hx - r * .18, hy - r * .25, hx + r * .18, hy + r * .25), fill=(255, 255, 255, 170))
    s1 = _rot([(-r * .32, -r * 1.0), (r * .32, -r * 1.0), (r * .32, -r * 1.35), (-r * .32, -r * 1.35)], ang, x, y)
    d.polygon(s1, fill=(60, 70, 60, 255))
    return glow


def _bat(d, x, y, r, col, ang=0):
    base = [(0, -.15), (.12, -.35), (.18, -.12), (.45, -.3), (.62, -.25), (1, -.4), (.88, -.05), (.75, .1), (.6, 0), (.48, .2),
            (.32, .08), (.18, .3), (0, .2), (-.18, .3), (-.32, .08), (-.48, .2), (-.6, 0), (-.75, .1), (-.88, -.05), (-1, -.4),
            (-.62, -.25), (-.45, -.3), (-.18, -.12), (-.12, -.35)]
    d.polygon(_rot([(px * r, py * r) for px, py in base], ang, x, y), fill=col)


def _pumpkin(d, x, y, r):
    for dx, w, c in ((-.45, .62, (214, 96, 20)), (.45, .62, (214, 96, 20)), (-.2, .62, (236, 120, 28)), (.2, .62, (236, 120, 28)),
                     (0, .6, (248, 140, 40))):
        d.ellipse((x + (dx - w) * r, y - .8 * r, x + (dx + w) * r, y + .8 * r), fill=c + (255,))
    d.rectangle((x - .1 * r, y - 1.1 * r, x + .1 * r, y - .7 * r), fill=(70, 110, 40, 255))
    for ex in (-.32, .32):  # очі й усмішка
        d.polygon([(x + (ex - .14) * r, y - .05 * r), (x + (ex + .14) * r, y - .05 * r), (x + ex * r, y - .32 * r)], fill=(60, 25, 5, 255))
    d.chord((x - .45 * r, y - .2 * r, x + .45 * r, y + .5 * r), 10, 170, fill=(60, 25, 5, 255))


def _holly(d, x, y, r, ang):
    for s in (-1, 1):
        _leaf(d, *_rot([(s * r * .75, 0)], ang, x, y)[0], r * .8, (30, 120, 60, 255), ang + s * .25, vein=(140, 210, 150, 200))
    for k, (bx, by) in enumerate(((-.15, -.25), (.15, -.25), (0, -.05))):
        px, py = _rot([(bx * r, by * r)], ang, x, y)[0]
        rr = r * .2
        d.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(210, 30, 40, 255))
        d.ellipse((px - rr * .35, py - rr * .6, px + rr * .05, py - rr * .2), fill=(255, 255, 255, 160))


def _firework(d, x, y, r, col, rnd):
    n = 14
    for k in range(n):
        a = k * 2 * math.pi / n + rnd.random() * .1
        x1, y1 = x + r * .35 * math.cos(a), y + r * .35 * math.sin(a)
        x2, y2 = x + r * math.cos(a), y + r * math.sin(a)
        d.line((x1, y1, x2, y2), fill=col, width=max(K, int(r / 18)))
        d.ellipse((x2 - r * .06, y2 - r * .06, x2 + r * .06, y2 + r * .06), fill=(255, 255, 255, 240))


# --------------------------------------------------------------------- теми
def _theme(acc, rnd):
    light = _mix(acc, (255, 255, 255), .45)
    dark = _mix(acc, (0, 0, 0), .35)
    lay = _shadow_in(_ring([dark, acc, light, acc], angular=True))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(40):  # «намистини» по центру кільця
        x, y = _polar(rm, k * 2 * math.pi / 48)
        rr = (7 if k % 2 else 4) * K
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 255, 255, 200 if k % 2 else 120))
    return lay


def _winter(acc, rnd):
    lay = _shadow_in(_ring([(70, 120, 190), (130, 185, 235), (200, 230, 250)]))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(12):  # великі сніжинки по кільцю
        a = k * 2 * math.pi / 14 + rnd.random() * .15
        x, y = _polar(rm, a)
        _snowflake(d, x, y, (25 + rnd.random() * 8) * K)
    for _ in range(140):  # іній — дрібні крапки й блискітки
        a, rr = rnd.random() * 2 * math.pi, rm + (rnd.random() - .5) * RING * K * .9
        x, y = _polar(rr, a)
        s = rnd.randint(1, 3) * K
        d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 255, 255, rnd.randint(120, 230)))
    for _ in range(10):
        x, y = _polar(rm + (rnd.random() - .5) * 30 * K, rnd.random() * 2 * math.pi)
        _sparkle(d, x, y, 9 * K)
    return lay


def _spring(acc, rnd):
    lay = _shadow_in(_ring([(70, 140, 80), (120, 190, 110), (170, 220, 140)]))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(40):  # листочки «гірляндою»
        a = k * 2 * math.pi / 40
        x, y = _polar(rm + (8 if k % 2 else -8) * K, a)
        _leaf(d, x, y, 17 * K, (50, 120, 55, 255) if k % 3 else (80, 160, 70, 255), a + (0.8 if k % 2 else -0.8), vein=(170, 220, 150, 160))
    petals = [(255, 182, 206, 255), (255, 255, 255, 255), (250, 210, 120, 255), (200, 170, 255, 255)]
    for k in range(10):
        a = k * 2 * math.pi / 10 + .13
        x, y = _polar(rm, a)
        _flower(d, x, y, (30 + rnd.random() * 6) * K, petals[k % len(petals)], ang=rnd.random())
    return lay


def _summer(acc, rnd):
    lay = _shadow_in(_ring([(245, 150, 40), (255, 200, 70), (255, 230, 130), (255, 180, 60)], angular=True))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    c = BIG / 2
    for k in range(72):  # промінчики сонця — смужки поперек кільця
        a = k * 2 * math.pi / 72
        r1, r2 = rm - RING * K * .32, rm + RING * K * .32
        w = .018 if k % 2 else .01
        pts = [(c + r1 * math.cos(a - w), c + r1 * math.sin(a - w)), (c + r2 * math.cos(a), c + r2 * math.sin(a)),
               (c + r1 * math.cos(a + w), c + r1 * math.sin(a + w))]
        d.polygon(pts, fill=(255, 250, 220, 150))
    for k in range(6):  # маленькі сонечка
        a = k * 2 * math.pi / 6 + .26
        x, y = _polar(rm, a)
        rr = 21 * K
        for j in range(12):
            b = j * math.pi / 6
            d.line((x + rr * 1.15 * math.cos(b), y + rr * 1.15 * math.sin(b), x + rr * 1.6 * math.cos(b), y + rr * 1.6 * math.sin(b)),
                   fill=(255, 120, 40, 255), width=2 * K)
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 225, 80, 255), outline=(255, 140, 40, 255), width=2 * K)
    for _ in range(16):
        x, y = _polar(rm + (rnd.random() - .5) * 36 * K, rnd.random() * 2 * math.pi)
        _sparkle(d, x, y, 8 * K)
    return lay


def _autumn(acc, rnd):
    lay = _shadow_in(_ring([(120, 60, 30), (190, 95, 40), (225, 140, 60)]))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    cols = [(230, 120, 30, 255), (200, 60, 30, 255), (245, 180, 50, 255), (170, 80, 40, 255)]
    for k in range(18):
        a = k * 2 * math.pi / 18 + rnd.random() * .1
        x, y = _polar(rm + (rnd.random() - .5) * 14 * K, a)
        if k % 3 == 0:
            _maple(d, x, y, (29 + rnd.random() * 6) * K, cols[k % len(cols)], rnd.random() * 2 * math.pi)
        else:
            _leaf(d, x, y, (22 + rnd.random() * 5) * K, cols[k % len(cols)], rnd.random() * 2 * math.pi, vein=(255, 220, 160, 150))
    for _ in range(26):  # жолуді-крапки
        x, y = _polar(rm + (rnd.random() - .5) * 40 * K, rnd.random() * 2 * math.pi)
        s = rnd.randint(2, 4) * K
        d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 210, 140, 170))
    return lay


def _christmas(acc, rnd):
    lay = _shadow_in(_ring([(20, 80, 45), (30, 120, 60), (45, 150, 80)]))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(64):  # «ялинкові голки» по кільцю
        a = k * 2 * math.pi / 64
        x, y = _polar(rm, a)
        for s in (-1, 1):
            _leaf(d, x, y, 18 * K, (25, 95, 50, 255) if k % 2 else (40, 130, 70, 255), a + s * .9)
    # гірлянда: дріт хвилею і лампочки
    pts = [_polar(rm + math.sin(t * 18) * 14 * K, t) for t in (i * 2 * math.pi / 720 for i in range(721))]
    d.line(pts, fill=(40, 40, 30, 255), width=2 * K)
    glows = []
    colors = [(255, 70, 70, 255), (255, 210, 60, 255), (80, 180, 255, 255), (120, 230, 120, 255), (255, 140, 220, 255)]
    for k in range(18):
        t = k * 2 * math.pi / 18 + math.pi / 36
        x, y = _polar(rm + math.sin(t * 18) * 14 * K, t)
        g = _bulb(d, x, y, 14 * K, colors[k % len(colors)], t + math.pi / 2 - math.pi / 2)
        glows.append((g, x, y))
    for g, x, y in glows:
        lay.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * K)), (int(x - g.width / 2), int(y - g.height / 2)))
    d = ImageDraw.Draw(lay)
    _star(d, *_polar(rm, -math.pi / 2), 42 * K, (255, 215, 70, 255))  # зірка вгорі
    _holly(d, *_polar(rm, math.pi / 2), 46 * K, 0)  # гілочка падуба внизу
    return lay


def _newyear(acc, rnd):
    lay = _shadow_in(_ring([(120, 90, 20), (210, 170, 60), (250, 225, 130), (190, 150, 40)], angular=True))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(6):
        a = k * 2 * math.pi / 6 + .3
        _firework(d, *_polar(rm, a), 36 * K, [(255, 90, 120, 255), (90, 200, 255, 255), (255, 240, 120, 255)][k % 3], rnd)
    conf = [(255, 80, 120), (80, 200, 255), (255, 240, 100), (150, 255, 160), (255, 255, 255)]
    for _ in range(120):  # конфеті
        x, y = _polar(rm + (rnd.random() - .5) * RING * K * .9, rnd.random() * 2 * math.pi)
        w, h, a = rnd.randint(3, 6) * K, rnd.randint(1, 2) * K, rnd.random() * math.pi
        d.polygon(_rot([(-w, -h), (w, -h), (w, h), (-w, h)], a, x, y), fill=conf[rnd.randint(0, 4)] + (240,))
    for _ in range(14):
        x, y = _polar(rm + (rnd.random() - .5) * 30 * K, rnd.random() * 2 * math.pi)
        _star(d, x, y, (9 + rnd.random() * 8) * K, (255, 250, 220, 255))
    return lay


def _valentine(acc, rnd):
    lay = _shadow_in(_ring([(170, 30, 70), (225, 70, 110), (250, 150, 180)]))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(16):
        a = k * 2 * math.pi / 16
        x, y = _polar(rm + (5 if k % 2 else -5) * K, a)
        _heart(d, x, y, (30 if k % 2 else 21) * K, (255, 255, 255, 240) if k % 3 == 0 else (255, 90, 130, 255) if k % 2 else (200, 20, 60, 255),
               rnd.uniform(-.4, .4))
    for _ in range(40):
        x, y = _polar(rm + (rnd.random() - .5) * 40 * K, rnd.random() * 2 * math.pi)
        _heart(d, x, y, rnd.randint(4, 7) * K, (255, 200, 215, 200))
    for _ in range(10):
        x, y = _polar(rm + (rnd.random() - .5) * 30 * K, rnd.random() * 2 * math.pi)
        _sparkle(d, x, y, 8 * K)
    return lay


def _independence(acc, rnd):
    # верхня половина — синя, нижня — жовта; по центру — орнамент «вишиванка»
    lay = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rectangle((0, 0, BIG, BIG / 2), fill=(0, 87, 183, 255))
    d.rectangle((0, BIG / 2, BIG, BIG), fill=(255, 205, 0, 255))
    w = RING * K
    hole = Image.new("L", (BIG, BIG), 0)
    _hole(ImageDraw.Draw(hole), w, fill=255)
    lay.paste((0, 0, 0, 0), (0, 0), hole)
    lay = _shadow_in(lay)
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(30):  # ромбики-хрестики
        a = k * 2 * math.pi / 30
        x, y = _polar(rm, a)
        r = 16 * K
        up = math.sin(a) < 0
        main, second = ((255, 205, 0, 255), (255, 255, 255, 255)) if up else ((180, 20, 30, 255), (30, 30, 30, 255))
        d.polygon(_rot([(0, -r), (r, 0), (0, r), (-r, 0)], a, x, y), fill=main)
        d.polygon(_rot([(0, -r * .45), (r * .45, 0), (0, r * .45), (-r * .45, 0)], a, x, y), fill=second)
        for s in (-1, 1):
            px, py = _polar(rm, a + s * math.pi / 30)
            d.rectangle((px - 3 * K, py - 3 * K, px + 3 * K, py + 3 * K), fill=main)
    _hole(d, w, outline=(255, 255, 255, 150), width=2 * K)
    return lay


def _halloween(acc, rnd):
    lay = _shadow_in(_ring([(30, 15, 40), (70, 30, 60), (240, 120, 30)], angular=False))
    d = ImageDraw.Draw(lay)
    rm = _rmid()
    for k in range(5):  # гарбузи
        a = k * 2 * math.pi / 5 + .3
        _pumpkin(d, *_polar(rm, a), 30 * K)
    for k in range(8):  # кажани
        a = k * 2 * math.pi / 8 + .95
        x, y = _polar(rm + (rnd.random() - .5) * 16 * K, a)
        _bat(d, x, y, (34 + rnd.random() * 6) * K, (15, 10, 20, 255), rnd.uniform(-.3, .3))
    for _ in range(40):  # «вогники»
        x, y = _polar(rm + (rnd.random() - .5) * 44 * K, rnd.random() * 2 * math.pi)
        s = rnd.randint(1, 3) * K
        d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 200, 90, rnd.randint(120, 230)))
    # павутинка вгорі ліворуч
    cx, cy = _polar(BIG / 2 - 10 * K, -3 * math.pi / 4)
    for j in range(5):
        b = -3 * math.pi / 4 + (j - 2) * .35 + math.pi
        d.line((cx, cy, cx + 90 * K * math.cos(b), cy + 90 * K * math.sin(b)), fill=(230, 230, 230, 180), width=K)
    for rr in (30, 55, 80):
        pts = [(cx + rr * K * math.cos(-3 * math.pi / 4 + math.pi + (j - 2) * .35), cy + rr * K * math.sin(-3 * math.pi / 4 + math.pi + (j - 2) * .35))
               for j in range(5)]
        d.line(pts, fill=(230, 230, 230, 160), width=K)
    return lay


DRAW = {"theme": _theme, "winter": _winter, "spring": _spring, "summer": _summer, "autumn": _autumn,
        "christmas": _christmas, "newyear": _newyear, "valentine": _valentine, "independence": _independence,
        "halloween": _halloween}


def decorate(img, kind, accent=(124, 92, 255), seed=0, square=False):
    """img — RGBA/RGB 800×800. -> RGBA 800×800 з рамкою: круглою (обкладинка пісні — Telegram показує її кругом)
    або квадратною (square=True — для картинок на кшталт підсумку тижня)."""
    return Image.alpha_composite(img.convert("RGBA"), Image.open(io.BytesIO(_layer(kind, tuple(accent), seed, bool(square)))))


@lru_cache(maxsize=4)
def _layer(kind, accent, seed, square):
    """Сама рамка (PNG). Від обкладинки вона не залежить, а малюється пів секунди — тож одна на всі пісні."""
    rnd = random.Random(seed or 7)
    with _SHAPE_LOCK:
        _SHAPE["sq"] = square
        try:
            lay = DRAW.get(kind, _theme)(accent, rnd).resize((S, S), Image.LANCZOS)
        finally:
            _SHAPE["sq"] = False
    buf = io.BytesIO()
    lay.save(buf, "PNG", compress_level=1)
    return buf.getvalue()
