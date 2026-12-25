"""Токен бота, канал і підпис під піснями.

Токен і канал зберігаються у credentials.json (окремо від settings.json, щоб
токен не потрапляв у резервні копії налаштувань). Якщо файлу ще немає,
береться те, що вписано в poster.py: так старе налаштування не губиться.
Усі функції читають дані щоразу, тому зміна токена чи підпису діє одразу,
без перезапуску панелі.
"""
import html
import re

import appsettings as A
from fsutil import atomic_write_text, read_json_safe
from poster import BASE

CRED_FILE = BASE / "credentials.json"
OK, WARN, BAD = "ok", "warn", "bad"

_TOKEN_RE = re.compile(r"^\d{6,}:[A-Za-z0-9_-]{30,}$")
_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")
_LINK_RE = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]+)/?$")


# ---------- перевірка введеного ----------
def valid_token(token):
    return bool(_TOKEN_RE.match(str(token or "").strip()))


def normalize_channel(raw):
    """-> (значення для Telegram, помилка). Приймає @імя, імя, посилання t.me/імя
    і числовий ID (-100...)."""
    c = str(raw or "").strip()
    m = _LINK_RE.match(c)
    if m:
        c = m.group(1)
    if re.fullmatch(r"-?\d{5,}", c):
        if not c.startswith("-"):
            return None, "числовий ID каналу має починатися з мінуса, наприклад -1001234567890"
        return int(c), None
    name = c.lstrip("@")
    if _NAME_RE.match(name):
        return "@" + name, None
    return None, "вкажи @імя_каналу, посилання t.me/імя або числовий ID (-100...)"


def suggest_link(channel):
    """Посилання на канал для підпису: є тільки в каналів із публічним @іменем."""
    value, _ = normalize_channel(channel)
    return f"https://t.me/{value[1:]}" if isinstance(value, str) else ""


def mask(token):
    t = str(token or "")
    return f"{t[:4]}…{t[-4:]}" if len(t) > 12 else "—"


# ---------- збережені дані ----------
def load():
    """{'token', 'channel'}: з credentials.json, а якщо там порожньо, з poster.py."""
    data = read_json_safe(CRED_FILE)
    if not isinstance(data, dict):
        data = {}
    import secretbox

    token = str(data.get("token") or "").strip()
    if not token and data.get("token_enc"):
        token = secretbox.unprotect(data["token_enc"]).strip()  # зашифрований засобами Windows
    elif token and secretbox.can_protect():  # старий файл з відкритим токеном — шифруємо один раз
        try:
            _write(token, str(data.get("channel") or ""))
        except Exception:
            pass
    channel = str(data.get("channel") or "").strip()
    if not token or not channel:
        try:
            import poster

            token = token or str(getattr(poster, "TOKEN", "") or "").strip()
            channel = channel or str(getattr(poster, "CHANNEL", "") or "").strip()
        except Exception:
            pass
    return {"token": token, "channel": channel}


def _write(token, channel):
    """credentials.json: на Windows токен — зашифрований (розшифрувати може лише цей користувач цього ПК)."""
    import json

    import secretbox

    data = {"channel": channel}
    enc = secretbox.protect(token) if secretbox.can_protect() else ""
    if enc and enc != token:
        data["token_enc"] = enc
    else:
        data["token"] = token
    atomic_write_text(CRED_FILE, json.dumps(data, ensure_ascii=False, indent=2))


def write_token(token, channel=""):
    """Лише токен (крок «Бот» майстра): канал ще може бути порожнім."""
    if not valid_token(token):
        raise ValueError("токен має вигляд 123456789:AAH... (його видає @BotFather)")
    _write(token, str(channel or ""))


def save(token, channel):
    """Зберігає перевірені токен і канал. Піднімає ValueError, якщо щось не так."""
    token = str(token or "").strip()
    if not valid_token(token):
        raise ValueError("токен має вигляд 123456789:AAH... (його видає @BotFather)")
    value, err = normalize_channel(channel)
    if err:
        raise ValueError(err)
    _write(token, str(value))
    try:  # новий токен — знімаємо позначку «Telegram не приймає токен»
        if A.load_state().get("token_bad"):
            A.put_state(token_bad=False)
    except Exception:
        pass


def token():
    return load()["token"]


def channel():
    """Канал у вигляді, який приймають і бот, і Telethon (число або @імя); None, якщо не заданий."""
    return normalize_channel(load()["channel"])[0]


def test_channel():
    """Тестовий канал (з налаштувань) у вигляді для Telegram; None, якщо не вказано чи вказано з помилкою."""
    raw = A.load()["test_channel"]
    return normalize_channel(raw)[0] if raw.strip() else None


def target_channel(target):
    """Канал для публікації: 'test' -> тестовий, інакше основний. ValueError, якщо тестового нема."""
    if target == "test":
        ch = test_channel()
        if ch is None:
            raise ValueError("тестовий канал не вказано: Налаштування → Бот і канал")
        return ch
    return channel()


def target_name(target):
    """Назва каналу для підписів у панелі."""
    try:
        ch = target_channel(target)
    except ValueError:
        return "тестовий канал (не вказано)"
    return str(ch) if ch is not None else "канал не вказано"


def is_configured():
    d = load()
    return valid_token(d["token"]) and normalize_channel(d["channel"])[0] is not None


def problem():
    """Короткий опис, чого бракує (для повідомлень); None, якщо все гаразд."""
    d = load()
    if not valid_token(d["token"]):
        return "не вказано токен бота"
    if normalize_channel(d["channel"])[0] is None:
        return "не вказано канал"
    return None


