"""Окремий бот для прив'язаного чату коментарів. Не має доступу до публікацій.
Нові підключення вимкнено до явного запуску; режим журналу — типовий.
"""
import collections
import json
import re
import threading
import time
import unicodedata
import uuid
from datetime import datetime
from urllib.parse import urlsplit

import botconfig
import secretbox
from fsutil import atomic_write_text
from poster import BASE
from tgbot_lite import _request

CONFIG = BASE / "moderation.json"
HISTORY = BASE / "moderation_log.json"
RULES = "https://telegra.ph/Music-LF--Pravila-kanalu-01-01"
DEFAULT_CHANNEL = "@LonelinessMusicTikTok"
DEFAULT_WORDS = "блять, блядь, сука, нахуй, долбоєб, довбойоб"
DEFAULT_DOMAINS = "open.spotify.com, spotify.link, youtube.com, youtu.be, soundcloud.com, music.apple.com, deezer.com, tiktok.com"
LOCK = threading.RLock()
WAKE = threading.Event()
ST = {"state": "Вимкнено", "last": "", "thread": None, "received": 0,
      "last_message": "", "error": "", "processing_error": "", "diagnosis": "", "sent": ""}
MAX_LOG = 300
URL = re.compile(r"(?:https?://|www\.|t\.me/|telegram\.me/|discord\.gg/)[^\s<>]+", re.I)
SPECIAL = {"https://t.me/lonelinessmusictiktok", "https://t.me/ad_wmusicua", RULES.lower()}
ADMIN = {"creator", "administrator"}


def api(token, method, http_timeout=12, **args):
    return _request(token, method, args, http_timeout)


def _read(path, default):
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError("Неправильний формат даних модерації.")
        return d
    except FileNotFoundError:
        return default


def config():
    raw = _read(CONFIG, {})
    return dict(raw, token=secretbox.unprotect(raw.get("token_enc", "")),
                enabled=raw.get("enabled") is True, auto=raw.get("auto") is True,
                words=str(raw.get("words", DEFAULT_WORDS)),
                domains=str(raw.get("domains", DEFAULT_DOMAINS)))


def _save_config(c):
    raw = {k: v for k, v in c.items() if k != "token"}
    raw["token_enc"] = secretbox.protect(c.get("token", ""))
    atomic_write_text(CONFIG, json.dumps(raw, ensure_ascii=False, indent=2))


def store():
    d = _read(HISTORY, {"events": [], "offsets": {}})
    if not isinstance(d.get("events"), list) or not isinstance(d.get("offsets"), dict):
        raise ValueError("Неправильний формат журналу модерації.")
    return d


def _save_store(d):
    d["events"] = d["events"][-MAX_LOG:]
    atomic_write_text(HISTORY, json.dumps(d, ensure_ascii=False, indent=2))


def _scope(c):
    return (c.get("bot_id"), c.get("chat_id"))


def _key(c):
    return f"{c.get('bot_id')}:{c.get('chat_id')}"


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _parts(text):
    return [x.strip().casefold() for x in re.split(r"[,\n;]", text) if x.strip()]


