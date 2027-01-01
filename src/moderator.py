"""Окремий бот для прив'язаного чату коментарів. Не має доступу до публікацій.
Нові підключення вимкнено до явного запуску; автоматичні попередження за лайку налаштовуються.
"""
import collections
import json
import hmac
import secrets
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
OLD_WORDS = "блять, блядь, сука, нахуй, долбоєб, довбойоб"
DEFAULT_WORDS = OLD_WORDS + ", бля, хуй, хуя, хуєвий, хуевый, пізда, пизда, піздець, пиздец, єбать, ебать, єбаний, ебаный, ёбаный, нахуя, долбоеб, долбоёб, fuck, fucking, fucker, motherfucker, shit, bitch"
DEFAULT_DOMAINS = "open.spotify.com, spotify.link, youtube.com, youtu.be, soundcloud.com, music.apple.com, deezer.com, tiktok.com"
LOCK = threading.RLock()
WAKE = threading.Event()
ST = {"state": "Вимкнено", "last": "", "thread": None, "received": 0,
      "last_message": "", "error": "", "processing_error": "", "diagnosis": "", "sent": ""}
MAX_LOG = 1000
STRIKE_LIMIT = 3
DEFAULT_MUTE = 15
PROFANITY = "Слово зі списку образ / лайки"
PAIR = {"code": "", "expires": 0., "scope": None}
REVIEW = {"pending", "warning_failed", "mute_failed", "warning_sending", "mute_sending"}
PRIVATE_RATES = {}
PRIVATE_PENDING = {}  # one pending action per paired administrator, never written to disk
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
    try:
        minutes = max(1, min(1440, int(raw.get("mute_minutes", DEFAULT_MUTE))))
    except (ValueError, TypeError):
        minutes = DEFAULT_MUTE
    admins = raw.get("private_admins", [])
    admins = [x for x in admins if type(x) is int and x > 0][:10] if isinstance(admins, list) else []
    return dict(raw, token=secretbox.unprotect(raw.get("token_enc", "")),
                enabled=raw.get("enabled") is True, auto=raw.get("auto") is True,
                auto_warn=raw.get("auto_warn", True) is True, mute_minutes=minutes, private_admins=admins,
                words=DEFAULT_WORDS if raw.get("words", OLD_WORDS) == OLD_WORDS else str(raw.get("words")),
                domains=str(raw.get("domains", DEFAULT_DOMAINS)))


def _save_config(c):
    raw = {k: v for k, v in c.items() if k != "token"}
    raw["token_enc"] = secretbox.protect(c.get("token", ""))
    atomic_write_text(CONFIG, json.dumps(raw, ensure_ascii=False, indent=2))


def store():
    d = _read(HISTORY, {"events": [], "offsets": {}})
    if not isinstance(d.get("events"), list) or not isinstance(d.get("offsets"), dict):
        raise ValueError("Неправильний формат журналу модерації.")
    d.setdefault("strikes", {})
    if not isinstance(d["strikes"], dict):
        raise ValueError("Неправильний формат попереджень.")
    if "sanctions" not in d:
        # Migrate retained histories from earlier releases, including active bans and mutes.
        d["sanctions"] = {}
        for e in d["events"]:
            uid, status = e.get("uid"), e.get("status")
            if not uid or not e.get("bot_id") or not e.get("chat_id"):
                continue
            c = {"bot_id": e["bot_id"], "chat_id": e["chat_id"]}
            key = _strike_key(c, uid)
            if status in ("muted", "auto_muted", "banned"):
                try:
                    until = int(datetime.fromisoformat(e.get("action_at") or e["when"]).timestamp()) + int(e.get("mute_minutes", 0))*60
                except (ValueError, TypeError, KeyError):
                    until = 0
                d["sanctions"][key] = {"uid": str(uid), "name": e["user"], "kind": "ban" if status == "banned" else "mute",
                                       "until": 0 if status == "banned" else until}
            elif status in ("unbanned", "unmuted"):
                d["sanctions"].pop(key, None)
    if not isinstance(d["sanctions"], dict):
        raise ValueError("Неправильний формат санкцій.")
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
                reasons.append(PROFANITY)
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



def _user_name(user):
    return secretbox.mask(str(user.get("username") and "@" + user["username"] or user.get("first_name") or user.get("id") or "Канал"))[:100]


def _command(text, username, private=False):
    """Recognize direct requests only; mentioning 'rules' in a sentence doesn't trigger a reply."""
    t = _normal(text).strip(" .!?…:;")
    t = re.sub(r"[, ]+будь ласка$", "", t)
    match = re.fullmatch(r"/([a-z]+)(?:@" + re.escape(username.casefold()) + r")?", t)
    if match:
        return match.group(1)
    if re.fullmatch(r"(?:rules|chat rules|channel rules|what are (?:the )?rules|правила(?: (?:чату|каналу|групи|спільноти))?|(?:де|які|дай|скинь|покажи|надішли) правила(?: (?:чату|каналу|групи|спільноти))?(?: будь ласка)?|правила чата)", t):
        return "rules"
    if private:
        return {"статус": "status", "журнал": "journal", "попередження": "warnings",
                "налаштування": "settings", "меню": "help", "допомога": "help", "команди": "help", "мути": "muted", "бани": "bans"}.get(t, "")
    return ""


