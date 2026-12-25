"""«Пакетно» → «З папок на ПК»: бот дивиться в папки video і music і пропонує пости.

Пропозиції можна редагувати (інше відео, інші пісні, час, вимкнути пост).
Створені пости забирають свої файли з папок (переміщення в чергу).
"""
import random
from contextlib import nullcontext
from datetime import date, datetime, timedelta
from pathlib import Path

import streamlit as st

import appsettings as A
import library
import media
import progress
import target_ui
import ui
from queueutil import find_by_uid, next_free_name, post_uid, renumber_queue
from scheduler import scheduled_times
from ui import esc

SS = st.session_state
TIME_OPTIONS = sorted({f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)})


def _size(n):
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.0f} {unit}" if unit in ("Б", "КБ") else f"{n:.1f} {unit}"
        n /= 1024


def _dur(sec):
    return f"{sec // 60}:{sec % 60:02d}" if sec else ""


def _label(item):
    if item is None:
        return ""
    if item["kind"] == "song":
        name = f"{item['artist']} — {item['title']}" if item["artist"] else item["title"]
        extra = " · ".join(x for x in (_dur(item["dur"]), _size(item["size"])) if x)
        return f"{name} · {extra}"
    return f"{item['name']} · {_size(item['size'])}"


# =====================================================================
#  План (пропозиції) у сесії
# =====================================================================
def _regen():
    SS["lib_regen"] = True
    SS["lib_show"] = PAGE


def _other_variants():
    SS["lib_seed"] = random.randint(1, 10 ** 6)
    if SS.get("lib_mode") == "names":
        SS["lib_mode"] = "smart"
    SS["lib_regen"] = True


PER = {1: "1", 2: "2", "8d": "1 + 8D"}


def _n_songs(per):
    """Скільки пісень обирається вручну: у режимі «1 + 8D» — одна (друга — її 8D)."""
    return 1 if per == "8d" else per


def _keys(ver, i, per):
    k = f"lp{ver}_{i}"
    return {"on": k + "_on", "v": k + "_v", "s": [f"{k}_s{j}" for j in range(_n_songs(per))], "d": k + "_d",
            "t": k + "_t", "pv": k + "_pv", "d8": k + "_d8" if per == "8d" else None}


def _put_item(ver, i, per, item, dt):
    """Записує пропозицію у віджети (лише до того, як вони намальовані, або в колбеку)."""
    k = _keys(ver, i, per)
    SS[k["on"]] = item.get("on", True)
    SS[k["v"]] = item.get("video", "")
    songs = list(item.get("songs", []))
    for j, key in enumerate(k["s"]):
        SS[key] = songs[j] if j < len(songs) else ""
    if k["d8"]:
        SS[k["d8"]] = item.get("d8") or ""
    if dt:
        SS[k["d"]], SS[k["t"]] = dt.date(), dt.time()


def _build(lib, free_videos, free_songs):
    per, mode = SS["lib_per"], SS["lib_mode"]
    items = library.suggest(free_videos, free_songs, per, SS["lib_count"], mode, SS.get("lib_seed", 0))
    times = SS.get("lib_times") or []
    slots = library.week_slots(A.load(), len(items), SS["lib_start"], scheduled_times(), times=times) if times else []
    ver = SS.get("lib_ver", 0) + 1
    SS["lib_ver"] = ver
    for i, it in enumerate(items):
        it["dt"] = slots[i] if i < len(slots) else None
        _put_item(ver, i, per, it, it["dt"])
    SS["lib_plan"] = {"ver": ver, "per": per, "items": items, "known": sorted(i["rel"] for i in lib["videos"] + lib["songs"])}


def _add_one(free_videos, free_songs):
    """Колбек «＋ Ще пропозиція»: додає пост із файлів, яких ще нема в плані."""
    plan = SS.get("lib_plan")
    if not plan:
        return
    used = set(_used_now(plan))
    extra = library.suggest(free_videos, free_songs, plan["per"], 1, SS.get("lib_mode", "smart"),
                            random.randint(1, 10 ** 6), exclude=used)
    if not extra:
        SS["lib_msg"] = ("warn", "Вільних файлів більше немає: усе вже в пропозиціях.")
        return
    item = extra[0]
    last = None
    for i in range(len(plan["items"])):
        k = _keys(plan["ver"], i, plan["per"])
        if k["d"] in SS and k["t"] in SS:
            last = datetime.combine(SS[k["d"]], SS[k["t"]])
    times = SS.get("lib_times") or []
    taken = set(scheduled_times()) | ({last} if last else set())
    start = max(SS["lib_start"], last.date()) if last else SS["lib_start"]
    slots = [s for s in library.week_slots(A.load(), len(plan["items"]) + 3, start, taken, times=times) if not last or s > last]
    item["dt"] = slots[0] if times and slots else None
    plan["items"].append(item)
    _put_item(plan["ver"], len(plan["items"]) - 1, plan["per"], item, item["dt"])
    SS["lib_show"] = max(SS.get("lib_show", PAGE), len(plan["items"]))  # нову пропозицію одразу видно


def _used_now(plan, skip=None):
    out = []
    for i in range(len(plan["items"])):
        if i == skip:
            continue
        k = _keys(plan["ver"], i, plan["per"])
        if not SS.get(k["on"], True):
            continue
        if SS.get(k["v"]):
            out.append(SS[k["v"]])
        out += [SS.get(s) for s in k["s"] if SS.get(s)]
        if k["d8"] and SS.get(k["d8"]):
            out.append(SS[k["d8"]])
    return out


def _reroll_songs(i, free_songs):
    """Колбек «🎲 Інші пісні»: вільні пісні замість поточних."""
    plan = SS["lib_plan"]
    k = _keys(plan["ver"], i, plan["per"])
    used = set(_used_now(plan, skip=i))
    current = {SS.get(s) for s in k["s"]}
    pool = [s["rel"] for s in free_songs if s["rel"] not in used and s["rel"] not in current
            and not (k["d8"] and s.get("is8d"))]
    if not pool:
        SS["lib_msg"] = ("warn", "Інших вільних пісень немає.")
        return
    random.shuffle(pool)
    for j, key in enumerate(k["s"]):
        if j < len(pool):
            SS[key] = pool[j]
    if k["d8"]:
        _rematch(i, free_songs)


def _rematch(i, free_songs):
    """Колбек: змінилась пісня в режимі «1 + 8D» — шукаємо її 8D-версію в папці."""
    plan = SS["lib_plan"]
    k = _keys(plan["ver"], i, plan["per"])
    song = next((s for s in free_songs if s["rel"] == SS.get(k["s"][0])), None)
    used = set(_used_now(plan, skip=i))
    twin = library.find_8d(song, free_songs, exclude=used) if song else None
    SS[k["d8"]] = twin["rel"] if twin else ""


def _restore(plan):
    """Віджети пропозицій зникають із сесії, коли сторінку не показано (інша сторінка
    чи «Завантажити файли»). Повертаємо їх зі збереженого плану — правки не губляться."""
    for i, item in enumerate(plan["items"]):
        k = _keys(plan["ver"], i, plan["per"])
        if k["v"] not in SS:
            _put_item(plan["ver"], i, plan["per"], item, item.get("dt"))


def _sync(plan):
    """Запам'ятовує в плані поточні значення віджетів."""
    for i, item in enumerate(plan["items"]):
        k = _keys(plan["ver"], i, plan["per"])
        if k["v"] not in SS:
            continue
        item["on"] = bool(SS.get(k["on"], True))
        item["video"] = SS.get(k["v"]) or ""
        item["songs"] = [SS[x] for x in k["s"] if SS.get(x)]
        if k["d8"]:
            item["d8"] = SS.get(k["d8"]) or ""
        if k["d"] in SS and k["t"] in SS:
            item["dt"] = datetime.combine(SS[k["d"]], SS[k["t"]])


