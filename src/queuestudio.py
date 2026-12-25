"""Черга — вікно в стилі «Пакетно»: ліворуч усі пости (черга програми й відкладене в Telegram,
згруповано за днями), праворуч вибраний пост — відео (переглядається), пісні (слухаються), підпис
(можна змінити), час і дії. Логіка — тут; вікно працює через audioserve (POST /j/<ключ>/qs).
Старий вигляд Черги (з усіма інструментами) лишається — кнопка над вікном.
"""
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import library
from applog import get_logger
import frame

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
    for s in frame.glob(folder, "*.mp3"):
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
    import songinfo

    return int(songinfo.get(path)["d"])


def _post(folder, kind, dt, now):
    import batchstudio as bs
    import botconfig
    import sender
    from queueutil import get_target, post_uid
    from scheduler import get_error

    vids = frame.glob(folder, "video*.mp4")
    v = vids[0] if vids else None
    try:
        if frame.has(folder, "caption.txt") is False:
            raise FileNotFoundError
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


@frame.whole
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
            kind, text, *more = fn(lambda s: JOB["job"].update(step=str(s)) if JOB["job"] else None)
        except Exception as e:
            log.exception("Черга: %s", label)
            kind, text, more = "error", f"{label}: не вдалося — {e}", []
        with _LOCK:
            JOB["job"] = None
            JOB["msg"] = dict(more[0] if more else {}, kind=kind, text=text, t=time.time())

    threading.Thread(target=run, name="mlf-qs-job", daemon=True).start()
    return ""


SHIFTS = (-7 * 1440, 7 * 1440 * 4)


def _many(data):
    """Дія над кількома вибраними постами. -> (текст, дані для «Скасувати» або None)."""
    from poster import list_queue
    from queueutil import QUEUE_LOCK, post_uid, renumber_queue
    from scheduler import clear_schedule, delete_post, get_schedule, scheduled_times, set_schedule

    import jobs
    import undo

    do, now = data.get("do"), datetime.now()
    want = {str(x) for x in data.get("ids") or []}
    with QUEUE_LOCK:
        mine = [f for f in list_queue() if post_uid(f) in want]
        if not mine:
            return "Цих постів уже немає в черзі.", None
        n, before, skipped = 0, undo.snap(mine), 0
        if do == "shift":
            step = timedelta(minutes=max(SHIFTS[0], min(SHIFTS[1], int(data.get("min") or 0))))
            for f in mine:
                dt = get_schedule(f)
                if dt and dt + step > now:
                    set_schedule(f, dt + step)
                    n += 1
                elif dt:
                    skipped += 1
            text = f"Час зсунуто: {_posts(n)}." + (f" Не чіпав {skipped}: опинились би в минулому." if skipped else "")
        elif do == "clear":
            for f in mine:
                if get_schedule(f):
                    clear_schedule(f)
                    n += 1
            text = f"Тепер без часу: {_posts(n)}."
        elif do == "spread":
            import appsettings as A

            mine.sort(key=lambda f: (get_schedule(f) is None, get_schedule(f) or now, f.name))
            own = {get_schedule(f) for f in mine}
            other = {get_schedule(f) for f in list_queue() if f not in mine}
            taken = (set(scheduled_times()) - own) | {t for t in other if t}
            start = max([now, *taken]) if data.get("after") else now
            slots = library.week_slots(A.load(), len(mine), start.date(), taken, now=start)
            if not slots:
                return "У розкладі немає годин: додай їх у Налаштування → Розклад.", None
            for f, dt in zip(mine, slots):
                set_schedule(f, dt)
                n += 1
            text = f"Розставлено: {_posts(n)}, з {slots[0]:%d.%m} по {slots[n - 1]:%d.%m}."
        elif do == "trash":
            slots = []
            for f in mine:
                if jobs.busy_prefix(":" + f.name):  # відео саме стискається
                    skipped += 1
                    continue
                try:
                    slot = delete_post(f, renumber=False)
                    slots += [slot] if slot else []
                except OSError as e:
                    log.warning("Пост %s не прибрано: %s", f.name, e)
                    skipped += 1
            renumber_queue()
            text = f"У кошику: {_posts(len(slots))}." + (f" Не вдалося прибрати {skipped}: файли зайняті." if skipped else "")
            return text, undo.offer(text, before, slots) if slots else None
        else:
            return "Невідома дія.", None
    return text, undo.offer(text, before) if n else None


