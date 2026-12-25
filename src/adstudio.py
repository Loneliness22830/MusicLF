"""Реклама — вікно в стилі «Пакетно».

Ідея сторінки з нуля: реклама в музичному каналі — це замовлення. Хтось платить, пост виходить
у вільне вікно між піснями, висить закріпленим N годин і зникає через M годин (формат «1/24»).
Тому вікно — менеджер замовлень:
  ліворуч  — усі рекламні пости: потребують уваги, заплановані за днями, зараз у каналі, архів, кошик;
  праворуч — редактор із живим прев'ю Telegram (оформлення виділенням, картинка, кнопки, формат),
             вибір часу з підказкою, де поруч музичні пости, і замовник / ціна / оплата;
  угорі    — скільки заплановано, скільки зараз у каналі й скільки заробив цього місяця.
Логіка публікації — ads.py (та сама, що в старому вигляді). Вікно говорить із програмою через
audioserve (POST /j/<ключ>/as). Старий вигляд лишається — кнопка над вікном.
"""
import base64
import json
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import ads
from applog import get_logger
import frame

log = get_logger()
JOB = {"job": None, "msg": None}
_LOCK = threading.RLock()
TG_OK = {"ok": False}
STUDIO_DRAFT = ads.DRAFT_DIR / "studio.json"
ISO = "%Y-%m-%dT%H:%M"
NEAR_MIN = 30  # реклама ближче за стільки хвилин до іншого поста — попередження

# Формат розміщення: (назва, закріпити, відкріпити через, прибрати через)
PRESETS = [
    ("plain", "Просто пост", False, 0, 0),
    ("1/24", "1/24", True, 1, 24),
    ("2/24", "2/24", True, 2, 24),
    ("1/47", "1/48", True, 1, 47),
    ("0/24", "24 год у стрічці", False, 0, 24),
    ("pin", "Закріп без строку", True, 0, 0),
]


def _iso(dt):
    return dt.strftime(ISO) if dt else ""


def _reg(path):
    import audioserve

    return f"/f/{audioserve.register(path)}/{Path(path).suffix.lstrip('.').lower() or 'bin'}"


def _body(htm):
    """HTML з ads.to_html -> HTML для прев'ю (спойлер, цитата, переноси, посилання в новому вікні)."""
    body = re.sub(r"\n?<blockquote>", "<blockquote>", htm)
    body = re.sub(r"</blockquote>\n?", "</blockquote>", body)
    body = body.replace('<span class="tg-spoiler">', '<span class="sp" title="Спойлер: розкриється по кліку">')
    body = re.sub(r'<a href="([^"]*)">', r'<a href="\1" data-url="\1">', body)
    return body.replace("\n", "<br>")


def _channel(target):
    import botconfig

    try:
        return botconfig.target_name(target)
    except Exception:
        return "Канал"


def _live(ad, now):
    """«Зараз у каналі»: опублікована, не прибрана і ще щось із нею станеться (або свіжа)."""
    if ad["status"] != "sent" or ad["deleted_at"]:
        return False
    sent = ads.parse_dt(ad["sent_at"])
    return bool(ad["pinned"] or ad["delete_at"] or (sent and now - sent < timedelta(hours=24)))


def _item(ad, now):
    photo = ads.photo_path(ad)
    sent = ads.parse_dt(ad["sent_at"])
    link = ads.message_link(ad["chat"], ad["message_id"]) if ad["status"] == "sent" and not ad["deleted_at"] else ""
    w = ads.when(ad)
    if ad["status"] == "sent":
        group = "live" if _live(ad, now) else "archive"
    elif ad["status"] == "scheduled":
        group = "up"
    else:
        group = "att"
    return {
        "id": ad["id"], "status": ad["status"], "group": group, "title": ads.title(ad, 80),
        "source": ad["source"], "note": ad["note"], "client": ad["client"], "price": ad["price"], "paid": ad["paid"],
        "photo": str(photo) if photo else "", "photo_u": _reg(photo) if photo else "",
        "buttons": ad["buttons"], "preview": ad["preview"], "silent": ad["silent"], "pin": ad["pin"],
        "unpin": ad["unpin_after_h"], "del": ad["delete_after_h"], "target": ad["target"], "tname": _channel(ad["target"]),
        "when": _iso(w), "sent_at": _iso(sent), "deleted_at": _iso(ads.parse_dt(ad["deleted_at"])),
        "pinned": ad["pinned"], "unpin_at": _iso(ads.parse_dt(ad["unpin_at"])), "delete_at": _iso(ads.parse_dt(ad["delete_at"])),
        "error": ad["error"], "warning": ad["warning"], "retry_at": _iso(ads.parse_dt(ad["retry_at"])),
        "tries": ad["auto_tries"], "link": link, "views": ad["views"], "views_at": ad["views_at"],
        "can_delete": bool(link and sent and now - sent < timedelta(hours=ads.DELETE_LIMIT_H)),
        "sort": _iso(w) if ad["status"] != "sent" else _iso(sent),
    }


