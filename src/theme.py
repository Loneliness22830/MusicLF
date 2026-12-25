"""Вигляд панелі: стиль «Мінімал».

Світла або темна тема, один акцентний колір, тонкі лінії й багато повітря.
Вміст сторінки лежить на «аркуші» (картка з легким склом), а під ним фон,
який обирається в Налаштування -> Вигляд: чистий, сяйво, аврора, крапки,
сітка, хвилі, папір, зорі або своє фото.

Фон малюється тільки CSS на псевдоелементах .stApp::before/::after, тому він
не займає місця на сторінці, не ламає верстку й не залежить від того, як
Streamlit розкладає елементи. Усі кольори беруться зі змінних :root.
"""
import base64
import io
import math
import random

from fsutil import atomic_write_bytes, atomic_write_text
from palette import (  # noqa: F401  (частину використовують інші модулі через theme)
    CUSTOM,
    PRESETS,
    effective_accent,
    hex_rgb,
    hue,
    lighten,
    luminance,
    mix,
    on_accent,
    rgb_hex,
    rgb_str,
)
from poster import BASE

# =====================================================================
#  Палітри, режими, шрифти, фони
# =====================================================================
MODE_LABELS = {"light": "☀  Світла", "dark": "☾  Темна"}

# Назва і коротке пояснення кожного фону (порядок = порядок у налаштуваннях).
BACKGROUNDS = {
    "plain": ("Чистий", "Рівний спокійний колір"),
    "glow": ("Сяйво", "М'яке світло акценту по кутах"),
    "aurora": ("Аврора", "Кольорові плями, що повільно пливуть"),
    "neon": ("Неон", "Світна неонова стрічка, яку можна налаштувати"),
    "dots": ("Крапки", "Тонка сітка з крапок"),
    "grid": ("Сітка", "Лінії, як у зошиті"),
    "waves": ("Хвилі", "Тонкі хвилясті лінії"),
    "paper": ("Папір", "Тепла зерниста фактура"),
    "stars": ("Зорі", "Нічне небо"),
    "photo": ("Своє фото", "Будь-яке зображення з комп'ютера"),
}
MOVING = {"glow", "aurora", "neon", "waves", "stars"}  # фони, які вміють повільно рухатися
STRENGTH = {"glow", "aurora", "neon", "dots", "grid", "waves", "paper", "stars"}  # де діє «інтенсивність»

# Неонова стрічка
NEON_SHAPES = {
    "wave": "Хвиля", "loop": "Петля", "infinity": "Нескінченність",
    "zigzag": "Блискавка", "double": "Дві стрічки", "ring": "Кільце",
}
NEON_EFFECTS = {
    "sway": "Погойдування", "flow": "Біжуче світло", "pulse": "Пульсація",
    "flicker": "Мерехтіння", "still": "Нерухомо",
}
NEON_PRESETS = {
    "Кіберпанк": ("#ff2bd6", "#22d3ee"),
    "Захід": ("#ff7a2f", "#ff2b8a"),
    "Тропіки": ("#2bff88", "#00c8ff"),
    "Лід": ("#7dd3fc", "#f0f9ff"),
    "Лава": ("#ff3b3b", "#ffb300"),
    "Фіалка": ("#c084fc", "#6366f1"),
}
_NEON_TIME = {  # тривалість одного циклу ефекту для швидкості 1..5, с
    "sway": (40, 30, 22, 15, 10), "flow": (10, 7, 5, 3.4, 2.2),
    "pulse": (7, 5, 3.6, 2.6, 1.8), "flicker": (9, 7, 5, 3.6, 2.6),
}

# Шрифт: (основний, заголовки, запит до Google Fonts). Усі підтримують кирилицю.
_SYS = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
FONTS = {
    "Onest": ("'Onest', " + _SYS, "'Onest', " + _SYS, "family=Onest:wght@300;400;500;600;700"),
    "Manrope": ("'Manrope', " + _SYS, "'Manrope', " + _SYS, "family=Manrope:wght@300;400;500;600;700"),
    "Inter": ("'Inter', " + _SYS, "'Inter', " + _SYS, "family=Inter:wght@300;400;500;600;700"),
    "Golos Text": ("'Golos Text', " + _SYS, "'Golos Text', " + _SYS, "family=Golos+Text:wght@400;500;600;700"),
    "Geologica": ("'Geologica', " + _SYS, "'Geologica', " + _SYS, "family=Geologica:wght@300;400;500;600;700"),
    "Unbounded + Onest": (
        "'Onest', " + _SYS,
        "'Unbounded', 'Onest', " + _SYS,
        "family=Onest:wght@300;400;500;600;700&family=Unbounded:wght@400;500;600",
    ),
    "IBM Plex Sans": ("'IBM Plex Sans', " + _SYS, "'IBM Plex Sans', " + _SYS, "family=IBM+Plex+Sans:wght@300;400;500;600;700"),
    "Системний": (_SYS, _SYS, None),
}

# Які налаштування належать до вигляду (після їх зміни оновлюється config.toml).
THEME_KEYS = {
    "preset", "accent", "mode", "radius", "font", "density", "glass",
    "bg_style", "bg_strength", "bg_motion", "bg_dim", "bg_blur",
    "sheet_transp", "side_transp", "glass_blur", "ui_motion", "lite_mode",
    "neon_c1", "neon_c2", "neon_shape", "neon_width", "neon_effect", "neon_speed", "head_font", "ui_scale",
    "ui_style", "tg_own_accent",
}
PALETTE_KEYS = ["accent"]

PHOTO_FILE = BASE / "background.jpg"
PHOTO_THUMB = BASE / "background_thumb.jpg"


# =====================================================================
#  Кольори
# =====================================================================
# (hex_rgb, mix, on_accent, hue, effective_accent... живуть у palette.py)


# =====================================================================
#  Токени (усі кольори теми)
# =====================================================================
_LIGHT = {
    "scheme": "light",
    "bg": "#f3f3f1",
    "side": "rgba(250, 250, 249, .74)", "side_solid": "#f7f7f6",
    "sheet": "rgba(255, 255, 255, .8)", "sheet_solid": "#ffffff", "sheet_line": "rgba(24, 24, 27, .07)",
    "card": "#ffffff", "field": "#ffffff",
    "fill": "rgba(24, 24, 27, .045)", "fill2": "rgba(24, 24, 27, .08)",
    "line": "rgba(24, 24, 27, .08)", "line2": "rgba(24, 24, 27, .13)", "line3": "rgba(24, 24, 27, .24)",
    "text": "#18181b", "text2": "#3f3f46", "muted": "#71717a", "faint": "#a1a1aa",
    "ink": "24, 24, 27",
    "sh_xs": "0 1px 2px rgba(16, 16, 24, .05)",
    "sh_sm": "0 1px 2px rgba(16, 16, 24, .06), 0 1px 1px rgba(16, 16, 24, .03)",
    "sh_lg": "0 1px 2px rgba(16, 16, 24, .04), 0 12px 40px -12px rgba(16, 16, 24, .16)",
    "good": "#15803d", "good_soft": "rgba(22, 163, 74, .10)",
    "warn": "#b45309", "warn_soft": "rgba(245, 158, 11, .14)",
    "bad": "#dc2626", "bad_soft": "rgba(239, 68, 68, .10)",
    "secondary": "#eaeae7",
}
_DARK = {
    "scheme": "dark",
    "bg": "#0b0b0e",
    "side": "rgba(17, 17, 21, .72)", "side_solid": "#111115",
    "sheet": "rgba(21, 21, 25, .82)", "sheet_solid": "#151519", "sheet_line": "rgba(255, 255, 255, .07)",
    "card": "#1d1d22", "field": "rgba(255, 255, 255, .035)",
    "fill": "rgba(255, 255, 255, .05)", "fill2": "rgba(255, 255, 255, .09)",
    "line": "rgba(255, 255, 255, .08)", "line2": "rgba(255, 255, 255, .13)", "line3": "rgba(255, 255, 255, .24)",
    "text": "#f4f4f5", "text2": "#d4d4d8", "muted": "#a1a1aa", "faint": "#71717a",
    "ink": "255, 255, 255",
    "sh_xs": "0 1px 2px rgba(0, 0, 0, .3)",
    "sh_sm": "0 1px 2px rgba(0, 0, 0, .35), 0 0 0 1px rgba(255, 255, 255, .02)",
    "sh_lg": "0 1px 2px rgba(0, 0, 0, .3), 0 18px 50px -14px rgba(0, 0, 0, .6)",
    "good": "#4ade80", "good_soft": "rgba(74, 222, 128, .12)",
    "warn": "#fbbf24", "warn_soft": "rgba(251, 191, 36, .13)",
    "bad": "#f87171", "bad_soft": "rgba(248, 113, 113, .13)",
    "secondary": "#1b1b20",
}
# Деякі фони мають власний відтінок основи.
_BASE = {
    ("paper", "light"): "#f2efe8", ("paper", "dark"): "#13120f",
    ("stars", "light"): "#eceef4", ("stars", "dark"): "#06070c",
    ("plain", "light"): "#f4f4f2", ("plain", "dark"): "#0c0c0f",
    ("neon", "light"): "#f3f2f7", ("neon", "dark"): "#07060c",
}


def tokens(s):
    mode = s.get("mode", "light")
    t = dict(_DARK if mode == "dark" else _LIGHT)
    t["bg"] = _BASE.get((s.get("bg_style"), mode), t["bg"])
    acc = s["accent"]
    t["accent"] = acc
    t["accent_rgb"] = rgb_str(acc)
    t["on_accent"] = on_accent(acc)
    lum = luminance(acc)
    if mode == "light":
        t["accent_hover"] = mix(acc, "#000000", 0.12) if lum > 0.25 else mix(acc, "#ffffff", 0.14)
        # текст акцентного кольору на світлому має бути достатньо темним
        t["accent_ink"] = mix(acc, "#000000", 0.45) if lum > 0.55 else acc
        t["accent_soft"] = f"rgba({rgb_str(acc)}, .10)"
    else:
        t["accent_hover"] = mix(acc, "#ffffff", 0.14)
        t["accent_ink"] = mix(acc, "#ffffff", 0.55) if lum < 0.35 else acc
        t["accent_soft"] = f"rgba({rgb_str(acc)}, .16)"
    # прозорість панелей (у легкому режимі панелі суцільні)
    lite = s.get("lite_mode", False)
    # на яскравих фонах (фото, неон, зорі) аркуш із текстом не прозоріший за 20 % — інакше текст губиться
    loud = s.get("bg_style") in ("photo", "neon", "stars")
    sheet_t = min(s.get("sheet_transp", 18), 20) if loud else s.get("sheet_transp", 18)
    side_t = min(s.get("side_transp", 26), 26) if loud else s.get("side_transp", 26)
    sheet_a = 1 - (0 if lite else sheet_t) / 100
    side_a = 1 - (0 if lite else side_t) / 100
    t["sheet"] = f"rgba({rgb_str(t['sheet_solid'])}, {sheet_a:.2f})"
    t["side"] = f"rgba({rgb_str(t['side_solid'])}, {side_a:.2f})"
    px = s.get("glass_blur", 22)
    glass = s.get("glass", True) and not lite and px > 0
    t["blur_sheet"] = f"blur({px}px) saturate(1.5)" if glass and sheet_a < 1 else "none"
    t["blur_side"] = f"blur({px}px) saturate(1.5)" if glass and side_a < 1 else "none"
    return t


# =====================================================================
#  Фони
# =====================================================================
def _svg_url(svg):
    return 'url("data:image/svg+xml;utf8,' + svg.replace("#", "%23").replace('"', "'") + '")'


def _smooth(pts):
    """Плавна крива через точки (Catmull-Rom -> кубічні Безьє)."""
    d = [f"M{pts[0][0]:.0f} {pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d.append(f"C{c1[0]:.0f} {c1[1]:.1f} {c2[0]:.0f} {c2[1]:.1f} {p2[0]:.0f} {p2[1]:.1f}")
    return "".join(d)


_WAVE_PATHS = []


def _wave_paths():
    if not _WAVE_PATHS:
        w, h, n = 1600, 1000, 24
        for i in range(n):
            base = h * (i + 0.5) / n
            amp = 16 + 22 * (0.5 + 0.5 * math.sin(i * 0.55))
            ph = i * 0.42
            pts = []
            for x in range(-60, w + 61, 55):
                y = (base + amp * math.sin(x / 250 + ph) + amp * 0.35 * math.sin(x / 109 + ph * 1.7)
                     + 55 * math.sin(i * 0.2 + x / 640))
                pts.append((x, y))
            _WAVE_PATHS.append(_smooth(pts))
    return _WAVE_PATHS


def _waves(ink, acc, a):
    paths = []
    for i, d in enumerate(_wave_paths()):
        color, op = (acc, a * 1.6) if i % 6 == 3 else (ink, a)
        paths.append(f"<path d='{d}' stroke='rgb({color})' stroke-opacity='{min(op, 1):.3f}'/>")
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 1000' preserveAspectRatio='xMidYMid slice'>"
        "<g fill='none' stroke-width='1.1' vector-effect='non-scaling-stroke'>" + "".join(paths) + "</g></svg>"
    )
    return _svg_url(svg)


def _noise(ink, a, size=220):
    r, g, b = (int(c) / 255 for c in ink.split(","))
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{size}' height='{size}'>"
        "<filter id='n' x='0' y='0' width='100%' height='100%'>"
        "<feTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='3' seed='4' stitchTiles='stitch'/>"
        f"<feColorMatrix values='0 0 0 0 {r:.3f}  0 0 0 0 {g:.3f}  0 0 0 0 {b:.3f}  0 0 0 {a:.3f} 0'/></filter>"
        "<rect width='100%' height='100%' filter='url(#n)'/></svg>"
    )
    return _svg_url(svg)


def _stars(seed, n, tile, rmin, rmax, alphas, color, scale=1.0):
    """Зорі як набір крихітних радіальних градієнтів, що повторюються плиткою."""
    rnd = random.Random(seed)
    tile = round(tile * scale)
    imgs, sizes = [], []
    for _ in range(n):
        x, y = rnd.uniform(0, tile), rnd.uniform(0, tile)
        r = rnd.uniform(rmin, rmax)
        a = rnd.choice(alphas)
        imgs.append(f"radial-gradient({r:.1f}px {r:.1f}px at {x:.0f}px {y:.0f}px, rgba({color}, {a}) 55%, transparent 100%)")
        sizes.append(f"{tile}px {tile}px")
    return imgs, sizes


# ---------- неонова стрічка ----------
_NEON_PATHS = {}


def _neon_paths(shape):
    """Шляхи стрічки в полотні 1600x1000 (кешуються)."""
    if shape in _NEON_PATHS:
        return _NEON_PATHS[shape]
    if shape == "loop":  # витягнута циклоїда з однією петлею посередині
        pts = []
        for i in range(0, 91):
            t = -0.9 * math.pi + i / 90 * 2.8 * math.pi
            pts.append((560 + 175 * t - 300 * math.sin(t), 560 - 230 * math.cos(t) - 55 * t))
        paths = [_smooth(pts)]
    elif shape == "infinity":  # лемніската
        pts = []
        for i in range(0, 121):
            t = i / 120 * 2 * math.pi
            k = 1 + math.sin(t) ** 2
            pts.append((800 + 600 * math.cos(t) / k, 500 + 520 * math.sin(t) * math.cos(t) / k))
        paths = [_smooth(pts) + "Z"]
    elif shape == "zigzag":  # блискавка: гострі зламі з круглими кінцями
        pts = [(-60, 760), (260, 420), (430, 640), (700, 300), (880, 560), (1150, 230), (1330, 470), (1680, 150)]
        paths = ["M" + " L".join(f"{x} {y}" for x, y in pts)]
    elif shape == "double":
        paths = []
        for ph, dy in ((0.0, -70), (1.5, 90)):
            pts = [(x, 520 + dy + 170 * math.sin(x / 270 + ph) + 50 * math.sin(x / 113 + ph) - (x - 800) * 0.14)
                   for x in range(-120, 1721, 60)]
            paths.append(_smooth(pts))
    elif shape == "ring":
        cx, cy, r = 1100, 360, 300
        paths = [f"M{cx - r} {cy}a{r} {r} 0 1 0 {2 * r} 0a{r} {r} 0 1 0 {-2 * r} 0Z"]
    else:  # wave
        pts = [(x, 540 + 190 * math.sin(x / 260 + 0.6) + 60 * math.sin(x / 111) - (x - 800) * 0.12)
               for x in range(-120, 1721, 55)]
        paths = [_smooth(pts)]
    _NEON_PATHS[shape] = paths
    return paths