# =====================================================================
#  Відео без звуку: попередити й дати обрати пісню, яку накласти (з папки sounds чи music)
# =====================================================================
_SILENT = {}


def silent_info(path):
    """-> (тривалість, є звук) або None; кешується за шляхом і часом зміни файлу."""
    try:
        p = Path(path)
        key = (str(p), p.stat().st_mtime_ns)
    except OSError:
        return None
    if key not in _SILENT:
        try:
            import videosound

            _SILENT[key] = videosound.info(p)
        except Exception:
            _SILENT[key] = None
    return _SILENT[key]


def _is_silent(rel):
    got = silent_info(library.BASE / rel) if rel else None
    return bool(got) and not got[1]


def _snd_choices():
    return SS.setdefault("lib_snd", {})


def _snd_open(rel):
    """Відкрити вікно вибору: повне перемальовування (вікно малюється поза фрагментом пропозицій)."""
    SS["snd_open"] = rel
    st.rerun()


def _snd_clear(rel):
    _snd_choices().pop(rel, None)


def _snd_apply(ctx):
    """Колбек прихованої кнопки: вікно вибору вже передало вибір через сервер плеєра."""
    import audioserve

    pick = audioserve.take_pick(ctx)
    SS.pop("snd_open", None)
    if pick:
        _snd_choices()[ctx] = pick
        SS["lib_msg"] = ("ok", f"Звук для «{Path(ctx).name}»: {Path(pick['path']).stem}.")


def _snd_label(choice):
    import soundpick

    return f"{Path(choice['path']).stem} · {soundpick.MODES.get(choice.get('mode'), '').lower()}"


def _snd_line(rel, key):
    """Під пропозицією: попередження про відео без звуку + вибір пісні, яку накласти."""
    if not rel or not _is_silent(rel):
        return
    ch = _snd_choices().get(rel)
    with st.container(key=f"snd_{key}"):
        if ch and Path(ch["path"]).exists():
            a, b, c = st.columns([4, 1.3, 0.6])
            a.markdown(f'<div class="snd-ok">🔊 <b>{esc(_snd_label(ch))}</b></div>', unsafe_allow_html=True)
            if b.button("Змінити", key=f"snd_ch_{key}", use_container_width=True):
                _snd_open(rel)
            c.button("✕", key=f"snd_x_{key}", on_click=_snd_clear, args=(rel,), use_container_width=True,
                     help="Не накладати цю пісню (тоді програма візьме фрагмент пісні поста)")
        else:
            a, b = st.columns([4, 1.9])
            a.markdown('<div class="snd-warn">🔇 <b>У відео немає звуку</b> — обери пісню, яку накласти</div>',
                       unsafe_allow_html=True)
            if b.button("🎵 Обрати звук", key=f"snd_pk_{key}", use_container_width=True, type="primary"):
                _snd_open(rel)


def _snd_dialog(S):
    """Вікно «Обрати звук» (st.dialog; у старих Streamlit — блок на сторінці)."""
    rel = SS.get("snd_open")
    if not rel:
        return
    import soundpick

    def body():
        got = silent_info(library.BASE / rel)
        ch = _snd_choices().get(rel) or {}
        try:
            import lan

            lan_on = lan.is_open(st.get_option("server.address")) and bool(S.get("lan_access"))
        except Exception:
            lan_on = False
        try:
            import playerbar

            pal = playerbar.palette(S)
        except Exception:
            pal = None
        soundpick.render(rel, Path(rel).name, got[0] if got else 0, ch.get("path"), ch.get("mode", "chorus"), pal, lan_on)
        st.markdown('<style>.st-key-' + soundpick.APPLY_KEY + ' { display: none !important; }</style>'
                    '<div class="css-only"></div>', unsafe_allow_html=True)
        if st.button("ok", key=soundpick.APPLY_KEY):  # вікно — теж фрагмент: після вибору перемальовуємо все
            _snd_apply(rel)
            st.rerun()
        st.caption("▶ — послухати той шматок, що ляже на відео. Пісню накладе програма, коли створить пост "
                   "(з плавною появою й затуханням). Пісні з папки sounds не забираються.")

    dlg = getattr(st, "dialog", None) or getattr(st, "experimental_dialog", None)
    if dlg:
        SS.pop("snd_open", None)  # закрив хрестиком — наступна дія вікно вже не відкриє
        try:
            dlg("🎵 Звук для відео", width="large")(body)()
            return
        except TypeError:
            dlg("🎵 Звук для відео")(body)()
            return
    with st.container(border=True):
        body()
        if st.button("Закрити", key="snd_close"):
            SS.pop("snd_open", None)
            st.rerun()


def _apply_sounds(created):
    """Після створення постів: накласти обрані пісні на відео без звуку. -> (скільки, помилки)."""
    import videosound

    n, bad = 0, []
    for folder, e in created:
        ch = e.get("snd")
        if not ch:
            continue
        try:
            if videosound.add(folder, ch.get("mode", "chorus"), force=True, song=ch["path"]):
                n += 1
        except Exception as err:
            bad.append(f"{Path(folder).name}: {err}")
    return n, bad


def _flash():
    if "lib_msg" in SS:
        kind, text = SS.pop("lib_msg")
        ui.notify(st, kind, text)


# =====================================================================
#  Сторінка
# =====================================================================
def _open(path):
    if not library.open_folder(path):
        SS["lib_msg"] = ("warn", f"Відкрий папку вручну: {path}")


def _folders_head(lib, dup, S=None):
    """Один рядок: скільки файлів + кнопки папок (video, music, sounds, inbox) і «оновити»."""
    vdir, mdir = lib["dirs"]
    sdir, idir = library.sounds_dir(), library.inbox_dir()
    gb = sum(i["size"] for i in lib["videos"] + lib["songs"])
    n_snd = len(library.sound_files())
    waiting = len(library.inbox_pending())
    items = [ui.mini("відео", len(lib["videos"])), ui.mini("пісень", len(lib["songs"])),
             ui.mini("звуків для відео", n_snd)]
    if gb:
        items.append(ui.mini("разом", esc(_size(gb))))
    if dup:
        items.append(ui.mini("уже в постах", len(dup), "warn"))
    st.markdown(ui.minis(items), unsafe_allow_html=True)
    cols = st.columns([1, 1, 1, 1, 0.55])
    cols[0].button(f"📂 {vdir.name}", key="lib_open_v", use_container_width=True, on_click=_open, args=(vdir,),
                   help=f"{vdir}\nВідео для постів (mp4).")
    cols[1].button(f"📂 {mdir.name}", key="lib_open_m", use_container_width=True, on_click=_open, args=(mdir,),
                   help=f"{mdir}\nПісні для постів (mp3) — переїжджають у пост, коли його створено.")
    cols[2].button(f"📂 {sdir.name}", key="lib_open_s", use_container_width=True, on_click=_open, args=(sdir,),
                   help=f"{sdir}\nПісні, які накладаються на відео без звуку («🎵 Обрати звук» під постом). "
                        "Звідси нічого не забирається — одну пісню можна брати для багатьох відео.")
    cols[3].button(f"📥 inbox{f' · {waiting}' if waiting else ''}", key="lib_open_in", use_container_width=True,
                   on_click=_open, args=(idir,),
                   help=f"{idir}\nКидай сюди будь-які відео й пісні (mov, mkv, m4a, wav, flac…) — програма сама "
                        "розкладе їх по video і music і перетворить у mp4/mp3.")
    cols[4].button("🔄", key="lib_refresh", on_click=library.invalidate, use_container_width=True,
                   help="Перечитати папки (наприклад, після того як закинув нові файли).")
    notes = []
    if waiting:
        notes.append(f"📥 у inbox чекає {waiting}" + (" — за хвилину-дві з'являться в папках" if A.load().get("inbox_auto")
                                                     else " — розкласти: кнопка «Розкласти inbox» у новому вигляді «Пакетно»"))
    rep = library.INBOX_LAST.get("report")
    if rep and (rep["skipped"] or rep["errors"]):
        notes.append("📥 inbox: " + "; ".join(
            ([f"не відео й не пісні (лишились там): {', '.join(rep['skipped'][:4])}"] if rep["skipped"] else [])
            + rep["errors"][:3]))
    if lib["busy"]:
        notes.append("⏳ ще копіюються: " + ", ".join(lib["busy"][:5]) + (" …" if len(lib["busy"]) > 5 else ""))
    if notes:
        st.caption(" · ".join(notes))


