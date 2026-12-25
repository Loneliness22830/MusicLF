"""87. «Паспорт» поста: звідки взялись файли і що з постом відбувалось (створено, час, помилки, вихід).

Лежить у папці поста як passport.json і їде разом із ним в архів, тож в Історії теж видно.
"""
import json
from datetime import datetime
from pathlib import Path

FILE = "passport.json"
MAX_EVENTS = 60


def read(folder):
    try:
        data = json.loads((Path(folder) / FILE).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(folder, data):
    from fsutil import atomic_write_text

    atomic_write_text(Path(folder) / FILE, json.dumps(data, ensure_ascii=False, indent=1))


def add(folder, text, when=None):
    """Додає подію. Ніколи не кидає помилок: паспорт — не привід зламати роботу."""
    try:
        folder = Path(folder)
        if not folder.is_dir():
            return
        data = read(folder)
        ev = data.setdefault("events", [])
        stamp = (when or datetime.now()).strftime("%Y-%m-%d %H:%M")
        if ev and ev[-1][1] == text:  # той самий запис підряд — лише час
            ev[-1][0] = stamp
        else:
            ev.append([stamp, str(text)[:300]])
        data["events"] = ev[-MAX_EVENTS:]
        _write(folder, data)
    except Exception:
        pass


def created(folder, how, video="", songs=(), d8=""):
    """Звідки пост: how — «з папок», «вручну», «з телефону»…; video/songs — початкові назви файлів."""
    try:
        data = read(folder)
        data["created"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        data["how"] = how
        data["sources"] = {"video": Path(video).name if video else "", "songs": [Path(s).name for s in songs if s],
                           "d8": d8}
        _write(folder, data)
        parts = ([f"відео «{Path(video).name}»"] if video else []) + [f"«{Path(s).name}»" for s in songs if s]
        add(folder, f"створено {how}" + (": " + ", ".join(parts) if parts else ""))
    except Exception:
        pass


def video_name(folder):
    return (read(folder).get("sources") or {}).get("video", "")


def lines(folder):
    """[(«дд.мм гг:хх», текст)] від найстарішої події."""
    out = []
    for stamp, text in read(folder).get("events") or []:
        try:
            stamp = datetime.strptime(stamp, "%Y-%m-%d %H:%M").strftime("%d.%m %H:%M")
        except ValueError:
            pass
        out.append((stamp, text))
    return out


def html(folder):
    """Список подій для st.markdown (починається з «<»)."""
    from html import escape

    data = read(folder)
    rows = lines(folder)
    if not rows:
        return '<div class="pass"><i>Паспорт порожній: пост створено до оновлення.</i></div>'
    head = ""
    src = data.get("sources") or {}
    if src.get("video") or src.get("songs"):
        head = ('<div class="pass-src">' + escape(" · ".join(([src["video"]] if src.get("video") else [])
                                                         + list(src.get("songs") or []))) + "</div>")
    return '<div class="pass">' + head + "".join(
        f"<div><b>{escape(s)}</b><span>{escape(t)}</span></div>" for s, t in rows[-15:]) + "</div>"