def _neon_svg(s, dark, k, flow_only=False):
    """SVG неонової стрічки. Сяйво — шари з розмиттям (малюються один раз),
    трубка й гаряча серцевина зверху. flow_only: лише біжучий вогник."""
    c1, c2 = s.get("neon_c1", "#ff2bd6"), s.get("neon_c2", "#22d3ee")
    w = max(1, min(12, int(s.get("neon_width", 4))))
    paths = _neon_paths(s.get("neon_shape", "wave"))
    grad = (
        "<linearGradient id='g' x1='0' y1='0' x2='1600' y2='0' gradientUnits='userSpaceOnUse'>"
        f"<stop offset='0' stop-color='{c1}'/><stop offset='1' stop-color='{c2}'/></linearGradient>"
    )
    region = "filterUnits='userSpaceOnUse' x='-300' y='-300' width='2200' height='1600'"
    out = []
    if flow_only:
        dur = _NEON_TIME["flow"][max(1, min(5, int(s.get("neon_speed", 3)))) - 1]
        for i, d in enumerate(paths):
            delay = f" begin='-{dur * i / 2:.2f}s'" if i else ""
            for width, op, color in ((w * 4, 0.35, "url(#g)"), (w * 1.4, 0.95, "#ffffff" if dark else "url(#g)")):
                out.append(
                    f"<path d='{d}' pathLength='1000' stroke='{color}' stroke-width='{width:.1f}' stroke-opacity='{op}'"
                    " stroke-dasharray='60 940'>"
                    f"<animate attributeName='stroke-dashoffset' from='1000' to='0' dur='{dur}s'{delay} repeatCount='indefinite'/></path>"
                )
        defs = grad
    else:
        haze, glow = (0.55, 0.85) if dark else (0.6, 0.85)
        core = "#ffffff" if dark else mix(c1, "#ffffff", 0.75)
        for d in paths:
            out.append(f"<path d='{d}' stroke='url(#g)' stroke-width='{w * 7}' stroke-opacity='{haze * k:.3f}' filter='url(#b2)'/>")
            out.append(f"<path d='{d}' stroke='url(#g)' stroke-width='{w * 2.4:.1f}' stroke-opacity='{glow * (0.35 + 0.65 * k):.3f}' filter='url(#b1)'/>")
            out.append(f"<path d='{d}' stroke='url(#g)' stroke-width='{w}'/>")
            out.append(f"<path d='{d}' stroke='{core}' stroke-width='{max(0.8, w * 0.38):.1f}' stroke-opacity='.85'/>")
        defs = (
            grad
            + f"<filter id='b1' {region}><feGaussianBlur stdDeviation='{w * 1.6:.1f}'/></filter>"
            + f"<filter id='b2' {region}><feGaussianBlur stdDeviation='{w * 6:.1f}'/></filter>"
        )
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 1000' preserveAspectRatio='xMidYMid slice'>"
        f"<defs>{defs}</defs><g fill='none' stroke-linecap='round' stroke-linejoin='round'>" + "".join(out) + "</g></svg>"
    )
    return _svg_url(svg)


BG_FPS = 15


def _stepped(segment_seconds):
    """Рух фону кроками: 15 оновлень за секунду замість 60.

    Фон рухається на кілька пікселів за секунду, тож кроки менші за піксель і
    оку не видно різниці. Зате скло (розмиття під панелями) перераховується
    вчетверо рідше: відеокарта відпочиває, прокрутка й анімації плавніші."""
    return f"steps({max(1, round(segment_seconds * BG_FPS))}, end)"


def _layer(images, sizes=None, extra=""):
    css = "background-image: " + ", ".join(images) + ";"
    if sizes:
        css += "background-size: " + ", ".join(sizes) + ";"
    return css + extra


def bg_layers(style, s, t, scale=1.0, photo_uri=None):
    """Повертає (колір основи, CSS шару A, CSS шару B, CSS руху) для фону.

    Шари задаються у відсотках від розміру, тому той самий код малює і фон
    сторінки, і маленькі превʼю в налаштуваннях (scale зменшує візерунки)."""
    dark = s.get("mode") == "dark"
    k = max(0, min(100, s.get("bg_strength", 60))) / 100
    ink, acc = t["ink"], t["accent_rgb"]
    c2, c3, c4 = (rgb_str(hue(t["accent"], d, 0.7, 0.55 if dark else 0.64)) for d in (55, -50, 150))
    base = t["bg"]
    a, b, motion = "", "", ""
    px = lambda v: f"{max(2, round(v * scale))}px"  # noqa: E731

    if style == "glow":
        al = (0.30 if dark else 0.26) * k
        a = _layer([
            f"radial-gradient(55% 48% at 8% 0%, rgba({acc}, {al:.3f}), transparent 72%)",
            f"radial-gradient(45% 42% at 100% 6%, rgba({c2}, {al * 0.7:.3f}), transparent 70%)",
            f"radial-gradient(60% 45% at 75% 108%, rgba({c3}, {al * 0.55:.3f}), transparent 70%)",
        ])
        motion = f"A{{animation: mlf-breathe 18s {_stepped(9)} infinite;}}"
    elif style == "aurora":
        al = (0.45 if dark else 0.62) * k
        a = "inset: -14%;" + _layer([
            f"radial-gradient(34% 38% at 22% 24%, rgba({acc}, {al:.3f}), transparent 70%)",
            f"radial-gradient(30% 36% at 80% 20%, rgba({c2}, {al * 0.9:.3f}), transparent 70%)",
            f"radial-gradient(36% 40% at 68% 80%, rgba({c3}, {al * 0.85:.3f}), transparent 72%)",
        ])
        b = "inset: -14%;" + _layer([
            f"radial-gradient(28% 32% at 30% 82%, rgba({c4}, {al * 0.7:.3f}), transparent 70%)",
            f"radial-gradient(24% 28% at 52% 46%, rgba({acc}, {al * 0.35:.3f}), transparent 70%)",
        ])
        motion = (
            f"A{{animation: mlf-drift 36s {_stepped(18)} infinite alternate; will-change: transform;}}"
            f"B{{animation: mlf-drift2 44s {_stepped(44)} infinite alternate; will-change: transform;}}"
        )
    elif style == "neon":
        n1, n2 = rgb_str(s.get("neon_c1", "#ff2bd6")), rgb_str(s.get("neon_c2", "#22d3ee"))
        amb = (0.16 if dark else 0.12) * k
        effect = s.get("neon_effect", "sway")
        pad = "inset: -6%;" if effect in ("sway", "pulse") else ""
        a = pad + (
            f"background: {_neon_svg(s, dark, k)} center / cover no-repeat,"
            f" radial-gradient(50% 45% at 12% 85%, rgba({n1}, {amb:.3f}), transparent 70%),"
            f" radial-gradient(50% 45% at 90% 10%, rgba({n2}, {amb:.3f}), transparent 70%);"
        )
        speed = max(1, min(5, int(s.get("neon_speed", 3)))) - 1
        if effect == "flow":
            b = f"background: {_neon_svg(s, dark, k, flow_only=True)} center / cover no-repeat;"
            motion = "B{}"  # рух усередині SVG; вимикається разом із фоном
        elif effect in _NEON_TIME:
            sec = _NEON_TIME[effect][speed]
            kind = {"sway": "mlf-sway", "pulse": "mlf-npulse", "flicker": "mlf-flicker"}[effect]
            # мерехтіння різке саме по собі; решта — кроками (див. _stepped)
            ease = "linear" if effect == "flicker" else _stepped(sec if effect == "sway" else sec / 2)
            extra = " alternate" if effect == "sway" else ""
            motion = f"A{{animation: {kind} {sec}s {ease} infinite{extra}; will-change: transform, opacity;}}"
    elif style == "dots":
        al = (0.26 if dark else 0.26) * k + 0.04
        mask = "radial-gradient(ellipse 90% 80% at 50% 25%, #000 30%, transparent 100%)"
        a = _layer(
            [f"radial-gradient(rgba({ink}, {al:.3f}) 1px, transparent 1.6px)"],
            [f"{px(22)} {px(22)}"],
            f"-webkit-mask-image: {mask}; mask-image: {mask};",
        )
        b = _layer([f"radial-gradient(50% 38% at 50% -4%, rgba({acc}, {0.14 * k:.3f}), transparent 70%)"])
    elif style == "grid":
        al = (0.085 if dark else 0.075) * k + 0.025
        mask = "radial-gradient(ellipse 85% 75% at 50% 20%, #000 25%, transparent 100%)"
        a = _layer(
            [f"linear-gradient(rgba({ink}, {al:.3f}) 1px, transparent 1px)",
             f"linear-gradient(90deg, rgba({ink}, {al:.3f}) 1px, transparent 1px)"],
            [f"{px(44)} {px(44)}", f"{px(44)} {px(44)}"],
            f"-webkit-mask-image: {mask}; mask-image: {mask};",
        )
        b = _layer([f"radial-gradient(45% 40% at 0% 0%, rgba({acc}, {0.13 * k:.3f}), transparent 70%)"])
    elif style == "waves":
        al = (0.17 if dark else 0.16) * k + 0.04
        a = "inset: -4%;" + f"background: {_waves(ink, acc, al)} center / cover no-repeat;"
        b = _layer([f"radial-gradient(50% 45% at 100% 100%, rgba({acc}, {0.12 * k:.3f}), transparent 70%)"])
        motion = f"A{{animation: mlf-float 40s {_stepped(40)} infinite alternate; will-change: transform;}}"
    elif style == "paper":
        warm = "60, 45, 25" if not dark else "255, 245, 225"
        a = f"background: {_noise(warm, (0.22 if dark else 0.30) * k + 0.04)}; background-size: {px(220)} {px(220)};"
        b = _layer([f"radial-gradient(ellipse at 50% 35%, transparent 45%, rgba({warm}, {0.07 * k + 0.02:.3f}) 100%)"])
    elif style == "stars":
        col = "255, 255, 255" if dark else "70, 76, 100"
        f = 1.0 if dark else 0.55
        i1, s1 = _stars(11, 9, 190, 0.6, 1.0, [round(x * f * (0.5 + k / 2), 2) for x in (0.45, 0.65, 0.85)], col, scale)
        i2, s2 = _stars(23, 7, 290, 0.7, 1.2, [round(x * f * (0.5 + k / 2), 2) for x in (0.5, 0.8)], col, scale)
        i3, s3 = _stars(37, 4, 470, 1.1, 1.6, [round(x * f * (0.5 + k / 2), 2) for x in (0.8, 1.0)], col, scale)
        neb = [
            f"radial-gradient(45% 40% at 82% 12%, rgba({acc}, {0.16 * k:.3f}), transparent 70%)",
            f"radial-gradient(50% 45% at 10% 95%, rgba({c2}, {0.10 * k:.3f}), transparent 70%)",
        ]
        a = _layer(i1 + i2 + i3 + neb, s1 + s2 + s3 + ["100% 100%"] * 2)
        i4, s4 = _stars(53, 6, 330, 1.0, 1.5, [round(f * (0.6 + k * 0.4), 2)], col, scale)
        b = _layer(i4, s4)
        motion = f"B{{animation: mlf-twinkle 6s {_stepped(3)} infinite;}}"
    elif style == "photo" and photo_uri:
        blur = s.get("bg_blur", 0) if scale >= 1 else min(s.get("bg_blur", 0), 4)
        dim = s.get("bg_dim", 35) / 100
        pad = f"inset: -{blur * 2}px;" if blur else ""
        filt = f"filter: blur({blur}px);" if blur else ""
        a = f"{pad}background: url('{photo_uri}') center / cover no-repeat;{filt}"
        bg_rgb = rgb_str(t["bg"])
        b = f"background: rgba({bg_rgb}, {dim:.2f});"
    elif style == "photo":  # фото ще не завантажено: показуємо сяйво
        return bg_layers("glow", s, t, scale)
    return base, a, b, motion


def _moving(s):
    return bool(s.get("bg_motion", True)) and not s.get("lite_mode", False)


def _bg_css(s, t, photo_uri):
    style = s.get("bg_style", "plain")
    base, a, b, motion = bg_layers(style, s, t, 1.0, photo_uri)
    if style == "neon" and s.get("neon_effect") == "flow" and not _moving(s):
        b = ""  # біжучий вогник анімований усередині SVG: без руху просто не малюємо його
    css = (
        f".stApp {{ background: {base} !important; }}"
        ".stApp::before, .stApp::after { content: ''; position: fixed; inset: 0; z-index: -1; pointer-events: none; }"
        f".stApp::before {{ {a} }}"
        f".stApp::after {{ {b} }}"
    )
    if _moving(s) and motion:
        css += motion.replace("A{", ".stApp::before{").replace("B{", ".stApp::after{")
    return css


KEYFRAMES = """
@keyframes mlf-drift { 0% { transform: translate3d(0, 0, 0) rotate(0deg) scale(1); }
  50% { transform: translate3d(4%, -3%, 0) rotate(7deg) scale(1.06); }
  100% { transform: translate3d(-3%, 4%, 0) rotate(-5deg) scale(1.03); } }
@keyframes mlf-drift2 { 0% { transform: translate3d(0, 0, 0) scale(1); }
  100% { transform: translate3d(-5%, -4%, 0) scale(1.12); } }
@keyframes mlf-float { 0% { transform: translate3d(0, 0, 0); } 100% { transform: translate3d(-1.5%, -2.5%, 0); } }
@keyframes mlf-breathe { 0%, 100% { opacity: .85; } 50% { opacity: 1; } }
@keyframes mlf-twinkle { 0%, 100% { opacity: .35; } 50% { opacity: 1; } }
@keyframes mlf-eq { 0%, 100% { transform: scaleY(1); } 50% { transform: scaleY(.4); } }
@keyframes mlf-sway { 0% { transform: translate3d(-2%, 1.5%, 0) rotate(-1.5deg); } 100% { transform: translate3d(2%, -1.5%, 0) rotate(1.5deg); } }
@keyframes mlf-npulse { 0%, 100% { opacity: .7; transform: scale(1); } 50% { opacity: 1; transform: scale(1.015); } }
@keyframes mlf-flicker { 0%, 7%, 9.5%, 12%, 45%, 48%, 79%, 82%, 100% { opacity: 1; } 8% { opacity: .35; } 11% { opacity: .65; }
  46.5% { opacity: .45; } 80.5% { opacity: .25; } }
@media (prefers-reduced-motion: reduce) { .stApp::before, .stApp::after, .mark i { animation: none !important; } }
"""