def _audit(c, d, status, label, user="", uid=0, message_id=0, source="app"):
    e = {"id": uuid.uuid4().hex, "chat_id": c.get("chat_id"), "bot_id": c.get("bot_id"),
         "message_id": message_id, "uid": uid, "user": user or "Модератор",
         "text": "", "reasons": [label], "when": _now(), "date": int(time.time()),
         "status": status, "source": source, "kind": "audit", "action_at": _now()}
    d["events"].append(e)
    return e


def _step(event, action, success, detail=""):
    event.setdefault("actions", []).append({"at": _now(), "action": action,
                                            "ok": bool(success), "detail": detail})


def _strike_key(c, uid):
    return _key(c) + ":" + str(uid)


def _strike_rows(c, d):
    prefix = _key(c) + ":"
    return sorted([dict(v, uid=k[len(prefix):]) for k, v in d["strikes"].items()
                   if k.startswith(prefix) and isinstance(v, dict) and v.get("count", 0) > 0],
                  key=lambda x: (x["count"], x.get("last", "")), reverse=True)


def _sanction_set(c, d, uid, name, kind, until=0):
    d.setdefault("sanctions", {})[_strike_key(c, uid)] = {"uid": str(uid), "name": name, "kind": kind, "until": until}


def _sanction_rows(c, d):
    prefix = _key(c) + ":"
    now = time.time()
    return sorted([v for k, v in d.get("sanctions", {}).items()
                   if k.startswith(prefix) and isinstance(v, dict)
                   and (v.get("kind") == "ban" or not v.get("until") or v.get("until", 0) > now)],
                  key=lambda r: (r["kind"], r.get("until", 0)))


def _auto_warning(c, d, event, filt, manual=False):
    """One distinct recent violation = one warning. Reserve before sending, then persist results."""
    uid = event["uid"]
    try:
        if filt.is_admin(c, uid, fresh=True):
            event["status"] = "dismissed"
            _step(event, "Перевірка адміністратора", True, "Учасника не санкціоновано")
            _save_store(d)
            return
    except Exception:
        _step(event, "Перевірка прав учасника", False, "Потрібен ручний розгляд")
        _save_store(d)
        return
    key = _strike_key(c, uid)
    current = d["strikes"].get(key, {})
    count = min(STRIKE_LIMIT, int(current.get("count", 0)) + 1)
    event["status"] = "warning_sending"
    _step(event, "Надсилання автопопередження", True, "Запит розпочато")
    _save_store(d)
    try:
        reply = {"reply_parameters": {"message_id": event["message_id"], "allow_sending_without_reply": False}} if event.get("message_id") else {}
        prefix = f"{event['user']} · " if not event.get("message_id") else ""
        reason = "Дотримуйся правил спілкування." if manual else "Будь ласка, без лайки в коментарях."
        api(c["token"], "sendMessage", chat_id=c["chat_id"],
            text=f"⚠️ {prefix}Попередження {count}/{STRIKE_LIMIT}. {reason} "
                 f"Після {STRIKE_LIMIT} попереджень — обмеження на {c['mute_minutes']} хв.",
            link_preview_options={"is_disabled": True}, **reply)
    except Exception as ex:
        event.update(status="warning_failed", action_at=_now())
        _step(event, "Автопопередження", False, _error(ex))
        _save_store(d)
        return
    event.update(status="warned" if manual else "auto_warned", action_at=_now(), warning_count=count)
    d["strikes"][key] = {"count": count, "name": event["user"], "last": _now()}
    _step(event, "Автопопередження", True, f"{count}/{STRIKE_LIMIT}")
    ST["sent"] = _now()
    _save_store(d)
    if count < STRIKE_LIMIT:
        return
    event.update(status="mute_sending", mute_minutes=c["mute_minutes"])
    _step(event, "Автоматичний мут", True, "Запит розпочато")
    _save_store(d)
    try:
        # Fresh role check: a user may have become admin between the warning and mute.
        if filt.is_admin(c, uid, fresh=True):
            raise ValueError("Учасник тепер адміністратор.")
        until = int(time.time()) + c["mute_minutes"] * 60
        api(c["token"], "restrictChatMember", chat_id=c["chat_id"], user_id=uid,
            permissions={"can_send_messages": False}, until_date=until)
    except Exception as ex:
        event.update(status="mute_failed", action_at=_now())
        _step(event, "Автоматичний мут", False,
              str(ex) if isinstance(ex, ValueError) else _error(ex))
        # Do not reset the strikes if the API failed: user sees 3/3 and can resolve the permissions.
    else:
        event.update(status="auto_muted", action_at=_now())
        _sanction_set(c, d, uid, event["user"], "mute", until)
        _step(event, "Автоматичний мут", True, f"{c['mute_minutes']} хв; лічильник скинуто")
        d["strikes"].pop(key, None)
    _save_store(d)


