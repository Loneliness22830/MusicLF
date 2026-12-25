"""Черга — вікно в стилі «Пакетно»: ліворуч усі пости (черга програми й відкладене в Telegram,
згруповано за днями), праворуч вибраний пост — відео (переглядається), пісні (слухаються), підпис
(можна змінити), час і дії. Логіка — тут; вікно працює через audioserve (POST /j/<ключ>/qs).
Старий вигляд Черги (з усіма інструментами) лишається — кнопка над вікном.
"""
import threading
import time
from datetime import datetime
from pathlib import Path

import library
from applog import get_logger

log = get_logger()
JOB = {"job": None, "msg": None}
_LOCK = threading.RLock()
TG_OK = {"ok": False}


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M") if dt else None


def _songs(folder):
    import batchstudio as bs
    import sender

    out = []
    for s in sorted(Path(folder).glob("*.mp3")):
        if ".tmp." in s.name:
            continue
        try:
            t, a = sender._audio_meta(s)
        except Exception:
            t, a = s.stem, ""
        out.append({"t": t, "a": a, "u": bs._reg(s), "c": bs._cover(s), "n": s.name,
                    "e8": library.is_8d(s.name) or library.is_8d(f"{t}.mp3"), "d": _dur(s)})
    return out


def _dur(path):
    try:
        from mutagen.mp3 import MP3

        return int(MP3(str(path)).info.length)
    except Exception:
        return 0


def _post(folder, kind, dt, now):
    import batchstudio as bs
    import botconfig
    import sender
    from queueutil import get_target, post_uid
    from scheduler import get_error

    vids = sorted(Path(folder).glob("video*.mp4"))
    v = vids[0] if vids else None
    try:
        cap_file = (Path(folder) / "caption.txt").read_text(encoding="utf-8").strip()
    except OSError:
        cap_file = ""
    try:
        caption = sender.extra_caption(folder)
    except Exception:
        caption = cap_file
    target = get_target(folder)
    if v is not None:
        bs._want_probe([v])
    return {
        "id": post_uid(folder) if kind == "queue" else "tg:" + Path(folder).name,
        "name": Path(folder).name, "kind": kind, "dt": _iso(dt), "late": bool(dt and dt < now and kind == "queue"),
        "err": (get_error(folder) or "") if kind == "queue" else "",
        "target": target, "tname": botconfig.target_name(target) if target else "",
        "video": bs._reg(v) if v else "", "vpath": str(v) if v else "", "probe": bs.probe(v) if v else None,
        "songs": _songs(folder), "caption": caption, "own_caption": bool(cap_file),
    }


def state():
    from poster import list_queue
    from scheduler import get_schedule

    now = datetime.now()
    items = []
    for f in list_queue():
        try:  # пост міг саме цієї миті вийти й переїхати в архів — просто пропускаємо
            items.append(_post(f, "queue", get_schedule(f), now))
        except (OSError, ValueError):
            continue
    try:
        import tg_schedule

        for f, dt, _ in tg_schedule.list_scheduled():
            if dt and dt >= now:
                try:
                    items.append(_post(f, "tg", dt, now))
                except (OSError, ValueError):
                    continue
    except Exception:
        pass
    return {"ok": True, "items": items, "job": JOB["job"], "msg": JOB["msg"], "tg_ok": bool(TG_OK["ok"]),
            "now": _iso(now)}


def _folder(pid):
    from queueutil import find_by_uid

    if not pid or str(pid).startswith("tg:"):
        return None
    return find_by_uid(pid)


def _tg_folder(pid):
    try:
        import tg_schedule

        name = str(pid)[3:]
        return next((f for f, _, _ in tg_schedule.list_scheduled() if f.name == name), None)
    except Exception:
        return None


def _bg(label, fn):
    with _LOCK:
        if JOB["job"]:
            return "Уже щось роблю — зачекай."
        JOB["job"] = {"label": label, "step": "Починаю…", "t0": time.time()}
        JOB["msg"] = None

    def run():
        try:
            kind, text = fn(lambda s: JOB["job"].update(step=str(s)) if JOB["job"] else None)
        except Exception as e:
            log.exception("Черга: %s", label)
            kind, text = "error", f"{label}: не вдалося — {e}"
        with _LOCK:
            JOB["job"] = None
            JOB["msg"] = {"kind": kind, "text": text, "t": time.time()}

    threading.Thread(target=run, name="mlf-qs-job", daemon=True).start()
    return ""