# Анімації інтерфейсу (лише transform і opacity: їх малює відеокарта, процесор не навантажується).
# Окремі елементи НЕ «випливають» при появі: Streamlit перемальовує їх у довільному порядку,
# і це виглядало хаотично. Натомість уся сторінка з'являється разом (див. page_css).
MOTION_CSS = """
@keyframes mlf-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@keyframes mlf-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes mlf-pop { 0% { opacity: 0; transform: scale(.5); } 70% { transform: scale(1.1); } 100% { opacity: 1; transform: scale(1); } }
@keyframes mlf-ping { 0% { transform: scale(1); opacity: .6; } 80%, 100% { transform: scale(2.8); opacity: 0; } }
@keyframes mlf-halo { 0% { box-shadow: 0 0 0 0 rgba(var(--accent-rgb), .45); } 70%, 100% { box-shadow: 0 0 0 8px rgba(var(--accent-rgb), 0); } }
@keyframes mlf-bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-5px); } }
@keyframes mlf-shine { from { transform: translateX(-130%) skewX(-18deg); } to { transform: translateX(330%) skewX(-18deg); } }
@keyframes mlf-soft { 0%, 100% { opacity: 1; } 50% { opacity: .62; } }
@keyframes mlf-grow { from { transform: scaleY(0); } to { transform: scaleY(1); } }
@keyframes mlf-slide { from { opacity: 0; transform: translateX(-10px); } to { opacity: 1; transform: none; } }
[data-testid="stExpanderDetails"] { animation: mlf-in .35s ease backwards; }
[data-testid="stSidebar"] [data-testid="stRadio"] label p { transition: transform .2s ease, color .2s; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover p { transform: translateX(3px); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked)::before { animation: mlf-grow .35s cubic-bezier(.2, .7, .2, 1) backwards; }
.mark i { animation: mlf-eq 1.6s ease-in-out 3; } .mark i:nth-child(2) { animation-delay: -.4s; }
.mark i:nth-child(3) { animation-delay: -.8s; } .mark i:nth-child(4) { animation-delay: -1.2s; }
.brand:hover .mark { transform: rotate(-6deg) scale(1.06); } .mark { transition: transform .3s cubic-bezier(.2, .7, .2, 1.4); }
.ph-eyebrow::before { animation: mlf-halo 2.4s ease-out 2; }
.dot::after { animation: mlf-ping 2s cubic-bezier(0, 0, .2, 1) 3; }
.empty-g { animation: mlf-bob 3.2s ease-in-out 2; }
.chip.bad { animation: mlf-soft 2.2s ease-in-out infinite; }
.mini, .sb-card, .pal, .bgp { transition: transform .25s cubic-bezier(.2, .7, .2, 1), box-shadow .25s, border-color .2s, background .2s; }
.mini:hover, .sb-card:hover { transform: translateY(-3px); box-shadow: var(--sh-sm); }
.pal:hover, .bgp:hover { transform: translateY(-2px); }
.sb-row { transition: background .2s, padding .2s; border-radius: 8px; }
.bar-col i { animation: mlf-grow .7s cubic-bezier(.2, .7, .2, 1) backwards; }
.bar-col:nth-child(2) i { animation-delay: .03s; } .bar-col:nth-child(3) i { animation-delay: .06s; }
.bar-col:nth-child(4) i { animation-delay: .09s; } .bar-col:nth-child(5) i { animation-delay: .12s; }
.bar-col:nth-child(6) i { animation-delay: .15s; } .bar-col:nth-child(7) i { animation-delay: .18s; }
.bar-col:nth-child(8) i { animation-delay: .21s; } .bar-col:nth-child(9) i { animation-delay: .24s; }
.bar-col:nth-child(10) i { animation-delay: .27s; } .bar-col:nth-child(11) i { animation-delay: .3s; }
.bar-col:nth-child(12) i { animation-delay: .33s; } .bar-col:nth-child(13) i { animation-delay: .36s; }
.bar-col:nth-child(n+14) i { animation-delay: .39s; }
.sb-row:hover { background: var(--fill); padding-left: 10px; padding-right: 10px; }
.post-num { transition: transform .25s cubic-bezier(.2, .7, .2, 1.4), background .2s, color .2s; }
[data-testid="stVerticalBlockBorderWrapper"]:hover .post-num { transform: scale(1.06); background: var(--accent-soft); color: var(--accent-ink); }
.stApp [data-testid="stVerticalBlockBorderWrapper"] { transition: border-color .25s; }
.stApp [data-testid="stVerticalBlockBorderWrapper"]:hover { border-color: var(--line2) !important; }
.stApp button[kind="secondary"]:hover, .stApp button[kind="secondaryFormSubmit"]:hover { transform: translateY(-1px); box-shadow: var(--sh-sm); }
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] { position: relative; overflow: hidden; }
.stApp button[kind="primary"]::after, .stApp button[kind="primaryFormSubmit"]::after {
    content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 35%; pointer-events: none;
    background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .38), transparent); transform: translateX(-130%) skewX(-18deg);
}
.stApp button[kind="primary"]:hover::after, .stApp button[kind="primaryFormSubmit"]:hover::after { animation: mlf-shine .9s ease; }
.stApp button[kind="primary"]:hover, .stApp button[kind="primaryFormSubmit"]:hover { transform: translateY(-1px); box-shadow: 0 6px 18px -6px rgba(var(--accent-rgb), .6); }
.stApp [data-testid="stFileUploaderDropzone"]:hover { transform: scale(1.005); }
.stApp [data-testid="stFileUploaderDropzone"] { transition: border-color .15s, background .15s, transform .2s; }
.stApp [data-testid="stFileUploaderFile"] { animation: mlf-in .35s ease backwards; }
.stApp [data-testid="stAlert"] { animation: mlf-in .4s cubic-bezier(.2, .7, .2, 1) backwards; }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; } }
"""


# =====================================================================
#  Своє фото для фону
# =====================================================================
_URI_CACHE = {}


def _mime(data):
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


def has_photo():
    return PHOTO_FILE.exists() and PHOTO_THUMB.exists()


def photo_uri(thumb=False):
    """data:-посилання на фото (кешується, доки файл не змінено)."""
    path = PHOTO_THUMB if thumb else PHOTO_FILE
    try:
        st_ = path.stat()
    except OSError:
        return None
    key = (str(path), st_.st_mtime_ns, st_.st_size)
    if key not in _URI_CACHE:
        data = path.read_bytes()
        mime = _mime(data)
        if not mime:
            return None
        if len(_URI_CACHE) > 4:
            _URI_CACHE.clear()
        _URI_CACHE[key] = f"data:{mime};base64," + base64.b64encode(data).decode("ascii")
    return _URI_CACHE[key]


def save_photo(data):
    """Зберігає зображення для фону: зменшене до 1920 px і мініатюра для превʼю.
    Повертає (успіх, повідомлення)."""
    if not data:
        return False, "Файл порожній."
    try:
        from PIL import Image, ImageOps
    except ImportError:
        Image = None
    if Image is not None:
        try:
            im = Image.open(io.BytesIO(data))
            im = ImageOps.exif_transpose(im).convert("RGB")
        except Exception:
            return False, "Не вдалося відкрити зображення. Підійде JPG, PNG або WEBP."
        out = []
        for size, quality in ((1920, 82), (480, 78)):
            copy = im.copy()
            copy.thumbnail((size, size))
            buf = io.BytesIO()
            copy.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
            out.append(buf.getvalue())
        full, small = out
    else:  # без Pillow: беремо файл як є, якщо це звичайна картинка розумного розміру
        if not _mime(data):
            return False, "Підійде JPG, PNG, WEBP або GIF."
        if len(data) > 4 * 1024 * 1024:
            return False, "Зображення завелике (більше 4 МБ). Зменш його або встанови Pillow."
        full = small = data
    try:
        atomic_write_bytes(PHOTO_FILE, full)
        atomic_write_bytes(PHOTO_THUMB, small)
    except OSError as e:
        return False, f"Не вдалося зберегти: {e}"
    _URI_CACHE.clear()
    return True, ""


def remove_photo():
    for path in (PHOTO_FILE, PHOTO_THUMB):
        try:
            path.unlink()
        except OSError:
            pass
    _URI_CACHE.clear()


# =====================================================================
#  Синхронізація з config.toml (дрібні елементи Streamlit)
# =====================================================================
def streamlit_config(s):
    s = dict(s, accent=effective_accent(s))
    t = tokens(s)
    if s.get("ui_style", "space") == "space":  # календар, галочки, таблиці й вікна — теж кольорів «Космосу»
        import space_style

        sp = space_style.tokens(s)
        t = dict(t, bg=sp["bg"], secondary=sp["card2"], text=sp["text"])
        if not s.get("tg_own_accent"):
            s["accent"] = sp["accent"]
    return (
        "[server]\n"
        "maxUploadSize = 2000\n"
        # 71: з інших пристроїв панель відкривається лише якщо ввімкнено «з телефону» і є PIN
        + ("" if s.get("lan_access") and s.get("pin_hash") else 'address = "localhost"\n') + "\n"
        "[theme]\n"
        f'base = "{t["scheme"]}"\n'
        f'primaryColor = "{s["accent"]}"\n'
        f'backgroundColor = "{t["bg"]}"\n'
        f'secondaryBackgroundColor = "{t["secondary"]}"\n'
        f'textColor = "{t["text"]}"\n'
        'font = "sans serif"\n'
    )


_CFG_WRITTEN = {"text": None}


_WIN_MODE = {"t": 0.0, "v": None}


def windows_mode():
    """65. "light"/"dark" — як зараз у Windows (Параметри → Персоналізація → Кольори), або None."""
    import sys
    import time

    if sys.platform != "win32":
        return None
    if time.time() - _WIN_MODE["t"] < 30:
        return _WIN_MODE["v"]
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            light = winreg.QueryValueEx(k, "AppsUseLightTheme")[0]
        v = "light" if int(light) else "dark"
    except Exception:
        v = None
    _WIN_MODE.update(t=time.time(), v=v)
    return v


def sync_streamlit_theme(s):
    """Записує .streamlit/config.toml, щоб календар, таблиці, повзунки й
    галочки теж були світлими/темними й акцентного кольору. Якщо нічого не
    змінилось від минулого виклику, диск не чіпається взагалі."""
    try:
        cfg = BASE / ".streamlit" / "config.toml"
        text = streamlit_config(s)
        if _CFG_WRITTEN["text"] == text and cfg.exists():
            return False
        _CFG_WRITTEN["text"] = text
        try:
            if cfg.read_text(encoding="utf-8") == text:
                return False
        except OSError:
            pass
        cfg.parent.mkdir(exist_ok=True)
        atomic_write_text(cfg, text, encoding="utf-8")
        return True
    except Exception:
        return False