# Telegram applies the group's default permissions after a restriction is lifted.
# All permission flags must be true to remove a per-user restriction.
UNRESTRICT = dict.fromkeys(("can_send_messages", "can_send_audios", "can_send_documents",
    "can_send_photos", "can_send_videos", "can_send_video_notes", "can_send_voice_notes",
    "can_send_polls", "can_send_other_messages", "can_add_web_page_previews",
    "can_change_info", "can_invite_users", "can_pin_messages", "can_manage_topics"), True)
USER_ACTIONS = {"user_warn": "Попередити", "user_unwarn": "Зняти одне попередження",
                "clear_strike": "Скинути всі попередження", "user_mute": "Замутити",
                "user_unmute": "Зняти мут / індивідуальні обмеження",
                "user_ban": "Заблокувати", "user_unban": "Розблокувати"}


def _uid(value):
    if isinstance(value, bool) or not re.fullmatch(r"[1-9][0-9]{0,15}", str(value or "")):
        raise ValueError("Вкажи числовий Telegram ID учасника.")
    n = int(value)
    if n >= (1 << 52):
        raise ValueError("Некоректний Telegram ID.")
    return n


def _resolve(c, d, value):
    value = str(value or "").strip()
    if value.startswith("@"):
        names = {int(e["uid"]) for e in d["events"] if e.get("uid") and
                 (e.get("bot_id"), e.get("chat_id")) == _scope(c) and
                 e.get("user", "").casefold() == value.casefold()}
        if len(names) != 1:
            raise ValueError("Нік не знайдено однозначно в журналі. Вкажи числовий ID.")
        uid = _uid(str(names.pop()))
        info = _user_info(c,d,uid)
        if info["name"].casefold() != value.casefold():
            raise ValueError("Нік змінився. Перевір користувача за числовим ID.")
        return uid
    return _uid(value)


def _user_info(c, d, uid):
    if not c.get("token") or not c.get("chat_id"):
        raise ValueError("Спочатку підключи бота.")
    member = api(c["token"], "getChatMember", chat_id=c["chat_id"], user_id=uid)
    if not isinstance(member, dict) or member.get("status") not in (ADMIN | {"member","restricted","left","kicked"}):
        raise ValueError("Telegram не повернув статус учасника.")
    user = member.get("user") or {}
    if user and user.get("id") != uid:
        raise ValueError("Telegram повернув іншого учасника.")
    entry = d["strikes"].get(_strike_key(c, uid), {})
    previous = next((e["user"] for e in reversed(d["events"]) if e.get("uid") == uid and
                     (e.get("bot_id"), e.get("chat_id")) == _scope(c)), str(uid))
    name = _user_name(user) if user else entry.get("name", previous)
    return {"uid": str(uid), "name": name, "status": member["status"], "admin": member["status"] in ADMIN,
            "bot": bool(user.get("is_bot")) or uid == c.get("bot_id"), "count": int(entry.get("count", 0)),
            "until": int(member.get("until_date") or 0),
            "muted": member["status"] == "restricted" and not member.get("can_send_messages", False),
            "restricted": member["status"] == "restricted", "banned": member["status"] == "kicked"}


def _sync_sanction(c,d,info):
    uid=int(info["uid"])
    key=_strike_key(c,uid)
    before=d["sanctions"].get(key)
    if info["banned"]:
        _sanction_set(c,d,uid,info["name"],"ban")
    elif info["restricted"]:
        _sanction_set(c,d,uid,info["name"],"mute",info["until"])
    else:
        d["sanctions"].pop(key,None)
    if before != d["sanctions"].get(key):
        _save_store(d)


