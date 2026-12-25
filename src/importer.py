"""73. Забрати відео й пісні з флешки, SD-картки, телефона (як диска) чи будь-якої папки.

Файли копіюються в inbox (з флешки нічого не видаляється), далі inbox розкладає їх по video/music
і перетворює mov/m4a/… у mp4/mp3. Уже забрані колись файли вдруге не копіюються (imported.json).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from applog import get_logger
from poster import BASE

log = get_logger()
SEEN_FILE = BASE / "imported.json"
SEEN_MAX = 20000
SKIP_DIRS = {"$recycle.bin", "system volume information", "android", ".thumbnails", "thumbnails", "cache",
             "windows", "program files", "program files (x86)", "appdata"}
MAX_FILES = 3000
MAX_DEPTH = 8


def _exts():
    import library

    return library.VIDEO_EXT | library.MUSIC_EXT | library.AUDIO_CONVERT | library.VIDEO_CONVERT


def removable_drives():
    """[(шлях, підпис)] флешок і карт пам'яті (Windows). Телефон через USB видно лише в режимі «як диск»."""
    if sys.platform != "win32":
        return []
    out = []
    try:
        import ctypes

        k32 = ctypes.windll.kernel32
        mask = k32.GetLogicalDrives()
        for i in range(26):
            if not mask & (1 << i):
                continue
            root = f"{chr(65 + i)}:\\"
            if k32.GetDriveTypeW(root) != 2:  # DRIVE_REMOVABLE
                continue
            name = ctypes.create_unicode_buffer(261)
            k32.GetVolumeInformationW(root, name, 261, None, None, None, None, 0)
            out.append((root, f"{root} {name.value}".strip()))
    except Exception as e:
        log.warning("Флешки: %s", e)
    return out


def _seen():
    try:
        data = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
        return set(data) if isinstance(data, list) else set()
    except (OSError, ValueError):
        return set()


def _remember(sigs):
    from fsutil import atomic_write_text

    seen = list(_seen() | set(sigs))[-SEEN_MAX:]
    atomic_write_text(SEEN_FILE, json.dumps(seen, ensure_ascii=False))


def _sig(name, size):
    return f"{Path(name).stem.lower()}|{size}"


def _library_sigs():
    import library

    sigs = set()
    for folder in (library.video_dir(create=False), library.music_dir(create=False), library.inbox_dir(create=False)):
        if folder and folder.is_dir():
            for p in folder.rglob("*"):
                try:
                    if p.is_file():
                        sigs.add(_sig(p.name, p.stat().st_size))
                except OSError:
                    pass
    return sigs


def scan(root):
    """-> {"new": [(шлях, розмір)], "old": скільки вже забрано, "video": n, "audio": n, "size": байтів, "cut": bool}"""
    root = Path(root).expanduser()
    if not root.is_dir():
        raise ValueError(f"папки немає: {root}")
    if root.resolve() == BASE.resolve() or BASE.resolve() in root.resolve().parents:
        raise ValueError("це папка самої програми — обери флешку чи іншу папку")
    import library

    exts, video = _exts(), library.VIDEO_EXT | library.VIDEO_CONVERT
    known = _seen() | _library_sigs()
    new, old, cut = [], 0, False
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d.lower() not in SKIP_DIRS
                       and len(Path(dirpath).parts) - base_depth < MAX_DEPTH]
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.suffix.lower() not in exts or fn.startswith(("._", "~$")):
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if size < 50 * 1024:  # обрізки, звуки повідомлень
                continue
            if _sig(fn, size) in known:
                old += 1
                continue
            new.append((p, size))
            if len(new) >= MAX_FILES:
                cut = True
                break
        if cut:
            break
    nv = sum(1 for p, _ in new if p.suffix.lower() in video)
    return {"new": new, "old": old, "video": nv, "audio": len(new) - nv, "size": sum(s for _, s in new), "cut": cut}


def take(files, on_step=None):
    """Копіює файли в inbox і розкладає їх. -> текст для повідомлення."""
    import library
    import media

    inbox = library.inbox_dir()
    total = sum(s for _, s in files)
    media.need_space(inbox, total, factor=1.6)
    done, errors, sigs = 0, [], []
    for i, (p, size) in enumerate(files, 1):
        if on_step:
            on_step(f"{i}/{len(files)} · {Path(p).name}")
        try:
            dest = library._free_dest(inbox, Path(p).name)
            tmp = dest.with_name(dest.name + ".part")  # inbox не чіпає .part, поки копіюється
            shutil.copy2(p, tmp)
            os.replace(tmp, dest)
            sigs.append(_sig(Path(p).name, size))
            done += 1
        except OSError as e:
            errors.append(f"{Path(p).name}: {e}")
    if sigs:
        _remember(sigs)
    time.sleep(0.1)
    rep = library.sort_inbox(now=time.time() + 3600) or {}  # щойно скопійовані — уже готові
    text = f"забрано файлів: {done}"
    if rep.get("converted"):
        text += f", перетворено у mp4/mp3: {rep['converted']}"
    if errors:
        text += f"; не вдалося: {len(errors)} ({errors[0][:80]})"
    log.info("Імпорт: %s", text)
    return text
