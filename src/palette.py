"""Кольори панелі без важких залежностей.

Цей модуль імпортують і панель (theme.py), і заставка запуску (splash.py,
launcher.py). Заставка має з'явитися миттєво, тому тут лише стандартна
бібліотека: жодних aiogram, telethon чи streamlit.
"""
import colorsys
import json
from pathlib import Path

CUSTOM = "Власна"

# Палітра = акцентний колір для світлої і для темної теми (у темній він світліший).
PRESETS = {
    "Індиго": {"light": "#4f46e5", "dark": "#8f90ff"},
    "Графіт": {"light": "#27272a", "dark": "#e4e4e7"},
    "Океан": {"light": "#0369a1", "dark": "#4cc3f5"},
    "Шавлія": {"light": "#2f7a55", "dark": "#5fd39a"},
    "Теракота": {"light": "#c2410c", "dark": "#fb8a5c"},
    "Бурштин": {"light": "#a16207", "dark": "#f4b740"},
    "Слива": {"light": "#7e3fd0", "dark": "#b794f6"},
    "Троянда": {"light": "#d02f63", "dark": "#f47a9e"},
    "Ніч": {"light": "#1e3a8a", "dark": "#7aa2ff"},
    "Захід сонця": {"light": "#db5a1f", "dark": "#ff9a62"},
    "Неон": {"light": "#c026d3", "dark": "#f472f6"},
    "Пастель": {"light": "#8b7bd8", "dark": "#c4b5fd"},
    "Вініл": {"light": "#3f3f46", "dark": "#d6c7a1"},
    "М'ята": {"light": "#0f9f8f", "dark": "#5eead4"},
}

# Основні кольори світлої й темної теми (заставка й екран очікування).
BASE = {
    "light": {"bg": "#f3f3f1", "card": "#ffffff", "text": "#18181b", "muted": "#71717a",
              "line": "rgba(24, 24, 27, .08)", "fill": "rgba(24, 24, 27, .045)", "ink": "24, 24, 27"},
    "dark": {"bg": "#0b0b0e", "card": "#151519", "text": "#f4f4f5", "muted": "#a1a1aa",
             "line": "rgba(255, 255, 255, .08)", "fill": "rgba(255, 255, 255, .05)", "ink": "255, 255, 255"},
}

LOOK_DEFAULTS = {"mode": "light", "preset": "Індиго", "accent": "#4f46e5", "ui_motion": True, "lite_mode": False}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in rgb)


def rgb_str(h):
    return ", ".join(str(c) for c in hex_rgb(h))


def luminance(h):
    r, g, b = hex_rgb(h)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def mix(a, b, t):
    """Колір між a і b: t=0 -> a, t=1 -> b."""
    ra, rb = hex_rgb(a), hex_rgb(b)
    return rgb_hex([x + (y - x) * t for x, y in zip(ra, rb)])


def lighten(h, t):
    return mix(h, "#ffffff", t)


def on_accent(h):
    """Колір тексту на акцентному фоні: темний на світлому й навпаки."""
    return "#111113" if luminance(h) > 0.6 else "#ffffff"


def hue(h, shift_deg, sat=None, light=None):
    """Той самий колір, повернутий по колу відтінків (для аврори й сяйва)."""
    r, g, b = (c / 255 for c in hex_rgb(h))
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    if ss < 0.12:  # сірий акцент: беремо спокійний синьо-сірий
        hh, ss = 0.62, 0.32
    hh = (hh + shift_deg / 360) % 1
    ss = ss if sat is None else sat
    ll = ll if light is None else light
    return rgb_hex([c * 255 for c in colorsys.hls_to_rgb(hh, ll, ss)])


def effective_accent(s):
    """Акцент для поточного режиму: у палітри він свій для світлої і темної теми."""
    p = PRESETS.get(s.get("preset"))
    return p[s.get("mode", "light")] if p else s["accent"]


def _hm(text, default):
    try:
        h, m = str(text).split(":")
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError):
        return default


def wanted_mode(s, now):
    """Яка тема має бути зараз, якщо ввімкнено «тема сама»: темна між dark_from і dark_to."""
    t = now.hour * 60 + now.minute
    a, b = _hm(s.get("dark_from"), 20 * 60), _hm(s.get("dark_to"), 7 * 60)
    dark = (a <= t or t < b) if a > b else (a <= t < b)
    return "dark" if dark else "light"


def auto_mode(s, now):
    """Що змінити в налаштуваннях, щоб тема відповідала часу доби ({} — нічого)."""
    if not s.get("auto_mode"):
        return {}
    want = wanted_mode(s, now)
    if want == s.get("mode"):
        return {}
    out = {"mode": want}
    p = PRESETS.get(s.get("preset"))
    if p:
        out["accent"] = p[want]
    return out


def shown_mode(s, now, windows=None):
    """Тема, яку показувати просто зараз: як у Windows (windows — light/dark), за годиною або обрана."""
    if s.get("mode_follow"):
        return windows or s.get("mode", "dark")
    if s.get("auto_mode"):
        return wanted_mode(s, now)
    return s.get("mode", "dark")


def read_look(folder):
    """Тема з settings.json без appsettings (той тягне за собою aiogram).
    Будь-яка помилка -> значення за замовчуванням."""
    look = dict(LOOK_DEFAULTS)
    try:
        raw = json.loads((Path(folder) / "settings.json").read_text(encoding="utf-8"))
    except Exception:
        return look
    if not isinstance(raw, dict) or raw.get("ui_version", 0) < 3:
        return look  # старий дизайн: після запуску панель однаково перейде на новий
    if raw.get("mode") in BASE:
        look["mode"] = raw["mode"]
    if isinstance(raw.get("preset"), str):
        look["preset"] = raw["preset"]
    acc = raw.get("accent")
    if isinstance(acc, str) and len(acc) == 7 and acc.startswith("#"):
        try:
            hex_rgb(acc)
            look["accent"] = acc
        except ValueError:
            pass
    look["ui_style"], look["tg_own_accent"] = raw.get("ui_style", "space"), bool(raw.get("tg_own_accent"))
    if raw.get("auto_mode") is True:
        from datetime import datetime

        look["mode"] = wanted_mode(raw, datetime.now())
    for key in ("ui_motion", "lite_mode"):
        if isinstance(raw.get(key), bool):
            look[key] = raw[key]
    return look