# =====================================================================
#  Основний CSS
# =====================================================================
STATIC_CSS = """
/* ---------- основа ---------- */
html, body { background: var(--bg); }
.stApp { color: var(--text); isolation: isolate; color-scheme: var(--scheme); -webkit-font-smoothing: antialiased; }
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp [data-baseweb],
.stApp [data-testid="stMarkdownContainer"], [data-baseweb="popover"], [data-testid="stToast"] { font-family: var(--font-body); }
[data-testid="stAppViewContainer"], [data-testid="stMain"], section.main, .main, [data-testid="stBottom"] > div { background: transparent !important; }
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stDecoration"], footer, [data-testid="stStatusWidget"], [data-testid="stAppDeployButton"],
[data-testid="stHeaderActionElements"], [data-testid="stHeadingActionElements"], a.anchor-link { display: none !important; }
[data-testid="stToolbar"] { opacity: .4; transition: opacity .2s; }
[data-testid="stToolbar"]:hover { opacity: 1; }
.stApp h1, .stApp h2, .stApp h3, .stApp h4 { font-family: var(--font-head) !important; color: var(--text) !important; font-weight: 600 !important; letter-spacing: -.02em; }
.stApp h3 { font-size: 1.04rem !important; padding: .5rem 0 .25rem !important; }
.stApp p, .stApp li { color: inherit; }
.stApp strong, .stApp b { font-weight: 600; }
.stApp a { color: var(--accent-ink); text-decoration-color: rgba(var(--accent-rgb), .35); text-underline-offset: 3px; }
.stApp hr { border: 0; border-top: 1px solid var(--line) !important; margin: 1.2rem 0; }
::selection { background: rgba(var(--accent-rgb), .22); }
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-thumb { background: rgba(var(--ink), .16); border-radius: 10px; border: 3px solid transparent; background-clip: padding-box; }
::-webkit-scrollbar-thumb:hover { background: rgba(var(--ink), .28); border: 3px solid transparent; background-clip: padding-box; }
::-webkit-scrollbar-track { background: transparent; }
[data-testid="stCaptionContainer"], .stApp .stCaption { color: var(--muted) !important; font-size: .82rem; }
.stApp input::placeholder, .stApp textarea::placeholder { color: var(--faint) !important; }

/* ---------- аркуш із вмістом сторінки ---------- */
.main .block-container, [data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] {
    max-width: 1120px !important; margin: 2.6rem auto 3.5rem !important; padding: 2.3rem 2.6rem 2.8rem !important;
    background: var(--sheet); border: 1px solid var(--sheet-line); border-radius: var(--radius-lg);
    box-shadow: var(--sh-lg); -webkit-backdrop-filter: var(--blur-sheet); backdrop-filter: var(--blur-sheet);
}

/* ---------- бокова панель ---------- */
[data-testid="stSidebar"] {
    background: var(--side) !important; border-right: 1px solid var(--line) !important;
    -webkit-backdrop-filter: var(--blur-side); backdrop-filter: var(--blur-side);
}
[data-testid="stSidebar"] > div:first-child, [data-testid="stSidebarContent"] { background: transparent !important; }
[data-testid="stSidebarUserContent"] { padding: .4rem 1rem 1.6rem !important; }
[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebarCollapsedControl"] button, [data-testid="collapsedControl"] button {
    color: var(--muted) !important; border-radius: var(--radius-sm);
}
[data-testid="stSidebarCollapseButton"] button:hover, [data-testid="stSidebarCollapsedControl"] button:hover { background: var(--fill) !important; color: var(--text) !important; }
.brand { display: flex; align-items: center; gap: 11px; padding: .2rem 10px 1.3rem; }
.mark {
    width: 32px; height: 32px; border-radius: 10px; flex: none; background: var(--accent);
    display: flex; align-items: center; justify-content: center; gap: 2.5px;
    box-shadow: 0 6px 14px -6px rgba(var(--accent-rgb), .7), inset 0 1px 0 rgba(255, 255, 255, .18);
}
.mark i { display: block; width: 3px; border-radius: 2px; background: var(--on-accent); transform-origin: 50% 50%; }
.mark i:nth-child(1) { height: 9px; } .mark i:nth-child(2) { height: 16px; }
.mark i:nth-child(3) { height: 12px; } .mark i:nth-child(4) { height: 6px; }
.brand-name { font-family: var(--font-head); font-weight: 650; font-size: 1rem; letter-spacing: -.01em; color: var(--text); line-height: 1.2; }
.brand-sub { font-size: .74rem; color: var(--muted); }
.rail-title { font-size: .7rem; font-weight: 600; color: var(--faint); text-transform: uppercase; letter-spacing: .09em; margin: 1.6rem 10px .45rem; }
.rail-card { margin: 0 2px; padding: 2px 12px; background: var(--fill); border-radius: var(--radius-sm); }
.rail-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 7px 0; font-size: .82rem; border-bottom: 1px solid var(--line); }
.rail-row:last-child { border-bottom: 0; }
.rail-row b small { display: block; font-size: .74rem; font-weight: 400; color: var(--muted); margin-top: 1px; }
.st-key-evt_box { margin-top: 12px !important; }
.lbl-pad { height: 1.72rem; }
.wk-line { display: flex; flex-direction: column; gap: 1px; padding-top: 2px; line-height: 1.3; }
.wk-line b { font-size: .92rem; font-weight: 600; color: var(--text); }
.wk-line span { font-size: .78rem; color: var(--muted); }
.st-key-week_box, .st-key-lib_params { padding-top: 2px; }
.snd-warn, .snd-ok, .snd-sum { display: flex; align-items: center; gap: 6px; min-height: 2.4rem; padding: 6px 12px;
  border-radius: var(--radius-sm); font-size: .84rem; line-height: 1.35; }
.snd-warn { background: color-mix(in srgb, var(--warn) 14%, transparent); color: var(--text); }
.snd-warn b { color: var(--warn); font-weight: 600; }
.snd-ok { background: color-mix(in srgb, var(--good) 12%, transparent); color: var(--text); overflow: hidden; }
.snd-ok b { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.snd-sum { background: var(--fill); color: var(--text2, var(--text)); margin-bottom: 8px; display: block; }
.snd-sum b { color: var(--warn); }
.rail-row span { color: var(--muted); }
.rail-row b { font-weight: 500; color: var(--text); text-align: right; font-variant-numeric: tabular-nums; }
.rail-row b.good { color: var(--good); } .rail-row b.warn { color: var(--warn); } .rail-row b.bad { color: var(--bad); }
.rail-alert { margin: 10px 2px 0; padding: 9px 11px; border-radius: var(--radius-sm); background: var(--bad-soft); color: var(--bad); font-size: .8rem; line-height: 1.45; }
.rail-foot { color: var(--faint); font-size: .72rem; margin: .9rem 10px 0; }
[data-testid="stSidebar"] [data-testid="stCheckbox"], [data-testid="stSidebar"] [data-testid="stToggle"] { margin-top: .7rem; padding: 0 8px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { position: relative; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked)::before {
    content: ""; position: absolute; left: 5px; top: 26%; bottom: 26%; width: 3px; border-radius: 3px; background: var(--accent);
}
.dot { display: inline-block; position: relative; width: 7px; height: 7px; border-radius: 50%; background: currentColor; margin-right: 6px; vertical-align: 1px; }
.dot::after { content: ""; position: absolute; inset: 0; border-radius: 50%; background: currentColor; opacity: 0; }

/* ---------- перемикачі: сегменти у вмісті ---------- */
.stApp [data-testid="stRadio"] [role="radiogroup"] {
    gap: 2px; padding: 3px; width: fit-content; max-width: 100%; flex-wrap: wrap;
    background: var(--fill); border-radius: calc(var(--radius-sm) + 3px);
}
.stApp [data-testid="stRadio"] label {
    margin: 0 !important; padding: 5px 14px; border-radius: var(--radius-sm); cursor: pointer; box-sizing: border-box;
    border: 1px solid transparent; transition: background .15s, box-shadow .15s, border-color .15s;
}
/* ховаємо кружечок радіо: стара розмітка (baseweb) і нова (react-aria, Streamlit 1.5x) */
.stApp [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child,
.stApp [data-testid="stRadio"] label > div:first-child:not(:has([data-testid="stMarkdownContainer"])),
.stApp [data-testid="stRadio"] label div:has(+ :is([data-testid="stMarkdownContainer"], :has([data-testid="stMarkdownContainer"]))) { display: none !important; }
.stApp [data-testid="stRadio"] label [data-testid="stMarkdownContainer"] { margin: 0; }
.stApp [data-testid="stRadio"] label p { font-size: .87rem; color: var(--muted); margin: 0; font-weight: 500; }
.stApp [data-testid="stRadio"] label:hover p { color: var(--text); }
.stApp [data-testid="stRadio"] label:has(input:checked) { background: var(--card); border-color: var(--line); box-shadow: var(--sh-sm); }
.stApp [data-testid="stRadio"] label:has(input:checked) p { color: var(--text); }
/* список: меню в боковій панелі та розділи налаштувань */
/* меню й список розділів на всю ширину (у нових версіях віджет за замовчуванням «за вмістом») */
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
[data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [data-testid="stRadio"] > div,
[data-testid="stSidebar"] [role="radiogroup"] > *,
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"],
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] [data-testid="stRadio"],
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] [role="radiogroup"] > * { width: 100% !important; max-width: 100% !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"],
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] [role="radiogroup"],
.element-container:has(.list-anchor) + .element-container [role="radiogroup"] {
    flex-direction: column; flex-wrap: nowrap; gap: 2px; padding: 0; width: 100%; background: transparent;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label,
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] label,
.element-container:has(.list-anchor) + .element-container label { width: 100%; padding: 8px 12px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label p,
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] label p,
.element-container:has(.list-anchor) + .element-container label p { font-size: .92rem; color: var(--text2); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover,
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] label:hover,
.element-container:has(.list-anchor) + .element-container label:hover { background: var(--fill); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) { background: var(--card); border-color: var(--line); box-shadow: var(--sh-sm); }
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] label:has(input:checked),
.element-container:has(.list-anchor) + .element-container label:has(input:checked) { background: var(--fill2); border-color: transparent; box-shadow: none; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p,
[data-testid="stElementContainer"]:has(.list-anchor) + [data-testid="stElementContainer"] label:has(input:checked) p,
.element-container:has(.list-anchor) + .element-container label:has(input:checked) p { color: var(--text); font-weight: 600; }
[data-testid="stElementContainer"]:has(.list-anchor), .element-container:has(.list-anchor),
[data-testid="stElementContainer"]:has(.css-only), .element-container:has(.css-only) { display: none; }

/* ---------- заголовок сторінки, кроки ---------- */
.ph { margin: 0 0 1.8rem; }
.ph-eyebrow { display: flex; align-items: center; gap: 8px; font-size: .76rem; font-weight: 500; color: var(--muted); margin-bottom: .45rem; font-variant-numeric: tabular-nums; }
.ph-eyebrow::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 0 3px rgba(var(--accent-rgb), .15); }
.ph-title { font-family: var(--font-head); font-size: 2.05rem; font-weight: 650; line-height: 1.12; letter-spacing: -.03em; color: var(--text); }
.ph-sub { color: var(--muted); font-size: .95rem; margin-top: .45rem; max-width: 62ch; line-height: 1.55; }
.sec-label { color: var(--faint); font-size: .7rem; font-weight: 600; text-transform: uppercase; letter-spacing: .09em; margin: .3rem 0 .6rem; }
.step { display: flex; gap: 12px; align-items: center; margin: 1.7rem 0 .8rem; }
.step-n {
    flex: none; width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-size: .78rem; font-weight: 600; font-variant-numeric: tabular-nums; color: var(--accent-ink);
    background: var(--accent-soft);
}
.step-t { font-family: var(--font-head); font-weight: 600; font-size: 1rem; letter-spacing: -.01em; color: var(--text); }
.step-s { color: var(--muted); font-size: .84rem; margin-top: 1px; }
.card-h { margin-bottom: .2rem; }
.card-t { font-family: var(--font-head); font-weight: 600; font-size: .98rem; letter-spacing: -.01em; color: var(--text); }
.card-s { color: var(--muted); font-size: .82rem; margin-top: 2px; line-height: 1.5; }

/* ---------- чипи ---------- */
.chips { display: flex; gap: 6px; flex-wrap: wrap; }
.chip {
    display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 9px; border-radius: 999px;
    font-size: .74rem; font-weight: 500; white-space: nowrap; background: var(--fill); color: var(--text2);
}
.chip b { font-weight: 600; color: var(--text); }
.chip.accent { background: var(--accent-soft); color: var(--accent-ink); }
.chip.good { background: var(--good-soft); color: var(--good); }
.chip.warn { background: var(--warn-soft); color: var(--warn); }
.chip.bad { background: var(--bad-soft); color: var(--bad); }

/* ---------- підсумки, порожні стани ---------- */
.minis { display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: 10px; margin: 0 0 1.3rem; }
.mini { background: var(--fill); border-radius: var(--radius); padding: 12px 16px 13px; }
.mini-l { display: flex; align-items: center; gap: 6px; font-size: .78rem; color: var(--muted); }
.mini-v { font-family: var(--font-head); font-size: 1.5rem; font-weight: 600; letter-spacing: -.02em; color: var(--text); margin-top: 3px; font-variant-numeric: tabular-nums; line-height: 1.15; }
.mini.good .mini-l::before, .mini.warn .mini-l::before, .mini.bad .mini-l::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--good); }
.mini.warn .mini-l::before { background: var(--warn); } .mini.bad .mini-l::before { background: var(--bad); }
.mini.warn { background: var(--warn-soft); } .mini.warn .mini-v { color: var(--warn); }
.mini.bad { background: var(--bad-soft); } .mini.bad .mini-v { color: var(--bad); }
.empty { text-align: center; padding: 44px 24px 46px; border: 1px dashed var(--line2); border-radius: var(--radius); margin: .4rem 0; }
.empty-g {
    width: 46px; height: 46px; margin: 0 auto; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-size: 1.15rem; color: var(--accent-ink); background: var(--accent-soft);
}
.empty-t { font-family: var(--font-head); font-weight: 600; font-size: 1.02rem; margin-top: 14px; color: var(--text); }
.empty-s { color: var(--muted); font-size: .88rem; margin-top: 4px; }

/* ---------- картка поста ---------- */
.post-head { display: flex; gap: 14px; align-items: flex-start; }
.post-num {
    flex: none; min-width: 44px; height: 44px; padding: 0 6px; box-sizing: border-box; border-radius: var(--radius-sm);
    display: flex; align-items: center; justify-content: center; background: var(--fill);
    font-weight: 600; font-size: .9rem; font-variant-numeric: tabular-nums; color: var(--text2); letter-spacing: .02em;
}
.post-body { min-width: 0; }
.post-title { font-weight: 600; font-size: 1rem; line-height: 1.3; color: var(--text); letter-spacing: -.005em; }
.post-files { color: var(--muted); font-size: .8rem; margin-top: 2px; overflow-wrap: anywhere; }
.post-pills { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }

/* ---------- картки, випадаючі блоки, форми ---------- */
.stApp [data-testid="stVerticalBlockBorderWrapper"] { border-color: var(--line) !important; border-radius: var(--radius) !important; }
.stApp [data-testid="stExpander"] { border: 0 !important; background: transparent !important; }
.stApp [data-testid="stExpander"] details { border: 1px solid var(--line) !important; border-radius: var(--radius) !important; background: transparent !important; }
.stApp [data-testid="stExpander"] summary { padding: .75rem 1rem; border-radius: var(--radius); }
.stApp [data-testid="stExpander"] summary:hover { background: var(--fill); }
.stApp [data-testid="stExpander"] details[open] > summary { border-radius: var(--radius) var(--radius) 0 0; }
.stApp [data-testid="stExpander"] summary p { font-weight: 500; font-size: .93rem; }
.stApp [data-testid="stForm"] { border: 1px solid var(--line) !important; border-radius: var(--radius) !important; }
.stApp [data-testid="stAlert"] > div, .stApp [data-testid="stAlertContainer"] { border-radius: var(--radius-sm) !important; }
.stApp [data-testid="stAlert"] p { font-size: .9rem; }

/* ---------- завантаження файлів ---------- */
.stApp [data-testid="stFileUploaderDropzone"] {
    background: var(--fill) !important; border: 1px dashed var(--line3) !important; border-radius: var(--radius) !important;
    padding: 1.1rem 1.2rem !important; transition: border-color .15s, background .15s;
}
.stApp [data-testid="stFileUploaderDropzone"]:hover { border-color: var(--accent) !important; background: var(--accent-soft) !important; }
.stApp [data-testid="stFileUploaderDropzoneInstructions"] span, .stApp [data-testid="stFileUploaderDropzone"] small { color: var(--muted) !important; }
.stApp [data-testid="stFileUploaderFile"] { background: var(--fill); border-radius: var(--radius-sm); padding: 5px 10px; margin-top: 6px; }

/* ---------- кнопки ---------- */
.stApp button[kind="secondary"], .stApp button[kind="secondaryFormSubmit"],
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] {
    min-height: var(--btn-h); padding: 0 16px; border-radius: var(--radius-sm); font-weight: 500;
    transition: background .15s, border-color .15s, box-shadow .15s, transform .1s;
}
.stApp button[kind="secondary"], .stApp button[kind="secondaryFormSubmit"] {
    background: var(--card) !important; color: var(--text) !important; border: 1px solid var(--line2) !important; box-shadow: var(--sh-xs);
}
.stApp button[kind="secondary"]:hover, .stApp button[kind="secondaryFormSubmit"]:hover { border-color: var(--line3) !important; background: var(--fill-solid) !important; }
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] {
    background: var(--accent) !important; color: var(--on-accent) !important; border: 1px solid var(--accent) !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .12), inset 0 1px 0 rgba(255, 255, 255, .16);
}
.stApp button[kind="primary"]:hover, .stApp button[kind="primaryFormSubmit"]:hover { background: var(--accent-hover) !important; border-color: var(--accent-hover) !important; }
.stApp button[kind="primary"] *, .stApp button[kind="primaryFormSubmit"] * { color: var(--on-accent) !important; }
.stApp button[kind="secondary"] p, .stApp button[kind="primary"] p, .stApp button[kind="secondaryFormSubmit"] p, .stApp button[kind="primaryFormSubmit"] p { font-size: .88rem; font-weight: 500; }
.stApp button:is([kind="secondary"], [kind="primary"], [kind="secondaryFormSubmit"], [kind="primaryFormSubmit"]):active { transform: translateY(1px); }
.stApp button:is([kind="secondary"], [kind="primary"], [kind="secondaryFormSubmit"], [kind="primaryFormSubmit"]):focus-visible { outline: 2px solid rgba(var(--accent-rgb), .45) !important; outline-offset: 2px; }
.stApp button:is([kind="secondary"], [kind="primary"], [kind="secondaryFormSubmit"], [kind="primaryFormSubmit"]):disabled { opacity: .45; box-shadow: none; }
.stProgress > div > div > div > div { background: var(--accent) !important; }

/* ---------- поля вводу ---------- */
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div:first-child {
    background: var(--field) !important; border: 1px solid var(--line2) !important; border-radius: var(--radius-sm) !important;
    box-shadow: var(--sh-xs); transition: border-color .15s, box-shadow .15s;
}
.stApp [data-baseweb="base-input"], .stApp [data-baseweb="input"] input, .stApp [data-baseweb="textarea"] textarea { background: transparent !important; }
.stApp [data-baseweb="input"]:hover, .stApp [data-baseweb="textarea"]:hover, .stApp [data-baseweb="select"] > div:first-child:hover { border-color: var(--line3) !important; }
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="textarea"]:focus-within, .stApp [data-baseweb="select"] > div:first-child:focus-within {
    border-color: var(--accent) !important; box-shadow: 0 0 0 3px rgba(var(--accent-rgb), .16) !important;
}
.stApp input, .stApp textarea { color: var(--text) !important; caret-color: var(--accent); }
.stApp [data-testid="stNumberInputContainer"] {
    background: var(--field) !important; border: 1px solid var(--line2) !important; border-radius: var(--radius-sm) !important; box-shadow: var(--sh-xs);
}
.stApp [data-testid="stNumberInputContainer"]:focus-within { border-color: var(--accent) !important; box-shadow: 0 0 0 3px rgba(var(--accent-rgb), .16) !important; }
.stApp [data-testid="stNumberInputContainer"] [data-baseweb="input"] { border: 0 !important; box-shadow: none !important; border-radius: 0 !important; background: transparent !important; }
.stApp [data-testid="stNumberInputStepDown"], .stApp [data-testid="stNumberInputStepUp"] { background: transparent !important; color: var(--muted) !important; }
.stApp [data-testid="stNumberInputStepDown"]:hover, .stApp [data-testid="stNumberInputStepUp"]:hover { background: var(--fill) !important; color: var(--text) !important; }
.stApp [data-testid="stWidgetLabel"] p, .stApp label[data-testid="stWidgetLabel"] { color: var(--text2); font-size: .84rem; font-weight: 500; }
.stApp [data-testid="stCheckbox"] label p, .stApp [data-testid="stToggle"] label p { color: var(--text); font-size: .9rem; }
.stApp [data-testid="stSlider"] [role="slider"] { background-color: var(--accent) !important; box-shadow: 0 0 0 4px rgba(var(--accent-rgb), .16) !important; }
.stApp [data-testid="stSliderThumbValue"] { color: var(--accent-ink) !important; font-weight: 600; }
[data-baseweb="tag"] { background: var(--accent-soft) !important; border: 0 !important; border-radius: 7px !important; }
[data-baseweb="tag"] span, [data-baseweb="tag"] svg { color: var(--accent-ink) !important; fill: var(--accent-ink) !important; }
[data-baseweb="popover"] > div { background: var(--card) !important; border: 1px solid var(--line2) !important; border-radius: var(--radius-sm) !important; box-shadow: var(--sh-lg) !important; overflow: hidden; }
[data-baseweb="popover"] [data-baseweb="menu"], [data-baseweb="popover"] ul, [data-baseweb="calendar"] { background: var(--card) !important; }
[data-baseweb="menu"] li, [role="option"] { color: var(--text) !important; }
[data-baseweb="menu"] li:hover, [role="option"]:hover, [role="option"][aria-selected="true"] { background: var(--fill2) !important; }
[data-testid="stTooltipContent"] { background: var(--text) !important; color: var(--bg) !important; border-radius: 8px !important; font-size: .8rem; }
[data-testid="stTooltipContent"] * { color: var(--bg) !important; }
[data-testid="stToast"] { background: var(--card) !important; border: 1px solid var(--line2); border-radius: var(--radius-sm) !important; box-shadow: var(--sh-lg) !important; color: var(--text) !important; }
.stApp [data-baseweb="tab-list"] { gap: 4px; }
.stApp [data-baseweb="tab"] { color: var(--muted); }
.stApp [data-baseweb="tab"][aria-selected="true"] { color: var(--text); }
.stApp [data-baseweb="tab-highlight"] { background: var(--text) !important; }
.stApp [data-baseweb="tab-border"] { background: var(--line) !important; }

/* ---------- таблиці, код, медіа ---------- */
.stApp [data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: var(--radius-sm); overflow: hidden; }
.stApp [data-testid="stTable"] table { border-collapse: separate; border-spacing: 0; width: 100%; border: 1px solid var(--line); border-radius: var(--radius-sm); overflow: hidden; }
.stApp [data-testid="stTable"] th { background: var(--fill); color: var(--muted); font-weight: 500; font-size: .78rem; border-color: var(--line) !important; }
.stApp [data-testid="stTable"] td { border-color: var(--line) !important; font-size: .9rem; color: var(--text); }
.stApp [data-testid="stCode"] pre, .stApp pre { background: var(--fill) !important; border-radius: var(--radius-sm) !important; }
.stApp :not(pre) > code { color: var(--text2); background: var(--fill); padding: 1px 6px; border-radius: 6px; font-size: .86em; }
.stApp video { border-radius: var(--radius-sm); background: #000; max-width: 100%; }
.stApp [data-testid="stImage"] img, .stApp [data-testid="stImage"] { border-radius: var(--radius-sm); }
/* вбудовані сторінки (годинник очікування): кути обрізаються самим iframe */
.stApp iframe { border-radius: var(--radius); display: block; }
.stApp audio { width: 100%; height: 40px; border-radius: 999px; }

/* ---------- екран очікування: плитки і списки ---------- */
.sb-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin: .8rem 0 1.6rem; }
.sb-card { position: relative; background: var(--fill); border-radius: var(--radius); padding: 15px 18px 16px; }
.sb-card.hero { background: var(--accent); }
.sb-card.hero .sb-title, .sb-card.hero .sb-big, .sb-card.hero .sb-sub, .sb-card.hero .sb-sub b { color: var(--on-accent) !important; }
.sb-card.hero .sb-sub { opacity: .8; }
.sb-card.warn { background: var(--warn-soft); } .sb-card.bad { background: var(--bad-soft); }
.sb-title { display: flex; align-items: center; gap: 7px; font-size: .8rem; font-weight: 500; color: var(--muted); }
.sb-card.good .sb-title::before, .sb-card.warn .sb-title::before, .sb-card.bad .sb-title::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--good); }
.sb-card.warn .sb-title::before { background: var(--warn); } .sb-card.bad .sb-title::before { background: var(--bad); }
.sb-big { font-family: var(--font-head); font-size: 2.2rem; font-weight: 600; line-height: 1.1; margin: .35rem 0 .3rem; letter-spacing: -.03em; color: var(--text); font-variant-numeric: tabular-nums; }
.sb-big.sm { font-size: 1.3rem; letter-spacing: -.015em; }
.sb-card.warn .sb-big { color: var(--warn); } .sb-card.bad .sb-big { color: var(--bad); }
.sb-sub { color: var(--muted); font-size: .82rem; line-height: 1.65; }
.sb-sub b { color: var(--text2); font-weight: 600; }
.sb-row { display: flex; gap: 12px; align-items: center; padding: 10px 4px; border-bottom: 1px solid var(--line); }
.sb-row:last-child { border-bottom: 0; }
.sb-time { font-weight: 600; font-size: .86rem; white-space: nowrap; font-variant-numeric: tabular-nums; color: var(--text); }
.sb-text { flex: 1; color: var(--text2); font-size: .88rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sb-tag { font-size: .72rem; font-weight: 500; padding: 2px 9px; border-radius: 999px; white-space: nowrap; background: var(--fill); color: var(--muted); }
.sb-empty { color: var(--muted); padding: 10px 2px; font-size: .9rem; }
.bars-wrap { background: var(--fill); border-radius: var(--radius); padding: 14px 18px 12px; }
.bars-head { color: var(--muted); font-size: .82rem; margin-bottom: 10px; }
.bars-head b { color: var(--text); font-weight: 600; }
.bars { display: grid; grid-template-columns: repeat(auto-fit, minmax(22px, 1fr)); gap: 8px; align-items: end; height: 190px; }
.bar-col { height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; min-width: 0; }
.bar-col b { font-size: .72rem; font-weight: 600; color: var(--text2); margin-bottom: 4px; font-variant-numeric: tabular-nums; min-height: 1em; }
.bar-col i { display: block; width: 100%; max-width: 34px; height: var(--h); border-radius: 6px 6px 3px 3px;
    background: rgba(var(--accent-rgb), .32); transform-origin: 50% 100%; transition: background .2s; }
.bar-col:hover i { background: rgba(var(--accent-rgb), .55); }
.bar-col.today i { background: var(--accent); }
.bar-col.zero i { background: var(--line2); }
.bar-col span { margin-top: 7px; font-size: .68rem; line-height: 1.25; color: var(--muted); text-align: center; white-space: nowrap; }
.bar-col.today span { color: var(--accent-ink); font-weight: 600; }

/* ---------- налаштування: фони, палітри, підпис ---------- */
.bgp {
    position: relative; height: 80px; border-radius: var(--radius-sm); overflow: hidden; isolation: isolate;
    border: 1px solid var(--line2); transition: box-shadow .15s, border-color .15s;
}
.bgp::before, .bgp::after { content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none; }
.bgp i { position: absolute; left: 22%; right: 22%; top: 30%; bottom: -12%; border-radius: 7px 7px 0 0; background: var(--sheet-solid); opacity: .92; box-shadow: var(--sh-sm); }
.bgp i::before { content: ""; position: absolute; left: 12%; top: 18%; width: 38%; height: 6px; border-radius: 3px; background: var(--fill2); }
.bgp i::after { content: ""; position: absolute; left: 12%; top: 42%; width: 22%; height: 6px; border-radius: 3px; background: var(--accent); opacity: .85; }
.bgp.on { border-color: var(--accent); box-shadow: 0 0 0 3px rgba(var(--accent-rgb), .18); }
.npre {
    height: 30px; border-radius: 999px; background: linear-gradient(90deg, var(--c1), var(--c2)); position: relative;
    box-shadow: 0 0 14px -2px var(--c1), 0 0 18px -4px var(--c2); border: 2px solid transparent;
}
.npre::after { content: ""; position: absolute; left: 14%; right: 14%; top: 50%; height: 2px; margin-top: -1px; border-radius: 2px; background: rgba(255, 255, 255, .85); }
.npre.on { border-color: var(--sheet-solid); outline: 2px solid var(--accent); }
[data-testid="stElementContainer"]:has(.npre), .element-container:has(.npre) { margin-bottom: -.55rem; }
.bgp-empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: var(--muted); font-size: .8rem; gap: 6px; background: var(--fill); }
.pal {
    position: relative; height: 56px; border-radius: var(--radius-sm); border: 1px solid var(--line2); background: var(--sheet-solid);
    display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box; overflow: hidden;
}
.pal b { width: 22px; height: 22px; border-radius: 50%; flex: none; }
.pal span { flex: 1; display: flex; flex-direction: column; gap: 5px; }
.pal span i { display: block; height: 5px; border-radius: 3px; background: var(--fill2); width: 70%; }
.pal span i + i { width: 45%; }
.pal em { flex: none; width: 30px; height: 16px; border-radius: 5px; }
.pal.on { border-color: var(--accent); box-shadow: 0 0 0 3px rgba(var(--accent-rgb), .18); }
[data-testid="stElementContainer"]:has(.bgp), .element-container:has(.bgp),
[data-testid="stElementContainer"]:has(.pal), .element-container:has(.pal) { margin-bottom: -.55rem; }
.sw { display: flex; gap: 5px; margin: -2px 0 10px 4px; }
.sw i { width: 22px; height: 8px; border-radius: 4px; display: inline-block; }
.tgp { display: flex; align-items: center; gap: 12px; padding: 10px 14px; max-width: 420px; border-radius: var(--radius-sm); background: var(--fill); }
.tgp-cover { position: relative; flex: none; width: 52px; height: 52px; border-radius: 10px; overflow: hidden; background: var(--fill2); display: flex; align-items: center; justify-content: center; }
.tgp-cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.tgp-cover b { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: #fff; font-size: 16px; background: rgba(0, 0, 0, .28); }
.tgp-body { flex: 1; min-width: 0; }
.tgp-t { font-weight: 600; font-size: .92rem; color: var(--text); }
.tgp-a { font-size: .82rem; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tgp-d { font-size: .78rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.tgp-cap { font-size: .74rem; color: var(--faint); margin: 6px 2px 0; }
/* ---------- поки сторінка оновлюється ----------
   Streamlit під час оновлення робить старий вміст напівпрозорим — звідси «блимання».
   Тут вміст лишається яскравим (лише при довгому оновленні ледь тьмяніє), а вгорі
   біжить тонка смужка: видно, що робота йде. */
.stApp [data-stale="true"], .stApp .stale-element { opacity: .78 !important; transition: opacity .5s ease .9s !important; }
@keyframes mlf-run { 0% { transform: translateX(-110%); } 100% { transform: translateX(260%); } }
[data-testid="stHeader"]::after {
    content: ""; position: fixed; top: 0; left: 0; width: 38%; height: 2px; pointer-events: none; z-index: 999990;
    background: linear-gradient(90deg, transparent, var(--accent), transparent); opacity: 0; transform: translateX(-110%);
    transition: opacity .25s ease;
}
body:has([data-stale="true"]) [data-testid="stHeader"]::after, body:has(.stale-element) [data-testid="stHeader"]::after {
    opacity: 1; transition-delay: .3s; animation: mlf-run 1.15s cubic-bezier(.4, 0, .2, 1) .3s infinite;
}
/* ---------- реклама: пост так, як у каналі ---------- */
.adp { max-width: 470px; border-radius: var(--radius); overflow: hidden; border: 1px solid var(--line); background: var(--sheet-solid); box-shadow: var(--sh-xs); }
.adp-top { display: flex; align-items: center; gap: 10px; padding: 9px 14px; border-bottom: 1px solid var(--line); }
.adp-av { width: 32px; height: 32px; border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center; font-size: .9rem; font-weight: 700; color: var(--on-accent); background: linear-gradient(135deg, var(--accent), rgba(var(--accent-rgb), .55)); }
.adp-name { font-weight: 600; font-size: .9rem; color: var(--text); line-height: 1.2; }
.adp-sub { font-size: .74rem; color: var(--muted); }
.adp-chat { padding: 14px 14px 16px; background: radial-gradient(120% 80% at 100% 0%, rgba(var(--accent-rgb), .10), transparent 60%), var(--fill); }
.adp-msg { position: relative; max-width: 100%; background: var(--sheet-solid); border-radius: 14px 14px 14px 4px; padding: 8px 12px 6px; box-shadow: var(--sh-xs); overflow: hidden; }
.adp-msg.has-img { padding: 0 0 6px; }
.adp-msg.has-img .adp-text, .adp-msg.has-img .adp-meta { padding-left: 12px; padding-right: 12px; }
.adp-img { display: block; width: 100%; max-height: 360px; object-fit: cover; margin-bottom: 6px; }
.adp-text { font-size: .93rem; line-height: 1.5; color: var(--text); overflow-wrap: anywhere; }
.adp-text a { color: var(--accent); text-decoration: none; font-weight: 500; }
.adp-text a:hover { text-decoration: underline; }
.adp-text code { font-size: .85em; padding: 1px 5px; border-radius: 5px; background: var(--accent-soft); color: var(--accent-ink); }
.adp-text blockquote.adp-q { margin: 4px 0; padding: 4px 10px; border-left: 3px solid var(--accent); border-radius: 4px 8px 8px 4px; background: var(--accent-soft); color: var(--text); }
.adp-sp { filter: blur(4.5px); background: var(--fill2); border-radius: 4px; transition: filter .2s; cursor: pointer; }
.adp-sp:hover { filter: none; background: transparent; }
.adp-empty { color: var(--faint); font-style: italic; }
.adp-wp { margin: 6px 0 2px; padding: 6px 10px; border-left: 3px solid var(--accent); border-radius: 4px 8px 8px 4px; background: var(--accent-soft); font-size: .8rem; display: flex; flex-direction: column; gap: 1px; }
.adp-wp b { color: var(--accent-ink); font-weight: 600; }
.adp-wp span { color: var(--muted); }
.adp-meta { text-align: right; font-size: .7rem; color: var(--faint); margin-top: 2px; font-variant-numeric: tabular-nums; }
.adp-btns { display: flex; flex-direction: column; gap: 5px; margin-top: 5px; }
.adp-btn { position: relative; display: block; text-align: center; padding: 8px 22px; border-radius: 10px; font-size: .86rem; font-weight: 500; text-decoration: none !important; color: var(--accent-ink) !important; background: rgba(var(--accent-rgb), .14); transition: background .2s; }
.adp-btn:hover { background: rgba(var(--accent-rgb), .24); }
.adp-btn i { position: absolute; top: 3px; right: 7px; font-style: normal; font-size: .7rem; opacity: .75; }
.adp-cap { font-size: .74rem; color: var(--faint); padding: 6px 14px 8px; }
.tgq-chat { display: flex; flex-direction: column; gap: 8px; }
.tgq-vid { height: 150px; display: flex; align-items: center; justify-content: center; font-size: 2rem; color: #fff; background: linear-gradient(135deg, rgba(var(--accent-rgb), .7), rgba(0, 0, 0, .55)); margin-bottom: 6px; }
.tgq-song { display: flex; align-items: center; gap: 10px; }
.tgq-art { width: 46px; height: 46px; border-radius: 50%; overflow: hidden; flex: none; display: flex; align-items: center; justify-content: center; background: var(--accent); color: var(--on-accent); font-size: 1.1rem; }
.tgq-art img { width: 100%; height: 100%; object-fit: cover; }
.tgq-info { display: flex; flex-direction: column; min-width: 0; line-height: 1.25; }
.tgq-info b { font-size: .9rem; font-weight: 600; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tgq-info span { font-size: .8rem; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tgq-info i { font-style: normal; font-size: .72rem; color: var(--faint); }
.tgq-sig { margin-top: 6px; }
.post-num.has-cover { padding: 0; width: 46px; min-width: 46px; height: 46px; overflow: hidden; position: relative; }
.post-num.has-cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.post-num.has-cover span { position: absolute; right: 2px; bottom: 2px; font-size: .62rem; line-height: 1; padding: 2px 4px; border-radius: 6px; background: rgba(0, 0, 0, .55); color: #fff; }
.todo { display: flex; flex-direction: column; gap: 6px; }
.todo div { display: flex; gap: 10px; align-items: baseline; font-size: .86rem; color: var(--text); padding: 6px 10px; border-radius: var(--radius-sm); background: var(--fill); }
.todo div.warn { background: rgba(234, 179, 8, .10); }
.todo div.bad { background: rgba(239, 68, 68, .10); }
.todo b { flex: none; width: 1.3em; text-align: center; }
.mark.logo { background: none !important; padding: 0 !important; overflow: hidden; } .mark.logo img { width: 100%; height: 100%; object-fit: cover; border-radius: inherit; display: block; }
.tour-h { font-weight: 650; font-size: .95rem; color: var(--text); margin-bottom: 6px; }
.tour-s { display: flex; gap: 10px; align-items: baseline; padding: 3px 0; font-size: .86rem; color: var(--text2); }
.tour-s b { flex: none; width: 1.6em; height: 1.6em; display: inline-grid; place-items: center; border-radius: 50%; background: var(--accent-soft); color: var(--accent-ink); font-size: .78rem; }
.wn-h { font-weight: 650; font-size: 1rem; color: var(--text); margin-bottom: 8px; }
.wn-i { display: flex; gap: 10px; align-items: baseline; padding: 4px 0; font-size: .88rem; color: var(--text2); }
.wn-i b { flex: none; width: 1.4em; text-align: center; }
.sb-next { display: flex; gap: 14px; align-items: center; font-size: 1rem; font-weight: 400; letter-spacing: 0; line-height: 1.35; text-shadow: none; -webkit-text-stroke: 0; }
.sb-next img { width: 72px; height: 72px; border-radius: 12px; object-fit: cover; box-shadow: var(--sh-sm); flex: none; }
.sb-next .sb-ph { width: 72px; height: 72px; border-radius: 12px; background: var(--accent-soft); display: grid; place-items: center; font-size: 1.8rem; flex: none; }
.sb-next .sb-nt { min-width: 0; font-size: .86rem; color: var(--text2); line-height: 1.35; }
.sb-next .sb-nt b { display: block; color: var(--text); font-size: .95rem; font-weight: 650; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lf-size { font-size: .74rem; color: var(--faint); } .lf-size.big { color: var(--bad); font-weight: 600; }
.du { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 6px; }
.du div { background: var(--fill); border-radius: var(--radius-sm); padding: 8px 10px; font-size: .8rem; color: var(--muted); }
.du b { display: block; font-size: 1rem; color: var(--text); }
.tl { margin: 4px 0 14px; }
.tl-h { font-size: .8rem; font-weight: 600; color: var(--text2); margin-bottom: 4px; }
.tl-bar { position: relative; height: 58px; border-radius: var(--radius-sm); background: linear-gradient(to bottom, transparent 28px, var(--line2) 28px, var(--line2) 30px, transparent 30px), var(--fill); }
.tl-tick { position: absolute; top: 0; bottom: 0; width: 1px; background: var(--line); }
.tl-tick em { position: absolute; bottom: 1px; left: 3px; font-size: .58rem; font-style: normal; color: var(--faint); }
.tl-now { position: absolute; top: 3px; bottom: 3px; width: 2px; margin-left: -1px; background: var(--bad); border-radius: 2px; opacity: .7; }
.tl-dot { position: absolute; top: 23px; width: 12px; height: 12px; margin-left: -6px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 0 3px var(--card); z-index: 1; }
.tl-dot.test { background: #eab308; } .tl-dot.tg { background: var(--good); }
.tl-dot b { position: absolute; left: 50%; bottom: 14px; transform: translateX(-50%); white-space: nowrap; line-height: 1; font-size: .66rem; font-weight: 650; color: var(--text); }
.tl-dot b small { font-weight: 400; color: var(--faint); margin-left: 3px; }
.tl-dot.up b { bottom: auto; top: 14px; }
.tl-empty { position: absolute; left: 50%; top: 8px; transform: translateX(-50%); font-size: .74rem; color: var(--faint); }
.wk { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; margin: 2px 0 6px; }
.wk-d { display: flex; flex-direction: column; gap: 4px; padding: 8px 6px; border-radius: var(--radius-sm); background: var(--fill); min-width: 0; }
.wk-d.today { background: var(--accent-soft); box-shadow: inset 0 0 0 1px rgba(var(--accent-rgb), .35); }
.wk-d.off { opacity: .6; }
.wk-h { display: flex; flex-direction: column; align-items: center; line-height: 1.15; margin-bottom: 2px; }
.wk-h b { font-size: .8rem; font-weight: 650; color: var(--text); }
.wk-h span { font-size: .68rem; color: var(--faint); }
.wk-c { display: flex; justify-content: space-between; gap: 4px; align-items: baseline; padding: 3px 6px; border-radius: 7px; background: var(--card); border-left: 3px solid var(--accent); font-size: .74rem; min-width: 0; }
.wk-c b { font-weight: 600; color: var(--text); }
.wk-c span { color: var(--faint); font-size: .66rem; }
.wk-c.test { border-left-color: #eab308; }
.wk-c.d8 b::after { content: " 🌀"; font-size: .62rem; }
.wk-c.late { border-left-color: var(--faint); opacity: .7; }
.wk-c.tg { border-left-color: #38bdf8; background: rgba(56, 189, 248, .08); }
.wk-c.tg b::before { content: "☁ "; font-size: .62rem; color: #38bdf8; }
.wk-c.bad { border-left-color: var(--bad); background: rgba(239, 68, 68, .10); }
.wk-empty { text-align: center; color: var(--faint); font-size: .8rem; padding: 4px 0; }
.wk-legend { display: flex; flex-wrap: wrap; gap: 12px; font-size: .74rem; color: var(--muted); margin-bottom: 4px; }
.wk-legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 4px; vertical-align: -1px; }
@media (max-width: 900px) { .wk { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.adl { display: flex; align-items: center; gap: 8px; min-height: 2.4rem; padding: 0 12px; border-radius: var(--radius-sm); background: var(--fill); font-size: .85rem; min-width: 0; }
.adl b { font-weight: 600; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 45%; }
.adl span { color: var(--faint); flex: none; }
.adl a, .adl em { color: var(--accent); text-decoration: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; font-style: normal; }
.adl.bad em { color: var(--bad); }
.adl-open { font-size: .82rem; margin: 2px 0 4px; }
.adl-open a { color: var(--accent) !important; text-decoration: none; }
.adl-open a:hover { text-decoration: underline; }
.sig-preview { background: var(--fill); border-radius: var(--radius-sm); border-left: 3px solid var(--accent); padding: 10px 14px; margin: .4rem 0 .2rem; line-height: 1.6; }
.sig-link { text-decoration: underline; text-decoration-color: var(--accent); text-underline-offset: 3px; }
.sig-title { color: var(--muted); font-size: .85rem; }
.kv { display: flex; justify-content: space-between; gap: 12px; padding: 8px 2px; border-bottom: 1px solid var(--line); font-size: .9rem; }
.kv:last-child { border-bottom: 0; }
.kv span:first-child { color: var(--muted); }

@media (max-width: 900px) {
    .main .block-container, [data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] {
        margin: 3.4rem .6rem 1.5rem !important; padding: 1.4rem 1.1rem 1.8rem !important; border-radius: var(--radius) !important;
    }
    .ph-title { font-size: 1.6rem; }
    .post-head { gap: 10px; }
    .sb-big { font-size: 1.8rem; }
}
"""

