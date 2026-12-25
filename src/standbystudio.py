"""Екран очікування: диспетчерська з глобусом. Тут — лише дані (усе справжнє: черга, відкладені в Telegram,
архів, перегляди, підписники) і показ вікна; сам вигляд — у standbystudio_ui.py, карта Землі — у globe_data.py."""
import time
from datetime import timedelta
import frame

REFRESH_KEY = "sbx_refresh"
KIOSK_KEY = "sbx_kiosk"
_HEAVY = {"at": 0.0, "n": -1, "data": None}  # підрахунок за всім архівом — не частіше разу на хвилину
HEAVY_TTL = 60
DAY_PARTS = (("Ранок", 5, 12), ("День", 12, 17), ("Вечір", 17, 23), ("Ніч", 23, 29))


def _trend(now_, before):
    """Зміна у відсотках або None, якщо порівнювати ні з чим."""
    return round((now_ - before) / before * 100) if before else None


def _heavy(now):
    """Перегляди, порівняння з минулими періодами, пора доби — за всім архівом."""
    import archive
    import stats

    posts = stats.published_posts()
    if _HEAVY["data"] and _HEAVY["n"] == len(posts) and time.monotonic() - _HEAVY["at"] < HEAVY_TTL:
        return _HEAVY["data"]
    facts, full = archive.several(posts, .15)
    if not full:  # архів читається вперше — переглядів ще немає, вікно допитає за мить
        frame.mark("cw")
    seen = [(p["dt"], a["views"]) for p, a in zip(posts, facts)]
    has_views = any(v for _, v in seen)

    def total(days, back=0):
        lo, hi = now - timedelta(days=days * (back + 1)), now - timedelta(days=days * back)
        return sum((v or 0) if has_views else 1 for d, v in seen if lo <= d < hi)

    def count(days, back=0):
        lo, hi = now - timedelta(days=days * (back + 1)), now - timedelta(days=days * back)
        return sum(1 for d, _ in seen if lo <= d < hi)

    def spark(days, points):
        step = days / points
        out = [0] * points
        for d, v in seen:
            age = (now - d).total_seconds() / 86400
            if 0 <= age < days:
                out[points - 1 - int(age / step)] += (v or 0) if has_views else 1
        return out

    periods = {"7": [total(7), spark(7, 7)], "30": [total(30), spark(30, 15)], "365": [total(365), spark(365, 12)]}
    recent = [(d, v) for d, v in seen if d >= now - timedelta(days=90)]
    parts = []
    for name, a, b in DAY_PARTS:
        mine = [v for d, v in recent if a <= d.hour < b or a <= d.hour + 24 < b]
        got = [v for v in mine if v is not None]
        parts.append({"name": name, "pct": round(len(mine) / len(recent) * 100, 1) if recent else 0, "n": len(mine),
                      "avg": round(sum(got) / len(got)) if got else None})
    if any(p["n"] and p["avg"] is None for p in parts):  # перегляди є не для всіх — тоді скрізь кількість постів
        for p in parts:
            p["avg"] = None
    first = min((d for d, _ in seen), default=None)
    data = {
        "has_views": has_views, "periods": periods, "parts": parts,
        "month": {"n": count(30), "prev": count(30, 1), "d": _trend(count(30), count(30, 1))},
        "year": {"n": count(365), "prev": count(365, 1), "d": _trend(count(365), count(365, 1))},
        "first": f"{first:%d.%m.%Y}" if first else "",
    }
    if full:
        _HEAVY.update(at=time.monotonic(), n=len(posts), data=data)
    return data


def _status(S, d):
    from scheduler import is_running, other_instance

    bad = len(d["errors"]) + d["overdue"]
    if bad:
        return {"k": "bad", "t": f"Увага: {bad}", "tip": "Є пости, що не вийшли вчасно або з помилкою — відкрий Чергу"}
    if S.get("paused"):
        return {"k": "warn", "t": "Пауза", "tip": "Публікацію з черги зупинено. Відкладені в Telegram вийдуть самі"}
    if is_running():
        return {"k": "ok", "t": "Працює", "tip": "Планувальник працює, пости виходять за розкладом"}
    if other_instance():
        return {"k": "warn", "t": "Інша копія", "tip": "Пости публікує інша відкрита копія програми"}
    return {"k": "bad", "t": "Вимкнено", "tip": "Планувальник не працює"}


def _when(dt, now):
    days = (dt.date() - now.date()).days
    day = "сьогодні" if days == 0 else "завтра" if days == 1 else f"{dt:%d.%m}"
    return f"{day} о {dt:%H:%M}"