def _member_action(c, d, op, uid, minutes=None, source="app", actor=None):
    info = _user_info(c, d, uid)
    if info["admin"] or info["bot"]:
        raise ValueError("Адміністраторів та ботів не можна санкціонувати.")
    if actor:
        rights = api(c["token"], "getChatMember", chat_id=c["chat_id"], user_id=actor)
        if rights.get("status") != "creator" and not (rights.get("status") == "administrator" and rights.get("can_restrict_members")):
            raise ValueError("Твій акаунт не має права обмежувати учасників.")
    key = _strike_key(c, uid)
    name = info["name"]
    if op in ("clear_strike", "user_unwarn"):
        n = info["count"]
        if not n:
            raise ValueError("Активних попереджень немає.")
        remain = 0 if op == "clear_strike" else n-1
        if remain:
            d["strikes"][key]["count"] = remain
        else:
            d["strikes"].pop(key, None)
        _audit(c,d,"strike_reset",f"Попередження: {n} → {remain}",name,uid,source=source)
    elif op == "user_warn":
        if info["status"] not in ("member", "restricted"):
            raise ValueError("Користувач не є учасником чату.")
        e = _audit(c,d,"pending","Ручне попередження",name,uid,source=source)
        _auto_warning(c,d,e,FILTER,manual=True)
        if e["status"] not in ("warned","auto_muted"):
            raise ValueError("Попередження або автоматичний мут не виконано. Дивись журнал.")
    else:
        rights = api(c["token"], "getChatMember", chat_id=c["chat_id"], user_id=c["bot_id"])
        if rights.get("status") != "creator" and not (rights.get("status") == "administrator" and rights.get("can_restrict_members")):
            raise ValueError("Бот не має права обмежувати учасників.")
        if op == "user_mute":
            if info["status"] not in ("member", "restricted"):
                raise ValueError("Користувач не є учасником чату.")
            minutes = c["mute_minutes"] if minutes is None else int(minutes)
            if not 1 <= minutes <= 1440:
                raise ValueError("Мут: від 1 до 1440 хвилин.")
            until = int(time.time()) + minutes*60
            api(c["token"],"restrictChatMember",chat_id=c["chat_id"],user_id=uid,
                permissions={"can_send_messages":False},until_date=until)
            _sanction_set(c,d,uid,name,"mute",until)
            d["strikes"].pop(key,None)
            _audit(c,d,"muted",f"Мут на {minutes} хв; лічильник скинуто",name,uid,source=source)
        elif op == "user_unmute":
            if not info["restricted"]:
                raise ValueError("У Telegram зараз немає індивідуальних обмежень цього учасника.")
            api(c["token"],"restrictChatMember",chat_id=c["chat_id"],user_id=uid,
                permissions=UNRESTRICT,use_independent_chat_permissions=True)
            d["sanctions"].pop(key,None)
            _audit(c,d,"unmuted","Індивідуальні обмеження знято; загальні правила чату діють",name,uid,source=source)
        elif op == "user_ban":
            if info["banned"]:
                raise ValueError("Цей користувач уже заблокований.")
            api(c["token"],"banChatMember",chat_id=c["chat_id"],user_id=uid)
            _sanction_set(c,d,uid,name,"ban")
            _audit(c,d,"banned","Користувача заблоковано",name,uid,source=source)
        elif op == "user_unban":
            if not info["banned"]:
                raise ValueError("У Telegram зараз немає бану для цього користувача.")
            api(c["token"],"unbanChatMember",chat_id=c["chat_id"],user_id=uid,only_if_banned=True)
            d["sanctions"].pop(key,None)
            _audit(c,d,"unbanned","Бан знято; користувач може приєднатися знову",name,uid,source=source)
        else:
            raise ValueError("Невідома дія.")
    _save_store(d)


def _action_label(op, info, minutes=None):
    label = f"{USER_ACTIONS[op]}: {info['name']} (ID {info['uid']})"
    if op == "user_mute": label += f" на {minutes} хв; попередження скинуться"
    if op == "user_warn": label += "; 3-тє попередження призводить до муту"
    if op == "user_ban": label += "; Telegram може видалити попередні повідомлення"
    if op == "user_unban": label += "; учасник зможе приєднатися знову"
    return label


def _dm(c, m, text, keyboard=False, confirm=None):
    fields = {"chat_id": m["chat"]["id"], "text": text[:4000],
              "link_preview_options": {"is_disabled": True}}
    if confirm:
        fields["reply_markup"] = {"keyboard": [[{"text": "/confirm " + confirm}, {"text": "/cancel"}]],
                                  "resize_keyboard": True, "one_time_keyboard": True}
    elif keyboard:
        fields["reply_markup"] = {"keyboard": [[{"text": "Статус"}, {"text": "Журнал"}],
                                                [{"text": "Попередження"}, {"text": "Налаштування"}],
                                                [{"text": "Мути"}, {"text": "Бани"}],
                                                [{"text": "Команди"}, {"text": "Правила чату"}, {"text": "Меню"}]],
                                  "resize_keyboard": True, "is_persistent": True}
    api(c["token"], "sendMessage", **fields)
    ST["sent"] = _now()


