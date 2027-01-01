"""Особисті нотатки: локальні, без синхронізації та без ключів доступу в релізі."""
import json
import threading
import uuid
from datetime import datetime
from urllib.parse import urlsplit

from fsutil import atomic_write_text
from poster import BASE

FILE = BASE / "notes.json"
LOCK = threading.RLock()
MAX_NOTES = 500
DEFAULTS = (
    ("rules", "Правила каналу • редагування",
     "Відкрий сторінку в браузері, у якому вже увійшов до Telegraph, і натисни Edit. "
     "Якщо авторизація втрачена, попроси нове одноразове посилання для входу. "
     "Після збереження адреса правил не зміниться. Не зберігай коди чи ключі доступу в нотатках.",
     "https://telegra.ph/Music-LF--Pravila-kanalu-01-01"),
    ("channel", "Telegram-канал", "Music L.F. — основна сторінка каналу.",
     "https://t.me/LonelinessMusicTikTok"),
    ("support", "Реклама / технічна підтримка", "Контакт адміністрації: @Ad_WMusicUA.",
     "https://t.me/Ad_WMusicUA"),
    ("tiktok1", "TikTok • w_music_ua", "Перший музичний акаунт.",
     "https://www.tiktok.com/@w_music_ua"),
    ("tiktok2", "TikTok • 00y.01h", "Другий музичний акаунт.",
     "https://www.tiktok.com/@00y.01h"),
)


def _seed():
    return [{"id": key, "title": title, "body": body, "url": url,
             "pinned": True, "updated": ""} for key, title, body, url in DEFAULTS]


def _save(items):
    atomic_write_text(FILE, json.dumps(items, ensure_ascii=False, indent=2) + "\n")


def _load():
    try:
        raw = json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raw = _seed()
        _save(raw)  # навіть якщо користувач видалить усі нотатки, вони не з'являться знову
    if not isinstance(raw, list) or len(raw) > MAX_NOTES:
        raise ValueError("Неправильний формат файлу нотаток.")
    seen = set()
    for item in raw:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in
                                                ("id", "title", "body", "url", "updated")):
            raise ValueError("Пошкоджений запис нотаток.")
        if not item["id"] or item["id"] in seen or not isinstance(item.get("pinned"), bool):
            raise ValueError("Пошкоджений ідентифікатор нотатки.")
        seen.add(item["id"])
    return raw


def _validated_url(value):
    value = value.strip()
    if not value:
        return ""
    try:
        u = urlsplit(value)
        if u.scheme.lower() != "https" or not u.hostname or u.username or u.password:
            raise ValueError()
        if any(c.isspace() or ord(c) < 32 for c in value):
            raise ValueError()
        if u.hostname.lower() == "edit.telegra.ph":
            raise ValueError("Одноразове посилання входу не можна зберігати. Використай постійну адресу правил.")
    except ValueError as e:
        raise ValueError(str(e) or "Вкажи звичайне посилання https://.") from None
    return value


def handle(data):
    """Міст QML. Короткі операції під блокуванням; зміни атомарні."""
    with LOCK:
        try:
            items = _load()
            op = data.get("op", "state")
            ident = data.get("id", "")
            index = next((i for i, item in enumerate(items) if item["id"] == ident), None)
            msg = ""
            if op == "save":
                title = str(data.get("title") or "").strip()
                body = str(data.get("body") or "").strip()
                url = str(data.get("url") or "").strip()
                if not title or len(title) > 120 or len(body) > 20000 or len(url) > 2000:
                    raise ValueError("Назва обов’язкова (до 120 символів), текст до 20 000, посилання до 2 000.")
                url = _validated_url(url)
                if ident and index is None:
                    raise ValueError("Цю нотатку вже видалено.")
                if index is None and len(items) >= MAX_NOTES:
                    raise ValueError("Досягнуто ліміту нотаток.")
                note = {"id": ident or uuid.uuid4().hex, "title": title, "body": body,
                        "url": url, "pinned": bool(data.get("pinned")),
                        "updated": datetime.now().isoformat(timespec="seconds")}
                if index is None:
                    items.insert(0, note)
                else:
                    items[index] = note
                _save(items)
                ident = note["id"]
                msg = "Нотатку збережено."
            elif op == "delete":
                if data.get("confirmed") is not True:
                    raise ValueError("Підтвердь видалення нотатки.")
                if index is None:
                    raise ValueError("Цю нотатку вже видалено.")
                items.pop(index)
                _save(items)
                msg = "Нотатку видалено."
                ident = ""
            elif op == "pin":
                if index is None:
                    raise ValueError("Цю нотатку вже видалено.")
                items[index]["pinned"] = not items[index]["pinned"]
                _save(items)
            elif op != "state":
                raise ValueError("Невідома дія.")
            items.sort(key=lambda x: (x["pinned"], x["updated"]), reverse=True)
            # Не виводимо зміст нотаток у повідомлення про помилки.
            return {"ok": True, "items": items, "selected": ident, "note": msg}
        except (OSError, ValueError, TypeError):
            # Якщо формат не прочитано, нічого не перезаписуємо.
            import sys
            err = sys.exc_info()[1]
            return {"ok": False, "msg": str(err) if isinstance(err, ValueError) else
                    "Не вдалося прочитати або зберегти нотатки."}
