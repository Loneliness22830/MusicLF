"""Теги й тривалість пісні: файл читається раз (і назавжди, поки не зміниться), далі — з пам'яті програми.
Раніше кожне відкриття «Черги» заново читало всі пісні разом із картинками всередині."""
import frame
import memo

_MEM = {}
NONE = {"t": None, "a": None, "g": [], "d": 0.0, "r": 0, "b": 0}


def _read(path):
    out, info, tags = dict(NONE, g=[]), None, None
    try:  # усе за одне читання файлу
        from mutagen.easyid3 import EasyID3
        from mutagen.mp3 import MP3

        f = MP3(str(path), ID3=EasyID3)
        info, tags = f.info, f.tags
    except Exception:  # щось одне зіпсоване (теги чи звук) — беремо, що читається
        try:
            from mutagen.mp3 import MP3

            info = MP3(str(path)).info
        except Exception:
            pass
        try:
            from mutagen.easyid3 import EasyID3

            tags = EasyID3(str(path))
        except Exception:
            pass
    if info is not None:
        out.update(d=float(info.length or 0), r=int(getattr(info, "sample_rate", 0) or 0), b=int(getattr(info, "bitrate", 0) or 0))
    if tags:
        out.update(t=(tags.get("title") or [None])[0], a=(tags.get("artist") or [None])[0], g=list(tags.get("genre") or []))
    return out


def get(path, known_stat=None):
    """-> {"t": назва або None, "a": виконавець або None, "g": жанри, "d": тривалість, "r": частота, "b": бітрейт}."""
    try:
        st = frame.stat(path) if known_stat is None else known_stat
    except OSError:
        return NONE
    key = (str(path), st.st_size, st.st_mtime_ns)
    hit = _MEM.get(key)
    if hit is None:
        memo_key = memo.key_of("tags", path, st.st_size, st.st_mtime_ns)
        hit = memo.raw(memo_key)
        if hit is None:
            hit = _read(path)
            if not hit["d"] and hit["t"] is None:  # не прочиталась (зайнята чи ще копіюється) — не запам'ятовуємо
                return hit
            memo.raw_put(memo_key, hit)
        if len(_MEM) > 5000:
            _MEM.clear()
        _MEM[key] = hit
    return hit