def _tools(lib):
    """Усе додаткове про файли — в одному згорнутому блоці з вкладками (менше місця на сторінці)."""
    items = lib["videos"] + lib["songs"]
    with st.expander(f"🧰 Файли в папках · {len(items)} — переглянути, теги, однакові, з флешки"):
        t1, t2, t3, t4 = st.tabs(["📁 Файли", "🏷 Теги", "🔊 Однакові", "💾 З флешки"])
        with t1:
            _files_box(lib, boxed=False)
        with t2:
            _tags_box(lib, boxed=False)
        with t3:
            _sound_dupes(lib, boxed=False)
        with t4:
            _import_box(boxed=False)


def _tags_box(lib, boxed=True):
    """37. Теги кількох пісень разом — таблицею."""
    if not (hasattr(st, "data_editor") and hasattr(st, "column_config")) or not lib["songs"]:
        if not boxed:
            st.caption("Пісень у папці music поки немає.")
        return
    with st.expander("🏷 Теги пісень разом (виконавець і назва — таблицею)") if boxed else nullcontext():
        flt = st.text_input("Фільтр", key="tg_flt", placeholder="🔎 Частина назви файлу, виконавця…",
                            label_visibility="collapsed").strip().lower()
        only_bad = st.checkbox("Лише без виконавця чи назви", key="tg_bad")
        songs = [s for s in lib["songs"]
                 if (not flt or flt in f"{s['name']} {s.get('artist', '')} {s.get('title', '')}".lower())
                 and (not only_bad or not (s.get("artist") and s.get("title")))][:300]
        if not songs:
            st.caption("Нічого не знайдено.")
            return
        rows = [{"Файл": s["name"], "Виконавець": s.get("artist") or "", "Назва": s.get("title") or ""} for s in songs]
        cc = st.column_config
        ver = SS.get("tg_ver", 0)
        edited = st.data_editor(rows, hide_index=True, num_rows="fixed", use_container_width=True, key=f"tg_tbl_{ver}",
                                column_config={"Файл": cc.TextColumn("Файл", disabled=True),
                                               "Виконавець": cc.TextColumn("Виконавець"), "Назва": cc.TextColumn("Назва")})
        if hasattr(edited, "to_dict"):
            edited = edited.to_dict("records")
        changes = [(s["rel"], str(r.get("Виконавець") or ""), str(r.get("Назва") or ""))
                   for s, r in zip(songs, edited or [])
                   if (str(r.get("Виконавець") or ""), str(r.get("Назва") or "")) != (s.get("artist") or "", s.get("title") or "")]
        st.caption(f"Пісень у таблиці: {len(songs)}" + (f" · змінено: {len(changes)}" if changes else "")
                   + ". Клітинки правляться, як в Excel; Ctrl+V вставляє цілий стовпчик.")
        if st.button(f"💾 Зберегти теги ({len(changes)})", key="tg_save", type="primary", disabled=not changes):
            done, errors = library.write_tags(changes)
            SS["tg_ver"] = ver + 1
            SS["lib_msg"] = ("ok" if not errors else "warn",
                             f"Теги збережено: {done}." + (f" Не вдалося: {errors[0][0]} — {errors[0][1]}" if errors else ""))
            st.rerun()


def _sound_dupes(lib, boxed=True):
    """29. Однакові за звуком пісні (інша назва, бітрейт, тиша на початку)."""
    import audiofp
    import jobs

    if len(lib["songs"]) < 2:
        if not boxed:
            st.caption("Треба хоча б дві пісні в папці music.")
        return
    with st.expander("🔊 Однакові пісні за звуком") if boxed else nullcontext():
        busy = jobs.busy("afp")
        st.caption("Програма «послухає» початок кожної пісні й знайде ту саму пісню під іншою назвою чи з іншим "
                   "бітрейтом. 8D-версії з оригіналами — не дублікати. Перший раз — хвилина-дві на сотню пісень.")
        if st.button("⏳ Слухаю…" if busy else "🔊 Знайти однакові за звуком", key="afp_go", disabled=busy):
            jobs.start("afp", "Шукаю однакові пісні за звуком", audiofp.run)
            st.rerun()
        groups = audiofp.LAST.get("groups")
        if groups is None:
            return
        by_rel = {s["rel"]: s for s in lib["songs"]}
        groups = [[r for r in g if r in by_rel] for g in groups]
        groups = [g for g in groups if len(g) > 1]
        if not groups:
            st.success("Однакових за звуком пісень немає.")
            return
        extra = []
        for g in groups[:20]:
            keep, rest = by_rel[g[0]], [by_rel[r] for r in g[1:]]
            extra += [s["rel"] for s in rest]
            st.markdown(ui.kv([(f"✓ {keep['name']}", _size(keep["size"]))]
                              + [(f"✗ {s['name']}", _size(s["size"])) for s in rest]), unsafe_allow_html=True)
        st.caption("Лишається більший файл (✓) — зазвичай він якісніший. Зайві (✗) підуть у кошик на тиждень.")
        if st.button(f"🧹 Прибрати зайві ({len(extra)})", key="afp_rm"):
            n, errors = library.remove_files(extra, to_trash=True)
            audiofp.LAST["groups"] = None
            SS["lib_msg"] = ("ok" if not errors else "warn",
                             f"Прибрано пісень-дублікатів: {n}." + (" Не вдалося: " + "; ".join(errors[:3]) if errors else ""))
            st.rerun()


def _import_box(boxed=True):
    """73. Забрати відео й пісні з флешки, SD-картки, телефона чи іншої папки."""
    import importer
    import jobs

    with st.expander("💾 Забрати з флешки, телефона чи іншої папки") if boxed else nullcontext():
        drives = importer.removable_drives()
        opts = [d for d, _ in drives] + ["other"]
        names = dict(drives, other="📁 Інша папка…")
        if SS.get("imp_src") not in opts:
            SS["imp_src"] = opts[0]
        src = st.radio("Звідки", opts, format_func=names.get, key="imp_src", horizontal=True,
                       label_visibility="collapsed") if len(opts) > 1 else "other"
        if src == "other":
            st.text_input("Папка", key="imp_path", placeholder=r"напр. E:\DCIM або C:\Users\Я\Downloads",
                          help="Телефон через USB: обери на ньому «Передача файлів», а якщо як диск його не видно — "
                               "скопіюй папку з телефона на ПК і вкажи її тут.")
            root = SS.get("imp_path", "").strip().strip('"')
        else:
            root = src
        if not drives:
            st.caption("Флешок і карт пам'яті зараз не видно — вкажи папку вручну.")
        busy = jobs.busy("import")
        if st.button("🔎 Знайти відео й пісні", key="imp_scan", disabled=not root or busy):
            try:
                SS["imp_res"] = (root, importer.scan(root))
            except Exception as e:
                SS.pop("imp_res", None)
                st.warning(f"Не вдалося переглянути: {e}")
        found = SS.get("imp_res")
        if busy:
            st.caption("⏳ Забираю файли у фоні — можна працювати далі.")
        elif found and found[0] == root:
            r = found[1]
            if not r["new"]:
                st.info("Нових файлів немає" + (f" (уже забрані раніше: {r['old']})." if r["old"] else "."))
            else:
                st.markdown(ui.minis([ui.mini("відео", r["video"]), ui.mini("пісень і аудіо", r["audio"]),
                                      ui.mini("разом", esc(_size(r["size"]))),
                                      ui.mini("уже забрані", r["old"])]), unsafe_allow_html=True)
                if r["cut"]:
                    st.caption(f"Показано перші {len(r['new'])} — решту знайде наступний пошук.")
                st.caption("Файли копіюються (з флешки нічого не видаляється), потім самі розкладаються "
                           "по video і music; mov, m4a, wav тощо — перетворюються в mp4/mp3.")
                if st.button(f"📥 Забрати {len(r['new'])} файл(ів)", key="imp_go", type="primary"):
                    files = list(r["new"])
                    jobs.start("import", f"Забираю {len(files)} файл(ів)", lambda: importer.take(files))
                    SS.pop("imp_res", None)
                    st.rerun()