def _title(folder):
    import stats

    info = stats.describe(folder)
    songs = [t for t in info["songs"] if ".tmp" not in t]  # тимчасовий файл обробки — не пісня
    if songs:
        name = songs[0]
        for sep in (" — ", " - "):  # «Music L.F. — …» у кожному рядку лише забирає місце
            if name.startswith("Music L.F." + sep):
                name = name[len("Music L.F." + sep):]
        return name + (f" +{len(songs) - 1}" if len(songs) > 1 else "")
    return "Відео" if info["video"] else "Пост"


# ---------------------------------------------------------------------
#  Хвиля пісні для корони навколо планети
# ---------------------------------------------------------------------
BARS = 180
_WAVES = {"busy": set()}


def _measure(path):
    """Гучність пісні у BARS точках (0…255), щоб було видно куплети й приспіви. -> base64 або ""."""
    import base64
    import subprocess

    import media
    import numpy as np

    ff = media.ffmpeg_path()
    if not ff:
        return ""
    with media._FF_SLOTS:
        r = subprocess.run([ff, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "4000", "-f", "s16le", "pipe:1"],
                           capture_output=True, timeout=120, creationflags=media.FF_FLAGS)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 2 * 2], dtype=np.int16).astype(np.float32)
    if len(x) < BARS * 40:
        return ""
    x = x[:len(x) // BARS * BARS].reshape(BARS, -1)
    v = np.sqrt((x * x).mean(axis=1))
    lo, hi = np.percentile(v, 4), np.percentile(v, 98)
    base = np.clip((v - lo) / (hi - lo), 0, 1) ** 1.25 if hi > lo * 1.02 else np.full(BARS, .5)
    fine = v - np.convolve(np.pad(v, 4, "edge"), np.ones(9) / 9, "valid")  # чим сусідні миті відрізняються: інакше гучна пісня — рівна стіна
    v = np.clip(base * (.72 + .17 * np.clip(fine / (np.percentile(np.abs(fine), 80) + 1e-6), -1.65, 1.65)), 0, 1)
    return base64.b64encode((255 * (.10 + .90 * v)).astype(np.uint8).tobytes()).decode()


def _strip(raw):
    """Хвиля як картинка 180×1: її читає шейдер корони."""
    import base64
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.frombytes("L", (BARS, 1), raw).convert("RGB").save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _calm():
    """Спокійна хвиля, коли справжньої немає: порожня черга, пост без пісні або немає ffmpeg."""
    import math

    return _strip(bytes(int(255 * (.12 + .30 * abs(math.sin(i * .31) * .5 + math.sin(i * .83 + 1) * .32 + math.sin(i * 2.1) * .18))) for i in range(BARS)))


def wave(folder):
    """-> (картинка хвилі або "", чи ще рахується). Рахується у фоні один раз, далі — з пам'яті програми."""
    import base64
    import threading

    import library
    import media
    import memo

    songs = frame.glob(folder, "*.mp3")
    path = next((s for s in songs if not library.is_8d(s.name)), songs[0] if songs else None)
    if path is None:
        return "", False
    got = memo.get("crown", path)
    if got is not None:
        return (_strip(base64.b64decode(got)) if got else ""), False
    if not media.ffmpeg_path():  # не запам'ятовуємо: ffmpeg можуть поставити потім
        return "", False
    key = memo.key("crown", path)
    if key in _WAVES["busy"]:
        return "", True
    _WAVES["busy"].add(key)

    def run():
        try:
            memo.put("crown", path, _measure(path))
        except Exception as e:
            from applog import get_logger

            get_logger().info("Хвиля пісні %s: %s", path, e)
            memo.put("crown", path, "")
        finally:
            _WAVES["busy"].discard(key)

    threading.Thread(target=run, name="mlf-crown", daemon=True).start()
    return "", True


def _next(nxt, now, last):
    ts = int(nxt["dt"].timestamp() * 1000)
    pic, wait = wave(nxt["folder"])
    start = int(last.timestamp() * 1000) if last and last < nxt["dt"] else ts - 86400000
    return {"ts": ts, "title": _title(nxt["folder"]), "when": _when(nxt["dt"], now), "via": nxt["via"], "from": start, "wave": pic, "wait": wait}


@frame.whole
def state():
    import appsettings as A
    import insights
    import stats

    S = A.load()
    d = stats.collect(sizes=False)
    now = d["now"]
    h = _heavy(now)
    up = d["upcoming"]
    ahead = [u for u in up if u["dt"] >= now - timedelta(minutes=1)] or up
    nxt = ahead[0] if ahead else None
    left_today = sum(1 for u in up if u["dt"].date() == now.date() and u["dt"] > now)
    planned_days = {u["dt"].date() for u in up if now.date() < u["dt"].date() <= now.date() + timedelta(days=7)}
    subs = insights.subs_series(A.load_state())[-30:]
    last = d["last"]["dt"] if d.get("last") else None
    if len(subs) > 1:
        area = {"title": "Підписники", "value": subs[-1][1], "pts": [v for _, v in subs], "d": _trend(subs[-1][1], subs[0][1]),
                "diff": subs[-1][1] - subs[0][1], "tip": f"За {len(subs)} дн.", "days": [f"{x[8:10]}.{x[5:7]}" for x, _ in subs]}
    else:
        pts = [n for _, n in d["per_day"]]
        area = {"title": "Пости за 14 днів", "value": sum(pts), "pts": pts, "d": _trend(sum(pts[7:]), sum(pts[:7])),
                "diff": sum(pts[7:]) - sum(pts[:7]), "tip": "Цей тиждень проти минулого", "days": [f"{x:%d.%m}" for x, _ in d["per_day"]]}
    return {
        "ok": True, "now": int(now.timestamp() * 1000), "status": _status(S, d), "h": h, "area": area,
        "tg": d["tg_count"], "queue": d["queue_count"], "no_time": d["no_time"], "total": d["total"],
        "today": d["today"], "today_all": d["today"] + left_today, "week_days": len(planned_days),
        "next": _next(nxt, now, last) if nxt else None, "wave": _calm(), "last": int(last.timestamp() * 1000) if last else 0,
        "ready": sum(1 for u in up if u["dt"] > now), "all": d["queue_count"] + d["tg_count"],
        "up": [{"id": u["folder"].name, "title": _title(u["folder"]), "when": _when(u["dt"], now), "via": u["via"]} for u in ahead[:40]],
    }


def handle(data):
    op = data.get("op")
    if op == "assets":
        import globe_data

        return {"ok": True, **globe_data.assets()}
    return state()


def register():
    import audioserve

    audioserve.on_json("sb", handle)


def render(S, pages, back, channel="", on_kiosk=None, kiosk=False):
    """pages — [(ключ, назва)] пунктів меню; back — назва сторінки, куди веде «←»."""
    import html
    import json

    import streamlit as st
    import streamlit.components.v1 as components

    import audioserve
    import globe_data
    import playerbar
    import space_style
    import standbystudio_ui
    import ui

    register()
    try:
        import lan

        lan_on = lan.is_open(st.get_option("server.address")) and bool(S.get("lan_access"))
    except Exception:
        lan_on = False
    port = audioserve.ensure(lan=lan_on)
    pal = playerbar.palette(S)
    if S.get("ui_style", "space") != "space" or S.get("mode") != "dark":  # сам екран завжди темний, як космос
        dark = space_style.tokens({"mode": "dark"})
        pal.update(text=dark["text"], muted=dark["muted"], line=dark["line"], fill=dark["card2"], bg=dark["card"])
    conf = {
        "port": int(port), "key": audioserve.KEY, "pages": [[k, n] for k, n in pages], "back": back,
        "name": str(S.get("tag_artist") or "Music L.F.")[:22], "chan": str(channel or ""), "logo": ui.logo_uri(),
        "still": bool(S.get("lite_mode")) or not S.get("ui_motion", True), "refresh": REFRESH_KEY, "kiosk": KIOSK_KEY,
        "is_kiosk": bool(kiosk),
    }
    body = (standbystudio_ui.PAGE.replace("__FONT__", globe_data.font_css())
            .replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items()))
            .replace("__CONF__", json.dumps(conf, ensure_ascii=False).replace("</", "<\\/")))
    components.html(body, height=820, scrolling=False)
    st.markdown(standbystudio_ui.HOST_CSS + '<div class="css-only"></div>', unsafe_allow_html=True)
    if S.get("ui_style", "space") == "space" and S.get("mode") != "dark":
        st.markdown(standbystudio_ui.DARK_RAIL_CSS + '<div class="css-only"></div>', unsafe_allow_html=True)
    with st.container(key="sbx_box"):
        st.button("refresh", key=REFRESH_KEY)
        st.button("kiosk", key=KIOSK_KEY, on_click=on_kiosk)