def _handle(data):
    import batchstudio as bs
    from queueutil import QUEUE_LOCK, renumber_queue
    from scheduler import clear_schedule, delete_post, get_schedule, set_schedule, swap_posts

    op, pid = data.get("op"), data.get("id")
    msg = ""
    if op == "state":
        return state()
    if op == "seen":
        JOB["msg"] = None
        return {"ok": True}
    if op == "probe":
        return {"ok": True, "probe": {p: bs.probe(Path(p)) for p in data.get("paths", []) if p}}
    if op == "vplay":
        path = Path(str(data.get("path", "")))
        roots = [library.BASE.resolve()]
        if not path.is_file() or not any(r in path.resolve().parents for r in roots):
            return {"ok": False, "msg": "відео вже немає"}
        try:
            import tgview

            play = tgview.playable(path)
        except Exception:
            play = path
        return {"ok": True, "u": bs._reg(play)}
    if op == "reveal":
        f = _folder(pid) or _tg_folder(pid)
        if f is None:
            return {"ok": False, "msg": "поста вже немає"}
        return {"ok": library.open_folder(f), "msg": str(f)}
    f = _folder(pid)
    if op == "time":
        if f is None:
            return {"ok": False, "msg": "цей пост уже не в черзі (або він у Telegram)"}
        v = str(data.get("dt") or "").strip()
        when = None
        if v:
            try:
                when = datetime.fromisoformat(v[:16].replace(" ", "T"))
            except ValueError:
                return {"ok": False, "msg": "Не зрозумів дату й час — обери ще раз."}
        with QUEUE_LOCK:
            if when:
                set_schedule(f, when)
            else:
                clear_schedule(f)
        msg = f"Пост №{f.name}: " + (when.strftime("%d.%m о %H:%M") if when else "без часу (за чергою)")
    elif op == "move":
        from poster import list_queue

        if f is None:
            return {"ok": False, "msg": "поста вже немає"}
        q = list_queue()
        i = next((k for k, x in enumerate(q) if x == f), None)
        j = (i or 0) + (1 if data.get("dir") == "down" else -1)
        if i is None or not 0 <= j < len(q):
            return state()
        swap_posts(q[i], q[j])
    elif op == "caption":
        if f is None:
            return {"ok": False, "msg": "поста вже немає"}
        text = str(data.get("text") or "").strip()
        p = f / "caption.txt"
        if text:
            p.write_text(text, encoding="utf-8")
            msg = "Підпис збережено."
        else:
            p.unlink(missing_ok=True)
            msg = "Підпис — стандартний."
    elif op == "trash":
        if f is None:
            return {"ok": False, "msg": "поста вже немає"}
        name = f.name
        delete_post(f)
        msg = f"Пост №{name} — у кошику (тиждень можна відновити)."
    elif op == "now":
        if f is None:
            return {"ok": False, "msg": "поста вже немає"}

        def go(step):
            from scheduler import SendError, send_folder

            try:
                send_folder(f, on_step=step)
                return "ok", f"Пост №{f.name} опубліковано!"
            except SendError as e:
                import humanize

                return "error", "Не вдалося опублікувати. " + " ".join(humanize.explain(e))

        msg = _bg(f"Публікую пост №{f.name}", go)
    elif op == "push":
        if f is None or not TG_OK["ok"]:
            return {"ok": False, "msg": "Telegram-акаунт не підключено"}
        dt = get_schedule(f)
        if not dt:
            return {"ok": False, "msg": "спершу постав час"}

        def go(step):
            import tg_schedule

            step("☁ Передаю в Telegram…")
            tg_schedule.push_post(f, dt)
            return "ok", f"Пост №{f.name} відкладено в Telegram на {dt:%d.%m о %H:%M} — вийде, навіть коли ПК вимкнений."

        msg = _bg(f"Передаю пост №{f.name} в Telegram", go)
    elif op == "pushall":
        if not TG_OK["ok"]:
            return {"ok": False, "msg": "Telegram-акаунт не підключено"}

        def go(step):
            import tg_schedule
            from poster import list_queue

            sent, bad = 0, []
            for x in list_queue():
                dt = get_schedule(x)
                if not dt:
                    continue
                step(f"☁ Пост №{x.name}…")
                try:
                    tg_schedule.push_post(x, dt, renumber=False)
                    sent += 1
                except Exception as e:
                    bad.append(f"№{x.name}: {e}")
            renumber_queue()
            return ("ok" if sent else "error"), f"Передано в Telegram: {sent}." + (" Не передано: " + "; ".join(bad[:3]) if bad else "")

        msg = _bg("Передаю пости в Telegram", go)
    else:
        return {"ok": False, "msg": "невідома дія"}
    out = state()
    if msg:
        out["note"] = msg
    return out


def handle(data):
    """Пост міг саме вийти (переїхати в архів) чи бути зміненим в іншому вікні — тоді просто свіжий список."""
    try:
        return _handle(data)
    except FileNotFoundError:
        out = state()
        out["note"] = "Цей пост уже вийшов або його перемістили — список оновлено."
        return out


def register():
    import audioserve

    audioserve.on_json("qs", handle)


def render(S, ok_tg=False):
    import html
    import json

    import streamlit as st
    import streamlit.components.v1 as components

    import audioserve
    import playerbar
    import queuestudio_ui

    TG_OK["ok"] = bool(ok_tg)
    register()
    try:
        import lan

        lan_on = lan.is_open(st.get_option("server.address")) and bool(S.get("lan_access"))
    except Exception:
        lan_on = False
    port = audioserve.ensure(lan=lan_on)
    pal = playerbar.palette(S)
    body = (queuestudio_ui.PAGE.replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items()))
            .replace("__PORT__", str(int(port))).replace("__KEY__", json.dumps(audioserve.KEY))
            .replace("__REFRESH__", json.dumps("qs_refresh")).replace("__MODE__", json.dumps(S.get("mode", "dark"))))
    import space_style
    components.html(space_style.skin(body, S), height=880, scrolling=False)
    st.markdown('<style>.st-key-qs_refresh { display: none !important; }</style><div class="css-only"></div>',
                unsafe_allow_html=True)
    st.button("refresh", key="qs_refresh")
