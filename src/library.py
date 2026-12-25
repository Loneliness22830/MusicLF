"""Бібліотека файлів на ПК: папки video і music у папці програми.

Ти кидаєш у них відео (mp4) і пісні (mp3), а панель і бот складають із них
пропозиції постів на майбутнє. Коли пост створено, його файли ПЕРЕМІЩУЮТЬСЯ
в чергу (queue/NNN), тож із папок video і music вони зникають.

Також тут:
  * пошук файлів, які вже стоять у майбутніх постах (дублікати) — їх можна прибрати;
  * збереження файлів, які надіслали боту в Telegram.
"""
import hashlib
import json
import os
import random
import re
import shutil
import threading
import time
from datetime import datetime, timedelta
from datetime import time as dtime
from pathlib import Path

from applog import get_logger
from poster import BASE, list_queue
from queueutil import QUEUE_LOCK, next_free_name, set_target
import frame

log = get_logger()

VIDEO_NAMES = ("video", "videos", "відео")
MUSIC_NAMES = ("music", "musics", "songs", "музика", "пісні")
VIDEO_EXT = {".mp4"}
MUSIC_EXT = {".mp3"}
SKIP_SUFFIX = (".part", ".tmp", ".crdownload", ".download", ".partial")
FRESH = 5  # секунд: файл, змінений щойно, ще копіюється — не чіпаємо
MODES = {"smart": "🤖 Розумно", "names": "🔤 За назвами", "random": "🎲 Випадково"}
_STOP = {"official", "video", "videos", "music", "lyrics", "lyric", "audio", "clip", "feat", "remix", "edit",
         "the", "and", "mp3", "mp4", "full", "version", "slowed", "reverb", "speed", "sped", "кліп", "пісня", "відео"}

_LOCK = threading.RLock()
FROM_BOT = set()  # файли, які зберіг бот (про них не треба окремо сповіщати)
_META = {}  # (шлях, розмір, час) -> метадані пісні
_FP = {}  # (шлях, розмір, час) -> відбиток файлу


# =====================================================================
#  Папки
# =====================================================================
_DIRS = {}


@frame.once()
def _find_dir(names, create=True):
    """Папка з однією з назв (без урахування регістру: Video, VIDEO…). Знайдену пам'ятаємо, поки вона є."""
    was = _DIRS.get((BASE, names))
    if was is not None and was.is_dir():
        return was
    try:
        with os.scandir(BASE) as it:
            got = sorted(e.name for e in it if e.name.lower() in names and e.is_dir())
        if got:
            _DIRS[(BASE, names)] = BASE / got[0]
            return BASE / got[0]
    except OSError:
        pass
    d = BASE / names[0]
    if create:
        d.mkdir(exist_ok=True)
    return d


def video_dir(create=True):
    return _find_dir(VIDEO_NAMES, create)


def music_dir(create=True):
    return _find_dir(MUSIC_NAMES, create)


SOUND_NAMES = ("sounds", "звуки")
SOUND_EXT = {".mp3", ".m4a", ".wav", ".ogg", ".flac", ".aac", ".opus"}


def sounds_dir(create=True):
    """Папка «sounds»: пісні й звуки, які можна накласти на відео без звуку (з неї нічого не забирається)."""
    return _find_dir(SOUND_NAMES, create)


def sound_files(limit=800):
    """-> [{path, name, artist, title, dur}] з папки sounds (і підпапок)."""
    d = sounds_dir(create=False)
    if not d.exists():
        return []
    out = []
    for p in sorted(d.iterdir(), key=lambda x: _natural(x.name)):  # лише сама папка, без підпапок
        if p.is_file() and p.suffix.lower() in SOUND_EXT and not p.name.startswith("."):
            try:
                st_ = p.stat()
                meta = _song_meta(p, (str(p), st_.st_size, st_.st_mtime_ns))
            except OSError:
                continue
            out.append({"path": p, "name": p.name, "artist": meta.get("artist", ""),
                        "title": meta.get("title") or p.stem, "dur": int(meta.get("dur") or 0)})
            if len(out) >= limit:
                break
    return out


INBOX_NAMES = ("inbox", "вхідні")
AUDIO_CONVERT = {".m4a", ".wav", ".flac", ".ogg", ".aac", ".opus", ".wma", ".webm_audio"}
VIDEO_CONVERT = {".mov", ".mkv", ".webm", ".avi", ".m4v", ".3gp"}
_INBOX_LOCK = threading.Lock()
INBOX_LAST = {"report": None}


def inbox_dir(create=True):
    """Папка «inbox»: кидай туди будь-які відео й пісні — програма сама розкладе по video і music."""
    return _find_dir(INBOX_NAMES, create)


def _free_dest(folder, name):
    dest = folder / name
    n = 2
    while dest.exists():
        dest = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"
        n += 1
    return dest


def inbox_pending(now=None):
    """Файли в inbox, які вже докопіювались (не чіпаємо те, що ще пишеться)."""
    now = now or time.time()
    d = inbox_dir(create=False)
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.rglob("*")):  # цілі папки теж: закинув папку з альбомом — розкладеться все
        name = p.name.lower()
        if not p.is_file() or name.startswith((".", "~$")) or name.endswith(SKIP_SUFFIX) or ".tmp." in name:
            continue
        if any(part.startswith(".") for part in p.relative_to(d).parts[:-1]):
            continue
        try:
            if now - p.stat().st_mtime < FRESH * 2:
                continue
        except OSError:
            continue
        out.append(p)
    return out