KIOSK_CSS = """
<style>
[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display: none !important; }
.main .block-container, [data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] { max-width: 1320px !important; margin-top: 1.5rem !important; }
</style>
"""


# Дизайн-система поверх базових стилів: одна шкала відступів і тексту, кольори за змістом
# (зелений — готово, жовтий — увага, червоний — помилка, колір теми — дія), цифри однакової ширини.
DESIGN_CSS = """
.stApp { font-variant-numeric: tabular-nums; }
.ph { margin: 0 0 var(--sp-5); }
.ph-sub { font-size: var(--fs-m); }
.step { margin: var(--sp-5) 0 var(--sp-3); }
.step-s, .card-s { font-size: var(--fs-s); }
.card-t { font-size: var(--fs-l); }
.chip { font-size: var(--fs-xs); }
.stApp [data-testid="stAlert"] p { font-size: var(--fs-m); }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p { font-size: var(--fs-s); }
/* повідомлення: колір означає зміст, той самий, що в чипах і крапках стану */
.stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background: var(--good-soft) !important; box-shadow: inset 3px 0 0 var(--good); }
.stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background: var(--warn-soft) !important; box-shadow: inset 3px 0 0 var(--warn); }
.stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background: var(--bad-soft) !important; box-shadow: inset 3px 0 0 var(--bad); }
.stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background: var(--accent-soft) !important; box-shadow: inset 3px 0 0 var(--accent); }
.stApp [data-testid="stAlertContainer"] :is([data-testid="stAlertContentSuccess"], [data-testid="stAlertContentWarning"], [data-testid="stAlertContentError"], [data-testid="stAlertContentInfo"]) p { color: var(--text) !important; }
/* тости — у стилі панелі */
[data-testid="stToast"] { background: var(--sheet-solid) !important; color: var(--text) !important; border: 1px solid var(--line) !important; border-radius: var(--radius-sm) !important; box-shadow: var(--sh-lg) !important; }
/* заголовки груп у меню */
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > *::after {
    position: absolute; left: 12px; top: -19px; font-size: .64rem; font-weight: 650; letter-spacing: .1em;
    text-transform: uppercase; color: var(--faint); pointer-events: none; white-space: nowrap;
}
/* «Сьогодні» */
.tl-dot.ad { background: var(--warn); } .tl-dot.q { background: var(--faint); width: 8px; height: 8px; margin-left: -4px; top: 25px; }
.todo div.good { background: var(--good-soft); }
.nx { display: flex; gap: var(--sp-4); align-items: center; margin-bottom: var(--sp-3); }
.nx-cover { flex: none; width: 92px; height: 92px; border-radius: var(--radius); object-fit: cover; background: var(--fill); box-shadow: var(--sh-sm); }
.nx-none { display: flex; align-items: center; justify-content: center; font-size: 2rem; color: var(--faint); }
.nx-body { min-width: 0; }
.nx-body .sec-label { margin: 0 0 4px; }
.nx-title { font-family: var(--font-head); font-size: 1.25rem; font-weight: 650; letter-spacing: -.02em; color: var(--text); margin-bottom: var(--sp-2); overflow-wrap: anywhere; }
.stk { background: var(--fill); border-radius: var(--radius); padding: var(--sp-3) var(--sp-4); margin-bottom: var(--sp-4); }
.stk-v { font-family: var(--font-head); font-size: 1.9rem; font-weight: 650; letter-spacing: -.03em; line-height: 1.1; }
.stk-v small { font-size: .9rem; font-weight: 500; color: var(--muted); }
.stk.good .stk-v { color: var(--good); } .stk.warn .stk-v { color: var(--warn); } .stk.bad .stk-v { color: var(--bad); }
.stk-bar { display: flex; height: 8px; border-radius: 99px; background: var(--line); overflow: hidden; margin: var(--sp-2) 0; }
.stk-bar i { background: var(--accent); } .stk-bar em { background: rgba(var(--accent-rgb), .35); }
.stk-l { display: flex; flex-direction: column; gap: 2px; font-size: var(--fs-xs); color: var(--muted); }
.stk-l i, .stk-l em { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 6px; background: var(--accent); }
.stk-l em { background: rgba(var(--accent-rgb), .35); }
.sysd { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-bottom: var(--sp-4); }
.sysd span { display: flex; flex-direction: column; padding: 8px 10px 8px 34px; position: relative; border-radius: var(--radius-sm); background: var(--fill); font-size: var(--fs-s); font-weight: 600; color: var(--text); }
.sysd small { font-weight: 400; color: var(--muted); font-size: var(--fs-xs); }
.sysd i { position: absolute; left: 10px; top: 10px; width: 16px; height: 16px; border-radius: 50%; font-style: normal; font-size: .62rem; font-weight: 800; display: flex; align-items: center; justify-content: center; color: #fff; background: var(--good); }
.sysd .warn i { background: var(--warn); } .sysd .bad i { background: var(--bad); }
/* Черга: дні, смужка стану, «Скасувати», список, масові дії */
.q-day { display: flex; align-items: baseline; gap: 10px; margin: var(--sp-4) 0 var(--sp-2); font-family: var(--font-head);
    font-size: var(--fs-s); font-weight: 650; letter-spacing: .02em; color: var(--text2); text-transform: none; }
.q-day::after { content: ""; flex: 1; height: 1px; background: var(--line); }
.q-day.empty { color: var(--faint); font-weight: 500; border: 1px dashed var(--line2); border-radius: var(--radius-sm); padding: 7px 12px; margin: var(--sp-2) 0; }
.q-day.empty::after { display: none; }
.q-day.empty span { margin-left: auto; font-size: var(--fs-xs); }
.post-head[class*="st-"] { padding-left: 12px; box-shadow: inset 3px 0 0 var(--line2); border-radius: 2px; }
.post-head.st-good { box-shadow: inset 3px 0 0 var(--good); }
.post-head.st-warn { box-shadow: inset 3px 0 0 var(--warn); }
.post-head.st-bad { box-shadow: inset 3px 0 0 var(--bad); }
.post-head.st-test { box-shadow: inset 3px 0 0 #eab308; }
.undo { padding: 9px 14px; border-radius: var(--radius-sm); background: var(--text); color: var(--bg); font-size: var(--fs-s); font-weight: 500; }
.stApp [class*="st-key-qrow_"] button { justify-content: flex-start !important; text-align: left; min-height: 36px; }
.stApp [class*="st-key-qrow_"] button p { font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stApp .st-key-bulkbar { position: sticky; top: 10px; z-index: 30; background: var(--sheet-solid) !important; box-shadow: var(--sh-lg); }
/* маленьке вікно поверх усіх */
.mini-w { display: flex; flex-direction: column; gap: 3px; }
.mini-w small { color: var(--muted); font-size: var(--fs-xs); text-transform: uppercase; letter-spacing: .08em; }
.mini-w b { font-family: var(--font-head); font-size: 1.05rem; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mini-w em { font-style: normal; font-size: 1.6rem; font-weight: 650; color: var(--accent-ink); font-variant-numeric: tabular-nums; }
/* 94: рамка фокусу для клавіатури (Tab) на всьому, що натискається */
.stApp :is(a, summary, [role="radio"], [role="checkbox"], [role="switch"], [role="tab"], [tabindex="0"]):focus-visible,
.stApp label:has(input:focus-visible) {
    outline: 2px solid rgba(var(--accent-rgb), .55) !important; outline-offset: 2px; border-radius: var(--radius-sm);
}
/* «← Назад», події дня */
.stApp .st-key-ph_back button { background: transparent !important; border: 0 !important; box-shadow: none !important;
    min-height: 0 !important; padding: 0 !important; margin-bottom: -6px; }
.stApp .st-key-ph_back button p { color: var(--muted) !important; font-size: var(--fs-s) !important; }
.stApp .st-key-ph_back button:hover p { color: var(--accent-ink) !important; }
.evt { display: flex; flex-direction: column; gap: 6px; }
.evt div { display: grid; grid-template-columns: 16px 38px 1fr; gap: 6px; align-items: baseline; font-size: .76rem; }
.evt b { width: 14px; height: 14px; border-radius: 50%; font-size: .56rem; color: #fff; display: flex; align-items: center;
    justify-content: center; background: var(--good); }
.evt .warn b { background: var(--warn); } .evt .bad b { background: var(--bad); }
.evt span { color: var(--muted); font-variant-numeric: tabular-nums; }
.evt em { font-style: normal; color: var(--text2); overflow-wrap: anywhere; }
/* статистика: горизонтальні смужки */
.hbars { display: flex; flex-direction: column; gap: 5px; margin: 4px 0 var(--sp-3); }
.hbars div { display: grid; grid-template-columns: minmax(120px, 38%) 1fr 64px; gap: 10px; align-items: center; font-size: var(--fs-s); }
.hbars span { color: var(--text2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hbars i { display: block; height: 10px; border-radius: 99px; background: var(--accent); min-width: 3px; }
.hbars b { font-weight: 600; text-align: right; font-variant-numeric: tabular-nums; }
.hbars small { color: var(--faint); font-size: var(--fs-xs); }
/* Історія: календар місяця */
.hcal { margin: var(--sp-2) 0 var(--sp-4); max-width: 340px; }
.hcal-t { font-size: var(--fs-s); color: var(--muted); margin-bottom: 6px; }
.hcal-g { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; }
.hcal-g b { font-size: var(--fs-xs); color: var(--faint); text-align: center; font-weight: 600; }
.hcal-g span { position: relative; aspect-ratio: 1; border-radius: 8px; background: var(--fill); display: flex;
    align-items: center; justify-content: center; font-size: var(--fs-xs); color: var(--text2); }
.hcal-g span:empty { background: transparent; }
.hcal-g span.now { box-shadow: inset 0 0 0 2px var(--accent); }
.hcal-g i { position: absolute; right: 3px; bottom: 1px; font-style: normal; font-size: .58rem; font-weight: 700; color: var(--accent-ink); }
/* Черга: ліворуч черга, праворуч Telegram */
.st-key-qsplit { flex-direction: row !important; align-items: flex-start !important; gap: 28px !important; }
.st-key-qsplit > .st-key-qmain, .st-key-qsplit > *:has(> .st-key-qmain) { flex: 3 1 0 !important; min-width: 0 !important; }
.st-key-qsplit > .st-key-qtg, .st-key-qsplit > *:has(> .st-key-qtg) { flex: 2 1 0 !important; min-width: 300px !important;
}
@media (max-width: 1100px) { .st-key-qsplit { flex-direction: column !important; }
    .st-key-qsplit > * { width: 100% !important; position: static !important; } }
/* ⏻ у верхньому куті бокової панелі */
.st-key-pwr_box { position: absolute !important; top: -6px; right: 0; z-index: 20; width: auto !important; gap: 4px !important; }
.st-key-pwr_box:has(.st-key-power_off) { position: relative !important; top: 0; right: 0; width: 100% !important; margin-bottom: 8px;
    background: var(--card, var(--fill)); border-radius: 12px; padding: 10px 10px 10px !important; box-shadow: 0 1px 3px rgba(0, 0, 0, .18);
    display: flex !important; flex-direction: column !important; gap: 0 !important; height: auto !important; }
.st-key-pwr_box:has(.st-key-power_off)::before { content: "Вимкнути програму?"; display: block; flex: none; order: -1;
    font-size: .88rem; font-weight: 600; color: var(--text); line-height: 1.3; padding: 0 2px 9px; }
.st-key-pwr_btn button { width: 32px !important; height: 32px !important; min-height: 32px !important; padding: 0 !important;
    border-radius: 50% !important; background: transparent !important; border: 0 !important; box-shadow: none !important; }
.st-key-pwr_btn button p { font-size: 1.05rem !important; color: var(--muted) !important; }
.st-key-pwr_btn button:hover { background: rgba(229, 72, 77, .14) !important; }
.st-key-pwr_btn button:hover p { color: #e5484d !important; }
html body .st-key-pwr_box:has(.st-key-power_off) > div { position: static !important; margin: 0 !important; transform: none !important; }
html body .st-key-pwr_box [data-testid="stHorizontalBlock"] { gap: 6px !important; flex-wrap: nowrap !important; margin: 0 !important; }
html body .st-key-pwr_box [data-testid="stColumn"], html body .st-key-pwr_box [data-testid="column"] { min-width: 0 !important;
    width: calc(50% - 3px) !important; flex: 1 1 0 !important; }
html body .st-key-power_off button, html body .st-key-pwr_no button { height: 34px !important; min-height: 34px !important;
    border-radius: 10px !important; padding: 0 10px !important; box-shadow: none !important; }
html body .st-key-power_off button { background: #e5484d !important; border: 1px solid #e5484d !important; }
html body .st-key-power_off button p, html body .st-key-power_off button div { color: #fff !important; font-weight: 600 !important; }
html body .st-key-power_off button:hover { background: #d63c41 !important; }
html body .st-key-pwr_no button { background: var(--fill) !important; border: 1px solid var(--line) !important; }
html body .st-key-pwr_no button p { color: var(--text) !important; }
.st-key-bt_head [data-testid="stHorizontalBlock"] { align-items: center !important; }
[data-testid="stSidebarUserContent"] { position: relative; }
/* PIN */
.pin-box { text-align: center; margin: 12vh 0 var(--sp-4); display: flex; flex-direction: column; align-items: center; gap: 10px; }
.pin-orb { display: none; }
.pin-hint { text-align: center; margin-top: 1rem; font-size: .76rem; color: var(--faint); }
/* Скоро свято */
.hol b { font-family: var(--font-head); font-size: 1rem; color: var(--text); }
.hol span { margin-left: 8px; color: var(--muted); font-size: var(--fs-s); }
.hol .hol-t { margin: 6px 0 2px; color: var(--text2); }
.hol small { color: var(--muted); }
/* Паспорт поста */
.pass { margin: 6px 0 4px; padding: 10px 12px; border-radius: var(--radius-sm); background: var(--fill); font-size: var(--fs-s); }
.pass > div { display: flex; gap: 12px; padding: 3px 0; }
.pass b { flex: none; width: 84px; color: var(--muted); font-weight: 500; font-variant-numeric: tabular-nums; }
.pass span { color: var(--text2); overflow-wrap: anywhere; }
.pass .pass-src { display: block; color: var(--muted); font-size: var(--fs-xs); margin-bottom: 6px; overflow-wrap: anywhere; }
/* QR для телефона */
.qr svg { width: 100%; max-width: 190px; height: auto; border-radius: 10px; display: block; }

/* 70. Телефон і вузьке вікно: менше відступів, більші кнопки, нічого не виїжджає вбік */
@media (max-width: 640px) {
    .main .block-container, [data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] {
        margin: 3rem .25rem 1rem !important; padding: 1rem .8rem 1.4rem !important; }
    .ph-title { font-size: 1.35rem; }
    .ph-sub { font-size: .9rem; }
    .minis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
    .mini { padding: 10px 12px; }
    .post-head { gap: 10px; flex-wrap: wrap; }
    .post-files { word-break: break-word; }
    .wk { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .stApp button[kind], .stApp [data-testid^="stBaseButton"] { min-height: 44px; }
    .stApp input, .stApp textarea { font-size: 16px !important; }  /* iPhone не збільшує сторінку при введенні */
    [data-testid="stDataFrame"], [data-testid="stTable"], .tl, .hbars { overflow-x: auto; max-width: 100%; }
    .hcal { max-width: 100%; }
    .kbd, .hk-hint { display: none !important; }
    .pin-box { margin-top: 6vh; }
}
/* Налаштування */
.set-path { font-size: var(--fs-s); color: var(--muted); margin: 0 0 var(--sp-3); }
.set-path b { color: var(--faint); margin: 0 4px; }
/* Новий пост */
.np-steps { display: flex; align-items: center; gap: 10px; margin: 0 0 var(--sp-4); }
.np-steps > i { flex: 1; height: 1px; background: var(--line2); max-width: 80px; }
.np-st { display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: var(--fs-s); font-weight: 600; }
.np-st b { width: 24px; height: 24px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-size: .74rem; background: var(--fill2); color: var(--muted); }
.np-st.done b { background: var(--good); color: #fff; } .np-st.done { color: var(--text); }
.np-st small { display: block; font-weight: 400; color: var(--faint); font-size: var(--fs-xs); }
.np-file { padding: 8px 12px; border-radius: var(--radius-sm); background: var(--fill); font-size: var(--fs-s); color: var(--text);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.np-file small { color: var(--muted); margin-left: 6px; }
.np-done { padding: 10px 14px; border-radius: var(--radius-sm); background: var(--good-soft); color: var(--text);
    box-shadow: inset 3px 0 0 var(--good); font-weight: 500; margin-bottom: var(--sp-2); }
.stApp [class*="st-key-np_var_"] button { min-height: 30px; padding: 0 6px; }
.stApp [class*="st-key-np_var_"] button p { font-size: var(--fs-xs) !important; font-family: ui-monospace, monospace; }
/* лічильники й крапка помилки в меню */
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > * p::after {
    float: right; margin-left: 8px; min-width: 20px; padding: 0 7px; border-radius: 99px; font-size: .7rem; font-weight: 600;
    line-height: 19px; text-align: center; background: var(--fill2); color: var(--muted);
}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > * p::before {
    display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--bad); margin-right: 7px; vertical-align: 1px;
    box-shadow: 0 0 0 3px var(--bad-soft);
}
/* кнопка дії в шапці сторінки — спокійна, щоб не сперечатися з головною кнопкою сторінки */
.stApp .st-key-ph_go button { background: transparent !important; box-shadow: none !important; color: var(--accent-ink) !important; border-color: var(--line) !important; }
.stApp .st-key-ph_go button p { color: var(--accent-ink) !important; font-weight: 600; }
"""