def _dup_card(dup):
    with st.container(border=True):
        st.markdown(
            '<div class="card-h"><div class="card-t">♻ Ці файли вже стоять у майбутніх постах</div>'
            '<div class="card-s">Їх копії є в черзі (або в Telegram), тому в пропозиції вони не потрапляють. '
            "Можна прибрати їх із папок, щоб не заважали.</div></div>",
            unsafe_allow_html=True,
        )
        rows = [(Path(rel).name, f"пост {post}") for rel, post in list(dup.items())[:8]]
        st.markdown(ui.kv(rows), unsafe_allow_html=True)
        if len(dup) > 8:
            st.caption(f"І ще {len(dup) - 8}.")
        sure = st.checkbox(f"Так, видалити ці файли з папок ({len(dup)})", key="lib_dup_sure")
        if st.button("🧹 Прибрати з папок", key="lib_dup_rm", disabled=not sure, use_container_width=True):
            n, errors = library.remove_files(list(dup))
            SS["lib_msg"] = ("ok" if not errors else "warn",
                             f"Прибрано файлів: {n}." + (" Не вдалося: " + "; ".join(errors[:3]) if errors else ""))
            SS.pop("lib_dup_sure", None)
            st.rerun()


def _mood_toggle():
    A.put(mood_match=bool(SS.get("lib_mood")))
    _regen()


def _mood_line():
    """36. Під настрій: галочка + скільки файлів уже «послухано»."""
    import jobs
    import mood

    SS["lib_mood"] = bool(A.load().get("mood_match", True))
    st.checkbox("🎭 Під настрій: динамічне відео — до енергійної пісні, спокійне — до спокійної", key="lib_mood",
                on_change=_mood_toggle)
    if not SS["lib_mood"]:
        return
    videos, songs = library.free_files()
    songs = [s for s in songs if not s.get("is8d")]
    done_v = sum(1 for v in videos if mood.motion(v["path"]) is not None)
    done_s = sum(1 for s in songs if mood.energy(s["path"]) is not None)
    left = (len(videos) - done_v) + (len(songs) - done_s)
    if left:
        a, b = st.columns([3, 1.2])
        a.caption(f"Настрій уже відомий: відео {done_v} з {len(videos)}, пісень {done_s} з {len(songs)}. "
                  "Решта рахується у фоні, поки ПК вільний.")
        busy = jobs.busy("mood")
        if b.button("⏳ Рахую…" if busy else "Порахувати зараз", key="lib_mood_go", disabled=busy, use_container_width=True):
            jobs.start("mood", "Рахую настрій відео й пісень", lambda: f"пораховано файлів: {mood.analyze_ahead(limit=10_000)}")
            st.rerun()


def _params(S, n_videos, songs):
    SS.setdefault("lib_per", A.batch_per(S))  # за замовчуванням «1 + 8D» — головний формат каналу
    if SS["lib_per"] not in PER:
        SS["lib_per"] = 1
    n_songs = sum(1 for x in songs if not x.get("is8d")) if SS["lib_per"] == "8d" else len(songs)
    SS.setdefault("lib_mode", "smart")
    SS.setdefault("lib_start", date.today())
    SS.setdefault("lib_times", list(S["default_times"]) or ["09:00"])
    if SS["lib_start"] < date.today():
        SS["lib_start"] = date.today()
    top = max(1, library.max_posts(n_videos, n_songs, _n_songs(SS["lib_per"])))
    if not isinstance(SS.get("lib_count"), int) or SS["lib_count"] > top or SS["lib_count"] < 1:
        SS["lib_count"] = top
    options = sorted(set(TIME_OPTIONS) | set(S["default_times"]))
    SS["lib_times"] = [t for t in SS["lib_times"] if t in options]

    with st.container(border=True, key="lib_params"):
        a, b, c = st.columns(3)
        a.radio("Пісень у пості", list(PER), format_func=PER.get, key="lib_per", horizontal=True, on_change=_regen,
                help="«1 + 8D»: пісня з папки music і її 8D-версія. Якщо в папці є файл із «8D» у назві "
                     "(наприклад «Believer (8D Audio).mp3»), бот візьме його; якщо ні — програма зробить 8D сама.")
        b.selectbox("Спосіб", list(library.MODES), format_func=library.MODES.get, key="lib_mode", on_change=_regen,
                    help="Розумно: спершу найстаріші файли, пісня з назвою як у відео — в один пост, "
                         "без однакових виконавців підряд. Будь-яку пропозицію нижче можна змінити.")
        c.number_input("Скільки постів", min_value=1, max_value=top, step=1, key="lib_count", on_change=_regen,
                       help=f"З файлів у папках вийде щонайбільше {top}.")
        d, e, f = st.columns([1, 2, 1])
        d.date_input("Починаючи з", key="lib_start", min_value=date.today(), on_change=_regen)
        e.multiselect("Час публікації щодня", options, key="lib_times", on_change=_regen, placeholder="Без часу — за чергою",
                      help="Зайняті в черзі часи пропускаються. Порожньо — пости без часу (виходять за чергою).")
        f.markdown('<div class="lbl-pad"></div>', unsafe_allow_html=True)
        f.button("✨ Інші варіанти", key="lib_again", on_click=_other_variants, use_container_width=True,
                 help="Скласти пропозиції заново (з іншим порядком пісень).")
        if SS["lib_mode"] == "smart":
            _mood_line()


