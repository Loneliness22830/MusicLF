"""Повна резервна копія: налаштування, реклама, обкладинка пісень, фон панелі — одним zip.

Токен бота, канал і ключі Telegram (credentials.json, tg_config.py, *.session) входять
лише за окремою галочкою: з ними архів не можна нікому пересилати.
Відновлення розпаковує тільки відомі файли — сторонні шляхи з архіву ігноруються.
"""
import io
import json
import zipfile
from pathlib import Path, PurePosixPath

from poster import BASE

PLAIN = ["settings.json", "cover.jpg", "cover.png", "background.jpg", "background_thumb.jpg", "logo.png",
         "standby_bg.jpg", "pairs.json", "stock_seen.json", "notes.json", "question_bg.jpg"]
SECRET = ["credentials.json", "tg_config.py", "stock_keys.json"]
FOLDERS = ["ads"]  # уся реклама: тексти, картинки, розклад
SKIP_IN = {"_draft"}
MAX_TOTAL = 300 * 1024 ** 2


def _files(with_secrets):
    out = []
    for name in PLAIN + (SECRET if with_secrets else []):
        p = BASE / name
        if p.is_file():
            out.append((name, p))
    if with_secrets:
        for p in BASE.glob("*.session"):
            out.append((p.name, p))
    for folder in FOLDERS:
        root = BASE / folder
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(BASE)
            if p.is_file() and not (set(rel.parts) & SKIP_IN):
                out.append((rel.as_posix(), p))
    return out


def build(with_secrets=False):
    """Повертає (байти zip, скільки файлів)."""
    buf = io.BytesIO()
    files = _files(with_secrets)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for arc, p in files:
            try:
                if arc == "credentials.json":  # токен на цьому ПК зашифрований — у копію кладемо такий,
                    import botconfig  # що відкриється й на іншому ПК (тому й раджу пароль на копію)

                    z.writestr(arc, json.dumps(botconfig.load(), ensure_ascii=False, indent=2))
                else:
                    z.write(p, arc)
            except OSError:
                pass
        z.writestr("musiclf-backup.json", json.dumps(
            {"files": [a for a, _ in files], "secrets": bool(with_secrets)}, ensure_ascii=False))
    return buf.getvalue(), len(files)


def _allowed(name):
    parts = PurePosixPath(name).parts
    if not parts or name.startswith("/") or ".." in parts or "\\" in name or ":" in name:
        return False
    if len(parts) == 1:
        return name in PLAIN or name in SECRET or name.endswith(".session")
    return parts[0] in FOLDERS and not (set(parts) & SKIP_IN)


def restore(data):
    """Розпаковує копію. Повертає (відновлено файлів, пропущено). settings.json проходить перевірку."""
    import appsettings as A
    from fsutil import atomic_write_bytes

    done = skipped = 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if "musiclf-backup.json" not in z.namelist():
            raise ValueError("це не резервна копія Music L.F.")
        if sum(i.file_size for i in z.infolist()) > MAX_TOTAL:
            raise ValueError("архів завеликий")
        for info in z.infolist():
            name = info.filename
            if info.is_dir() or name == "musiclf-backup.json":
                continue
            if not _allowed(name):
                skipped += 1
                continue
            raw = z.read(info)
            if name == "settings.json":
                A.replace_all(json.loads(raw.decode("utf-8")))
            elif name == "credentials.json":  # на новому ПК токен шифрується заново
                import botconfig

                cred = json.loads(raw.decode("utf-8"))
                token = str(cred.get("token") or "")
                if not token and cred.get("token_enc"):
                    import secretbox

                    token = secretbox.unprotect(cred["token_enc"])  # копія зі старої версії, той самий ПК
                botconfig._write(token, str(cred.get("channel") or ""))
            else:
                dest = BASE / Path(*PurePosixPath(name).parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                atomic_write_bytes(dest, raw)
            done += 1
    return done, skipped
