"""Історія — вікно в стилі «Пакетно».

Ідея сторінки з нуля: історія відповідає на два питання — «що вийшло» і «як зайшло».
  ліворуч  — опубліковані пости за днями (обкладинка, пісня, перегляди смужкою, позначки);
  праворуч — вибраний пост: відео й пісні (переглянути/послухати), підпис, перегляди, «паспорт»
             (як пост створювався й виходив) і дії: повторити, прибрати з каналу, не прибирати
             автоматично, папка, видалити з архіву;
  «Статистика» — календар місяця, найкращі години, топ тижня, виконавці, тижні, підписники,
             підпис А/Б, підсумок місяця картинкою, очистка архіву й журнал.
Вікно говорить із програмою через audioserve (POST /j/<ключ>/hs). Старий вигляд — кнопка над вікном.
"""
import calendar
import shutil
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import archive
import frame
import library
from applog import get_logger

log = get_logger()
JOB = {"job": None, "msg": None}
_LOCK = threading.RLock()
TG_OK = {"ok": False}
SKIP_ON_COPY = ("schedule.txt", "last_error.txt", "tg_info.json", "sent.json", "target.txt", "msgs.json", "views.json",
                "removed.json", "attempts.txt", "passport.json", ".pinned_best", ".keep_in_channel", ".caption_ab",
                ".hour_checked", ".video_dropped", ".post_id")


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M") if dt else ""


def _posts():
    import stats

    return stats.published_posts()


def _find(pid):
    return next((p for p in _posts() if p["folder"].name == str(pid)), None)


def _settings():
    import appsettings as A

    return A.load()


@frame.whole
def state():
    import insights

    S = _settings()
    now = datetime.now()
    items = []
    posts = _posts()
    facts, full = archive.several(posts)
    for p, a in zip(posts, facts):
        items.append({
            "id": p["folder"].name, "dt": _iso(p["dt"]), "via": p["via"], "title": a["title"],
            "views": a["views"], "removed": a["removed"], "keep": a["keep"], "best": a["best"], "test": a["test"],
            "in_chan": a["chan"],
        })
    st_ = __import__("appsettings").load_state()
    subs = insights.subs_series(st_)
    return {"ok": True, "items": items, "cw": not full, "job": JOB["job"], "msg": JOB["msg"], "tg_ok": bool(TG_OK["ok"]),
            "auto_del": int(S.get("channel_delete_days") or 0), "now": _iso(now),
            "subs": subs[-1][1] if subs else None, "subs_week": _subs_delta(subs, 7)}


def _subs_delta(subs, days):
    if len(subs) < 2:
        return None
    edge = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    old = [v for d, v in subs if d <= edge]
    return subs[-1][1] - (old[-1] if old else subs[0][1])


@frame.whole
def covers(ids):
    import batchstudio as bs

    out = {}
    posts = {p["folder"].name: p for p in _posts()}
    for pid in ids[:200]:
        p = posts.get(str(pid))
        if not p:
            out[pid] = ""
            continue
        a = archive.of(p)
        ok, c = bs.cover(p["folder"] / a["songs"][0]) if a["songs"] else (True, "")
        if not ok:  # ще малюється — вікно спитає про цей пост за мить
            continue
        if not c:  # без обкладинки — кадр із відео (якщо вже готовий)
            v = p["folder"] / a["video"] if a["video"] else None
            pr = bs.probe(v) if v else None
            if v and pr is None:
                bs._want_probe([v])
            c = (pr or {}).get("th") or ""
        out[pid] = c
    return out


@frame.whole
def post(pid):
    import batchstudio as bs
    import insights
    import passport
    import queuestudio
    import sender
    from queueutil import get_target

    p = _find(pid)
    if not p:
        return {"ok": False, "msg": "Цього поста вже немає в архіві."}
    f = p["folder"]
    vids = sorted(f.glob("video*.mp4"))
    v = vids[0] if vids else None
    if v is not None:
        bs._want_probe([v])
    try:
        caption = (f / "caption.txt").read_text(encoding="utf-8").strip()
    except OSError:
        try:
            caption = sender.extra_caption(f)
        except Exception:
            caption = ""
    m = insights.msgs(f)
    link = ""
    if m and not insights.removed(f):
        import ads

        link = ads.message_link(str(m.get("chat", "")), (m.get("ids") or [0])[0])
    target = get_target(f)
    try:
        import botconfig

        tname = botconfig.target_name(target)
    except Exception:
        tname = ""
    return {"ok": True, "post": {
        "id": pid, "dt": _iso(p["dt"]), "via": p["via"], "video": bs._reg(v) if v else "", "vpath": str(v) if v else "",
        "probe": bs.probe(v) if v else None, "songs": queuestudio._songs(f), "caption": caption,
        "passport": passport.lines(f), "views": insights.views_of(f), "removed": insights.removed(f),
        "keep": (f / insights.KEEP_FILE).exists(), "in_chan": bool(m), "link": link, "tname": tname, "test": target == "test",
        "size": _human(_size(f)),
    }}