def _busy(now):
    """Що ще виходить у найближчі 3 тижні: музичні пости (черга й Telegram) і реклама."""
    out = []
    try:
        from poster import list_queue
        from scheduler import get_schedule

        for f in list_queue():
            dt = get_schedule(f)
            if dt and dt >= now - timedelta(hours=1):
                out.append({"dt": _iso(dt), "kind": "post", "label": f"пост №{f.name}"})
    except Exception:
        pass
    try:
        import tg_schedule

        for f, dt, _ in tg_schedule.list_scheduled():
            if dt and dt >= now - timedelta(hours=1):
                out.append({"dt": _iso(dt), "kind": "tg", "label": f"☁ пост №{f.name}"})
    except Exception:
        pass
    for a in ads.upcoming():
        w = ads.when(a)
        if w:
            out.append({"dt": _iso(w), "kind": "ad", "label": "реклама: " + ads.title(a, 40), "id": a["id"]})
    horizon = _iso(now + timedelta(days=21))
    return sorted((b for b in out if b["dt"] <= horizon), key=lambda b: b["dt"])


def _money(items, now):
    month = now.strftime("%Y-%m")
    total = paid = 0.0
    n = 0
    for a in items:
        stamp = a["sent_at"] if a["status"] == "sent" else a["when"]
        if not stamp.startswith(month) or a["status"] in ("error", "missed"):
            continue
        p = ads.price_num(a)
        if p:
            n += 1
            total += p
            paid += p if a["paid"] else 0
    debt = sum(ads.price_num(a) for a in items if a["status"] == "sent" and not a["paid"])
    return {"month": total, "paid": paid, "n": n, "debt": debt}


def _trash():
    try:
        import trash

        return [{"slot": it["slot"].name, "label": it.get("label") or "реклама", "days": it.get("days_left", 0)}
                for it in trash.items() if it.get("kind") == "ad"][:30]
    except Exception:
        return []


