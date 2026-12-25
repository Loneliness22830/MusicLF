"""Дані для входу, які програма пам'ятає для всього комп'ютера: бот, канал, вхід у Telegram-акаунт, чат власника.

Вводяться один раз. Лежать у %APPDATA%\\MusicLF\\account.json, зашифровані засобами Windows: розшифрувати їх може лише
цей користувач на цьому ПК. Коли програму ставлять у нову папку, вона пропонує взяти їх звідси, а не вводити знову.
"""
import json
import os
import sys
import types
from datetime import datetime
from pathlib import Path

import botconfig
import secretbox
from applog import get_logger
from fsutil import atomic_write_text
from poster import BASE

log = get_logger()
PREFS = ("sig_text", "sig_url", "default_times", "batch_per")  # відповіді останнього кроку майстра
SESSION = "music_session"  # назва файлу входу, якщо tg_config.py ще немає


def _file():
    own = os.environ.get("MLF_ACCOUNT_DIR")
    if own:
        root = Path(own)
    elif os.name == "nt" and os.environ.get("APPDATA"):
        root = Path(os.environ["APPDATA"]) / "MusicLF"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "musiclf"
    return root / "account.json"


def _read():
    """Збережене повністю (із секретами) або {}."""
    try:  # без «останнього вдалого» з пам'яті: після «Забути» нічого не має лишитись
        raw = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict) or not raw.get("box"):
        return {}
    try:
        d = json.loads(secretbox.unprotect(raw["box"]) or "{}")
    except (ValueError, TypeError):
        return {}
    return d if isinstance(d, dict) and botconfig.valid_token(d.get("token")) else {}


# ---------------------------------------------------------------------
#  Telegram-акаунт у цій папці: tg_config.py + файл входу
# ---------------------------------------------------------------------
def tg_config():
    """Модуль tg_config (ключі Telegram) або None."""
    mod = sys.modules.get("tg_config")
    if mod is None and (BASE / "tg_config.py").exists():
        try:
            import tg_config as mod
        except Exception:
            mod = None
    return mod


def session_file(name=None):
    if name is None:
        name = str(getattr(tg_config(), "SESSION", "") or SESSION)
    return Path(str(BASE / name) + ".session")


def session_text():
    """Вхід у вигляді рядка (для збереження) або ""."""
    f = session_file()
    if not f.exists():
        return ""
    s = None
    try:
        from telethon.sessions import SQLiteSession, StringSession

        s = SQLiteSession(str(f))
        return StringSession.save(s) if s.auth_key else ""
    except Exception:
        return ""
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass


def write_tg(api_id, api_hash, session):
    """Записує ключі й вхід у цю папку. Діє одразу, без перезапуску."""
    from telethon.sessions import SQLiteSession, StringSession

    name = str(getattr(tg_config(), "SESSION", "") or SESSION)
    src, f = StringSession(session), session_file(name)
    for p in (f, Path(str(f) + "-journal")):  # від іншого акаунта нічого не лишаємо
        p.unlink(missing_ok=True)
    s = SQLiteSession(str(f))
    try:
        s.set_dc(src.dc_id, src.server_address, src.port)
        s.auth_key = src.auth_key
        s.save()
    finally:
        s.close()
    atomic_write_text(BASE / "tg_config.py", '"""Ключі Telegram-акаунта (my.telegram.org). Нікому не показуй."""\n'
                                             f"API_ID = {int(api_id)}\nAPI_HASH = {str(api_hash)!r}\nSESSION = {name!r}\n")
    mod = types.ModuleType("tg_config")
    mod.API_ID, mod.API_HASH, mod.SESSION = int(api_id), str(api_hash), name
    mod.__file__ = str(BASE / "tg_config.py")
    sys.modules["tg_config"] = mod
    if "tg_schedule" in sys.modules:
        sys.modules["tg_schedule"].tg_config = mod


# ---------------------------------------------------------------------
#  Запам'ятати / взяти / забути
# ---------------------------------------------------------------------
def remember(**extra):
    """Зберігає дані цієї папки для всього комп'ютера. extra: bot — @імя бота, tg_name — ім'я акаунта. -> чи є що пам'ятати."""
    import appsettings as A

    cur = botconfig.load()
    if not botconfig.is_configured():
        return False
    old, S = _read(), A.load()
    d = {"token": cur["token"], "channel": str(cur["channel"]), "admins": str(S.get("chat_admins") or ""), "notify": str(S.get("notify_chat_id") or ""),
         "prefs": {k: S[k] for k in PREFS if k in S}}
    same_bot = old.get("token") == d["token"]
    d["bot"] = extra.get("bot") or (old.get("bot", "") if same_bot else "")
    mod, sess = tg_config(), session_text()
    if mod is not None and sess and getattr(mod, "API_ID", None):
        d.update(api_id=int(mod.API_ID), api_hash=str(mod.API_HASH), session=sess,
                 tg_name=extra.get("tg_name") or (old.get("tg_name", "") if old.get("session") == sess else ""))
    if {k: v for k, v in old.items() if k != "at"} == d:
        return True
    d["at"] = datetime.now().isoformat(timespec="seconds")
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(f, json.dumps({"v": 1, "box": secretbox.protect(json.dumps(d, ensure_ascii=False))}, ensure_ascii=False))
    if os.name != "nt":
        os.chmod(f, 0o600)
    return True


def saved():
    """Що збережено — без секретів, для показу. None, якщо нічого."""
    d = _read()
    if not d:
        return None
    return {"bot": d.get("bot") or "", "channel": d.get("channel") or "", "tg": bool(d.get("session")), "tg_name": d.get("tg_name") or "",
            "chat": bool(d.get("admins")), "at": str(d.get("at") or "")[:10]}


def restore():
    """Переносить збережене в цю папку. ValueError — якщо нема чого."""
    import appsettings as A

    d = _read()
    if not d:
        raise ValueError("Збережених даних немає.")
    botconfig.save(d["token"], d["channel"])
    if d.get("session"):
        try:
            write_tg(d["api_id"], d["api_hash"], d["session"])
        except Exception as e:
            log.warning("Вхід у Telegram-акаунт не відновився: %s", type(e).__name__)
    new = {k: v for k, v in (d.get("prefs") or {}).items() if k in PREFS}
    if d.get("admins"):
        new["chat_admins"] = d["admins"]
    if d.get("notify"):
        new["notify_chat_id"] = d["notify"]
    if new:
        A.put(**new)


def forget():
    _file().unlink(missing_ok=True)