def _posts(n):
    k = "пост" if n % 10 == 1 and n % 100 != 11 else "пости" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "постів"
    return f"{n} {k}"


def _push(ids=None):
    """Пости з часом — відкладеними в Telegram (ids — лише вибрані)."""
    def go(step):
        import tg_schedule
        from poster import list_queue
        from queueutil import post_uid, renumber_queue
        from scheduler import get_schedule

        sent, bad = 0, []
        for x in list_queue():
            dt = get_schedule(x)
            if not dt or (ids is not None and post_uid(x) not in ids):
                continue
            step(f"☁ Пост №{x.name}…")
            try:
                tg_schedule.push_post(x, dt, renumber=False)
                sent += 1
            except Exception as e:
                bad.append(f"№{x.name}: {e}")
        renumber_queue()
        return ("ok" if sent else "error"), f"Передано в Telegram: {sent}." + (" Не передано: " + "; ".join(bad[:3]) if bad else "")

    return _bg("Передаю пости в Telegram", go)


def _handle(data):
    import batchstudio as bs
    from queueutil import QUEUE_LOCK
    from scheduler import clear_schedule, delete_post, get_schedule, set_schedule, swap_posts

    import undo

    op, pid = data.get("op"), data.get("id")
    msg, back = "", None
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
        before = undo.snap([f])
        with QUEUE_LOCK:
            if when:
                set_schedule(f, when)
            else:
                clear_schedule(f)
        msg = f"Пост №{f.name}: " + (when.strftime("%d.%m о %H:%M") if when else "без часу (за чергою)")
        back = undo.offer(msg, before)
    elif op == "move":
        from poster import list_queue

        if f is None:
            return {"ok": False, "msg": "поста вже немає"}
        q = list_queue()
        i = next((k for k, x in enumerate(q) if x == f), None)
        j = (i or 0) + (1 if data.get("dir") == "down" else -1)
        if i is None or not 0 <= j < len(q):
            return state()
        before = undo.snap([q[i], q[j]])
        if swap_posts(q[i], q[j]):
            back = undo.offer(f"Пост №{q[i].name} тепер {'нижче' if j > i else 'вище'}: №{q[j].name}.", before)
    elif op == "caption":
        if f is None:
            return {"ok": False, "msg": "поста вже немає"}
        text = str(data.get("text") or "").strip()
        p = f / "caption.txt"
        before = undo.snap([f])
        if text:
            p.write_text(text, encoding="utf-8")
            msg = "Підпис збережено."
        else:
            p.unlink(missing_ok=True)
            msg = "Підпис — стандартний."
            back = undo.offer(msg, before) if before["caps"][0][1] else None
    elif op == "trash":
        if f is None:
            return {"ok": False, "msg": "поста вже немає"}
        name, before = f.name, undo.snap([f])
        slot = delete_post(f)
        msg = f"Пост №{name} — у кошику (тиждень можна відновити)."
        back = undo.offer(f"Пост №{name} у кошику.", before, [slot])
    elif op == "many":
        if data.get("do") == "push":
            if not TG_OK["ok"]:
                return {"ok": False, "msg": "Telegram-акаунт не підключено"}
            msg = _push({str(x) for x in data.get("ids") or []})
        else:
            msg, back = _many(data)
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
        msg = _push()
    else:
        return {"ok": False, "msg": "невідома дія"}
    out = state()
    if msg:
        out["note"] = msg
    if back:
        out["undo"] = back
    return out


def dropped(data):
    """Файли, перетягнуті у вікно програми. Лише звідти: через сторінку в браузері шляхи до файлів ПК не приймаються."""
    import quickpost

    paths = [str(p) for p in data.get("paths") or []]
    if data["op"] == "drop":  # спершу показуємо, що вийде
        return dict(quickpost.plan(paths), paths=paths)
    err = _bg("Створюю пости" if int(data.get("n") or 1) > 1 else "Створюю пост",
              lambda step: quickpost.make(paths, bool(data.get("auto")), bool(data.get("add8")), step))
    return dict(state(), **({"note": err} if err else {}))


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