def _private(c, m, d, filt):
    user = m.get("from") or {}
    uid = user.get("id")
    text = str(m.get("text") or "").strip()
    if not uid or user.get("is_bot") or m.get("chat", {}).get("id") != uid or not text:
        return
    if abs(time.time() - m.get("date", 0)) > 300:
        return
    if len(PRIVATE_RATES) > 2000:
        PRIVATE_RATES.clear()
    pair = re.fullmatch(r"/start\s+(mod_[A-Za-z0-9_-]{14,32})", text)
    if pair:
        supplied = pair.group(1)
        valid = (PAIR["scope"] == _scope(c) and time.monotonic() < PAIR["expires"]
                 and hmac.compare_digest(PAIR["code"], supplied))
        # Pair code is never logged, copied into an event or accepted from a public chat.
        if valid and filt.is_admin(c, uid, fresh=True):
            admins = c["private_admins"]
            if uid not in admins:
                if len(admins) >= 10:
                    _dm(c, m, "Досягнуто ліміту доступів. Відклич зайві в MusicLF.")
                    return
                admins.append(uid)
            _save_config(c)
            PAIR.update(code="", expires=0., scope=None)
            _audit(c, d, "paired", "Приватний доступ підтверджено", _user_name(user), uid, source="private")
            _save_store(d)
            _dm(c, m, "✅ Доступ підтверджено. Приватне меню модератора.", keyboard=True)
        else:
            # Don't reveal whether the code or rights were incorrect; avoid reply spam.
            if time.monotonic() - PRIVATE_RATES.get(uid, -100) >= 10:
                PRIVATE_RATES[uid] = time.monotonic()
                _dm(c, m, "Доступ не підтверджено. Отримай новий код у MusicLF та переконайся, що ти адміністратор чату.")
                _audit(c,d,"private_denied","Відхилено спробу входу (без збереження коду)",source="private")
                _save_store(d)
        return
    if uid not in c["private_admins"]:
        if text == "/start" and time.monotonic() - PRIVATE_RATES.get(uid, -100) >= 10:
            PRIVATE_RATES[uid] = time.monotonic()
            _dm(c, m, "Приватне меню доступне лише авторизованим адміністраторам. Підключення — у MusicLF.")
            _audit(c,d,"private_denied","Приватний доступ не підтверджено",source="private")
            _save_store(d)
        return
    if not filt.is_admin(c, uid, fresh=True):
        # On a role change, persist revocation and require pairing again.
        PRIVATE_PENDING.pop((_scope(c),uid),None)
        c["private_admins"].remove(uid)
        _save_config(c)
        _audit(c, d, "revoked", "Адміністративні права в чаті втрачено; приватний доступ відкликано", _user_name(user), uid, source="private")
        _save_store(d)
        _dm(c, m, "Доступ відкликано: ти більше не адміністратор чату.")
        return
    # Never accept these administrative commands from public chat. Recheck actual
    # administrator rights on every confirmation and consume the nonce before the API call.
    pending_key = (_scope(c), uid)
    if len(PRIVATE_PENDING) > 100:
        PRIVATE_PENDING.clear()
    if text.casefold() == "/cancel":
        PRIVATE_PENDING.pop(pending_key, None)
        _dm(c,m,"Дію скасовано.",keyboard=True)
        return
    confirm = re.fullmatch(r"/confirm ([A-Za-z0-9_-]{8,24})", text)
    if confirm:
        action = PRIVATE_PENDING.get(pending_key)
        if not action or time.monotonic() >= action["expires"] or not hmac.compare_digest(action["nonce"],confirm.group(1)):
            _dm(c,m,"Підтвердження недійсне або вже використане.",keyboard=True)
            return
        PRIVATE_PENDING.pop(pending_key,None)
        try:
            _member_action(c,d,action["op"],action["uid"],action["minutes"],source="private",actor=uid)
            answer = "✅ " + action["label"] + " — виконано."
        except Exception as ex:
            detail = str(ex) if isinstance(ex,ValueError) else _error(ex)
            _audit(c,d,"action_failed","Приватна дія: "+action["op"]+" · "+detail,action["name"],action["uid"],source="private")
            _save_store(d)
            answer = "⚠️ "+detail
        _dm(c,m,answer,keyboard=True)
        return
    request = re.fullmatch(r"/(user|warn|unwarn|clearwarnings|mute|unmute|ban|unban)(?:@"+re.escape(c.get("username",""))+r")?\s+(\S+)(?:\s+(\d+))?",text,re.I)
    if request:
        command, target, duration = request.groups()
        try:
            target_id = _resolve(c,d,target)
            info = _user_info(c,d,target_id)
            if command.casefold() == "user":
                if duration: raise ValueError("Формат: /user ID")
                _sync_sanction(c,d,info)
                _dm(c,m,f"{info['name']} · ID {info['uid']}\nСтатус Telegram: {info['status']}\nПопередження: {info['count']}/{STRIKE_LIMIT}\nМут: {'так' if info['muted'] else 'ні'}; бан: {'так' if info['banned'] else 'ні'}",keyboard=True)
                return
            op = "clear_strike" if command.casefold() == "clearwarnings" else "user_"+command.casefold()
            if info["admin"] or info["bot"]: raise ValueError("Адміністраторів та ботів не можна санкціонувати.")
            if duration and op != "user_mute": raise ValueError("Тривалість можна задати лише для /mute.")
            minutes = int(duration) if duration else c["mute_minutes"]
            if not 1 <= minutes <= 1440: raise ValueError("Мут: від 1 до 1440 хв.")
            nonce=secrets.token_urlsafe(9)
            label=_action_label(op,info,minutes)
            PRIVATE_PENDING.pop(pending_key,None)
            _dm(c,m,label+"?\nПідтвердь протягом 2 хвилин: /confirm "+nonce,confirm=nonce)
            PRIVATE_PENDING[pending_key]={"nonce":nonce,"expires":time.monotonic()+120,"uid":target_id,"op":op,"minutes":minutes,"name":info["name"],"label":label}
        except Exception as ex:
            _dm(c,m,str(ex) if isinstance(ex,ValueError) else _error(ex),keyboard=True)
        return
    cmd = _command(text, c.get("username", ""), private=True)
    if cmd in ("start", "help"):
        answer = "🛡 Приватне меню Music L.F.\n/status — стан бота\n/journal — останні дії\n/warnings — активні попередження\n/settings — параметри\n/rules — правила\n/muted — активні мути (журнал)\n/bans — бани (журнал)\n/user ID — перевірити учасника\n/warn ID — попередження\n/unwarn ID — зняти одне\n/clearwarnings ID — скинути всі\n/mute ID [хв] — мут\n/unmute ID — зняти мут\n/ban ID — бан\n/unban ID — зняти бан\n/cancel — скасувати дію\nЗамість ID можна @нік із журналу. Усі санкції потребують підтвердження."
    elif cmd in ("status", "ping"):
        answer = f"🛡 {ST['state']}\nЧат: {c['chat_title']}\nОтримано: {ST['received']}\nНа розгляді: " + str(sum(e["status"] in REVIEW and (e.get("bot_id"),e["chat_id"]) == _scope(c) for e in d["events"]))
    elif cmd == "journal":
        labels = {"pending":"На розгляді","auto_warned":"Автопопередження","auto_muted":"Автомут",
                  "auto_deleted":"Автовидалення","deleted":"Видалено","warned":"Попереджено",
                  "muted":"Мут","unmuted":"Мут знято","strike_reset":"Попередження змінено","banned":"Заблоковано","unbanned":"Розблоковано","dismissed":"Пропущено",
                  "rules_sent":"Правила","ping_sent":"Перевірка","action_failed":"Помилка дії",
                  "mute_failed":"Помилка муту","warning_failed":"Помилка попередження"}
        rows = [e for e in d["events"] if (e.get("bot_id"), e["chat_id"]) == _scope(c) and e.get("status") not in ("private_view","private_denied","paired")][-10:]
        answer = "Останні дії:\n" + ("\n".join(f"{e['when'][11:16]} · {e['user']} · {labels.get(e['status'], 'Дія')} · {e['reasons'][0]}" for e in reversed(rows)) if rows else "Журнал порожній.")
    elif cmd == "warnings":
        rows = _strike_rows(c, d)[:30]
        answer = "Активні попередження:\n" + ("\n".join(f"{e['name']} · ID {e['uid']} — {e['count']}/{STRIKE_LIMIT}" for e in rows) if rows else "Немає.")
    elif cmd in ("muted","bans"):
        kind = "mute" if cmd == "muted" else "ban"
        rows = [r for r in _sanction_rows(c,d) if r["kind"] == kind][:30]
        answer = ("Мути" if kind=="mute" else "Бани") + " у журналі (фактичний стан — /user ID):\n" + ("\n".join(f"{r['name']} · ID {r['uid']}" + ((f" · до {datetime.fromtimestamp(r['until']).strftime('%d.%m %H:%M')}" if r["until"] else " · без терміну") if kind=="mute" else "") for r in rows) if rows else "Немає.")
    elif cmd == "settings":
        answer = f"Автопопередження: {'увімкнені' if c['auto_warn'] else 'вимкнені'}\nПоріг: {STRIKE_LIMIT}\nМут: {c['mute_minutes']} хв\nАвтовидалення спаму: {'так' if c['auto'] else 'ні'}"
    elif cmd == "rules":
        answer = "Правила Music L.F.: " + RULES
    else:
        return
    _dm(c, m, answer, keyboard=cmd in ("start", "help"))
    _audit(c, d, "private_view", "Приватне меню: " + cmd, _user_name(user), uid, source="private")
    _save_store(d)