def _size(f):
    import stats

    try:
        return stats.dir_size(f)
    except Exception:
        return 0


def _human(n):
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.0f} {unit}" if unit in ("Б", "КБ") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} ГБ"


@frame.whole
def overview():
    """Дані для «Статистики»."""
    import appsettings as A
    import insights
    import stats

    S = A.load()
    posts = _posts()
    now = datetime.now()
    chan = S.get("tag_artist", "") if S.get("tag_artist_on") else ""
    out = {"ok": True}
    # календар поточного й попередніх місяців (до 6)
    months = []
    y, mth = now.year, now.month
    for _ in range(6):
        per = {}
        for p in posts:
            if p["dt"].year == y and p["dt"].month == mth:
                per[p["dt"].day] = per.get(p["dt"].day, 0) + 1
        months.append({"y": y, "m": mth, "first": calendar.monthrange(y, mth)[0], "days": calendar.monthrange(y, mth)[1],
                       "per": per, "title": f"{insights.MONTHS[mth]} {y}"})
        y, mth = (y, mth - 1) if mth > 1 else (y - 1, 12)
    out["months"] = months
    out["best_hours"] = [[h, round(v), n] for h, v, n in insights.best_hours(posts)[:5]]
    out["top"] = [[p["folder"].name, f"{p['dt']:%d.%m %H:%M}", stats.summary(p["folder"]), v] for p, v in insights.top(posts, days=7)]
    out["top30"] = [[p["folder"].name, f"{p['dt']:%d.%m %H:%M}", stats.summary(p["folder"]), v] for p, v in insights.top(posts, days=30)]
    out["artists"] = [[a, c, round(v) if v else None] for a, c, v in insights.artists(posts, chan)[:8]]
    out["weeks"] = [[f"{d:%d.%m}", c, v] for d, c, v in insights.weekly(posts, weeks=10, now=now)]
    out["subs"] = [[d, v] for d, v in insights.subs_series(A.load_state())[-30:]]
    ab = insights.ab_result(posts)
    out["ab"] = insights.ab_verdict(ab) if ab else ""
    out["viewed"] = len(insights.with_views(posts))
    out["archive"] = {"n": len(posts), "size": _human(sum(_size(p["folder"]) for p in posts[:400]))}
    out["log"] = __import__("applog").tail(120)
    return out


def _again(p, month):
    import library as lib
    from queueutil import QUEUE_LOCK, next_free_name
    from scheduler import scheduled_times, set_schedule

    with QUEUE_LOCK:
        dest = next_free_name()
        shutil.copytree(p["folder"], dest, ignore=shutil.ignore_patterns(*SKIP_ON_COPY))
    try:
        import passport

        passport.created(dest, f"повтором поста від {p['dt']:%d.%m.%Y}")
    except Exception:
        pass
    if not month:
        return f"Скопійовано в чергу як пост №{dest.name}. Час і канал — у «Черзі»."
    want = max(p["dt"] + timedelta(days=30), datetime.now() + timedelta(hours=1)).replace(second=0, microsecond=0)
    taken = set(scheduled_times())
    if want in taken:
        slots = lib.week_slots(_settings(), 1, want.date(), taken, now=want)
        want = slots[0] if slots else want
    set_schedule(dest, want)
    return f"Пост повториться {want:%d.%m о %H:%M} (у черзі як №{dest.name})."


def _bg(label, fn):
    with _LOCK:
        if JOB["job"]:
            return "Уже щось роблю — зачекай."
        JOB["job"] = {"label": label, "step": "Зв'язуюся з Telegram…", "t0": time.time()}
        JOB["msg"] = None

    def run():
        try:
            kind, text = fn()
        except Exception as e:
            log.exception("Історія: %s", label)
            try:
                import humanize

                text = f"{label}: не вдалося. " + " ".join(humanize.explain(e))
            except Exception:
                text = f"{label}: не вдалося — {e}"
            kind = "error"
        with _LOCK:
            JOB["job"] = None
            JOB["msg"] = {"kind": kind, "text": text, "t": time.time()}

    threading.Thread(target=run, name="mlf-hs-job", daemon=True).start()
    return ""