def _normal(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _allowed(link, c):
    link = link.rstrip(".,!?:;)").casefold()
    if not link.startswith(("http://", "https://")):
        link = "https://" + link
    if link in SPECIAL:
        return True
    try:
        domain = urlsplit(link).hostname or ""
    except ValueError:
        return False
    return any(domain == d or domain.endswith("." + d) for d in _parts(c["domains"]))


def _links(m, text):
    out = URL.findall(text)
    for e in m.get("entities", []) + m.get("caption_entities", []):
        if e.get("type") == "text_link" and e.get("url"):
            out.append(str(e["url"]))
        elif e.get("type") == "url":
            try:
                start, length = int(e["offset"]), int(e["length"])
                value = text.encode("utf-16-le")[start * 2:(start + length) * 2].decode("utf-16-le")
                if value:
                    out.append(value)
            except (KeyError, ValueError, UnicodeError):
                pass
    return list(dict.fromkeys(out))


class Filter:
    def __init__(self):
        self.recent = {}
        self.rules_replies = {}
        self.ping_replies = {}
        self.roles = {}

    def classify(self, c, m, now=None, edited=False):
        now = now or time.time()
        uid = m["from"]["id"]
        text = str(m.get("text") or m.get("caption") or "")
        normalized = _normal(text)
        links = _links(m, text)
        external = any(not _allowed(x, c) for x in links)
        reasons = []
        if external:
            reasons.append("Стороннє посилання / можлива реклама")
        for word in _parts(c["words"]):
            if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", normalized):
                reasons.append("Слово зі списку образ / лайки")
                break
        if len(self.recent) > 2000 and uid not in self.recent:
            self.recent.clear()
        q = self.recent.setdefault(uid, collections.deque(maxlen=12))
        while q and now - q[0][0] > 60:
            q.popleft()
        # Редагування вже надісланого повідомлення не збільшує лічильник флуду.
        if not edited and not any(x[1] == m["message_id"] for x in q):
            q.append((now, m["message_id"], normalized))
        duplicate = bool(external and normalized and sum(x[2] == normalized for x in q) >= 3)
        flood = sum(now - x[0] <= 10 for x in q) >= 6
        if duplicate:
            reasons.append("Повторюваний спам із зовнішнім посиланням")
        if flood:
            reasons.append("Часті повідомлення / можливий флуд")
        return reasons, duplicate

    def is_admin(self, c, uid, fresh=False):
        key = (_scope(c), uid)
        found = self.roles.get(key)
        if not fresh and found and time.monotonic() - found[0] < 120:
            return found[1]
        status = api(c["token"], "getChatMember", chat_id=c["chat_id"], user_id=uid)["status"]
        if len(self.roles) > 2000:
            self.roles.clear()
        result = status in ADMIN
        self.roles[key] = (time.monotonic(), result)
        return result


FILTER = Filter()


def _validate(token, group=None):
    if not botconfig.valid_token(token):
        raise ValueError("Введи токен окремого бота від @BotFather.")
    main_token = botconfig.token()
    if main_token and token.split(":")[0] == main_token.split(":")[0]:
        raise ValueError("Потрібен інший бот, не бот публікації.")
    me = api(token, "getMe")
    if not me.get("is_bot"):
        raise ValueError("Це не Telegram-бот.")
    channel = botconfig.channel() or DEFAULT_CHANNEL
    channel_info = None
    try:
        channel_info = api(token, "getChat", chat_id=channel)
    except Exception:
        if not group:
            raise ValueError("Не вдалося знайти прив'язаний чат каналу. Вкажи його ID (-100…).") from None
    if channel_info and channel_info.get("type") != "channel":
        raise ValueError("Основний канал у налаштуваннях не є каналом Telegram.")
    linked = channel_info.get("linked_chat_id") if channel_info else None
    if group:
        group = str(group).strip()
        if not re.fullmatch(r"-100\d{5,}", group):
            raise ValueError("ID чату має починатися з -100.")
        group_id = int(group)
        if linked and group_id != linked:
            raise ValueError("Цей чат не прив'язаний до основного каналу.")
    elif linked:
        group_id = int(linked)
    else:
        raise ValueError("У каналу не знайдено чат коментарів. Вкажи його ID.")
    chat = api(token, "getChat", chat_id=group_id)
    if chat.get("type") != "supergroup" or not chat.get("linked_chat_id"):
        raise ValueError("Це має бути супергрупа, прив'язана до каналу.")
    if channel_info and chat["linked_chat_id"] != channel_info.get("id"):
        raise ValueError("Чат прив'язаний до іншого каналу.")
    rights = api(token, "getChatMember", chat_id=group_id, user_id=me["id"])
    if rights.get("status") not in ADMIN or not rights.get("can_delete_messages"):
        raise ValueError("Додай бота адміністратором чату з правом видаляти повідомлення.")
    return {"bot_id": me["id"], "username": me.get("username", ""), "chat_id": group_id,
            "chat_title": str(chat.get("title") or group_id), "can_restrict": bool(rights.get("can_restrict_members")),
            "linked_channel": chat["linked_chat_id"]}


def _process(c, upd, d, filt=FILTER):
    edited = "edited_message" in upd
    m = upd.get("message") or upd.get("edited_message") or {}
    u = m.get("from") or {}
    # Відповідаємо лише у прив'язаному чаті, ніколи на автоматично пересланий пост.
    if (m.get("chat", {}).get("id") != c.get("chat_id") or
            m.get("is_automatic_forward") or not m.get("message_id")):
        return
    ST.update(received=ST["received"] + 1, last_message=_now())
    now = time.time()
    when = m.get("edit_date" if edited else "date", 0)
    # Telegram і Windows можуть відрізнятися на кілька секунд.
    if when < c.get("since", now) - 120 or now - when > 48 * 3600:
        return
    text = str(m.get("text") or m.get("caption") or "")
    if not text:
        return
    sender = m.get("sender_chat") or {}
    uid = u.get("id")
    # Команди діагностики та правил працюють і від імені каналу / анонімного адміністратора.
    # Це НЕ дозволяє карати такі облікові записи.
    command = re.fullmatch(r"/(rules|ping)(?:@" + re.escape(c.get("username", "")) + r")?", text.strip(), re.I)
    if command:
        name = command.group(1).lower()
        key = ("chat", sender["id"]) if sender.get("id") else ("user", uid)
        rates = filt.rules_replies if name == "rules" else filt.ping_replies
        if (not edited and (sender.get("id") or (uid and not u.get("is_bot")))
                and abs(now - when) < 300 and now - rates.get(key, 0) >= 10):
            answer = ("Правила Music L.F.: " + RULES) if name == "rules" else "Модератор Music L.F. працює ✅"
            api(c["token"], "sendMessage", chat_id=c["chat_id"], text=answer,
                reply_parameters={"message_id": m["message_id"], "allow_sending_without_reply": False},
                link_preview_options={"is_disabled": True})
            if len(rates) > 1000:
                rates.clear()
            rates[key] = now
            ST["sent"] = _now()
        return
    # Адміністраторів, анонімних користувачів, ботів та повідомлення від імені каналу не санкціонуємо.
    if not uid or u.get("is_bot") or sender:
        return
    reasons, duplicate = filt.classify(c, m, now, edited)
    if not reasons:
        return
    # Якщо права користувача не вдалося перевірити, жодна санкція не виконується.
    try:
        if filt.is_admin(c, uid):
            return
    except Exception:
        reasons.append("Права учасника не перевірені")
        duplicate = False
    event = next((e for e in d["events"] if e["chat_id"] == c["chat_id"]
                  and e.get("bot_id") == c["bot_id"] and e["message_id"] == m["message_id"]), None)
    if event:
        if event["status"] == "pending":
            event.update(reasons=reasons, text=secretbox.mask(text)[:900])
        return
    e = {"id": uuid.uuid4().hex, "chat_id": c["chat_id"], "bot_id": c["bot_id"], "message_id": m["message_id"],
         "uid": uid, "user": str(u.get("username") and "@" + u["username"] or u.get("first_name") or uid)[:100],
         "text": secretbox.mask(text)[:900], "reasons": reasons, "when": _now(), "date": m.get("date", 0),
         "status": "pending"}
    d["events"].append(e)
    _save_store(d)  # записуємо до автоматичної дії; при помилці лишається на ручний розгляд
    if c.get("auto") and duplicate and not edited and 0 <= now - when <= 120 and when >= c.get("since", now):
        try:
            if not filt.is_admin(c, uid, fresh=True):
                api(c["token"], "deleteMessage", chat_id=c["chat_id"], message_id=m["message_id"])
                e.update(status="auto_deleted", action_at=_now())
                _save_store(d)
        except Exception:
            e["reasons"].append("Автовидалення не виконано; перевір вручну")


def _action(c, d, data):
    if data.get("confirmed") is not True:
        raise ValueError("Потрібне підтвердження.")
    e = next((x for x in d["events"] if x["id"] == data.get("id") and
              (x.get("bot_id"), x["chat_id"]) == _scope(c)), None)
    if not e:
        raise ValueError("Запис не належить цьому боту й чату.")
    op = data["op"]
    if op == "unban":
        if e["status"] != "banned":
            raise ValueError("Запис не містить блокування.")
        api(c["token"], "unbanChatMember", chat_id=c["chat_id"], user_id=e["uid"], only_if_banned=True)
        e.update(status="unbanned", action_at=_now())
        _save_store(d)
        return
    if e["status"] != "pending":
        raise ValueError("Цей запис уже розглянуто.")
    if op == "dismiss":
        e.update(status="dismissed", action_at=_now())
        _save_store(d)
        return
    if not c.get("token"):
        raise ValueError("Немає токена модератора.")
    if FILTER.is_admin(c, e["uid"], fresh=True):
        raise ValueError("Адміністратора не можна санкціонувати.")
    if op == "delete":
        if time.time() - e["date"] >= 48 * 3600:
            raise ValueError("Telegram не дозволяє видалити повідомлення старше 48 годин.")
        api(c["token"], "deleteMessage", chat_id=c["chat_id"], message_id=e["message_id"])
        status = "deleted"
    elif op == "warn":
        api(c["token"], "sendMessage", chat_id=c["chat_id"], text="Будь ласка, дотримуйся правил Music L.F.: " + RULES,
            reply_parameters={"message_id": e["message_id"], "allow_sending_without_reply": False},
            link_preview_options={"is_disabled": True})
        status = "warned"
    elif op == "mute":
        api(c["token"], "restrictChatMember", chat_id=c["chat_id"], user_id=e["uid"],
            permissions={"can_send_messages": False}, until_date=int(time.time()) + 3600)
        status = "muted"
    elif op == "ban":
        api(c["token"], "banChatMember", chat_id=c["chat_id"], user_id=e["uid"])
        status = "banned"
    else:
        raise ValueError("Невідома санкція.")
    e.update(status=status, action_at=_now())
    _save_store(d)


def _public(c, d):
    rows = [e for e in reversed(d["events"]) if (e.get("bot_id"), e["chat_id"]) == _scope(c)]
    return {"ok": True, "configured": bool(c.get("token") and c.get("chat_id")),
            "enabled": c["enabled"], "auto": c["auto"], "username": c.get("username", ""),
            "chat_id": str(c.get("chat_id") or ""), "chat_title": c.get("chat_title", ""),
            "can_restrict": bool(c.get("can_restrict")), "words": c["words"], "domains": c["domains"],
            "state": ST["state"] if c["enabled"] else "Вимкнено", "last": ST["last"],
            "received": ST["received"], "last_message": ST["last_message"], "error": ST["error"] or ST["processing_error"],
            "diagnosis": ST["diagnosis"], "sent": ST["sent"],
            "worker": bool(ST["thread"] and ST["thread"].is_alive()),
            "items": rows, "pending": sum(e["status"] == "pending" for e in rows)}


def handle(data):
    with LOCK:
        try:
            c, d = config(), store()
            op = data.get("op", "state")
            if op == "connect":
                if data.get("confirmed") is not True:
                    raise ValueError("Підтвердь підключення окремого бота.")
                token = str(data.get("token") or c.get("token") or "").strip()
                details = _validate(token, data.get("group"))
                c = dict(c, **details, token=token, enabled=False, auto=False)
                _save_config(c)
                ST.update(state="Готовий", last="", received=0, last_message="", error="", processing_error="", diagnosis="", sent="")
            elif op == "enable":
                if data.get("confirmed") is not True or not c.get("token") or not c.get("chat_id"):
                    raise ValueError("Підключи бота й підтвердь запуск.")
                details = _validate(c["token"], c["chat_id"])
                if (details["bot_id"], details["chat_id"]) != _scope(c):
                    raise ValueError("Бот або чат змінилися. Підключи знову.")
                c.update(details)
                if not c["enabled"]:
                    c.update(enabled=True, since=int(time.time()))
                _save_config(c)
                ST.update(state="Запускається", error="", processing_error="", diagnosis="")
                start_background()  # не залежить від того, чи запустився основний планувальник
            elif op == "disable":
                if data.get("confirmed") is not True:
                    raise ValueError("Підтвердь зупинку.")
                c.update(enabled=False, auto=False)
                _save_config(c)
            elif op == "diagnose":
                if not c.get("token") or not c.get("chat_id"):
                    raise ValueError("Спершу підключи бота.")
                details = _validate(c["token"], c["chat_id"])
                if (details["bot_id"], details["chat_id"]) != _scope(c):
                    raise ValueError("Бот або чат змінилися. Підключи знову.")
                hook = api(c["token"], "getWebhookInfo")
                if hook.get("url"):
                    ST["diagnosis"] = "У цього бота активний webhook. Telegram не дозволяє одночасно отримувати getUpdates. Вимкни стару інтеграцію в тому сервісі, де її підключав."
                else:
                    ST["diagnosis"] = "Токен, чат і право видаляти повідомлення підтверджено. Webhook відсутній."
                if c["enabled"]:
                    start_background()
            elif op == "test":
                if data.get("confirmed") is not True or not c.get("token") or not c.get("chat_id"):
                    raise ValueError("Підключи бота й підтвердь надсилання тесту.")
                api(c["token"], "sendMessage", chat_id=c["chat_id"],
                    text="🛡 Music L.F. — тест підключення модератора.",
                    link_preview_options={"is_disabled": True})
                ST["sent"] = _now()
                ST["diagnosis"] = "Тестове повідомлення надіслано до прив'язаного чату. Для перевірки прийому напиши /ping."
            elif op == "settings":
                if data.get("confirmed") is not True:
                    raise ValueError("Підтвердь налаштування.")
                words, domains = str(data.get("words", "")), str(data.get("domains", ""))
                if len(words) > 4000 or len(domains) > 2000:
                    raise ValueError("Забагато слів або доменів.")
                if any(not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,63}", x) for x in _parts(domains)):
                    raise ValueError("Дозволені домени зазначай без https:// та шляхів.")
                c.update(words=words, domains=domains, auto=data.get("auto") is True)
                _save_config(c)
                FILTER.recent.clear()
            elif op in ("dismiss", "delete", "warn", "mute", "ban", "unban"):
                _action(c, d, data)
            elif op == "state":
                if c["enabled"] and c.get("token") and c.get("chat_id"):
                    start_background()
            else:
                raise ValueError("Невідома дія модератора.")
            if op != "state":
                WAKE.set()
            return _public(c, d)
        except ValueError as e:
            return {"ok": False, "msg": secretbox.mask(str(e))}
        except Exception as e:
            return {"ok": False, "msg": _error(e)}


def _error(e):
    # Не повертаємо відповіді від сервера дослівно: у них можуть бути приватні дані.
    from tgbot_lite import TelegramConflictError, TelegramUnauthorizedError, TelegramForbiddenError, TelegramRetryAfter, TelegramBadRequest, TelegramNetworkError
    if isinstance(e, TelegramConflictError):
        if "webhook" in str(e).lower():
            return "Webhook активний: Telegram не дозволяє getUpdates. Вимкни стару інтеграцію."
        return "Конфлікт Telegram: цей токен уже опитується іншим процесом. Закрий інший екземпляр бота."
    if isinstance(e, TelegramUnauthorizedError):
        return "Telegram відхилив токен. Перевір токен у BotFather."
    if isinstance(e, TelegramForbiddenError):
        return "Telegram заборонив дію. Перевір, що бот є адміністратором чату коментарів."
    if isinstance(e, TelegramRetryAfter):
        return "Telegram тимчасово обмежив частоту запитів. Бот повторить спробу."
    if isinstance(e, TelegramBadRequest):
        return "Telegram відхилив запит. Перевір ID, права чату та доступність повідомлення."
    if isinstance(e, (TelegramNetworkError, OSError)):
        return "Немає зв'язку з Telegram або локальний файл недоступний."
    return "Дію не виконано. Перевір підключення, токен і права бота."


def _loop():
    while True:
        try:
            with LOCK:
                c = config()
                if not c["enabled"] or not c.get("token") or not c.get("chat_id"):
                    c = None
                else:
                    offset = store()["offsets"].get(_key(c), 0)
            if c is None:
                WAKE.wait(15)
                WAKE.clear()
                continue
            updates = api(c["token"], "getUpdates", http_timeout=20, offset=offset, limit=50, timeout=10,
                          allowed_updates=["message", "edited_message"])
            # Після паузи/переналаштування старий запит не має права виконувати дії.
            ST.update(state="Працює", last=_now(), error="")
            for u in updates or []:
                # Відпускаємо блокування між оновленнями, щоб вікно могло зупинити бота.
                with LOCK:
                    live = config()
                    if not live["enabled"] or _scope(live) != _scope(c) or live["token"] != c["token"]:
                        break
                    d = store()
                    off = int(u["update_id"]) + 1
                    if off <= d["offsets"].get(_key(live), 0):
                        continue
                    try:
                        _process(live, u, d)
                    except Exception as e:
                        ST.update(state="Деякі повідомлення не оброблено", processing_error=_error(e))
                    d["offsets"][_key(live)] = off
                    _save_store(d)
        except Exception as e:
            ST.update(state="Помилка зв’язку", error=_error(e))
            WAKE.wait(max(12, min(int(getattr(e, "retry_after", 12)), 300)))
            WAKE.clear()


def start_background():
    import moving
    with LOCK:
        if moving.moved_to():
            ST.update(state="Програму перенесено", error="Відкрий нову папку програми.")
            return
        if ST["thread"] and ST["thread"].is_alive():
            return
        ST["thread"] = threading.Thread(target=_loop, name="mlf-moderator", daemon=True)
        ST["thread"].start()