def font_import(font):
    _, _, query = FONTS.get(font, FONTS["Onest"])
    return f"@import url('https://fonts.googleapis.com/css2?{query}&display=swap');" if query else ""


_CSS_CACHE = {}


def _photo_key():
    try:
        st_ = PHOTO_FILE.stat()
        return (st_.st_mtime_ns, st_.st_size)
    except OSError:
        return None


def scale_css(scale):
    """Масштаб — лише вмісту сторінки й бокової панелі. Не всього .stApp: тоді Chromium зменшує й висоти,
    задані у vh (вікно прокрутки, бокова панель), і сторінка обрізається посередині екрана."""
    z = f"{max(60, min(200, int(scale))) / 100:.2f}"
    return ('[data-testid="stMainBlockContainer"], .main .block-container, '
            f'[data-testid="stSidebarUserContent"] {{ zoom: {z}; }} :root {{ --uiz: {z}; }}')


# Сторінки-«вікна» (нове «Пакетно»): аркуш на всю ширину, без великих полів — інакше біля панелі
# лишається багато порожнього місця. Селектор із :has — лише там, де є таке вікно.
WIDE_CSS = (
    "html body .main .block-container:has(.st-key-qs_refresh), html body [data-testid='stMainBlockContainer']:has(.st-key-qs_refresh), "
    "html body .main .block-container:has(.st-key-as_refresh), html body [data-testid='stMainBlockContainer']:has(.st-key-as_refresh), "
    "html body .main .block-container:has(.st-key-hs_refresh), html body [data-testid='stMainBlockContainer']:has(.st-key-hs_refresh), "
    "html body .main .block-container:has(.st-key-ss_refresh), html body [data-testid='stMainBlockContainer']:has(.st-key-ss_refresh), "
    "html body .main .block-container:has(.st-key-bs_refresh), "
    "html body [data-testid='stMain'] .block-container:has(.st-key-bs_refresh), "
    "html body [data-testid='stMainBlockContainer']:has(.st-key-bs_refresh) {"
    " max-width: none !important; width: auto !important; align-self: stretch !important; flex: 0 0 auto !important;"
    " min-width: 0 !important; margin: .8rem 1rem 1.2rem !important; box-sizing: border-box !important;"
    " padding: 1.1rem 1.3rem 1.2rem !important; }"
)