def sort_inbox(now=None):
    """Розкладає inbox: mp4 -> video, mp3 -> music; інші аудіо (m4a, wav, flac…) переводить у mp3,
    інші відео (mov, mkv, webm…) — у mp4. Оригінали після перетворення йдуть у кошик.
    -> {"moved", "converted", "skipped": [назви], "errors": [текст]} або None, якщо вже працює."""
    if not _INBOX_LOCK.acquire(blocking=False):
        return None
    rep = {"moved": 0, "converted": 0, "skipped": [], "errors": []}
    try:
        for p in inbox_pending(now):
            ext = p.suffix.lower()
            try:
                if ext in VIDEO_EXT or ext in MUSIC_EXT:
                    folder = video_dir() if ext in VIDEO_EXT else music_dir()
                    shutil.move(str(p), str(_free_dest(folder, safe_name(p.stem, ext, "file"))))
                    rep["moved"] += 1
                elif ext in AUDIO_CONVERT or ext in VIDEO_CONVERT:
                    if _on_battery() and ext in VIDEO_CONVERT:
                        continue  # перетворення відео — важке: зачекаємо, поки ноутбук на зарядці
                    _convert_inbox(p, ext in VIDEO_CONVERT)
                    rep["converted"] += 1
                else:
                    rep["skipped"].append(p.name)
            except Exception as e:
                rep["errors"].append(f"{p.name}: {e}")
                log.warning("inbox: %s — %s", p.name, e)
        root = inbox_dir(create=False)
        for sub in sorted((x for x in root.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)):
            try:
                sub.rmdir()  # порожні папки після розкладання прибираємо (непорожні лишаються)
            except OSError:
                pass
        if rep["moved"] or rep["converted"]:
            invalidate()
            log.info("inbox: розкладено %s, перетворено %s", rep["moved"], rep["converted"])
        INBOX_LAST["report"] = rep
        return rep
    finally:
        _INBOX_LOCK.release()


def _on_battery():
    try:
        import power

        return bool(power.polite_wait())  # батарея або ПК зайнятий — важке перетворення почекає
    except Exception:
        return False