def _process(c, upd, d, filt=FILTER):
    edited = "edited_message" in upd
    m = upd.get("message") or upd.get("edited_message") or {}
    u = m.get("from") or {}
    if m.get("chat", {}).get("type") == "private" and not edited:
        _private(c, m, d, filt)
        return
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
    if PAIR["scope"] == _scope(c) and PAIR["code"] and PAIR["code"] in text:
        PAIR.update(code="", expires=0., scope=None)
        _audit(c,d,"revoked","Одноразовий код помічено в груповому чаті; скасовано")
        _save_store(d)
        return
    # Команди діагностики та правил працюють і від імені каналу / анонімного адміністратора.
    # Це НЕ дозволяє карати такі облікові записи.
    name = _command(text, c.get("username", ""))
    if name in ("rules", "ping"):
        key = ("chat", sender["id"]) if sender.get("id") else ("user", uid)
        rates = filt.rules_replies if name == "rules" else filt.ping_replies
        if (not edited and not any(e.get("kind") == "audit" and e.get("source") == "group" and e.get("message_id") == m["message_id"] and (e.get("bot_id"), e["chat_id"]) == _scope(c) for e in d["events"])
                and (sender.get("id") or (uid and not u.get("is_bot")))
                and abs(now - when) < 300 and now - rates.get(key, 0) >= 10):
            answer = ("Правила Music L.F.: " + RULES) if name == "rules" else "Модератор Music L.F. працює ✅"
            api(c["token"], "sendMessage", chat_id=c["chat_id"], text=answer,
                reply_parameters={"message_id": m["message_id"], "allow_sending_without_reply": False},
                link_preview_options={"is_disabled": True})
            if len(rates) > 1000:
                rates.clear()
            rates[key] = now
            ST["sent"] = _now()
            _audit(c, d, "rules_sent" if name == "rules" else "ping_sent", "Відповідь на запит правил" if name == "rules" else "Перевірка /ping", _user_name(u), uid or 0, m["message_id"], "group")
            _save_store(d)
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
                  and e.get("bot_id") == c["bot_id"] and e.get("kind") != "audit" and e["message_id"] == m["message_id"]), None)
    if event:
        if event["status"] == "pending":
            event.update(reasons=reasons, text=secretbox.mask(text)[:900])
        return
    e = {"id": uuid.uuid4().hex, "chat_id": c["chat_id"], "bot_id": c["bot_id"], "message_id": m["message_id"],
         "uid": uid, "user": _user_name(u),
         "text": secretbox.mask(text)[:900], "reasons": reasons, "when": _now(), "date": m.get("date", 0),
         "status": "pending"}
    d["events"].append(e)
    _save_store(d)  # записуємо до автоматичної дії; при помилці лишається на ручний розгляд
    if c["auto_warn"] and PROFANITY in reasons and not edited and 0 <= now - when <= 120 and when >= c.get("since", now) and "Права учасника не перевірені" not in reasons:
        _auto_warning(c, d, e, filt)
        return
    if c.get("auto") and duplicate and not edited and 0 <= now - when <= 120 and when >= c.get("since", now):
        try:
            if not filt.is_admin(c, uid, fresh=True):
                api(c["token"], "deleteMessage", chat_id=c["chat_id"], message_id=m["message_id"])
                e.update(status="auto_deleted", action_at=_now())
                _step(e, "Автовидалення спаму", True)
                _save_store(d)
        except Exception as ex:
            e["reasons"].append("Автовидалення не виконано; перевір вручну")
            _step(e, "Автовидалення спаму", False, _error(ex))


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
        _member_action(c,d,"user_unban",e["uid"])
        e.update(status="unbanned", action_at=_now())
        _step(e, "Розблокування", True)
        _save_store(d)
        return
    if e["status"] not in REVIEW:
        raise ValueError("Цей запис уже розглянуто.")
    if op == "dismiss":
        e.update(status="dismissed", action_at=_now())
        _step(e, "Пропущено адміністратором", True)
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
        if e.get("warning_count") or e["status"] == "warning_sending":
            raise ValueError("Цей запис уже отримав попередження або має невизначений статус. Перевір журнал.")
        _auto_warning(c,d,e,FILTER,manual=True)
        if e["status"] not in ("warned","auto_muted"):
            raise ValueError("Попередження або автоматичний мут не виконано. Дивись журнал.")
        return
    elif op == "mute":
        until = int(time.time()) + c["mute_minutes"] * 60
        api(c["token"], "restrictChatMember", chat_id=c["chat_id"], user_id=e["uid"],
            permissions={"can_send_messages": False}, until_date=until)
        _sanction_set(c,d,e["uid"],e["user"],"mute",until)
        e["mute_minutes"] = c["mute_minutes"]
        d["strikes"].pop(_strike_key(c, e["uid"]), None)
        status = "muted"
    elif op == "ban":
        api(c["token"], "banChatMember", chat_id=c["chat_id"], user_id=e["uid"])
        _sanction_set(c,d,e["uid"],e["user"],"ban")
        status = "banned"
    else:
        raise ValueError("Невідома санкція.")
    e.update(status=status, action_at=_now())
    _step(e, {"warn":"Ручне попередження","delete":"Ручне видалення","mute":"Ручний мут","ban":"Ручний бан"}.get(op, op), True)
    _save_store(d)