def _proposal(i, plan, by_rel, videos, songs, now):
    ver, per = plan["ver"], plan["per"]
    k = _keys(ver, i, per)
    item = plan["items"][i]
    on = SS.get(k["on"], True)
    others = {}
    for j in range(len(plan["items"])):
        if j == i:
            continue
        kj = _keys(ver, j, per)
        if not SS.get(kj["on"], True):
            continue
        for rel in [SS.get(kj["v"])] + [SS.get(s) for s in kj["s"]] + ([SS.get(kj["d8"])] if kj["d8"] else []):
            if rel:
                others.setdefault(rel, j + 1)
    usage = others

    def fmt(rel):
        if not rel:
            return "— без відео —" if rel == "" else ""
        it = by_rel.get(rel)
        text = _label(it) if it else f"⚠ {Path(rel).name} — файлу вже немає"
        if rel in usage:
            text += f"  ·  ⚠ уже в пропозиції {usage[rel]}"
        return text

    def fmt_song(rel):
        return "— без пісні —" if not rel else fmt(rel)

    def opts(cur, pool):
        out = [""] + [x["rel"] for x in pool]
        if cur and cur not in out:
            out.append(cur)
        return out

    with st.container(border=True):
        dt = None
        if k["d"] in SS and k["t"] in SS:
            dt = datetime.combine(SS[k["d"]], SS[k["t"]])
        pills = [ui.when_pill(dt, now) if dt else ("без часу · за чергою", "")]
        # впевнена пара (пісня пасує до назви відео / ти вже так ставив) — зеленим з ✓, решта — як підказка
        pills += [(("✓ " + w, "good") if ("пасує" in w or "вже ставив" in w) else (w, "accent"))
                  for w in item.get("why", [])]
        try:  # 38: ця пісня вже була в каналі нещодавно
            import stats

            S_ = A.load()
            rep = int(S_.get("repeat_days", 0) or 0)
            if rep:
                chan = S_.get("tag_artist", "") if S_.get("tag_artist_on") else ""
                idx, _ = stats.published_index(chan)
                for key in k["s"]:
                    it = by_rel.get(SS.get(key))
                    if it:
                        dt0 = idx.get(stats.loose_key(it.get("artist", ""), it.get("title", "") or it["name"], chan))
                        if dt0 and now - dt0 < timedelta(days=rep):
                            pills.append((f"⚠ ця пісня була {dt0:%d.%m}", "warn"))
        except Exception:
            pass
        if not on:
            pills = [("вимкнено — не буде створено", "")]
        title = Path(SS.get(k["v"]) or (SS.get(k["s"][0]) if k["s"] else "") or "Порожня пропозиція").stem
        st.markdown(ui.post_head(f"{i + 1}", title, "", pills), unsafe_allow_html=True)
        getattr(st, "toggle", st.checkbox)("Створити цей пост", key=k["on"])
        if on:
            st.selectbox("🎬 Відео", opts(SS.get(k["v"]), videos), format_func=fmt, key=k["v"])
            _snd_line(SS.get(k["v"]), f"c{ver}_{i}")
            if k["d8"]:
                originals = [x for x in songs if not x.get("is8d")]
                st.selectbox("🎵 Пісня", opts(SS.get(k["s"][0]), originals), format_func=fmt_song, key=k["s"][0],
                             on_change=_rematch, args=(i, songs))
                twins = [x for x in songs if x.get("is8d")]
                cur8 = SS.get(k["d8"]) or ""
                options8 = [""] + [x["rel"] for x in twins] + ([cur8] if cur8 and cur8 not in {x["rel"] for x in twins} else [])
                auto = "⚙ Зробить програма з пісні вище" if media.ffmpeg_path() else "⚠ Потрібен ffmpeg або 8D-файл у папці"
                st.selectbox("🌀 8D-версія", options8, format_func=lambda r: auto if not r else fmt(r), key=k["d8"],
                             help="Друга пісня поста — та сама пісня в 8D. Можна взяти файл із папки music "
                                  "(з «8D» у назві) або дати програмі зробити її (ffmpeg).")
            else:
                for j, key in enumerate(k["s"]):
                    st.selectbox(f"🎵 Пісня {j + 1}" if per != 1 else "🎵 Пісня", opts(SS.get(key), songs),
                                 format_func=fmt_song, key=key)
            if k["d"] in SS:
                a, b = st.columns(2)
                a.date_input("Дата", key=k["d"], min_value=min(date.today(), SS[k["d"]]))
                b.time_input("Час", key=k["t"], step=300)
            a, b = st.columns(2)
            a.button("🎲 Інші пісні", key=f"lp{ver}_{i}_rr", on_click=_reroll_songs, args=(i, songs),
                     use_container_width=True, disabled=not songs)
            preview = b.checkbox("▶ Переглянути", key=k["pv"])
            if preview:
                v = by_rel.get(SS.get(k["v"]))
                if v:
                    import tgview

                    tgview.video_player(v["path"], autoplay=False)
                for key in k["s"] + ([k["d8"]] if k["d8"] else []):
                    s = by_rel.get(SS.get(key))
                    if s:
                        st.caption(("🌀 " if key == k["d8"] else "🎵 ") + _label(s))
                        st.audio(str(s["path"]))


def _as_date(v):
    if v is None:
        return None
    if hasattr(v, "to_pydatetime"):
        v = v.to_pydatetime()
    return v.date() if isinstance(v, datetime) else v


def _as_time(v):
    if v is None:
        return None
    if hasattr(v, "to_pydatetime"):
        v = v.to_pydatetime()
    if isinstance(v, datetime):
        return v.time()
    if isinstance(v, str):
        try:
            return datetime.strptime(v[:5], "%H:%M").time()
        except ValueError:
            return None
    return v


def _table(plan, by_rel, videos, songs):
    """Усі пропозиції однією таблицею (як в Excel): рядок — пост. Зміни одразу йдуть у ті самі
    значення, що й у картках, тож можна перемикатися між виглядами без втрат."""
    ver, per = plan["ver"], plan["per"]

    def labels(pool):
        out, seen = {}, set()
        for x in pool:
            lab = x["name"]
            n = 2
            while lab in seen:
                lab = f"{x['name']} ({n})"
                n += 1
            seen.add(lab)
            out[lab] = x["rel"]
        return out

    v_map = labels(videos)
    originals = [x for x in songs if not x.get("is8d")] if per == "8d" else songs
    s_map = labels(originals)
    d_map = labels([x for x in songs if x.get("is8d")])
    rev = {r: lab for m in (v_map, s_map, d_map) for lab, r in m.items()}
    AUTO = "⚙ зробить програма"
    rows = []
    for i in range(len(plan["items"])):
        k = _keys(ver, i, per)
        row = {"✓": bool(SS.get(k["on"], True)), "Відео": rev.get(SS.get(k["v"]) or "", "")}
        for j, key in enumerate(k["s"]):
            row["Пісня" if len(k["s"]) == 1 else f"Пісня {j + 1}"] = rev.get(SS.get(key) or "", "")
        if k["d8"]:
            row["8D"] = rev.get(SS.get(k["d8"]) or "", AUTO)
        row["Дата"] = SS.get(k["d"])
        row["Час"] = SS.get(k["t"])
        rows.append(row)
    cc = st.column_config
    conf = {"✓": cc.CheckboxColumn("✓", help="Створити цей пост", width="small"),
            "Відео": cc.SelectboxColumn("Відео", options=[""] + list(v_map), width="large")}
    for name in [c for c in (rows[0] if rows else {}) if c.startswith("Пісня")]:
        conf[name] = cc.SelectboxColumn(name, options=[""] + list(s_map), width="large")
    if per == "8d":
        conf["8D"] = cc.SelectboxColumn("8D", options=[AUTO] + list(d_map), width="medium")
    if hasattr(cc, "DateColumn"):
        conf["Дата"] = cc.DateColumn("Дата", format="DD.MM.YYYY")
    if hasattr(cc, "TimeColumn"):
        conf["Час"] = cc.TimeColumn("Час", format="HH:mm", step=300)
    edited = st.data_editor(rows, column_config=conf, hide_index=True, num_rows="fixed", use_container_width=True,
                            key=f"lib_tbl_{ver}")
    if hasattr(edited, "to_dict"):
        edited = edited.to_dict("records")
    every = {**v_map, **s_map, **d_map}
    for i, row in enumerate(edited or []):
        if i >= len(plan["items"]):
            break
        k = _keys(ver, i, per)
        SS[k["on"]] = bool(row.get("✓", True))
        SS[k["v"]] = every.get(row.get("Відео") or "", "")
        for j, key in enumerate(k["s"]):
            SS[key] = every.get(row.get("Пісня" if len(k["s"]) == 1 else f"Пісня {j + 1}") or "", "")
        if k["d8"]:
            SS[k["d8"]] = every.get(row.get("8D") or "", "")
        d, t = _as_date(row.get("Дата")), _as_time(row.get("Час"))
        if d and t:
            SS[k["d"]], SS[k["t"]] = d, t
    st.caption("Порожня клітинка «Відео» чи «Пісня» — пост без неї. «⚙ зробить програма» — 8D зробить ffmpeg.")


def _entries(plan):
    out = []
    for i in range(len(plan["items"])):
        k = _keys(plan["ver"], i, plan["per"])
        if not SS.get(k["on"], True):
            continue
        dt = datetime.combine(SS[k["d"]], SS[k["t"]]) if k["d"] in SS and k["t"] in SS else None
        e = {"video": SS.get(k["v"]) or "", "songs": [SS[s] for s in k["s"] if SS.get(s)], "dt": dt}
        ch = SS.get("lib_snd", {}).get(e["video"]) if e["video"] else None
        if ch:
            e["snd"] = ch
        if k["d8"]:
            e["d8"] = SS.get(k["d8"]) or ""  # "" — 8D зробить програма
        out.append(e)
    return out