def _convert_inbox(src, is_video):
    import media

    ff = media.ffmpeg_path()
    if not ff:
        raise RuntimeError("для перетворення потрібен ffmpeg (winget install ffmpeg)")
    ext = ".mp4" if is_video else ".mp3"
    folder = video_dir() if is_video else music_dir()
    dest = _free_dest(folder, safe_name(src.stem, ext, "file"))
    tmp = dest.with_name(dest.stem + ".tmp" + ext)
    media.need_space(folder, src.stat().st_size, factor=1.5)
    if is_video:
        cmd = [ff, "-y", "-i", str(src), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
               "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(tmp)]
    else:
        cmd = [ff, "-y", "-i", str(src), "-vn", "-c:a", "libmp3lame", "-q:a", "0", "-ar", "44100", "-ac", "2",
               "-id3v2_version", "3", "-write_xing", "1", str(tmp)]
    r = media.run_ff(cmd, 3600, heavy=is_video)
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg не зміг перетворити файл: " + (r.stderr or "")[-200:])
    media.replace_retry(tmp, dest)
    try:
        import trash

        trash.put_file(src)  # оригінал — у кошик (7 днів), а не одразу назавжди
    except Exception:
        src.unlink(missing_ok=True)


def sort_inbox_async():
    """Запускає розкладання inbox у фоні (перетворення можуть тривати хвилини)."""
    if _INBOX_LOCK.locked() or not inbox_pending():
        return False
    threading.Thread(target=sort_inbox, name="mlf-inbox", daemon=True).start()
    return True


def open_folder(path):
    """Відкриває папку у Провіднику (лише Windows; деінде мовчки нічого)."""
    try:
        if hasattr(os, "startfile"):
            os.startfile(str(path))  # noqa: S606 — свідомо: папка програми
            return True
    except OSError:
        pass
    return False


# =====================================================================
#  Метадані й відбитки
# =====================================================================
def _split_name(stem):
    """«Виконавець - Назва» з імені файлу."""
    for sep in (" - ", " – ", " — ", "-"):
        if sep in stem:
            a, t = stem.split(sep, 1)
            if a.strip() and t.strip():
                return a.strip(), t.strip()
    return "", stem.strip()


def _song_meta(path, key):
    meta = _META.get(key)
    if meta:
        return meta
    try:
        import memo

        saved = memo.get("meta", path)
    except Exception:
        saved = None
    if saved and saved.get("dur"):  # без тривалості — перечитуємо (раніше її могли не визначити)
        import names

        saved = dict(saved, artist=names.fix_text(saved.get("artist", "")), title=names.fix_text(saved.get("title", "")))
        _META[key] = saved
        return saved
    artist, title, dur = "", "", 0
    try:
        from mutagen.easyid3 import EasyID3

        tags = EasyID3(str(path))
        artist = (tags.get("artist") or [""])[0]
        title = (tags.get("title") or [""])[0]
    except Exception:
        pass
    try:
        from mutagen.mp3 import MP3

        dur = int(MP3(str(path)).info.length)
    except Exception:
        dur = 0
    if not dur:  # не MP3 усередині, m4a/wav/ogg тощо — інший спосіб, а як ні — ffprobe
        try:
            import audiofix

            dur = int(audiofix.duration(path) or 0)
        except Exception:
            dur = 0
    import names

    fa, ft = _split_name(names.clean(Path(path).stem))
    meta = {"artist": names.fix_text((artist or fa).strip()), "title": names.fix_text((title or ft).strip()), "dur": dur}
    if len(_META) > 5000:
        _META.clear()
    _META[key] = meta
    try:
        import memo

        memo.put("meta", path, meta)
    except Exception:
        pass
    return meta


def _id3_len(head):
    """Довжина тегу ID3v2 на початку mp3 (теги змінюються при обробці, звук — ні)."""
    if len(head) >= 10 and head[:3] == b"ID3":
        size = (head[6] & 0x7F) << 21 | (head[7] & 0x7F) << 14 | (head[8] & 0x7F) << 7 | (head[9] & 0x7F)
        return 10 + size + (10 if head[5] & 0x10 else 0)
    return 0


def fingerprint(path, size=None, mtime_ns=None):
    """Відбиток вмісту: однаковий для копій файлу. Для mp3 теги не враховуються,
    тож пісня з черги (з уже зміненими тегами) впізнається як та сама."""
    import memo

    p = Path(path)
    if mtime_ns is None:
        try:
            st = frame.stat(p)
        except OSError:
            return None
        size, mtime_ns = st.st_size, st.st_mtime_ns
    key = (str(p), size, mtime_ns)
    if key in _FP:
        return _FP[key]
    note = memo.key_of("fp", p, size, mtime_ns)
    saved = memo.raw(note)  # між запусками: інакше щоразу по 256 КБ з кожного відео й пісні
    if saved:
        _FP[key] = saved
        return saved
    try:
        with open(p, "rb") as f:
            head = f.read(10)
            start = _id3_len(head) if p.suffix.lower() == ".mp3" else 0
            end = size
            if p.suffix.lower() == ".mp3" and size > 128:
                f.seek(size - 128)
                if f.read(3) == b"TAG":
                    end -= 128
            f.seek(start)
            chunk = f.read(min(256 * 1024, max(0, end - start)))
    except OSError:
        return None
    fp = f"{max(0, end - start)}:{hashlib.sha1(chunk).hexdigest()}"
    if len(_FP) > 20000:
        _FP.clear()
    _FP[key] = fp
    memo.raw_put(note, fp)
    return fp


_8D_RE = re.compile(r"(?i)(?<![a-zа-яіїєґ0-9])8\s*-?\s*d(?![a-zа-яіїєґ0-9])")
_8D_NOISE = re.compile(r"(?i)\b(audio|version|versión|use headphones|headphones|навушники|версія|аудіо)\b|🎧")


def is_8d(item_or_name):
    """Це 8D-версія? (у назві є «8D»: «Song (8D)», «8D Audio», «song_8d»…)"""
    name = item_or_name["name"] if isinstance(item_or_name, dict) else str(item_or_name)
    return bool(_8D_RE.search(Path(name).stem.replace("_", " ")))


def base_key(name):
    """Назва без «8D» і зайвих слів — щоб знайти пару «пісня ↔ її 8D-версія»."""
    stem = Path(str(name)).stem.replace("_", " ")
    stem = _8D_RE.sub(" ", stem)
    stem = _8D_NOISE.sub(" ", stem)
    stem = re.sub(r"[\(\)\[\]\{\}]", " ", stem)
    return re.sub(r"[^\w]+", "", stem.lower())


def find_8d(song, songs, exclude=()):
    """8D-версія пісні з папки music (або None)."""
    key = base_key(song["name"])
    if not key:
        return None
    cands = [s for s in songs if s["rel"] not in exclude and s["rel"] != song["rel"] and is_8d(s)]
    for s in cands:  # спершу точний збіг назви
        if base_key(s["name"]) == key:
            return s
    for s in cands:  # «Believer 8D» до «Imagine Dragons - Believer»
        k8 = base_key(s["name"])
        if min(len(k8), len(key)) >= 5 and (k8 in key or key in k8):
            return s
    return None


def _natural(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def _files(root, exts):
    """[(шлях, stat)] з папки й підпапок. На Windows розмір і час приходять разом зі списком — без окремих звернень."""
    out, todo = [], [str(root)]
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    low = e.name.lower()
                    if e.is_dir():
                        if not e.is_symlink():
                            todo.append(e.path)
                    elif (not low.startswith((".", "~$")) and not low.endswith(SKIP_SUFFIX) and ".tmp." not in low
                          and os.path.splitext(low)[1] in exts):
                        try:
                            out.append((Path(e.path), e.stat()))
                        except OSError:
                            continue
        except OSError:
            continue
    return out


_SCAN = {"t": 0.0, "res": None, "sig": None}
SCAN_TTL = 2.0  # секунд: кілька перемальовувань поспіль не перечитують диск


def _mtime(path):
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


def invalidate():
    """Скинути кеш (після того, як файли в папках змінила сама програма)."""
    _SCAN["t"] = 0.0
    _SCAN["res"] = None
    _DUP["key"] = None


def scan(now=None, fresh=False):
    """Що лежить у папках (кешується на SCAN_TTL секунд; fresh=True — читати диск заново). -> {"videos": [...], "songs": [...], "busy": [назви], "dirs": (video, music)}
    Кожен файл — словник: rel (шлях відносно папки програми), path, name, size, mtime, kind,
    для пісень ще artist, title, dur (секунди)."""
    cached = now is None and not fresh
    vdir, mdir = video_dir(), music_dir()
    sig = (_mtime(vdir), _mtime(mdir), _mtime(BASE))  # новий файл у папці змінює її час
    if (cached and _SCAN["res"] is not None and _SCAN["sig"] == sig
            and time.monotonic() - _SCAN["t"] < SCAN_TTL):
        return _SCAN["res"]
    now = time.time() if now is None else now
    res = {"videos": [], "songs": [], "busy": [], "dirs": (vdir, mdir)}
    with _LOCK:
        for kind, root, exts in (("video", vdir, VIDEO_EXT), ("song", mdir, MUSIC_EXT)):
            for p, st in _files(root, exts):
                if now - st.st_mtime < FRESH or st.st_size == 0:
                    res["busy"].append(p.name)  # ще копіюється
                    continue
                item = {
                    "rel": p.relative_to(BASE).as_posix(), "path": p, "name": p.name, "size": st.st_size,
                    "mtime": st.st_mtime, "ns": st.st_mtime_ns, "kind": kind, "artist": "", "title": p.stem, "dur": 0,
                    "is8d": kind == "song" and is_8d(p.name),
                }
                if kind == "song":
                    item.update(_song_meta(p, (str(p), st.st_size, st.st_mtime_ns)))
                res["videos" if kind == "video" else "songs"].append(item)
    for k in ("videos", "songs"):
        res[k].sort(key=lambda i: _natural(i["rel"]))
    if cached:
        _SCAN.update(t=time.monotonic(), res=res, sig=sig)
    return res


def future_files():
    """Файли майбутніх постів: черга і відкладені в Telegram."""
    return [p for p, _ in _future()]


def _future():
    """[(шлях, stat)] — зі списків папок, без окремого звернення до кожного файлу."""
    out = []
    folders = list(list_queue())
    try:
        with os.scandir(BASE / "scheduled") as it:
            folders += [BASE / "scheduled" / e.name for e in it if e.is_dir()]
    except OSError:
        pass
    for f in folders:
        try:
            with os.scandir(f) as it:
                out += [(f / e.name, e.stat()) for e in it
                        if os.path.splitext(e.name)[1].lower() in VIDEO_EXT | MUSIC_EXT and e.is_file()]
        except OSError:
            pass
    return out


_DUP = {"key": None, "res": {}}


def duplicates(lib):
    """Файли з папок, однакові з тими, що вже є в майбутніх постах.
    -> {rel: назва папки поста}. Для того самого результату scan() рахується один раз."""
    if _DUP["key"] is lib and lib is _SCAN["res"]:
        return _DUP["res"]
    res = _duplicates(lib)
    _DUP.update(key=lib, res=res)
    return res


def _duplicates(lib):
    used, sizes = {}, {v["size"] for v in lib["videos"]}  # однакові відео мають однаковий розмір — решту й не читаємо
    twins = set()
    for p, st in _future():
        if p.suffix.lower() in VIDEO_EXT:
            if st.st_size not in sizes:
                continue
            twins.add(st.st_size)
        fp = fingerprint(p, st.st_size, st.st_mtime_ns)
        if fp:
            used.setdefault(fp, p.parent.name)
    if not used:
        return {}
    out = {}
    for item in [v for v in lib["videos"] if v["size"] in twins] + lib["songs"]:
        fp = fingerprint(item["path"], item["size"], item.get("ns"))
        if fp in used:
            out[item["rel"]] = used[fp]
    return out


def folder_duplicates(lib):
    """Однакові файли всередині самих папок video/music: [(зайва копія, що лишається)] (rel)."""
    first, out = {}, []
    for item in sorted(lib["videos"] + lib["songs"], key=lambda i: (len(i["rel"]), i["rel"])):
        fp = fingerprint(item["path"])
        if not fp:
            continue
        if fp in first:
            out.append((item["rel"], first[fp]))
        else:
            first[fp] = item["rel"]
    return out


def rename_file(rel, new_name):
    """Перейменовує файл у папці video/music. -> новий шлях. ValueError — зрозумілою мовою."""
    src = _src(rel)
    ext = src.suffix.lower()
    name = safe_name(new_name, ext, "")
    if name == ext:
        raise ValueError("порожня назва")
    dest = src.with_name(name)
    if dest == src:
        return src
    if dest.exists() and dest.resolve() != src.resolve():
        raise ValueError(f"файл «{name}» уже є в цій папці")
    src.rename(dest)
    side = caption_sidecar(src)
    if side.exists():  # підпис до відео їде разом із ним
        try:
            side.rename(caption_sidecar(dest))
        except OSError:
            pass
    invalidate()
    return dest


def remove_files(rels, to_trash=False):
    """Видаляє файли з папок video/music (лише звідти); to_trash — у кошик на тиждень. -> (видалено, помилки)."""
    done, errors = 0, []
    roots = [video_dir().resolve(), music_dir().resolve()]
    for rel in rels:
        p = (BASE / rel).resolve()
        if not any(root in p.parents for root in roots):
            errors.append(f"{rel}: не з папок video/music")
            continue
        try:
            if to_trash:
                import trash

                trash.put_file(p)
            else:
                p.unlink()
            done += 1
            invalidate()
        except OSError as e:
            errors.append(f"{p.name}: {e}")
    return done, errors


# =====================================================================
#  Пропозиції постів
# =====================================================================
def _tokens(text):
    return {t for t in re.findall(r"[^\W\d_]{3,}", (text or "").lower()) if t not in _STOP}


def _artist_key(song):
    return re.sub(r"\W+", "", (song.get("artist") or "").lower())


def max_posts(n_videos, n_songs, per_post):
    if n_videos and n_songs:
        return min(n_videos, -(-n_songs // per_post))
    if n_videos:
        return n_videos
    return -(-n_songs // per_post)


def suggest(videos, songs, per_post=1, count=None, mode="smart", seed=0, exclude=()):
    """Пропонує пости. -> [{"video": rel або "", "songs": [rel], "why": [пояснення]}].
    smart: спершу найстаріші файли (щоб нічого не залежувалось), пісня з назвою як у
    відео — в один пост, без однакових виконавців підряд."""
    mode8d = per_post == "8d"
    per_post = 2 if per_post == 2 else 1
    skip = set(exclude)
    vids = [v for v in videos if v["rel"] not in skip]
    pool = [s for s in songs if s["rel"] not in skip]
    pool8d = []
    if mode8d:  # оригінали йдуть у пости, 8D-файли — лише як пара до свого оригіналу
        pool8d = [s for s in pool if is_8d(s)]
        pool = [s for s in pool if not is_8d(s)]
    rnd = random.Random(seed)
    if mode == "random":
        rnd.shuffle(vids)
        rnd.shuffle(pool)
    elif mode == "smart":
        vids.sort(key=lambda i: (i["mtime"], _natural(i["rel"])))
        if seed:
            rnd.shuffle(pool)  # «інші варіанти»: той самий принцип, інший порядок пісень
        else:
            pool.sort(key=lambda i: (i["mtime"], _natural(i["rel"])))
    total = max_posts(len(vids), len(pool), per_post)
    count = total if count is None else max(0, min(int(count), total))
    plan, recent = [], []
    matcher = None
    if mode == "smart":  # 36: настрій — лише з уже порахованого наперед (швидко)
        try:
            import appsettings as _A
            import mood

            if _A.load().get("mood_match", True):
                matcher = mood.Matcher(vids, pool)
                if not matcher.ready():
                    matcher = None
        except Exception:
            matcher = None
    for i in range(count):
        v = vids[i] if i < len(vids) else None
        picked, why = [], []
        for j in range(per_post):
            if not pool:
                break
            best = None
            if mode == "smart" and v is not None and j == 0:
                liked, good = remembered(v["name"])
                if liked:
                    best = next((s for s in pool if _song_artist_key(s) in liked), None)
                    if best is not None:
                        why.append("таке поєднання вже добре зайшло в каналі" if good
                                   else "ти вже ставив цього виконавця до схожого відео")
            if best is None and mode == "smart" and v is not None and j == 0:
                vt = _tokens(Path(v["name"]).stem)
                if vt:
                    scored = [(len(vt & _tokens(f"{s['artist']} {s['title']} {Path(s['name']).stem}")), -k, s)
                              for k, s in enumerate(pool)]
                    top = max(scored, key=lambda x: (x[0], x[1]))
                    if top[0] > 0:
                        best = top[2]
                        why.append("пісня пасує до назви відео")
            if best is None and matcher is not None and v is not None and j == 0:
                busy = {x for grp in recent[-2:] for x in grp}
                cands = [s for s in pool[:10] if not _artist_key(s) or _artist_key(s) not in busy]
                best, mwhy = matcher.pick(v, cands)
                if best is not None:
                    why.append(mwhy)
            if best is None and mode == "smart":
                busy = {_artist_key(s) for s in picked} | {x for grp in recent[-2:] for x in grp}
                best = next((s for s in pool if not _artist_key(s) or _artist_key(s) not in busy), None)
                if best is None:
                    best = pool[0]
                elif best is not pool[0] and "різні виконавці" not in why:
                    why.append("різні виконавці")
            if best is None:
                best = pool[0]
            pool.remove(best)
            picked.append(best)
        recent.append({_artist_key(s) for s in picked if _artist_key(s)})
        item = {"video": v["rel"] if v else "", "songs": [s["rel"] for s in picked], "why": why}
        if mode8d:
            twin = find_8d(picked[0], pool8d) if picked else None
            if twin is not None:
                pool8d.remove(twin)
            item["d8"] = twin["rel"] if twin else ""  # "" — 8D зробить програма (ffmpeg)
            why.append("8D-версія з папки" if twin else "8D зробить програма")
        plan.append(item)
    return plan


def make_slots(count, start_day, times, taken, now=None, weekend=None, gap=0):
    """`count` вільних моментів часу (щодня в часи times; у суботу й неділю — weekend,
    якщо він заданий), починаючи з дня start_day. Час зайнятий, якщо на нього (або ближче
    ніж gap хвилин) уже стоїть пост — у черзі чи відкладений у Telegram."""
    import bisect

    slots = []
    if not times or count <= 0:
        return slots
    now = now or datetime.now()
    busy = sorted({t.replace(second=0, microsecond=0) for t in taken if t})
    near = timedelta(minutes=max(0, int(gap or 0)))

    def free(dt):
        if not near:
            i = bisect.bisect_left(busy, dt)
            return not (i < len(busy) and busy[i] == dt)
        i = bisect.bisect_right(busy, dt - near)  # рівно gap хвилин — уже можна
        return not (i < len(busy) and busy[i] < dt + near)

    day = start_day
    for _ in range(3650):
        for t in sorted(weekend if weekend and day.weekday() >= 5 else times):
            hh, mm = map(int, t.split(":"))
            dt = datetime.combine(day, dtime(hh, mm))
            if dt > now and free(dt):
                slots.append(dt)
                if len(slots) == count:
                    return slots
        day += timedelta(days=1)
    return slots


def week_slots(settings, count, start_day, taken, now=None, times=None):
    """Те саме, що make_slots, але з розкладом із налаштувань: будні — default_times,
    вихідні — weekend_times. Якщо передано власні times, що відрізняються від
    стандартних, вихідні не підставляються (людина обрала час вручну)."""
    std = list(settings.get("default_times") or [])
    times = list(times) if times is not None else std
    weekend = settings.get("weekend_times") or None
    if sorted(times) != sorted(std):
        weekend = None
    gap = min(60, int(settings.get("min_gap", 0) or 0))  # «надто близько» — теж зайнято
    return make_slots(count, start_day, times, taken, now=now, weekend=weekend, gap=gap)


# =====================================================================
#  Створення постів (файли переміщуються в чергу)
# =====================================================================
def _src(rel):
    """Шлях файлу з папок video/music або ValueError."""
    p = (BASE / rel).resolve()
    roots = [video_dir().resolve(), music_dir().resolve()]
    if not any(root in p.parents for root in roots):
        raise ValueError(f"«{rel}» не з папок video/music")
    if not p.is_file():
        raise ValueError(f"файлу «{Path(rel).name}» уже немає в папці")
    return p


def create_post(video_rel, song_rels, when=None, process_tags=True, target="main", d8=None, on_step=None,
                how="з папок"):
    """Створює пост у кінці черги, ПЕРЕМІЩУЮЧИ файли з папок. -> папка поста.
    d8: None — без 8D; шлях — 8D-файл із папки стає другою піснею; "" — 8D робить ffmpeg
    з першої пісні. Якщо щось не вдалося, уже переміщені файли повертаються назад."""
    from scheduler import set_schedule

    if not video_rel and not song_rels:
        raise ValueError("порожній пост")
    if d8 is not None and len(song_rels) != 1:
        raise ValueError("для «пісня + 8D» потрібна рівно одна пісня")
    srcs = ([("video.mp4", _src(video_rel))] if video_rel else []) + [
        (f"song{j}.mp3", _src(r)) for j, r in enumerate(song_rels, 1)
    ]
    pair_artists = []  # для «пам'яті пар»: виконавці з тегів (до переміщення файлів)
    if video_rel:
        for r in song_rels:
            try:
                p_ = _src(r)
                st_ = p_.stat()
                a_ = (_song_meta(p_, (str(p_), st_.st_size, st_.st_mtime_ns))["artist"] or "").strip().lower()
            except Exception:
                a_ = ""
            pair_artists.append(a_ or _artist_from_name(r))
    made = None  # 8D, зроблена програмою (тимчасовий файл)
    if d8:
        srcs.append(("song2.mp3", _src(d8)))
    elif d8 == "":
        import media

        if on_step:
            on_step(f"🌀 Роблю 8D-версію «{Path(song_rels[0]).stem}»")
        tmp_dir = BASE / "temp_8d"
        tmp_dir.mkdir(exist_ok=True)
        import appsettings as A

        made = media.make_8d(srcs[-1][1], tmp_dir / f"{os.getpid()}_{time.time_ns()}.mp3",
                             media.opts_8d(A.load()))  # поза блокуванням черги
    originals = {}
    with QUEUE_LOCK:
        folder = next_free_name()
        folder.mkdir(parents=True)
        moved = []
        try:
            for dest_name, src in srcs:
                dest = folder / dest_name
                shutil.move(str(src), str(dest))
                moved.append((dest, src))
                originals[dest] = src.name
            if made is not None:
                dest = folder / "song2.mp3"
                shutil.move(str(made), str(dest))
                originals[dest] = f"{Path(song_rels[0]).stem} (8D).mp3"
                made = None
        except Exception:
            for dest, src in reversed(moved):
                try:
                    shutil.move(str(dest), str(src))
                except OSError:
                    log.error("Не вдалося повернути %s у %s", dest, src)
            shutil.rmtree(folder, ignore_errors=True)
            if made is not None:
                made.unlink(missing_ok=True)
            raise
        try:
            import passport

            passport.created(folder, how, video_rel or "",
                             song_rels, "своя з папки" if d8 else ("зробить програма" if d8 == "" else ""))
        except Exception:
            pass
        if when:
            set_schedule(folder, when)
        set_target(folder, target)
        if video_rel:  # підпис, що прийшов разом із відео (переслане в бота) — стає підписом поста
            side = caption_sidecar(BASE / video_rel)
            if side.exists():
                try:
                    shutil.move(str(side), str(folder / "caption.txt"))
                except OSError as e:
                    log.warning("Підпис до відео не перенесено: %s", e)
    if video_rel and any(pair_artists):
        try:
            remember_pair(Path(video_rel).name, [a for a in pair_artists if a])
        except Exception as e:
            log.warning("Пам'ять пар: %s", e)
    if process_tags:
        try:
            import tagger

            for dest, name in originals.items():
                if dest.suffix == ".mp3":
                    tagger.process(dest, name)
        except Exception as e:  # теги — не привід скасовувати пост
            log.warning("Теги для поста %s: %s", folder.name, e)
    if video_rel and song_rels:
        if on_step:
            on_step("🔊 Перевіряю звук у відео")
        import appsettings as A
        import videosound

        videosound.ensure(folder, A.load())  # німе відео — звук із пісні цього ж поста
    invalidate()
    log.info("Пост %s створено з папок: %s", folder.name, ", ".join(originals.values()))
    return folder


# =====================================================================
#  Підпис, що прийшов із відео від бота (файл <назва відео>.caption.txt поруч)
# =====================================================================
def caption_sidecar(video_path):
    p = Path(video_path)
    return p.with_name(p.stem + ".caption.txt")


# =====================================================================
#  Пам'ять пар «відео ↔ пісня»: які виконавці йшли з якими відео
# =====================================================================
PAIRS_FILE = BASE / "pairs.json"
PAIRS_MAX = 400


def _pairs():
    try:
        data = json.loads(PAIRS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def remember_pair(video_name, artists, good=False):
    """Запам'ятовує: слова з назви відео -> виконавці пісень, з якими його поєднали.
    good=True — таке поєднання добре зайшло в каналі (97), його пропонуємо охочіше."""
    vt = sorted(_tokens(Path(video_name).stem))
    if not vt:
        return
    songs = [a.strip().lower() for a in artists if a and a.strip()]
    if not songs:
        return
    old = next((d for d in _pairs() if d.get("v") == vt), {})
    entry = {"v": vt, "a": songs}
    if good or old.get("good"):
        entry["good"] = True
    if good and old.get("good") and old.get("a") == songs:
        return
    data = [d for d in _pairs() if d.get("v") != vt] + [entry]
    from fsutil import atomic_write_text

    atomic_write_text(PAIRS_FILE, json.dumps(data[-PAIRS_MAX:], ensure_ascii=False))


def _artist_from_name(name):
    """«Adele - Hello.mp3» -> «adele». Порожньо, якщо в назві немає « - »."""
    stem = Path(name).stem
    for sep in (" - ", " – ", " — "):
        if sep in stem:
            return re.sub(r"\s+", " ", stem.split(sep, 1)[0]).strip().lower()
    return ""


def remembered(video_name):
    """-> (виконавці, яких раніше ставили до схожого відео (≥ половини спільних слів у назві), чи зайшло це)."""
    vt = _tokens(Path(video_name).stem)
    if not vt:
        return [], False
    best, score, good = [], 0.0, False
    for d in _pairs():
        other = set(d.get("v") or [])
        if not other:
            continue
        j = len(vt & other) / len(vt | other)
        bonus = 0.15 if d.get("good") else 0.0  # пари, що зайшли, — у пріоритеті
        if j >= 0.5 and j + bonus > score:
            best, score, good = list(d.get("a") or []), j + bonus, bool(d.get("good"))
    return best, good


def remembered_artists(video_name):
    return remembered(video_name)[0]


def _song_artist_key(s):
    return (s.get("artist") or _artist_from_name(s["name"]) or "").strip().lower()



def create_posts(entries, on_step=None):
    """entries: [{"video", "songs", "dt" (datetime або None)}] -> ([(папка, пропозиція)], помилки).
    on_step(текст) — що робиться зараз (для смужки прогресу)."""
    created, errors = [], []
    for n, e in enumerate(entries, 1):
        if on_step:
            name = Path(e.get("video") or (e.get("songs") or ["?"])[0]).name
            try:
                on_step(f"Пост {n} з {len(entries)}: {name}")
            except Exception:
                pass
        try:
            created.append((create_post(e.get("video", ""), e.get("songs", []), e.get("dt"),
                                        target=e.get("target", "main"), d8=e.get("d8"), on_step=on_step), e))
        except Exception as err:
            label = Path(e.get("video") or (e.get("songs") or ["?"])[0]).name
            errors.append(f"{label}: {err}")
    return created, errors


def check_plan(entries, lib):
    """Помилки плану: файли, що зникли, повтори, порожні пости. -> [текст]."""
    have = {i["rel"] for i in lib["videos"] + lib["songs"]}
    seen, errors = {}, []
    need_ffmpeg = False
    for n, e in enumerate(entries, 1):
        files = ([e["video"]] if e.get("video") else []) + list(e.get("songs", []))
        if e.get("d8") is not None:  # режим «пісня + 8D»
            if len(e.get("songs", [])) != 1:
                errors.append(f"Пропозиція {n}: для «пісня + 8D» обери пісню.")
            if e["d8"]:
                files.append(e["d8"])
            else:
                need_ffmpeg = True
        if not files:
            errors.append(f"Пропозиція {n}: порожня — обери відео або пісню.")
        for rel in files:
            if rel not in have:
                errors.append(f"Пропозиція {n}: файлу «{Path(rel).name}» уже немає в папці.")
            elif rel in seen:
                errors.append(f"«{Path(rel).name}» стоїть і в пропозиції {seen[rel]}, і в {n}.")
            else:
                seen[rel] = n
    if need_ffmpeg:
        import media

        if not media.ffmpeg_path():
            errors.append("Щоб програма сама робила 8D, потрібен ffmpeg (встанови: winget install ffmpeg) — "
                          "або поклади готові 8D-файли в папку music і обери їх у пропозиціях.")
    return errors


# =====================================================================
#  Файли від бота
# =====================================================================
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(name, ext, fallback):
    """Ім'я файлу для Windows: без заборонених символів, з потрібним розширенням."""
    stem = str(name or "")
    if stem.lower().endswith(ext):
        stem = stem[: -len(ext)]
    stem = _BAD_CHARS.sub(" ", stem)
    stem = re.sub(r"\s+", " ", stem).strip(" .")[:100]
    if not stem or stem.upper() in {"CON", "PRN", "AUX", "NUL"}:
        stem = fallback
    return stem + ext


def target_path(kind, name, size):
    """Куди покласти файл від бота. -> (шлях, уже_є). Однакове ім'я й розмір = той самий файл."""
    folder = video_dir() if kind == "video" else music_dir()
    ext = ".mp4" if kind == "video" else ".mp3"
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    fname = safe_name(name, ext, f"{'video' if kind == 'video' else 'song'}_{stamp}")
    dest = folder / fname
    if dest.exists():
        try:
            if size and dest.stat().st_size == size:
                return dest, True
        except OSError:
            pass
        n = 2
        while dest.exists():
            dest = folder / f"{Path(fname).stem} ({n}){ext}"
            n += 1
    return dest, False


def summary_text(lib=None):
    """Короткий підсумок для бота: скільки чого в папках."""
    lib = lib or scan()
    v, s = lib["videos"], lib["songs"]
    gb = sum(i["size"] for i in v + s) / 1024 ** 3
    return f"🎬 відео: {len(v)} · 🎵 пісень: {len(s)}" + (f" · {gb:.1f} ГБ" if gb >= 0.1 else "")


# =====================================================================
#  Повернути пост із черги назад у папки video / music
# =====================================================================
def _return_name(path, kind):
    """Назва файлу в папці: відео — як було (video.mp4 -> назва з тегів пісні), пісні — «Виконавець - Назва»."""
    import spotify

    if kind == "song":
        return spotify.nice_name(path)
    songs = sorted(path.parent.glob("*.mp3"))
    if songs:  # відео без власної назви: беремо назву першої пісні поста
        return Path(spotify.nice_name(songs[0])).stem + ".mp4"
    return f"video_{path.parent.name}.mp4"


def return_plan(folder):
    """Що станеться, якщо повернути пост у папки.
    -> [{"src": файл поста, "kind": video|song, "dest": куди ляже, "dup": rel однакового файлу в папці або None,
         "is8d": True для 8D-версії — її не повертаємо, а видаляємо (щоб потім не робити 8D з 8D)}]"""
    import spotify

    lib = scan(fresh=True)
    have = {}
    for item in lib["videos"] + lib["songs"]:
        fp = fingerprint(item["path"])
        if fp:
            have.setdefault(fp, item["rel"])
    plan, taken = [], set()
    files = ([(folder / "video.mp4", "video")] if (folder / "video.mp4").exists() else []) + [
        (p, "song") for p in sorted(folder.glob("*.mp3"))
    ]
    for src, kind in files:
        if kind == "song" and spotify._is_8d(src):
            plan.append({"src": src, "kind": kind, "dest": None, "dup": None, "is8d": True})
            continue
        root = video_dir() if kind == "video" else music_dir()
        dup = have.get(fingerprint(src))
        name = _return_name(src, kind)
        dest = root / name
        n = 2
        while dest.exists() or dest in taken:
            dest = root / f"{Path(name).stem} ({n}){Path(name).suffix}"
            n += 1
        taken.add(dest)
        plan.append({"src": src, "kind": kind, "dest": dest, "dup": dup, "is8d": False})
    return plan


def return_post(folder, plan=None):
    """Повертає файли поста в папки video/music і прибирає пост із черги.
    Файли, однакові з тими, що вже лежать у папках (dup), видаляються — копія там уже є.
    8D-версії теж видаляються: оригінал повертається, а 8D програма за потреби зробить знову.
    -> (скільки повернуто, скільки видалено: дублікати й 8D)."""
    from queueutil import QUEUE_LOCK, renumber_queue

    plan = plan if plan is not None else return_plan(folder)
    moved, removed = [], 0
    with QUEUE_LOCK:
        if not folder.is_dir():
            raise ValueError("цього поста вже немає в черзі")
        if (folder / "sent.json").exists():
            raise ValueError("пост саме публікується або частково вийшов — повернути його не можна")
        try:
            for step in plan:
                if step["dup"] or step.get("is8d"):
                    continue
                step["dest"].parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(step["src"]), str(step["dest"]))
                moved.append(step)
        except Exception:
            for step in reversed(moved):  # не вдалося — усе назад у пост
                try:
                    shutil.move(str(step["dest"]), str(step["src"]))
                except OSError:
                    log.error("Не вдалося повернути %s у пост", step["dest"])
            raise
        removed = sum(1 for step in plan if step["dup"] or step.get("is8d"))
        shutil.rmtree(folder, ignore_errors=True)
        renumber_queue()
    invalidate()
    log.info("Пост %s повернуто в папки: файлів %s, дублікатів видалено %s", folder.name, len(moved), removed)
    return len(moved), removed


def write_tags(changes):
    """37. Теги кількох пісень разом: [(rel, виконавець, назва)] -> (скільки змінено, [(назва, помилка)])."""
    done, errors = 0, []
    for rel, artist, title in changes:
        path = BASE / rel
        try:
            from mutagen.easyid3 import EasyID3
            from mutagen.id3 import ID3NoHeaderError

            old = path.stat()  # час файлу лишаємо: інакше «Пакетно» вважало б його щойно скопійованим
            try:
                tags = EasyID3(str(path))
            except ID3NoHeaderError:
                tags = EasyID3()
            for k, v in (("artist", artist), ("title", title)):
                if v.strip():
                    tags[k] = [v.strip()]
                elif k in tags:
                    del tags[k]
            tags.save(str(path), v2_version=3)
            os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns + 1_000_000_000))  # +1 с — кеші бачать зміну
            done += 1
        except Exception as e:
            errors.append((Path(rel).name, str(e)[:120]))
    if done:
        _META.clear()
        invalidate()
    return done, errors


def rename_plan(lib=None):
    """30. Пісні в папці music, назву яких можна зробити «Виконавець - Назва» з тегів. -> [(шлях, нове ім'я)]."""
    lib = lib or scan()
    out, taken = [], set()
    for s in lib["songs"]:
        p = Path(s["path"]) if "path" in s else BASE / s["rel"]
        try:
            from mutagen.easyid3 import EasyID3

            tags = EasyID3(str(p))
            artist = (tags.get("artist") or [""])[0].strip()
            title = (tags.get("title") or [""])[0].strip()
        except Exception:
            continue
        if not (artist and title):
            continue
        mark = " (8D)" if s.get("is8d") and "8d" not in title.lower() else ""
        new = safe_name(f"{artist} - {title}{mark}", ".mp3", p.stem)
        if new == p.name or new.lower() in taken or (p.parent / new).exists():
            continue
        taken.add(new.lower())
        out.append((p, new))
    return out


def rename_by_tags(plan=None):
    """Перейменовує за планом. -> скільки перейменовано."""
    n = 0
    for p, new in plan if plan is not None else rename_plan():
        try:
            p.rename(p.with_name(new))
            n += 1
        except OSError:
            pass
    invalidate()
    return n


# ---------------------------------------------------------------------
#  План на кілька днів: рубрики за днями тижня, рівний розподіл, коли постів мало
# ---------------------------------------------------------------------
def free_files(lib=None):
    """-> (вільні відео, вільні пісні) з папок — без дублікатів."""
    lib = lib or scan()
    dup = duplicates(lib)
    return ([v for v in lib["videos"] if v["rel"] not in dup], [s for s in lib["songs"] if s["rel"] not in dup])


def rubric_folders():
    """Підпапки в music — кандидати в рубрики («retro», «lofi»…)."""
    md = music_dir(create=False)
    if not md.exists():
        return []
    return sorted(p.name for p in md.iterdir() if p.is_dir() and not p.name.startswith("."))


def _in_folder(item, folder):
    parts = item["rel"].split("/")
    return folder in parts[1:-1]


def _spread(slots, n):
    """41. Постів менше, ніж годин: рівно по днях — спершу по одному на день (середня година дня),
    потім по другому… -> n слотів у порядку часу."""
    by_day = {}
    for dt in sorted(slots):
        by_day.setdefault(dt.date(), []).append(dt)
    order = []
    for day in sorted(by_day):
        times = by_day[day]
        mid = len(times) // 2
        pref = sorted(range(len(times)), key=lambda k: (abs(k - mid), -k))
        order.append([times[k] for k in pref])
    chosen, rnd = [], 0
    while len(chosen) < n and any(rnd < len(t) for t in order):
        for t in order:
            if rnd < len(t) and len(chosen) < n:
                chosen.append(t[rnd])
        rnd += 1
    return sorted(chosen)


def week_plan(settings, videos=None, songs=None, days=7, taken=None, now=None):
    """Пости на `days` днів у звичні години: зайняті години пропускаються, рубрики (день тижня → підпапка
    в music) беруть пісні зі своєї папки, а якщо постів не вистачає на всі години — розподіл рівний.
    -> [пропозиція з "dt"] (порядок — за часом)."""
    from datetime import date as _date
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    import appsettings as A

    now = now or _dt.now()
    if videos is None or songs is None:
        videos, songs = free_files()
    if taken is None:
        from scheduler import scheduled_times

        taken = scheduled_times()
    times = settings.get("default_times") or ["09:00", "18:00"]
    per = A.batch_per(settings)
    edge = now + _td(days=days)
    n_slots = days * max(len(times), len(settings.get("weekend_times") or [])) + 2
    slots = [d for d in week_slots(settings, n_slots, _date.today() if now.date() == _date.today() else now.date(),
                                   taken, now=now, times=times) if d <= edge]
    rubrics = {int(k): v for k, v in (settings.get("rubrics") or {}).items() if v}
    rub_folders = set(rubrics.values())
    normal_songs = [s for s in songs if not any(_in_folder(s, f) for f in rub_folders)]
    used, plan = set(), []

    def take(pool_songs, n):
        items = suggest(videos, pool_songs, per, n, "smart", exclude=used)
        for it in items:
            used.update([it.get("video") or ""] + list(it.get("songs") or []) + [it.get("d8") or ""])
        return items

    # спершу рубрики: кожен такий день — пісні зі своєї папки
    rub_slots = [d for d in slots if d.weekday() in rubrics]
    for folder in sorted(rub_folders):
        mine = [d for d in rub_slots if rubrics[d.weekday()] == folder]
        if not mine:
            continue
        pool = [s for s in songs if _in_folder(s, folder)]
        for it, dt in zip(take(pool, len(mine)), mine):
            it["dt"] = dt
            it.setdefault("why", []).append(f"рубрика «{folder}»")
            plan.append(it)
    rest = [d for d in slots if d not in {p["dt"] for p in plan}]
    items = take(normal_songs, len(rest))
    if len(items) < len(rest) and settings.get("stretch", True):
        rest = _spread(rest, len(items))
    for it, dt in zip(items, rest):
        it["dt"] = dt
        plan.append(it)
    if per == "8d":
        import media

        if not media.ffmpeg_path():  # 8D робити нічим — лише пости, де 8D-файл уже є в папці
            plan = [it for it in plan if it.get("d8")]
    return sorted(plan, key=lambda it: it["dt"])