def handle(data):
    import insights

    op, pid = data.get("op"), data.get("id")
    msg = ""
    if op == "state":
        return state()
    if op == "seen":
        JOB["msg"] = None
        return {"ok": True}
    if op == "covers":
        return {"ok": True, "covers": covers(list(data.get("ids") or []))}
    if op == "post":
        return post(pid)
    if op == "overview":
        return overview()
    if op == "probe":
        import batchstudio as bs

        return {"ok": True, "probe": {p: bs.probe(Path(p)) for p in data.get("paths", []) if p}}
    if op == "vplay":
        import batchstudio as bs

        path = Path(str(data.get("path", "")))
        if not path.is_file() or library.BASE.resolve() not in path.resolve().parents:
            return {"ok": False, "msg": "відео вже немає"}
        try:
            import tgview

            play = tgview.playable(path)
        except Exception:
            play = path
        return {"ok": True, "u": bs._reg(play)}
    if op == "openlink":
        p = _find(pid)
        r = post(pid) if p else {}
        link = (r.get("post") or {}).get("link")
        if not link:
            return {"ok": False, "msg": "посилання немає"}
        import webbrowser

        webbrowser.open(link)
        return {"ok": True}
    if op == "reveal":
        p = _find(pid)
        return {"ok": bool(p) and library.open_folder(p["folder"])} if p else {"ok": False, "msg": "поста вже немає"}
    p = _find(pid) if pid else None
    if op in ("again", "month"):
        if not p:
            return {"ok": False, "msg": "поста вже немає"}
        msg = _again(p, op == "month")
    elif op == "keep":
        if not p:
            return {"ok": False, "msg": "поста вже немає"}
        k = p["folder"] / insights.KEEP_FILE
        if data.get("on"):
            k.write_text("1", encoding="utf-8")
            msg = "Цей пост лишиться в каналі, навіть коли інші прибираються автоматично."
        else:
            k.unlink(missing_ok=True)
            msg = "Пост знову прибиратиметься автоматично, як інші."
        archive.touched(p["folder"])
    elif op == "chan":
        if not p:
            return {"ok": False, "msg": "поста вже немає"}
        folder = p["folder"]

        def go():
            insights.remove_from_channel(folder)
            return "ok", "Пост прибрано з каналу."

        msg = _bg("Прибираю пост із каналу", go)
    elif op == "delete":
        if not p:
            return {"ok": False, "msg": "поста вже немає"}
        import stats
        import trash

        trash.put_post(p["folder"], stats.summary(p["folder"])[:60])
        stats.clear_caches()
        msg = "Пост прибрано з архіву в кошик (7 днів можна відновити). Канал не змінився."
    elif op == "views":
        if not TG_OK["ok"]:
            return {"ok": False, "msg": "Перегляди бачить лише Telegram-акаунт — його не підключено."}

        def go():
            n, err = insights.refresh()
            return ("error", err) if err else ("ok", f"Оновлено переглядів: {n}.")

        msg = _bg("Оновлюю перегляди", go)
    elif op == "cleanup":
        import stats

        days = max(7, int(data.get("days") or 90))
        old = [x for x in _posts() if x["dt"] < datetime.now() - timedelta(days=days)]
        if not data.get("go"):
            return {"ok": True, "count": len(old), "size": _human(sum(_size(x["folder"]) for x in old))}
        for x in old:
            shutil.rmtree(x["folder"], ignore_errors=True)
        stats.clear_caches()
        msg = f"Видалено з архіву постів: {len(old)}."
    elif op == "export":
        import csv

        import stats

        out = library.BASE / "history.csv"
        with open(out, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["Дата", "Час", "Спосіб", "Перегляди", "Вміст"])
            for x in _posts():
                w.writerow([x["dt"].strftime("%d.%m.%Y"), x["dt"].strftime("%H:%M"), x["via"],
                            insights.views_of(x["folder"]) or "", stats.summary(x["folder"])])
        library.open_folder(library.BASE)
        return {"ok": True, "note": f"Збережено history.csv у папці програми ({len(_posts())} постів)."}
    elif op == "month_png":
        import appsettings as A
        import imagecards

        S = A.load()
        y, m = int(data.get("y")), int(data.get("m"))
        chan = S.get("tag_artist", "") if S.get("tag_artist_on") else ""
        d = insights.month(_posts(), A.load_state(), y, m, chan)
        out = library.BASE / f"pidsumok-{y}-{m:02d}.png"
        out.write_bytes(imagecards.month_report(d, S["accent"], S.get("sig_text") or "Music L.F."))
        library.open_folder(library.BASE)
        return {"ok": True, "note": f"Картинку {out.name} збережено в папці програми."}
    else:
        return {"ok": False, "msg": "невідома дія"}
    out = state()
    if msg:
        out["note"] = msg
    return out


def register():
    import audioserve

    audioserve.on_json("hs", handle)


def render(S, ok_tg=False):
    import html
    import json

    import streamlit as st
    import streamlit.components.v1 as components

    import audioserve
    import historystudio_ui
    import playerbar

    TG_OK["ok"] = bool(ok_tg)
    register()
    try:
        import lan

        lan_on = lan.is_open(st.get_option("server.address")) and bool(S.get("lan_access"))
    except Exception:
        lan_on = False
    port = audioserve.ensure(lan=lan_on)
    pal = playerbar.palette(S)
    body = (historystudio_ui.PAGE.replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items()))
            .replace("__PORT__", str(int(port))).replace("__KEY__", json.dumps(audioserve.KEY))
            .replace("__REFRESH__", json.dumps("hs_refresh")).replace("__MODE__", json.dumps(S.get("mode", "dark"))))
    import space_style
    components.html(space_style.skin(body, S), height=880, scrolling=False)
    st.markdown('<style>.st-key-hs_refresh { display: none !important; }</style><div class="css-only"></div>',
                unsafe_allow_html=True)
    st.button("refresh", key="hs_refresh")