# Висота вікон-студій. Streamlit використовує ті самі елементи сторінки під різні вкладки, тож висоту не можна
# записувати прямо в елемент (вона лишалась порожнім місцем на наступній вкладці). Тому: вікно пише лише змінну
# --mlf-fit-h, а стиль діє тільки доки в iframe справді студія (її впізнаємо за вмістом srcdoc).
_FIT = 'iframe[srcdoc*="--mlf-fit-h"]'
FIT_CSS = (
    f"html body {_FIT} {{ height: var(--mlf-fit-h, calc(100vh - 28px)) !important; display: block; }}"
    f"html body [data-testid='stElementContainer']:has({_FIT}), html body .element-container:has({_FIT}), "
    f"html body [data-testid='stElementContainer'] div:has(> {_FIT}) {{ height: auto !important; min-height: 0 !important; max-height: none !important; }}"
)


def _studio_css():
    try:
        import studio_style

        return studio_style.css()
    except Exception:
        return ""


def build_css(s):
    """CSS усієї панелі. Результат кешується: доки вигляд не змінився, рядок
    не будується заново (SVG хвиль, зорі й неон рахуються лише раз)."""
    key = tuple((k, s.get(k)) for k in sorted(THEME_KEYS)) + (_photo_key() if s.get("bg_style") == "photo" else None,)
    css = _CSS_CACHE.get(key)
    if css is None:
        if len(_CSS_CACHE) > 12:
            _CSS_CACHE.clear()
        css = _CSS_CACHE[key] = _build_css(s)
    return css


def _build_css(s):
    s = dict(s)
    if s.get("font") not in FONTS:
        s["font"] = "Onest"
    s["accent"] = effective_accent(s)
    t = tokens(s)
    body, head, _ = FONTS[s["font"]]
    if s.get("head_font") in FONTS and s.get("head_font") != s["font"]:
        head = FONTS[s["head_font"]][1]  # окремий шрифт заголовків
    compact = s.get("density") == "Компактна"
    radius = int(s.get("radius", 14))
    photo = photo_uri() if s.get("bg_style") == "photo" else None
    root = (
        ":root {"
        f"--scheme: {t['scheme']}; --bg: {t['bg']}; --ink: {t['ink']};"
        f"--side: {t['side']}; --sheet: {t['sheet']}; --sheet-solid: {t['sheet_solid']}; --sheet-line: {t['sheet_line']};"
        f"--card: {t['card']}; --field: {t['field']}; --fill: {t['fill']}; --fill2: {t['fill2']};"
        f"--fill-solid: {mix(t['card'], t['text'], 0.035)};"
        f"--line: {t['line']}; --line2: {t['line2']}; --line3: {t['line3']};"
        f"--text: {t['text']}; --text2: {t['text2']}; --muted: {t['muted']}; --faint: {t['faint']};"
        f"--sh-xs: {t['sh_xs']}; --sh-sm: {t['sh_sm']}; --sh-lg: {t['sh_lg']};"
        f"--good: {t['good']}; --good-soft: {t['good_soft']}; --warn: {t['warn']}; --warn-soft: {t['warn_soft']};"
        f"--bad: {t['bad']}; --bad-soft: {t['bad_soft']};"
        f"--accent: {t['accent']}; --accent-rgb: {t['accent_rgb']}; --on-accent: {t['on_accent']};"
        f"--accent-hover: {t['accent_hover']}; --accent-ink: {t['accent_ink']}; --accent-soft: {t['accent_soft']};"
        f"--blur-sheet: {t['blur_sheet']}; --blur-side: {t['blur_side']};"
        f"--radius: {radius}px; --radius-sm: {max(4, round(radius * 0.65))}px; --radius-lg: {radius + 8}px;"
        f"--btn-h: {'34px' if compact else '40px'};"
        # єдина шкала відступів і тексту (дизайн-система): лише ці значення, без «на око»
        f"--sp-1: 4px; --sp-2: 8px; --sp-3: {'10px' if compact else '12px'}; --sp-4: {'16px' if compact else '20px'};"
        f"--sp-5: {'22px' if compact else '30px'};"
        "--fs-xs: .72rem; --fs-s: .84rem; --fs-m: .92rem; --fs-l: 1rem; --fs-xl: 2.05rem;"
        f"--font-body: {body}; --font-head: {head};"
        "}"
    )
    motion = MOTION_CSS if s.get("ui_motion", True) and not s.get("lite_mode", False) else ""
    dense = DENSE_CSS if compact else ""
    lite = ".stApp *, .stApp *::before, .stApp *::after { transition: none !important; }" if s.get("lite_mode") else ""
    scale = int(s.get("ui_scale", 100) or 100)
    if scale != 100:  # 91: масштаб усього інтерфейсу (текст, кнопки, відступи разом)
        lite += scale_css(scale)
    # УВАГА: рівно ОДИН <style> на початку рядка. Streamlit пропускає цей текст через
    # Markdown, а там HTML-блок <style> закінчується на першому </style>: другий тег
    # у тому ж рядку вже не HTML, і весь CSS вилазить на сторінку звичайним текстом.
    head_imp = font_import(s["head_font"]) if s.get("head_font") in FONTS and s.get("head_font") != s["font"] else ""
    import future_style
    import tgview

    tgcss = tgview.css(s.get("mode"))
    fut = future_style.css(s)
    fut_imp = future_style.FONTS_IMPORT if fut and s.get("ui_style") == "future" else ""
    if fut and s.get("head_font") in FONTS:  # свій шрифт заголовків, якщо його обрано, важливіший за стиль
        fut += f":root {{ --font-head: {FONTS[s['head_font']][1]}; }}"
    return (f"<style>{font_import(s['font'])}{head_imp}{fut_imp}{root}{STATIC_CSS}{DESIGN_CSS}{_bg_css(s, t, photo)}"
            f"{KEYFRAMES}{motion}{dense}{fut}{tgcss}{lite}{WIDE_CSS}{FIT_CSS}{_studio_css()}</style>")