def _public(c, d):
    rows = [e for e in reversed(d["events"]) if (e.get("bot_id"), e["chat_id"]) == _scope(c)]
    return {"ok": True, "configured": bool(c.get("token") and c.get("chat_id")),
            "enabled": c["enabled"], "auto": c["auto"], "auto_warn": c["auto_warn"],
            "mute_minutes": c["mute_minutes"], "strikes": _strike_rows(c,d), "sanctions": _sanction_rows(c,d),
            "private_count": len(c["private_admins"]),
            "pair_code": PAIR["code"] if PAIR["scope"] == _scope(c) and time.monotonic() < PAIR["expires"] else "",
            "pair_left": max(0, int(PAIR["expires"] - time.monotonic())) if PAIR["scope"] == _scope(c) else 0, "username": c.get("username", ""),
            "chat_id": str(c.get("chat_id") or ""), "chat_title": c.get("chat_title", ""),
            "can_restrict": bool(c.get("can_restrict")), "words": c["words"], "domains": c["domains"],
            "state": ST["state"] if c["enabled"] else "Вимкнено", "last": ST["last"],
            "received": ST["received"], "last_message": ST["last_message"], "error": ST["error"] or ST["processing_error"],
            "diagnosis": ST["diagnosis"], "sent": ST["sent"],
            "worker": bool(ST["thread"] and ST["thread"].is_alive()),
            "items": rows, "pending": sum(e["status"] in REVIEW for e in rows)}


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
                PRIVATE_PENDING.clear()
                if (details["bot_id"], details["chat_id"]) != _scope(c):
                    c["private_admins"] = []
                    PAIR.update(code="", expires=0., scope=None)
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
                _audit(c, d, "service_started", "Моніторинг запущено")
                _save_store(d)
                ST.update(state="Запускається", error="", processing_error="", diagnosis="")
                start_background()  # не залежить від того, чи запустився основний планувальник
            elif op == "disable":
                if data.get("confirmed") is not True:
                    raise ValueError("Підтвердь зупинку.")
                PRIVATE_PENDING.clear()
                c.update(enabled=False, auto=False)
                _save_config(c)
                _audit(c, d, "service_stopped", "Моніторинг зупинено")
                _save_store(d)
            elif op == "diagnose":
                if not c.get("token") or not c.get("chat_id"):
                    raise ValueError("Спершу підключи бота.")
                details = _validate(c["token"], c["chat_id"])
                if (details["bot_id"], details["chat_id"]) != _scope(c):
                    raise ValueError("Бот або чат змінилися. Підключи знову.")
                c.update(details)
                _save_config(c)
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
                _audit(c,d,"test_sent","Тестове повідомлення надіслано до чату")
                _save_store(d)
            elif op == "pair":
                if data.get("confirmed") is not True or not c.get("token") or not c["enabled"]:
                    raise ValueError("Спочатку запусти бота та підтвердь підключення.")
                PAIR.update(code="mod_" + secrets.token_urlsafe(15), expires=time.monotonic()+300, scope=_scope(c))
                _audit(c,d,"pair_created","Створено одноразовий код приватного доступу")
                _save_store(d)
            elif op == "revoke":
                if data.get("confirmed") is not True:
                    raise ValueError("Підтвердь відкликання приватного доступу.")
                PRIVATE_PENDING.clear()
                c["private_admins"] = []
                PAIR.update(code="", expires=0., scope=None)
                _save_config(c)
                _audit(c,d,"revoked","Усі приватні доступи відкликано")
                _save_store(d)
            elif op == "user_info":
                uid = _resolve(c,d,data.get("uid"))
                info = _user_info(c,d,uid)
                _sync_sanction(c,d,info)
                return dict(_public(c,d), user_info=info)
            elif op in USER_ACTIONS:
                if data.get("confirmed") is not True:
                    raise ValueError("Потрібне підтвердження.")
                uid = _resolve(c,d,data.get("uid"))
                try:
                    _member_action(c,d,op,uid,data.get("minutes"))
                except Exception as ex:
                    _audit(c,d,"action_failed","Дія з учасником не виконана: "+op+" · "+(str(ex) if isinstance(ex,ValueError) else _error(ex)),uid=uid)
                    _save_store(d)
                    raise
            elif op == "settings":
                if data.get("confirmed") is not True:
                    raise ValueError("Підтвердь налаштування.")
                words, domains = str(data.get("words", "")), str(data.get("domains", ""))
                if len(words) > 4000 or len(domains) > 2000:
                    raise ValueError("Забагато слів або доменів.")
                if any(not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,63}", x) for x in _parts(domains)):
                    raise ValueError("Дозволені домени зазначай без https:// та шляхів.")
                try:
                    minutes = int(data.get("mute_minutes", c["mute_minutes"]))
                except (ValueError, TypeError):
                    raise ValueError("Час муту: ціле число від 1 до 1440 хв.") from None
                if not 1 <= minutes <= 1440:
                    raise ValueError("Час муту: від 1 до 1440 хв.")
                c.update(words=words, domains=domains, auto=data.get("auto") is True,
                         auto_warn=data.get("auto_warn", c["auto_warn"]) is True, mute_minutes=minutes)
                _save_config(c)
                FILTER.recent.clear()
                _audit(c,d,"settings_saved",f"Автопопередження: {c['auto_warn']}; мут: {minutes} хв; авто-спам: {c['auto']}")
                _save_store(d)
            elif op in ("dismiss", "delete", "warn", "mute", "ban", "unban"):
                try:
                    _action(c, d, data)
                except Exception as ex:
                    if data.get("confirmed") is True:
                        _audit(c,d,"action_failed","Ручна дія не виконана: " + op + " · " + (str(ex) if isinstance(ex,ValueError) else _error(ex)))
                        _save_store(d)
                    raise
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
                        _audit(live,d,"action_failed","Помилка обробки повідомлення: " + _error(e))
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