# ---------- підпис під піснями ----------
SPOTIFY_FILE = "spotify.txt"  # у папці поста: своє посилання Spotify (або «-» — без нього)
TIKTOK_FILE = "tiktok.txt"  # те саме для TikTok
# додаткові посилання в підписі під піснею: (ключ у налаштуваннях, файл поста, назва за замовчуванням)
SIG_LINKS = [("spotify", SPOTIFY_FILE, "Spotify"), ("tiktok", TIKTOK_FILE, "TikTok")]
SIG_GAP = "\u2002\u2002"  # невеликий проміжок між частинами підпису


def _styled(text, url, s):
    text = html.escape(text)
    if s["sig_italic"]:
        text = f"<i>{text}</i>"
    if s["sig_bold"]:
        text = f"<b>{text}</b>"
    if url:
        text = f'<a href="{html.escape(url, quote=True)}">{text}</a>'
    return text


def extra_link(s, key, filename, folder=None):
    """Посилання для частини підпису (Spotify, TikTok): своє для поста (файл у папці поста)
    або за замовчуванням із налаштувань. "" — не показувати."""
    if not s[f"{key}_sig_on"]:
        return ""
    url = s[f"{key}_sig_url"].strip()
    if folder is not None:
        try:
            own = (folder / filename).read_text(encoding="utf-8").strip()
        except OSError:
            own = ""
        if own == "-":
            return ""
        if own and A.valid_url(own):
            url = own
    return url


def spotify_link(s, folder=None):
    return extra_link(s, "spotify", SPOTIFY_FILE, folder)


def link_buttons(s, folder=None):
    """Кнопки під постом (якщо ввімкнено sig_buttons): [(напис, посилання)].
    Spotify, TikTok і «Поділитися» (посилання на канал з підпису)."""
    if not s.get("sig_buttons"):
        return []
    out = []
    for key, filename, default in SIG_LINKS:
        url = extra_link(s, key, filename, folder)
        if url:
            out.append((" ".join(x for x in (s[f"{key}_sig_emoji"], s[f"{key}_sig_text"].strip() or default) if x), url))
    if s.get("share_button"):
        ch = str(s["sig_url"]).strip()
        if ch.startswith(("https://t.me/", "http://t.me/")):
            from urllib.parse import quote

            out.append(("📢 Поділитися", "https://t.me/share/url?url=" + quote(ch, safe="")))
    return out


def build_signature(s, folder=None, for_buttons=False):
    """HTML-підпис для Telegram: «Music L.F.» (посилання на канал), а через невеликі
    проміжки «🎧 Spotify» і «🎵 TikTok» (якщо вказано посилання), однаково оформлені.
    for_buttons: посилання підуть кнопками під постом — у тексті лишається тільки назва каналу."""
    parts = []
    text = str(s["sig_text"]).strip()
    if text:
        parts.append(_styled(text, str(s["sig_url"]).strip(), s))
    if for_buttons and s.get("sig_buttons"):
        return SIG_GAP.join(parts)
    for key, filename, default in SIG_LINKS:
        url = extra_link(s, key, filename, folder)
        if url:
            label = " ".join(x for x in (s[f"{key}_sig_emoji"], s[f"{key}_sig_text"].strip() or default) if x)
            parts.append(_styled(label, url, s))
    return SIG_GAP.join(parts)


def signature(folder=None, for_buttons=False):
    return build_signature(A.load(), folder, for_buttons)


def human_net_error(text):
    """Технічний текст помилки мережі -> зрозумілий."""
    t = (text or "").lower()
    if "timeout" in t or "timed out" in t:
        return "немає відповіді за 15 секунд"
    if "bad gateway" in t or "gateway" in t:
        return "сервер Telegram тимчасово збоїть"
    if "cannot connect" in t or "connect" in t or "getaddrinfo" in t or "name resolution" in t:
        return "ПК не може з'єднатися з api.telegram.org"
    return text or "немає зв'язку"


# ---------- перевірка в самому Telegram ----------
async def check_online(token, channel):
    """-> (список (рівень, назва, пояснення), токен_приймається: True/False/None).
    None означає, що перевірити не вдалося (немає зв'язку)."""
    from aiogram import Bot
    from aiogram.client.session.aiohttp import AiohttpSession

    results = []
    bot = Bot(token, session=AiohttpSession(timeout=15))
    try:
        try:
            me = await bot.get_me()
        except Exception as e:
            if type(e).__name__ == "TelegramUnauthorizedError":
                return [(BAD, "Токен бота", "Telegram не прийняв цей токен")], False
            return [(WARN, "Токен бота", f"не вдалося перевірити: {e}")], None
        results.append((OK, "Токен бота", f"працює (@{me.username})"))
        try:
            chat = await bot.get_chat(channel)
            results.append((OK, "Канал", f"знайдено: {chat.title}"))
            member = await bot.get_chat_member(channel, me.id)
            status = getattr(member, "status", "")
            can_post = getattr(member, "can_post_messages", status == "creator")
            if status in ("administrator", "creator") and can_post:
                results.append((OK, "Права бота", "бот адміністратор і може публікувати"))
            else:
                results.append(
                    (WARN, "Права бота", "додай бота адміністратором каналу з правом «Публікація повідомлень»")
                )
        except Exception as e:
            results.append((WARN, "Канал", f"не вдалося отримати доступ до {channel}: {e}"))
        return results, True
    finally:
        await bot.session.close()