def preview_css(s):
    """CSS для плиток-превʼю фонів у налаштуваннях (усі фони в поточному режимі)."""
    s = dict(s)
    s["accent"] = effective_accent(s)
    thumb = photo_uri(thumb=True)
    out = []
    vivid = max(s.get("bg_strength", 60), 75)  # у маленьких плитках візерунок має бути помітним
    for key in BACKGROUNDS:
        sk = dict(s, bg_style=key, bg_strength=vivid)
        base, a, b, _ = bg_layers(key, sk, tokens(sk), 0.55, thumb)
        a = a.replace("inset: -14%;", "").replace("inset: -6%;", "").replace("inset: -4%;", "")
        b = b.replace("inset: -14%;", "")
        if key == "neon" and s.get("neon_effect") == "flow" and not _moving(s):
            b = ""
        out.append(f".bgp-{key} {{ background: {base}; }} .bgp-{key}::before {{ {a} }} .bgp-{key}::after {{ {b} }}")
    return "<style>" + "".join(out) + "</style>"


def palette_html(name, s, selected):
    """Плитка палітри: кружок кольору, «текст» і кнопка цього кольору."""
    color = PRESETS[name][s.get("mode", "light")] if name in PRESETS else s["accent"]
    return (
        f'<div class="pal{" on" if selected else ""}"><b style="background:{color}"></b>'
        f'<span><i></i><i></i></span><em style="background:{color}"></em></div>'
    )


def preview_html(key, selected):
    """Плитка-превʼю одного фону: міні-аркуш на фоні."""
    inner = "<i></i>"
    if key == "photo" and not has_photo():
        inner = '<div class="bgp-empty">＋ завантаж фото нижче</div>'
    return f'<div class="bgp bgp-{key}{" on" if selected else ""}">{inner}</div>'


# =====================================================================
#  Герой екрана очікування (iframe): годинник і відлік до наступного поста
# =====================================================================
STANDBY_HEIGHT = 300
STANDBY_CLOCK = """
<style>
__IMPORT__
:root { --fill: __FILL__; --text: __TEXT__; --muted: __MUTED__; --line: __LINE__;
        --acc: __ACC__; --acc-rgb: __ACCRGB__; --on: __ON__; --r: __RADIUS__px; }
* { box-sizing: border-box; }
/* color-scheme: normal — як у самого iframe від Streamlit. Якщо тут стояло б «dark»,
   браузер підклав би під iframe суцільний квадратний фон, і кути картки зламались би */
html, body { margin: 0; height: 100%; background: transparent; font-family: __FONT__; color: var(--text); overflow: hidden; color-scheme: normal; }
/* напівпрозора картка, як і плитки під нею: крізь неї видно аркуш і фон */
.hero { position: relative; height: calc(100vh - 2px); border-radius: var(--r); border: 1px solid var(--line);
        background: var(--fill); overflow: hidden; padding: 20px 26px 22px; display: flex; flex-direction: column; }
.glow { position: absolute; inset: 0; pointer-events: none;
        background: radial-gradient(55% 95% at 100% 0%, rgba(var(--acc-rgb), .16), transparent 70%),
                    radial-gradient(35% 70% at 0% 100%, rgba(var(--acc-rgb), .08), transparent 70%); }
.top { position: relative; display: flex; justify-content: space-between; align-items: center; gap: 12px; font-size: 13px; color: var(--muted); }
.brand { display: flex; align-items: center; gap: 10px; color: var(--text); font-weight: 600; font-size: 14px; white-space: nowrap; }
.brand span { color: var(--muted); font-weight: 400; }
#z { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mark { width: 26px; height: 26px; border-radius: 8px; background: var(--acc); display: flex; align-items: center; justify-content: center; gap: 2px; flex: none; }
.mark i { display: block; width: 2.5px; border-radius: 2px; background: var(--on); }
.mark i:nth-child(1) { height: 7px; } .mark i:nth-child(2) { height: 13px; } .mark i:nth-child(3) { height: 10px; } .mark i:nth-child(4) { height: 5px; }
.anim .mark i { animation: eq 1.6s ease-in-out infinite; }
.anim .mark i:nth-child(2) { animation-delay: -.4s; } .anim .mark i:nth-child(3) { animation-delay: -.8s; } .anim .mark i:nth-child(4) { animation-delay: -1.2s; }
@keyframes eq { 0%, 100% { transform: scaleY(1); } 50% { transform: scaleY(.4); } }
.mid { position: relative; flex: 1; min-height: 0; display: flex; align-items: center; justify-content: space-between; gap: 28px; padding-top: 6px; }
.left { min-width: 0; }
.clock { font-size: 92px; font-weight: 300; letter-spacing: -.045em; line-height: .9; font-variant-numeric: tabular-nums; white-space: nowrap; }
.clock small { font-size: 34px; color: var(--muted); letter-spacing: -.02em; margin-left: 8px; }
.date { margin-top: 12px; color: var(--muted); font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.next { flex: 0 1 340px; min-width: 240px; padding: 16px 18px; border-radius: calc(var(--r) - 4px); background: var(--fill); border: 1px solid var(--line); }
.next-l { font-size: 12px; color: var(--muted); }
.next-v { font-size: 30px; font-weight: 500; letter-spacing: -.02em; margin-top: 4px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.next-s { font-size: 13px; color: var(--muted); margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.next-t { font-size: 12.5px; color: var(--text); margin-top: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; opacity: .85; }
.next-t:empty { display: none; }
.bar { height: 4px; border-radius: 4px; background: var(--line); margin-top: 12px; overflow: hidden; }
.bar i { position: relative; display: block; height: 100%; width: 0; background: var(--acc); border-radius: 4px; transition: width 1s linear; overflow: hidden; }
.anim .bar i::after { content: ""; position: absolute; inset: 0; background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .55), transparent);
  transform: translateX(-100%); animation: sweep 2.4s ease-in-out infinite; }
@keyframes sweep { to { transform: translateX(100%); } }
.anim .col { animation: blink 1s steps(1) infinite; }
@keyframes blink { 50% { opacity: .25; } }
.anim .glow { animation: drift 16s ease-in-out infinite alternate; }
@keyframes drift { from { transform: translate3d(0, 0, 0) scale(1); } to { transform: translate3d(-6%, 4%, 0) scale(1.08); } }
.anim .next { animation: rise .6s .15s cubic-bezier(.2, .7, .2, 1) backwards; }
.anim .clock, .anim .date { animation: rise .6s cubic-bezier(.2, .7, .2, 1) backwards; }
@keyframes rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
#sec { display: inline-block; }
.anim #sec.t { animation: tick .6s ease-out; }
@keyframes tick { 0% { opacity: .3; transform: translateY(-4px); } 100% { opacity: 1; transform: none; } }
/* вузьке вікно: усе в стовпчик і дрібніше, щоб нічого не обрізалось */
@media (max-width: 720px) {
  .hero { padding: 14px 16px 16px; }
  .mid { flex-direction: column; align-items: stretch; justify-content: flex-end; gap: 10px; }
  .clock { font-size: 58px; } .clock small { font-size: 24px; }
  .date { margin-top: 6px; font-size: 13px; }
  .next { flex: none; min-width: 0; padding: 10px 14px; }
  .next-v { font-size: 22px; } .next-t { display: none; }
  .bar { margin-top: 8px; }
}
@media (max-width: 420px) { .clock { font-size: 46px; } #z { display: none; } }
.viz { position: absolute; left: 0; right: 0; bottom: 0; height: 48px; display: flex; align-items: flex-end; gap: 3px;
       padding: 0 22px; opacity: .2; pointer-events: none; -webkit-mask-image: linear-gradient(90deg, transparent, #000 12%, #000 88%, transparent); }
.viz i { flex: 1; min-width: 2px; height: var(--a); background: var(--acc); border-radius: 3px 3px 0 0; }
.anim .viz i { animation: vz var(--d) ease-in-out var(--dl) infinite alternate; }
@keyframes vz { from { height: var(--a); } to { height: var(--b); } }
.mid { z-index: 1; }
@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }
</style>
<div class="hero __ANIM__">
  <div class="glow"></div>
  <div class="top"><div class="brand"><b class="mark"><i></i><i></i><i></i><i></i></b>Music L.F. <span>· очікування</span></div><div id="z"></div></div>
  <div class="mid">
    <div class="left"><div class="clock"><span id="hm">--:--</span><small id="sec">--</small></div><div class="date" id="d"></div></div>
    <div class="next"><div class="next-l">До наступного поста</div><div class="next-v" id="c">—</div><div class="next-s" id="w">нічого не заплановано</div>
      <div class="next-t" id="lbl"></div>
      <div class="bar" id="barw" style="display:none"><i id="bar"></i></div></div>
  </div>
  <div class="viz" id="viz" __VIZ__></div>
</div>
<script>
const target = __TARGET__, last = __LAST__, label = __LABEL__;
(function () {  // візуалізатор: смужки «еквалайзера» внизу картки
  const v = document.getElementById('viz');
  if (!v || v.hasAttribute('hidden')) return;
  let html = '';
  for (let k = 0; k < 56; k++) {
    const wave = Math.sin(k / 55 * Math.PI);  // вищі посередині
    const a = 8 + Math.random() * 22 * wave, b = 18 + Math.random() * 80 * wave;
    html += '<i style="--a:' + a.toFixed(0) + '%;--b:' + b.toFixed(0) + '%;--d:' + (0.45 + Math.random() * 0.9).toFixed(2)
          + 's;--dl:-' + (Math.random() * 1.2).toFixed(2) + 's"></i>';
  }
  v.innerHTML = html;
})();
document.getElementById('lbl').textContent = target ? label : '';
const p = n => String(n).padStart(2, '0');
const $ = id => document.getElementById(id);
function when(t) {
  const d = new Date(t), n = new Date();
  const day = new Date(d.getFullYear(), d.getMonth(), d.getDate()), today = new Date(n.getFullYear(), n.getMonth(), n.getDate());
  const diff = Math.round((day - today) / 86400000);
  const hm = p(d.getHours()) + ':' + p(d.getMinutes());
  if (diff === 0) return 'сьогодні о ' + hm;
  if (diff === 1) return 'завтра о ' + hm;
  return d.toLocaleDateString('uk-UA', {day: 'numeric', month: 'long'}) + ' о ' + hm;
}
function tick() {
  const n = new Date();
  $('hm').innerHTML = p(n.getHours()) + '<span class="col">:</span>' + p(n.getMinutes());
  const sec = $('sec'); sec.textContent = p(n.getSeconds());
  sec.classList.remove('t'); void sec.offsetWidth; sec.classList.add('t');
  const ds = n.toLocaleDateString('uk-UA', {weekday: 'long', day: 'numeric', month: 'long'});
  $('d').textContent = ds.charAt(0).toUpperCase() + ds.slice(1);
  $('z').textContent = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  if (!target) return;
  $('w').textContent = when(target);
  let s = Math.floor((target - n.getTime()) / 1000);
  if (s <= 0) { $('c').textContent = 'вже час'; }
  else {
    const d = Math.floor(s / 86400); s %= 86400;
    const h = Math.floor(s / 3600); s %= 3600;
    $('c').textContent = (d ? d + ' дн ' : '') + p(h) + ':' + p(Math.floor(s / 60)) + ':' + p(s % 60);
  }
  if (last && target > last) {
    $('barw').style.display = 'block';
    $('bar').style.width = Math.max(0, Math.min(100, (n.getTime() - last) / (target - last) * 100)).toFixed(2) + '%';
  }
}
tick(); setInterval(tick, 1000);
</script>
"""


STANDBY_BG = "standby_bg.jpg"  # окрема картинка для екрана очікування (лежить поруч із програмою)
_SB_BG = {}


def standby_bg_uri():
    """Фон екрана очікування як data URI (зменшений до 1600 px) або ""."""
    from poster import BASE

    p = BASE / STANDBY_BG
    try:
        st_ = p.stat()
    except OSError:
        return ""
    key = (st_.st_mtime_ns, st_.st_size)
    if _SB_BG.get("key") != key:
        import base64
        import io

        data = p.read_bytes()
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(data)).convert("RGB")
            img.thumbnail((1600, 1600))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=82)
            data = buf.getvalue()
        except Exception:
            pass
        _SB_BG.update(key=key, uri="data:image/jpeg;base64," + base64.b64encode(data).decode())
    return _SB_BG["uri"]


def _standby_bg_css():
    uri = standby_bg_uri()
    if not uri:
        return ""
    return (f'.hero {{ background: linear-gradient(rgba(8,8,14,.55), rgba(8,8,14,.72)), url("{uri}") center / cover; '
            "--text: #fafafa; --muted: rgba(255,255,255,.72); --line: rgba(255,255,255,.16); "
            "--fill: rgba(255,255,255,.07); color: var(--text); }\n")


DENSE_CSS = (
    ".main .block-container, [data-testid='stMain'] .block-container, [data-testid='stMainBlockContainer'] { padding: 1.6rem 1.8rem 2rem !important; }"
    ".stApp [data-testid='stVerticalBlock'] { gap: .7rem; } .ph { margin-bottom: 1.2rem; } .ph-title { font-size: 1.7rem; }"
)
ROOMY_CSS = (  # «Зручна» на окремій сторінці, коли загалом увімкнено «Компактна»
    ".main .block-container, [data-testid='stMain'] .block-container, [data-testid='stMainBlockContainer'] { padding: 2.3rem 2.6rem 2.8rem !important; }"
    ".stApp [data-testid='stVerticalBlock'] { gap: 1rem; } .ph { margin-bottom: 1.8rem; } .ph-title { font-size: 2.05rem; }"
)


def page_density_css(s, page):
    """Окрема щільність для сторінки (якщо задано й відрізняється від загальної) — короткий <style> або ""."""
    want = (s.get("page_density") or {}).get(page)
    if not want or want == s.get("density"):
        return ""
    if want == "Компактна":
        return f"<style>:root {{ --btn-h: 34px; }} {DENSE_CSS}</style>"
    return f"<style>:root {{ --btn-h: 40px; }} {ROOMY_CSS}</style>"


def standby_html(s, target_ms, last_ms="0", label=""):
    """Герой екрана очікування. target_ms: час наступного поста в мс або '0';
    last_ms: час останньої публікації (для смужки прогресу) або '0';
    label: що саме вийде наступним (номер, назва, спосіб)."""
    import json
    s = dict(s)
    if s.get("font") not in FONTS:
        s["font"] = "Onest"
    s["accent"] = effective_accent(s)
    _st = s.get("ui_style", "space")
    if _st in ("telegram", "space"):
        import space_style
        import tg_style

        tt = space_style.tokens(s) if _st == "space" else tg_style._T["dark" if s.get("mode") == "dark" else "light"]
        if not s.get("tg_own_accent"):
            s["accent"] = tt["accent"]
    t = tokens(s)
    if _st in ("telegram", "space"):
        t = dict(t, fill=tt["card"], text=tt["text"], muted=tt["muted"], line=tt["line"])
    return (
        STANDBY_CLOCK.replace("__IMPORT__", font_import(s["font"]))
        .replace("__FONT__", FONTS[s["font"]][0])
        .replace("__TEXT__", t["text"])
        .replace("__MUTED__", t["muted"])
        .replace("__LINE__", t["line"])
        .replace("__FILL__", t["fill"])
        .replace("__ACCRGB__", t["accent_rgb"])
        .replace("__ACC__", t["accent"])
        .replace("__ON__", t["on_accent"])
        .replace("__RADIUS__", str(int(s.get("radius", 14))))
        .replace("__ANIM__", "anim" if s.get("ui_motion", True) and not s.get("lite_mode", False) else "")
        .replace("__VIZ__", "" if s.get("standby_viz", True) and not s.get("lite_mode", False) else "hidden")
        .replace("</style>\n<div class=\"hero ", _standby_bg_css() + "</style>\n<div class=\"hero ", 1)
        .replace("__TARGET__", str(int(target_ms or 0)))
        .replace("__LAST__", str(int(last_ms or 0)))
        .replace("__LABEL__", json.dumps(str(label)[:160], ensure_ascii=False).replace("</", "<\\/"))
    )