def render(S, ok_tg=False, tg_schedule=None):
    import jobs

    jobs.render(st)
    _flash()
    lib = library.scan()
    dup = library.duplicates(lib)
    free_videos = [v for v in lib["videos"] if v["rel"] not in dup]
    free_songs = [s for s in lib["songs"] if s["rel"] not in dup]

    st.markdown(ui.step(1, "Файли на ПК", "Відео — у video, пісні — у music, звуки для німих відео — у sounds."),
                unsafe_allow_html=True)
    _folders_head(lib, dup, S)
    _tools(lib)
    if dup:
        _dup_card(dup)
    if not (free_videos or free_songs):
        vdir, mdir = lib["dirs"]
        st.markdown(ui.empty("📁", "У папках поки порожньо",
                             f"Відео (mp4) клади в {vdir}, пісні (mp3) — в {mdir}. Або надішли їх боту в Telegram."),
                    unsafe_allow_html=True)
        return

    _week_box(S, free_videos, free_songs)
    st.markdown(ui.step(2, "Параметри", "Скільки пісень у пості, скільки постів і коли."), unsafe_allow_html=True)
    _params(S, len(free_videos), free_songs)
    if SS.get("lib_per") == "8d":
        _d8_card(S, free_songs)

    plan = SS.get("lib_plan")
    if SS.pop("lib_regen", False) or not plan or plan.get("per") != SS["lib_per"]:
        _build(lib, free_videos, free_songs)
        plan = SS["lib_plan"]

    _snd_dialog(S)  # поза фрагментом: вікно у фрагменті Streamlit не дозволяє
    _fragment(_proposals)(ok_tg, tg_schedule)


PAGE = 12  # скільки пропозицій малювати одразу


def _fragment(fn):
    """Розділ із пропозиціями перемальовується сам по собі (st.fragment): правка одного
    поста не перезавантажує всю сторінку, тож усе відгукується швидше й без блимання."""
    if hasattr(st, "fragment"):
        try:
            return st.fragment(fn)
        except Exception:
            return fn
    return fn


def _more():
    SS["lib_show"] = SS.get("lib_show", PAGE) + PAGE


def _tg_proposals(plan, show, now):
    """Пропозиції як стрічка каналу: відео й пісні можна переглянути й послухати до створення постів."""
    import tgview

    ver, per = plan["ver"], plan["per"]
    s = A.load()
    st.caption("Так пости виглядатимуть у каналі. Натисни на відео чи пісню — заграє. "
               "Змінити відео, пісню чи час — у вигляді «▦ Картки».")
    last = None
    with tgview.feed("batch"):
        for i in range(min(show, len(plan["items"]))):
            k = _keys(ver, i, per)
            dt = datetime.combine(SS[k["d"]], SS[k["t"]]) if k["d"] in SS and k["t"] in SS else None
            label = tgview.day_label(dt.date(), now.date()) if dt else "Без часу"
            if label != last:
                tgview.date_sep(label)
                last = label
            rels = [SS.get(x) for x in k["s"]] + ([SS.get(k["d8"])] if k["d8"] and SS.get(k["d8"]) else [])
            video = SS.get(k["v"])
            on = SS.get(k["on"], True)
            why = plan["items"][i].get("why") or []
            tgview.bubble(f"lp{ver}_{i}", library.BASE / video if video else None,
                          [library.BASE / r for r in rels if r], s.get("default_caption", "").strip() if video else "",
                          dt or "за чергою", "ok" if on else "",
                          f"пропозиція {i + 1}" + ("" if on else " · не створюється") + (f" · {why[0]}" if why else ""))
            with st.container(key=f"tgact_lp{ver}_{i}"):
                c1, c2 = st.columns([1.3, 1])
                c1.checkbox("Створити цей пост", key=k["on"])
                c2.button("✎ Змінити", key=f"tgp_ed_{ver}_{i}", use_container_width=True,
                          on_click=lambda: SS.__setitem__("lib_view", "cards"))
                if on:
                    _snd_line(video, f"t{ver}_{i}")


def _proposals(ok_tg, tg_schedule):
    lib = library.scan()
    dup = library.duplicates(lib)
    free_videos = [v for v in lib["videos"] if v["rel"] not in dup]
    free_songs = [s for s in lib["songs"] if s["rel"] not in dup]
    by_rel = {i["rel"]: i for i in lib["videos"] + lib["songs"]}
    plan = SS.get("lib_plan")
    if not plan:
        return
    _restore(plan)
    now = datetime.now()
    st.markdown(ui.step(3, "Пропозиції", "Зміни що завгодно: відео, пісні, час. Вимкнений пост не створюється."),
                unsafe_allow_html=True)
    known = set(plan.get("known", []))
    new_files = [i for i in free_videos + free_songs if i["rel"] not in known]
    if new_files:
        st.info(f"У папках з'явились нові файли ({len(new_files)}). «✨ Інші варіанти» складе пропозиції з урахуванням їх, "
                "або додай пост кнопкою «＋ Ще пропозиція».")
    total = len(plan["items"])
    show = min(total, max(PAGE, int(SS.get("lib_show", PAGE))))
    mute = [r for r in {SS.get(_keys(plan["ver"], i, plan["per"])["v"]) for i in range(total)} if r and _is_silent(r)]
    if mute:
        left = [r for r in mute if r not in _snd_choices()]
        st.markdown('<div class="snd-sum">🔇 Відео без звуку: <b>%d</b>%s. Під такими постами — «🎵 Обрати звук»: '
                    "пісня з папки sounds чи music ляже на відео. Не обереш — програма візьме фрагмент пісні поста.</div>"
                    % (len(mute), f" · ще без вибору: {len(left)}" if left else " · для всіх обрано ✓"),
                    unsafe_allow_html=True)
    table_ok = hasattr(st, "data_editor") and hasattr(st, "column_config")
    if table_ok:
        if SS.get("lib_view") not in ("tg", "cards", "table"):
            SS["lib_view"] = "tg"
        st.radio("Вигляд пропозицій", ["tg", "cards", "table"], key="lib_view", horizontal=True, label_visibility="collapsed",
                 format_func={"tg": "💬 Як у Telegram", "cards": "▦ Картки", "table": "▤ Таблиця"}.get,
                 help="Таблиця — усі пости одним списком: відео, пісня, 8D, дата й час правляться як в Excel.")
    if table_ok and SS.get("lib_view") == "table":
        _table(plan, by_rel, free_videos, free_songs)
        show = total
    elif SS.get("lib_view", "tg") == "tg":
        _tg_proposals(plan, show, now)
    else:
        cols = st.columns(2)
        for i in range(show):
            with cols[i % 2]:
                _proposal(i, plan, by_rel, free_videos, free_songs, now)
    a, b = st.columns(2)
    a.button("＋ Ще пропозиція", key="lib_add", on_click=_add_one, args=(free_videos, free_songs),
             use_container_width=True)
    if show < total:
        b.button(f"⌄ Показати ще ({show} з {total})", key="lib_more", on_click=_more, use_container_width=True,
                 help="Решта пропозицій теж буде створена — тут їх просто не видно, щоб сторінка не гальмувала.")

    _sync(plan)
    entries = _entries(plan)
    errors = library.check_plan(entries, lib)
    past = [e for e in entries if e["dt"] and e["dt"] <= now]
    st.markdown(ui.step(4, "Створити", "Файли переїдуть із папок video і music у чергу."), unsafe_allow_html=True)
    with st.container(border=True):
        target = target_ui.picker("lib_target")
        for e in entries:
            e["target"] = target
        n_files = sum(bool(e["video"]) + len(e["songs"]) + bool(e.get("d8")) for e in entries)
        n_make = sum(1 for e in entries if e.get("d8") == "")
        dts = [e["dt"] for e in entries if e["dt"]]
        summary = [ui.mini("постів", len(entries)), ui.mini("файлів забере", n_files)]
        if n_make:
            summary.append(ui.mini("8D зробить програма", n_make, "accent"))
        if dts:
            span = (max(dts).date() - min(dts).date()).days + 1
            summary.append(ui.mini("на днів", span, "good"))
            summary.append(ui.mini("перший", esc(min(dts).strftime("%d.%m %H:%M"))))
            summary.append(ui.mini("останній", esc(max(dts).strftime("%d.%m %H:%M"))))
        secs = len(entries) * 2 + n_make * 25  # переміщення файлів — миттєво, 8D — до пів хвилини на пісню
        summary.append(ui.mini("займе", esc("до хвилини" if secs < 60 else f"≈ {round(secs / 60)} хв")))
        st.markdown(ui.minis(summary), unsafe_allow_html=True)
        for e in errors[:6]:
            st.error(e)
        if past:
            st.warning(f"Час деяких постів ({len(past)}) уже минув: вони вийдуть одразу після створення.")
        push = False
        if ok_tg and tg_schedule is not None and dts:
            push = st.checkbox("☁️ Одразу передати в Telegram (вийдуть самі, навіть коли ПК вимкнений)", key="lib_push")
        if st.button(f"✅ Створити пости ({len(entries)})", key="lib_create", type="primary",
                     disabled=bool(errors) or not entries, use_container_width=True):
            note = ""
            pushing = [e for e in entries if e["dt"]] if push else []
            with progress.chain("Створюю пости", total=len(entries) + len(pushing) + n_make) as step:
                created, bad = library.create_posts(entries, on_step=step)
                if any(e.get("snd") for _, e in created):
                    step("🎵 Накладаю обрані пісні на відео без звуку")
                    n_snd, bad_snd = _apply_sounds(created)
                    bad += bad_snd
                    if n_snd:
                        note += f" Звук додано до відео: {n_snd}."
                if push and created:
                    sent, fails = 0, []
                    for uid, e in [(post_uid(f), e) for f, e in created]:
                        folder = find_by_uid(uid)
                        if folder is None or not e["dt"]:
                            continue
                        step(f"☁️ Передаю в Telegram пост {folder.name}")
                        try:
                            tg_schedule.push_post(folder, e["dt"], renumber=False)
                            sent += 1
                        except Exception as err:
                            fails.append(f"{folder.name}: {err}")
                    renumber_queue()
                    note += f" У Telegram передано: {sent}." + (" Не передано: " + "; ".join(fails[:3]) if fails else "")
                step.done(f"Створено постів: {len(created)}", ok=bool(created))
            if len(created) >= ui.CELEBRATE_FROM:
                SS["celebrate"] = f"🎉 {len(created)} нових постів у черзі!"
            if created:
                SS["lib_msg"] = ("ok" if not bad else "warn",
                                 f"Створено постів: {len(created)}" + (" (у тестовий канал)" if target == "test" else "")
                                 + ". Їх файли прибрано з папок video і music."
                                 + note + (" Не вдалося: " + "; ".join(bad[:3]) if bad else ""))
            else:
                SS["lib_msg"] = ("error", "Пости не створено: " + "; ".join(bad[:3]))
            SS["lib_regen"] = True
            SS["lib_show"] = PAGE
            st.rerun()
        nxt = next_free_name().name
        st.caption(f"Нові пости стануть у кінець черги (з № {nxt}).")