def _draft():
    try:
        data = json.loads(STUDIO_DRAFT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    p = data.get("photo")
    if p and Path(p).is_file():
        data["photo_u"] = _reg(p)
    else:
        data["photo"], data["photo_u"] = "", ""
    return data


@frame.whole
def state():
    import botconfig

    now = datetime.now()
    every = ads.all_ads()
    items = [_item(a, now) for a in every]
    return {
        "ok": True, "items": items, "busy": _busy(now), "money": _money(every, now), "trash": _trash(),
        "draft": _draft(), "job": JOB["job"], "msg": JOB["msg"], "tg_ok": bool(TG_OK["ok"]),
        "configured": botconfig.is_configured(), "problem": "" if botconfig.is_configured() else botconfig.problem(),
        "test": botconfig.test_channel() is not None, "names": {"main": _channel("main"), "test": _channel("test")},
        "now": _iso(now), "presets": [list(p) for p in PRESETS], "unpin_h": ads.UNPIN_HOURS, "del_h": ads.DELETE_HOURS,
        "templates": _templates(), "caption_limit": ads.CAPTION_LIMIT, "text_limit": ads.TEXT_LIMIT,
    }


def _templates():
    return [[k, v] for k, v in ads.AD_TEMPLATES.items()]


def check(form):
    photo = bool(form.get("photo") and Path(str(form["photo"])).is_file())
    htm, length, limit, errors, warnings = ads.check(str(form.get("text") or ""), photo, form.get("buttons") or [])
    buttons, _ = ads.norm_buttons(form.get("buttons") or [])
    links = [{"label": re.sub(r"[*_+~|`]", "", lb), "url": norm or raw, "ok": bool(norm)}
             for lb, raw, norm, _, _ in ads.links(str(form.get("text") or ""))]
    return {"ok": True, "body": _body(htm), "length": length, "limit": limit, "errors": errors, "warnings": warnings,
            "buttons": buttons, "links": links}


def _fields(form, when):
    import botconfig

    pin = bool(form.get("pin"))
    return {
        "source": str(form.get("text") or ""), "note": " ".join(str(form.get("note") or "").split())[:300],
        "buttons": form.get("buttons") or [], "preview": bool(form.get("preview")), "silent": bool(form.get("silent")),
        "pin": pin, "unpin_after_h": int(form.get("unpin") or 0) if pin else 0, "delete_after_h": int(form.get("del") or 0),
        "when": when.strftime(ads.FMT), "target": form.get("target", "main") if botconfig.test_channel() is not None else "main",
        "client": " ".join(str(form.get("client") or "").split())[:80],
        "price": " ".join(str(form.get("price") or "").split())[:40], "paid": bool(form.get("paid")),
    }


def _photo_src(form):
    p = str(form.get("photo") or "")
    return p if p and Path(p).is_file() else None


def _save_photo(data_b64):
    raw = base64.b64decode(str(data_b64).split(",", 1)[-1])
    blob, ext = ads.prepare_photo(raw)
    ads.DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    for old in ads.DRAFT_DIR.glob("st_photo*"):
        old.unlink(missing_ok=True)
    dest = ads.DRAFT_DIR / f"st_photo_{int(time.time())}.{ext}"
    dest.write_bytes(blob)
    return dest


def _clone(ad):
    """Рекламу -> форма нової (картинка — копія в чернетці, щоб не чіпати оригінал)."""
    photo = ads.photo_path(ad)
    dest = ""
    if photo:
        import shutil

        ads.DRAFT_DIR.mkdir(parents=True, exist_ok=True)
        for old in ads.DRAFT_DIR.glob("st_photo*"):
            old.unlink(missing_ok=True)
        d = ads.DRAFT_DIR / f"st_photo_{int(time.time())}{photo.suffix.lower()}"
        shutil.copyfile(photo, d)
        dest = str(d)
    return {"text": ad["source"], "photo": dest, "buttons": ad["buttons"], "preview": ad["preview"], "silent": ad["silent"],
            "pin": ad["pin"], "unpin": ad["unpin_after_h"], "del": ad["delete_after_h"], "target": ad["target"],
            "client": ad["client"], "price": ad["price"], "paid": False, "note": ad["note"], "mode": "later"}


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
            log.exception("Реклама: %s", label)
            kind, text = "error", f"{label}: не вдалося — {e}"
        with _LOCK:
            JOB["job"] = None
            JOB["msg"] = {"kind": kind, "text": text, "t": time.time()}

    threading.Thread(target=run, name="mlf-as-job", daemon=True).start()
    return ""


def _open_url(url):
    url = str(url or "").strip()
    if not re.match(r"(?i)^(https?://|tg://)", url):
        return {"ok": False, "msg": "це не посилання"}
    import webbrowser

    webbrowser.open(url)
    return {"ok": True}


def handle(data):
    op, aid = data.get("op"), data.get("id") or None
    form = data.get("form") if isinstance(data.get("form"), dict) else {}
    msg = ""
    if op == "state":
        return state()
    if op == "seen":
        JOB["msg"] = None
        return {"ok": True}
    if op == "check":
        return check(form)
    if op == "draft":
        ads.DRAFT_DIR.mkdir(parents=True, exist_ok=True)
        keep = {k: form.get(k) for k in ("text", "photo", "buttons", "preview", "silent", "pin", "unpin", "del", "target",
                                         "mode", "date", "time", "client", "price", "paid", "note", "fmt")}
        STUDIO_DRAFT.write_text(json.dumps(keep, ensure_ascii=False), encoding="utf-8")
        return {"ok": True}
    if op == "photo":
        try:
            p = _save_photo(data.get("data", ""))
        except (ValueError, OSError) as e:
            return {"ok": False, "msg": f"Картинку не додано: {e}"}
        return {"ok": True, "path": str(p), "u": _reg(p)}
    if op == "openurl":
        return _open_url(data.get("url"))
    if op == "clone":
        ad = ads.load(aid)
        if not ad:
            return {"ok": False, "msg": "Цієї реклами вже немає."}
        f = _clone(ad)
        if f["photo"]:
            f["photo_u"] = _reg(f["photo"])
        return {"ok": True, "form": f}
    if op == "views":
        ad = ads.load(aid)
        if not ad or ad["status"] != "sent" or not ad["message_id"] or ad["deleted_at"] or not TG_OK["ok"]:
            return {"ok": True}
        try:
            import tg_schedule

            chat = int(ad["chat"]) if ad["chat"].lstrip("-").isdigit() else ad["chat"]
            v = tg_schedule.views(chat, [ad["message_id"]]).get(ad["message_id"])
        except Exception as e:
            log.info("Перегляди реклами %s: %s", aid, e)
            return {"ok": True}
        if v is not None:
            with ads.LOCK:
                cur = ads.load(aid)
                if cur:
                    cur.update(views=int(v), views_at=datetime.now().strftime(ads.STAMP))
                    ads.save(cur)
        return state()
    if op == "restore":
        import trash

        slot = next((it["slot"] for it in trash.items() if it.get("kind") == "ad" and it["slot"].name == data.get("slot")), None)
        if slot is None:
            return {"ok": False, "msg": "У кошику цього вже немає."}
        trash.restore(slot)
        msg = "Рекламу відновлено."
    elif op == "save":  # запланувати нову або зберегти зміни запланованої
        try:
            when = datetime.strptime(f"{form.get('date')}T{form.get('time')}", ISO)
        except (TypeError, ValueError):
            return {"ok": False, "msg": "Вкажи дату й час."}
        if when <= datetime.now():
            return {"ok": False, "msg": "Цей час уже минув — обери пізніший або «Зараз»."}
        errs = check(form)["errors"]
        if errs:
            return {"ok": False, "msg": errs[0]}
        ad = ads.store(_fields(form, when), _photo_src(form), ad_id=aid)
        if not aid:
            STUDIO_DRAFT.unlink(missing_ok=True)
        out = state()
        out["sel"] = ad["id"]
        out["note"] = f"Заплановано на {when:%d.%m о %H:%M}." if not aid else "Зміни збережено."
        return out
    elif op == "publish":  # нова чи редагована — опублікувати просто зараз
        errs = check(form)["errors"]
        if errs:
            return {"ok": False, "msg": errs[0]}
        ad = ads.store(_fields(form, datetime.now()), _photo_src(form), ad_id=aid, sending=True)
        if not aid:
            STUDIO_DRAFT.unlink(missing_ok=True)
        ad_id = ad["id"]

        def go():
            ok, m = ads.publish(ad_id, claimed=True)
            return ("ok" if m == "Опубліковано." else "warn", "Рекламу опубліковано. " + ("" if m == "Опубліковано." else m)) if ok \
                else ("error", f"Не вдалося опублікувати: {m}")

        msg = _bg("Публікую рекламу", go)
        out = state()
        out["sel"] = ad_id
        if msg:
            out["note"] = msg
        return out
    elif op == "now":
        ad = ads.load(aid)
        if not ad:
            return {"ok": False, "msg": "Цієї реклами вже немає."}

        def go():
            ok, m = ads.publish(aid)
            return ("ok", "Рекламу опубліковано.") if ok else ("error", f"Не вдалося: {m}")

        msg = _bg("Публікую рекламу", go)
    elif op == "meta":
        ads.set_meta(aid, **{k: data[k] for k in ("client", "price", "paid", "note") if k in data})
    elif op == "remove":
        try:
            ads.remove(aid)
        except ValueError as e:
            return {"ok": False, "msg": str(e)}
        msg = "Перенесено в кошик (7 днів можна відновити). З каналу нічого не прибрано."
    elif op == "unpin":
        def go():
            ok, m = ads.unpin(aid)
            return ("ok" if ok else "error", m if ok else f"Не вдалося відкріпити: {m}")

        msg = _bg("Відкріплюю", go)
    elif op == "chandel":
        def go():
            ok, m = ads.delete_from_channel(aid)
            return ("ok" if ok else "error", m if ok else f"Не вдалося прибрати: {m}")

        msg = _bg("Прибираю з каналу", go)
    elif op == "openlink":
        ad = ads.load(aid)
        link = ads.message_link(ad["chat"], ad["message_id"]) if ad else ""
        return _open_url(link) if link else {"ok": False, "msg": "посилання немає"}
    else:
        return {"ok": False, "msg": "невідома дія"}
    out = state()
    if msg:
        out["note"] = msg
    return out


def register():
    import audioserve

    audioserve.on_json("as", handle)


def render(S, ok_tg=False):
    import html

    import streamlit as st
    import streamlit.components.v1 as components

    import adstudio_ui
    import audioserve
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
    body = (adstudio_ui.PAGE.replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items()))
            .replace("__PORT__", str(int(port))).replace("__KEY__", json.dumps(audioserve.KEY))
            .replace("__REFRESH__", json.dumps("as_refresh")).replace("__MODE__", json.dumps(S.get("mode", "dark"))))
    import space_style
    components.html(space_style.skin(body, S), height=880, scrolling=False)
    st.markdown('<style>.st-key-as_refresh { display: none !important; }</style><div class="css-only"></div>',
                unsafe_allow_html=True)
    st.button("refresh", key="as_refresh")