# =====================================================================
#  Як звучатиме 8D (режим «1 + 8D»)
# =====================================================================
D8_KEYS = ("speed", "depth", "space", "bass")


def _d8_save():
    A.put(d8_preset=SS["w8_preset"], **{f"d8_{k}": SS[f"w8_{k}"] for k in D8_KEYS})
    SS.pop("d8_sample", None)


def _d8_preset():
    name = SS["w8_preset"]
    if name in media.PRESETS_8D:
        _, speed, depth, space, bass = media.PRESETS_8D[name]
        SS.update(w8_speed=speed, w8_depth=depth, w8_space=space, w8_bass=bass)
    _d8_save()


def _d8_custom():
    SS["w8_preset"] = "custom"
    _d8_save()


def _d8_card(S, songs):
    for k in D8_KEYS:
        if f"w8_{k}" not in SS:
            SS[f"w8_{k}"] = S[f"d8_{k}"]
    if SS.get("w8_preset") not in list(media.PRESETS_8D) + ["custom"]:
        SS["w8_preset"] = S["d8_preset"]
    labels = {k: v[0] for k, v in media.PRESETS_8D.items()} | {"custom": "🎛 Своє"}
    with st.container(border=True):
        st.markdown(
            '<div class="card-h"><div class="card-t">🌀 Як звучатиме 8D</div>'
            '<div class="card-s">Для 8D, які робить програма. «М\'яке» — звук лише трохи відходить убік і '
            "повільно кружляє, без різких перекидань з одного вуха в інше. Бас лишається по центру.</div></div>",
            unsafe_allow_html=True,
        )
        st.radio("Варіант", list(labels), format_func=labels.get, key="w8_preset", horizontal=True,
                 on_change=_d8_preset, label_visibility="collapsed")
        with st.expander("⚙ Тонко налаштувати"):
            st.slider("Швидкість: секунд на одне коло навколо голови", 3, 30, key="w8_speed", on_change=_d8_custom,
                      help="Більше секунд — повільніше й м'якше. 10–14 с звучить спокійно.")
            st.slider("Наскільки далеко звук іде в одне вухо, %", 10, 100, key="w8_depth", on_change=_d8_custom,
                      help="100% — до упору в одне вухо (різко). 40–60% — м'яко: звук ніби поруч, а не «стрибає».")
            st.radio("Простір (луна)", [0, 1, 2, 3], format_func=media.SPACE_8D.get, key="w8_space", horizontal=True,
                     on_change=_d8_custom)
            st.checkbox("Бас по центру (не «гойдає» голову)", key="w8_bass", on_change=_d8_custom)
        originals = [x for x in songs if not x.get("is8d")]
        if not media.ffmpeg_path():
            st.caption("⚠ Щоб програма робила 8D і давала прослухати зразок, потрібен ffmpeg: winget install ffmpeg")
            return
        if not originals:
            return
        a, b = st.columns([3, 2])
        if SS.get("w8_song") not in [x["rel"] for x in originals]:
            SS["w8_song"] = originals[0]["rel"]
        by = {x["rel"]: x for x in originals}
        a.selectbox("Зразок на пісні", list(by), format_func=lambda r: _label(by[r]), key="w8_song",
                    label_visibility="collapsed")
        if b.button("🎧 Прослухати 20 с", key="w8_listen", use_container_width=True,
                    help="Програма зробить уривок із поточними налаштуваннями. Слухай у навушниках."):
            song = by[SS["w8_song"]]
            start = min(45, song["dur"] // 3) if song["dur"] else 0
            out = library.BASE / "temp_8d" / "sample.mp3"
            out.parent.mkdir(exist_ok=True)
            try:
                with st.spinner("Роблю уривок 8D…"):
                    media.make_8d(song["path"], out, media.opts_8d(A.load()), start=start, seconds=20, timeout=120)
                SS["d8_sample"] = out.read_bytes()
            except Exception as e:
                SS.pop("d8_sample", None)
                st.error(f"Не вдалося: {e}")
        if SS.get("d8_sample"):
            st.audio(SS["d8_sample"], format="audio/mp3")


# =====================================================================
#  «⚡ Усе на тиждень» — одна кнопка: скласти, призначити час і створити
# =====================================================================
WEEK_DAYS = 7
BOT_LIMIT = 49 * 1024 ** 2  # бот надсилає відео лише до 50 МБ


def _week_plan(S, free_videos, free_songs):
    times = S["default_times"] or ["09:00", "18:00"]
    return library.week_plan(S, free_videos, free_songs, days=WEEK_DAYS), times


def _week_box(S, free_videos, free_songs):
    items, times = _week_plan(S, free_videos, free_songs)
    with st.container(border=True, key="week_box"):
        if not items:
            st.caption(f"⚡ Усе на тиждень: на найближчі {WEEK_DAYS} днів усі години вже зайняті "
                       "або в папках немає вільних файлів.")
            return
        first, last = items[0]["dt"], items[-1]["dt"]
        if not SS.get("week_ask"):
            a, b = st.columns([3, 2])
            a.markdown(f'<div class="wk-line"><b>⚡ Усе на тиждень одним кліком</b><span>пости з папок у твої години '
                       f'({esc(", ".join(times))}), зайняті пропускаються</span></div>', unsafe_allow_html=True)
            if b.button(f"⚡ Створити {len(items)}: {first:%d.%m} – {last:%d.%m}", key="week_go",
                        type="secondary", use_container_width=True):
                SS["week_ask"] = True
                st.rerun()
            return
        st.info(f"Створити {len(items)} пост(ів) з {first:%d.%m %H:%M} по {last:%d.%m %H:%M}? "
                "Файли переїдуть із папок video і music у чергу.")
        a, b = st.columns(2)
        if a.button("✓ Так, створити", key="week_yes", type="primary", use_container_width=True):
            SS.pop("week_ask", None)
            with progress.chain("Створюю пости на тиждень", total=len(items)) as step:
                created, bad = library.create_posts(items, on_step=step)
            if len(created) >= ui.CELEBRATE_FROM:
                SS["celebrate"] = f"🎉 Тиждень заповнено: {len(created)} постів!"
            SS["lib_msg"] = ("ok" if created and not bad else ("warn" if created else "error"),
                             f"Створено постів на тиждень: {len(created)}." + (" Не вдалося: " + "; ".join(bad[:3]) if bad else ""))
            SS["lib_regen"] = True
            st.rerun()
        if b.button("Скасувати", key="week_no", use_container_width=True):
            SS.pop("week_ask", None)
            st.rerun()


# =====================================================================
#  Що лежить у папках: послухати, подивитись, прибрати в кошик
# =====================================================================
FILES_PAGE = 20


def _files_box(lib, boxed=True):
    items = lib["videos"] + lib["songs"]
    if not items:
        if not boxed:
            st.caption("У папках video і music поки порожньо.")
        return
    with st.expander(f"📁 Що лежить у папках · {len(items)} — послухати, подивитись, прибрати") if boxed else nullcontext():
        q = st.text_input("Пошук файлу", key="lf_q", placeholder="🔎 назва", label_visibility="collapsed").strip().lower()
        shown = [i for i in items if q in i["name"].lower()] if q else items
        twins = library.folder_duplicates(lib)
        if twins:
            st.caption(f"♊ Однакових файлів у папках: {len(twins)} — " + ", ".join(Path(r).name for r, _ in twins[:3])
                       + (" …" if len(twins) > 3 else "") + ". Лишається по одному примірнику.")
            if st.button(f"🗑 Прибрати копії в кошик ({len(twins)})", key="lf_twins"):
                import trash

                n = 0
                for rel, _ in twins:
                    try:
                        trash.put_file(library.BASE / rel)
                        n += 1
                    except Exception:
                        pass
                library.invalidate()
                SS["lib_msg"] = ("ok", f"Прибрано копій у кошик: {n}.")
                st.rerun()
        import time

        old = sorted(lib["videos"] + lib["songs"], key=lambda i: i["mtime"])[:5]  # 98: що найдовше лежить без діла
        if old and (time.time() - old[0]["mtime"]) > 14 * 86400:
            st.caption("🕰 Найдовше лежать: " + ", ".join(
                f"{i['name']} ({int((time.time() - i['mtime']) // 86400)} дн.)" for i in old
                if time.time() - i["mtime"] > 14 * 86400) + ". «⚡ Усе на тиждень» бере спершу найстаріші.")
        plan_rn = library.rename_plan(lib)
        if plan_rn:  # 30: «Виконавець - Назва» з тегів — порядок у папці й зрозумілі назви в Telegram
            st.caption(f"🏷 Пісень, які можна назвати «Виконавець - Назва» з тегів: {len(plan_rn)} — напр. "
                       f"{plan_rn[0][0].name} → {plan_rn[0][1]}")
            if st.button(f"Перейменувати за тегами ({len(plan_rn)})", key="lf_rename"):
                n = library.rename_by_tags(plan_rn)
                SS["lib_msg"] = ("ok", f"Перейменовано пісень: {n}.")
                st.rerun()
        big_n = sum(1 for i in items if i["kind"] == "video" and i["size"] > BOT_LIMIT)
        if big_n:
            st.caption(f"📦 Великих відео (понад 50 МБ): {big_n}. Бот такі не надішле — натисни ⚡, щоб стиснути заздалегідь.")
        limit = SS.get("lf_show", FILES_PAGE)
        for it in shown[:limit]:
            key = it["rel"].replace("/", "_")
            icon = "🎬" if it["kind"] == "video" else ("🌀" if it.get("is8d") else "🎵")
            big = it["kind"] == "video" and it["size"] > BOT_LIMIT
            a, b, c, d, e = st.columns([5, 0.9, 0.9, 0.9, 0.9])
            a.markdown(f'<div class="adl"><b>{esc(icon + " " + it["name"])}</b>'
                       f'<span class="lf-size{" big" if big else ""}">{esc(_size(it["size"]))}'
                       f'{" · завелике для бота" if big else ""}</span></div>', unsafe_allow_html=True)
            play = b.checkbox("▶", key=f"lf_pl_{key}", help="Послухати / подивитись")
            ren = d.checkbox("✎", key=f"lf_rn_{key}", help="Перейменувати")
            import jobs

            jk = f"lfz:{it['rel']}"
            if big and jobs.busy(jk):
                e.caption("⏳")
            elif big and e.button("⚡", key=f"lf_cz_{key}", help="Стиснути відео у фоні (файл лишається в папці)",
                                  use_container_width=True):
                jobs.start(jk, f"Стиснення «{it['name']}»", lambda p=it["path"]: jobs.compress_job(p),
                           resume={"kind": "compress", "path": str(it["path"]), "crf": 28})
                SS["lib_msg"] = ("ok", f"Почав стискати «{it['name']}» у фоні — можна працювати далі.")
                st.rerun()
            if c.button("🗑", key=f"lf_rm_{key}", help="У кошик (7 днів можна відновити на сторінці «Черга»)",
                        use_container_width=True):
                import trash

                try:
                    trash.put_file(it["path"])
                    library.invalidate()
                    SS["lib_msg"] = ("ok", f"«{it['name']}» прибрано в кошик.")
                except Exception as e:
                    SS["lib_msg"] = ("error", f"Не вдалося прибрати: {e}")
                st.rerun()
            if ren:
                r1, r2 = st.columns([4, 1])
                new_name = r1.text_input("Нова назва", value=Path(it["name"]).stem, key=f"lf_nn_{key}",
                                         label_visibility="collapsed")
                if r2.button("Зберегти", key=f"lf_ok_{key}", use_container_width=True):
                    try:
                        dest = library.rename_file(it["rel"], new_name)
                        SS["lib_msg"] = ("ok", f"Перейменовано: «{dest.name}».")
                    except Exception as err:
                        SS["lib_msg"] = ("error", f"Не вдалося перейменувати: {err}")
                    st.rerun()
            if play:
                if it["kind"] == "video":
                    import tgview

                    tgview.video_player(it["path"], autoplay=False)
                else:
                    st.audio(str(it["path"]))
        if len(shown) > limit:
            st.button(f"⌄ Показати ще ({limit} з {len(shown)})", key="lf_more",
                      on_click=lambda: SS.__setitem__("lf_show", limit + FILES_PAGE))
