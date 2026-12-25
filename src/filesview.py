"""Сторінка «Провідник»: вміст папок video і music у вигляді провідника Windows —
зверху відео (великі значки з кадром, перегляд), знизу пісні (список із прослуховуванням).
Логіка — тут; вікно (iframe) працює через локальний сервер плеєра (audioserve, POST /j/<ключ>/fv).
"""
import html
import json
import os
import subprocess
from pathlib import Path

import library
import frame

REFRESH_KEY = "fv_refresh"


def _rel_path(rel, kinds=("video", "music")):
    """Шлях файлу лише з папок video / music (захист від «../»)."""
    p = (library.BASE / str(rel)).resolve()
    roots = {"video": library.video_dir().resolve(), "music": library.music_dir().resolve()}
    for k in kinds:
        if roots[k] in p.parents and p.is_file():
            return p
    return None


@frame.whole
def state():
    import batchstudio as bs

    lib = library.scan()
    dup = library.duplicates(lib)
    vids = [{"rel": v["rel"], "name": v["name"], "size": v["size"], "m": v.get("mtime", 0), "u": bs._reg(v["path"]),
             "dup": v["rel"] in dup} for v in lib["videos"]]
    songs = [{"rel": s["rel"], "name": s["name"], "t": s.get("title") or Path(s["name"]).stem, "a": s.get("artist") or "",
              "d": int(s.get("dur") or 0), "e8": bool(s.get("is8d")), "size": s["size"], "m": s.get("mtime", 0),
              "u": bs._reg(s["path"]), "c": bs._cover(s["path"]) if k < 300 else "", "dup": s["rel"] in dup}
             for k, s in enumerate(lib["songs"])]
    bs._want_probe([v["path"] for v in lib["videos"][:400]])
    try:  # перегляд HEVC-відео готується наперед, у фоні — тоді вони відкриваються одразу
        import tgview

        tgview.warm([v["path"] for v in lib["videos"][:150]])
    except Exception:
        pass
    vdir, mdir = lib["dirs"]
    return {"ok": True, "videos": vids, "songs": songs, "busy": lib["busy"],
            "probe": {v["rel"]: bs.probe(v["path"]) for v in lib["videos"]},
            "dirs": {"video": vdir.name, "music": mdir.name, "base": library.BASE.name}}


def handle(data):
    import batchstudio as bs

    op = data.get("op")
    if op == "state":
        return state()
    if op == "probe":
        lib = library.scan()
        return {"ok": True, "probe": {v["rel"]: bs.probe(v["path"]) for v in lib["videos"]}}
    if op == "refresh":
        library.invalidate()
        return state()
    if op == "vplay":
        return bs.vplay(data.get("rel", ""))
    if op == "open":
        return bs.open_dir(data.get("which"))
    if op == "sounds":
        return sounds()
    if op == "addsound":
        return add_sound(data)
    path = _rel_path(data.get("rel", ""))
    if path is None:
        return {"ok": False, "msg": "файлу вже немає"}
    if op == "reveal":
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(path)])  # noqa: S603,S607 — свій файл
            return {"ok": True}
        return {"ok": library.open_folder(path.parent), "msg": str(path.parent)}
    if op == "trash":
        import trash
        import undo

        slot = trash.put_file(path)
        library.invalidate()
        out = state()
        out["undo"] = undo.offer(f"«{path.name}» у кошику.", slots=[slot])
        out["note"] = f"«{path.name}» — у кошику (тиждень можна відновити: Налаштування → Кошик)."
        return out
    return {"ok": False, "msg": "невідома дія"}


def sounds():
    """Що можна накласти на відео: спершу папка sounds (заготовлені звуки), потім пісні з music."""
    import batchstudio as bs

    out = []
    for f in library.sound_files():
        p = Path(f["path"])
        out.append({"id": "s:" + p.name, "src": "sounds", "t": f.get("title") or p.stem, "a": f.get("artist") or "",
                    "d": int(f.get("dur") or 0), "u": bs._reg(p), "c": bs._cover(p) if p.suffix.lower() == ".mp3" else ""})
    for s_ in library.scan()["songs"]:
        if s_.get("is8d"):
            continue  # 8D на відео звучить дивно — не пропонуємо
        out.append({"id": "m:" + s_["rel"], "src": "music", "t": s_.get("title") or Path(s_["name"]).stem, "a": s_.get("artist") or "",
                    "d": int(s_.get("dur") or 0), "u": bs._reg(s_["path"]), "c": ""})
    d = library.sounds_dir(create=False)
    return {"ok": True, "items": out, "sounds_dir": d.name if d else "sounds"}


def _sound_path(sid):
    sid = str(sid or "")
    if sid.startswith("s:"):
        d = library.sounds_dir(create=False)
        p = (d / sid[2:]).resolve() if d else None
        return p if p and p.parent == d.resolve() and p.is_file() else None
    if sid.startswith("m:"):
        return _rel_path(sid[2:], kinds=("music",))
    return None


def add_sound(data):
    """Накласти звук на відео з папки video. Якщо в відео вже був звук — оригінал іде в кошик (тиждень можна відновити)."""
    import shutil
    import tempfile

    import batchstudio as bs
    import videosound

    video = _rel_path(data.get("rel", ""), kinds=("video",))
    song = _sound_path(data.get("snd"))
    if video is None:
        return {"ok": False, "msg": "відео вже немає"}
    if song is None:
        return {"ok": False, "msg": "цього звуку вже немає"}
    got = videosound.info(video)
    had = bool(got and got[1])
    if had:  # копія оригіналу — у кошик програми, щоб можна було повернути
        try:
            import trash

            tmpd = Path(tempfile.mkdtemp(prefix="mlf_orig_"))
            keep = tmpd / video.name
            shutil.copy2(video, keep)
            trash.put_file(keep)
            shutil.rmtree(tmpd, ignore_errors=True)
        except Exception:
            pass
    mode = data.get("mode") if data.get("mode") in videosound.STARTS else "chorus"
    try:
        a, b = data.get("start"), data.get("end")
        a = float(a) if a is not None else None
        b = float(b) if b is not None else None
    except (TypeError, ValueError):
        a = b = None
    old = video.stat().st_mtime
    try:
        res = videosound.add_file(video, song, mode, force=True, start=a, end=b)
    except RuntimeError as e:
        return {"ok": False, "msg": f"Звук не додано: {e}"}
    try:  # щойно змінений файл виглядав би як «ще копіюється» і на хвилину зник би зі списку
        os.utime(video, (old + 2, old + 2))
    except OSError:
        pass
    library.invalidate()
    bs._want_probe([video])
    out = state()
    out["note"] = f"Готово: на «{video.name}» — {res[0] if res else 'звук'}." + (" Оригінал зі старим звуком — у кошику." if had else "")
    out["done"] = data.get("rel")
    return out


def register():
    import audioserve

    audioserve.on_json("fv", handle)


def render(S):
    import streamlit as st
    import streamlit.components.v1 as components

    import audioserve
    import playerbar

    register()
    try:
        import lan

        lan_on = lan.is_open(st.get_option("server.address")) and bool(S.get("lan_access"))
    except Exception:
        lan_on = False
    port = audioserve.ensure(lan=lan_on)
    pal = playerbar.palette(S)
    body = (PAGE.replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items()))
            .replace("__PORT__", str(int(port))).replace("__KEY__", json.dumps(audioserve.KEY))
            .replace("__MODE__", json.dumps(S.get("mode", "dark"))))
    import space_style
    components.html(space_style.skin(body, S), height=860, scrolling=False)


PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { --bg: #182533; --fill: #202b36; --text: #f5f5f5; --muted: #7f91a4; --line: rgba(255,255,255,.08); --accent: #5288c1; --on: #fff;
  __VARS__ --warn: #e5a03a; --bad: #e5484d; --good: #3fb67b; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text); overflow: hidden; -webkit-font-smoothing: antialiased;
  font: 13.5px/1.35 'Segoe UI Variable Text', 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; user-select: none; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; }
input { font: inherit; color: var(--text); }
svg { width: 16px; height: 16px; fill: currentColor; flex: none; }
.app { height: calc(100vh - 6px); min-height: 520px; display: grid; grid-template-rows: auto 1fr auto; background: var(--bg);
  border: 1px solid var(--line); border-radius: 14px; overflow: hidden; position: relative; }
.bar { display: flex; align-items: center; gap: 8px; padding: 9px 12px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.crumb { display: flex; align-items: center; gap: 6px; background: var(--fill); border-radius: 8px; height: 32px; padding: 0 12px;
  color: var(--muted); font-size: 13px; min-width: 200px; flex: 1 1 260px; overflow: hidden; white-space: nowrap; }
.crumb b { color: var(--text); font-weight: 600; } .crumb i { font-style: normal; opacity: .6; }
.q { background: var(--fill); border: 0; border-radius: 8px; height: 32px; padding: 0 12px; outline: none; width: 220px; }
.q:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.tb { display: inline-flex; align-items: center; gap: 6px; height: 32px; padding: 0 10px; border-radius: 8px; color: var(--muted); white-space: nowrap; }
.tb:hover { background: var(--fill); color: var(--text); }
.seg { display: inline-flex; background: var(--fill); border-radius: 8px; padding: 2px; }
.seg button { height: 28px; padding: 0 10px; border-radius: 6px; color: var(--muted); display: inline-flex; align-items: center; gap: 6px; }
.seg button.on { background: var(--bg); color: var(--text); box-shadow: 0 1px 2px rgba(0,0,0,.25); }
.dd { position: relative; }
.ddm { position: absolute; right: 0; top: calc(100% + 5px); z-index: 30; min-width: 170px; background: var(--bg); border: 1px solid var(--line);
  border-radius: 10px; padding: 5px; box-shadow: 0 16px 40px -10px rgba(0,0,0,.6); display: none; }
.dd.open .ddm { display: block; }
.ddm button { display: flex; width: 100%; justify-content: space-between; padding: 7px 10px; border-radius: 7px; white-space: nowrap; }
.ddm button:hover { background: var(--fill); } .ddm button.on { color: var(--accent); } .ddm button.on::after { content: "✓"; margin-left: 12px; }
.body { overflow-y: auto; padding: 6px 14px 14px; min-height: 0; }
.body::-webkit-scrollbar { width: 10px; } .body::-webkit-scrollbar-thumb { background: var(--line); border-radius: 8px; border: 2px solid var(--bg); }
.grp { display: flex; align-items: center; gap: 8px; padding: 12px 2px 8px; color: var(--accent); font-weight: 600; cursor: pointer; position: sticky;
  top: -6px; background: var(--bg); z-index: 5; }
.grp::after { content: ""; flex: 1; height: 1px; background: var(--line); margin-left: 6px; }
.grp small { color: var(--muted); font-weight: 400; }
.grp .chev { transition: transform .15s; display: inline-block; color: var(--muted); }
.grp.shut .chev { transform: rotate(-90deg); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(var(--tile, 168px), 1fr)); gap: 10px 8px; padding: 4px 0 6px; }
.tile { border-radius: 10px; padding: 6px; cursor: default; border: 1px solid transparent; }
.tile:hover { background: color-mix(in srgb, var(--fill) 70%, transparent); }
.tile.sel { background: color-mix(in srgb, var(--accent) 16%, transparent); border-color: color-mix(in srgb, var(--accent) 45%, transparent); }
.thumb { aspect-ratio: 4 / 3; border-radius: 8px; background: var(--fill) center / cover no-repeat; position: relative; display: flex;
  align-items: center; justify-content: center; color: var(--muted); font-size: 22px; overflow: hidden; }
.thumb .tag { position: absolute; right: 5px; bottom: 5px; background: rgba(0,0,0,.66); color: #fff; font-size: 11px; padding: 1px 6px; border-radius: 5px;
  font-variant-numeric: tabular-nums; }
.thumb .lt { position: absolute; left: 5px; top: 5px; display: flex; gap: 4px; }
.thumb .lt span { background: rgba(0,0,0,.66); color: #fff; font-size: 10.5px; padding: 1px 6px; border-radius: 5px; }
.thumb .pl { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; opacity: 0; transition: opacity .15s; }
.thumb .pl i { width: 44px; height: 44px; border-radius: 50%; background: rgba(0,0,0,.55); display: flex; align-items: center; justify-content: center; color: #fff; }
.tile:hover .thumb .pl { opacity: 1; }
.tname { margin-top: 6px; font-size: 12.5px; line-height: 1.3; text-align: center; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2;
  -webkit-box-orient: vertical; word-break: break-word; }
.tsub { text-align: center; font-size: 11.5px; color: var(--muted); margin-top: 2px; }
.dim { opacity: .55; }
/* список (вигляд «Таблиця») */
.tbl { width: 100%; border-collapse: separate; border-spacing: 0; }
.tbl th { text-align: left; font-weight: 500; color: var(--muted); font-size: 12px; padding: 6px 8px; border-bottom: 1px solid var(--line); cursor: pointer;
  white-space: nowrap; position: sticky; top: 30px; background: var(--bg); z-index: 4; }
.tbl th:hover { color: var(--text); }
.tbl td { padding: 5px 8px; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 0; }
.tbl tr.r:hover td { background: color-mix(in srgb, var(--fill) 70%, transparent); }
.tbl tr.r.sel td { background: color-mix(in srgb, var(--accent) 16%, transparent); }
.tbl tr.r td:first-child { border-radius: 8px 0 0 8px; } .tbl tr.r td:last-child { border-radius: 0 8px 8px 0; }
.tbl .n { display: flex; align-items: center; gap: 10px; min-width: 0; }
.tbl .n b { font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
.tbl .mu { color: var(--muted); }
.tbl td.x { overflow: visible; text-overflow: clip; max-width: none; }
.cv { width: 34px; height: 34px; border-radius: 6px; background: var(--fill) center / cover; flex: none; display: flex; align-items: center;
  justify-content: center; color: var(--muted); font-size: 13px; }
.cvv { width: 54px; height: 34px; }
.pbtn { width: 30px; height: 30px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; color: var(--muted); flex: none; }
.pbtn:hover, .pbtn.on { background: var(--accent); color: var(--on); }
.e8 { font-size: 10px; font-weight: 700; color: var(--accent); border: 1px solid var(--accent); border-radius: 4px; padding: 0 3px; margin-left: 6px; }
.more { width: 28px; height: 28px; border-radius: 7px; color: var(--muted); opacity: 0; font-size: 17px; }
tr.r:hover .more, .tile:hover .more, .more.open { opacity: 1; } .more:hover { background: var(--line); color: var(--text); }
.tile { position: relative; } .tile .more { position: absolute; top: 10px; right: 10px; background: rgba(0,0,0,.55); color: #fff; }
.menu { position: fixed; z-index: 60; min-width: 230px; background: var(--bg); border: 1px solid var(--line); border-radius: 12px; padding: 6px;
  box-shadow: 0 18px 44px -10px rgba(0,0,0,.6); }
.menu .hd { padding: 6px 10px 8px; font-size: 12px; color: var(--muted); border-bottom: 1px solid var(--line); margin-bottom: 4px; max-width: 300px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.menu .it { display: flex; width: 100%; padding: 8px 10px; border-radius: 8px; text-align: left; }
.menu .it:hover { background: var(--fill); } .menu .red { color: var(--bad); }
.menu .warn { padding: 4px 10px 8px; font-size: 12px; color: var(--muted); max-width: 300px; line-height: 1.4; white-space: normal; }
.menu .yn { display: flex; gap: 6px; padding: 0 6px 4px; } .menu .yn button { flex: 1; border-radius: 8px; padding: 7px; }
.menu .yes { background: var(--bad); color: #fff; } .menu .no { background: var(--fill); }
.status { display: flex; align-items: center; gap: 14px; padding: 6px 14px; border-top: 1px solid var(--line); color: var(--muted); font-size: 12px; }
.status b { color: var(--text); font-weight: 600; }
.status .grow { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
/* перегляд відео */
.view { position: absolute; inset: 0; background: color-mix(in srgb, #000 82%, transparent); z-index: 50; display: none; align-items: center;
  justify-content: center; backdrop-filter: blur(4px); }
.view.show { display: flex; }
.vwin { width: min(92%, 1100px); height: min(92%, 760px); background: var(--bg); border: 1px solid var(--line); border-radius: 14px; display: grid;
  grid-template-rows: auto 1fr; overflow: hidden; box-shadow: 0 30px 80px -20px rgba(0,0,0,.7); }
.vtop { display: flex; align-items: center; gap: 8px; padding: 8px 10px 8px 14px; border-bottom: 1px solid var(--line); }
.vtop b { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.vstage { background: #000; position: relative; display: flex; align-items: center; justify-content: center; min-height: 0; }
.vstage video { width: 100%; height: 100%; object-fit: contain; }
.vnav { position: absolute; top: 50%; transform: translateY(-50%); width: 44px; height: 44px; border-radius: 50%; background: rgba(255,255,255,.12);
  color: #fff; font-size: 20px; } .vnav:hover { background: rgba(255,255,255,.22); }
.vnav.l { left: 12px; } .vnav.r { right: 12px; }
.spin { width: 26px; height: 26px; border-radius: 50%; border: 3px solid rgba(255,255,255,.25); border-top-color: #fff; animation: sp .8s linear infinite; }
@keyframes sp { to { transform: rotate(360deg); } }
.thumb .lt span.mute, .mutebd { background: var(--warn) !important; color: #1b1b1b !important; font-weight: 700; }
.mutebd { font-size: 10.5px; padding: 1px 6px; border-radius: 5px; margin-left: 6px; }
.chipf { font-size: 11.5px; font-weight: 600; padding: 2px 8px; border-radius: 7px; background: color-mix(in srgb, var(--warn) 18%, transparent); color: var(--warn); margin-left: 4px; }
.chipf.on { background: var(--warn); color: #1b1b1b; }
.status .sb { height: 24px; padding: 0 10px; border-radius: 7px; background: var(--accent); color: var(--on); font-weight: 600; font-size: 12px; }
.vbody { display: grid; grid-template-columns: 1fr; min-height: 0; }
.vbody.snd { grid-template-columns: minmax(0, 1fr) 360px; }
.sp { border-left: 1px solid var(--line); display: flex; flex-direction: column; min-height: 0; background: var(--bg); }
.sp .sh { padding: 12px 14px 8px; display: flex; flex-direction: column; gap: 8px; border-bottom: 1px solid var(--line); }
.sp .sh b { font-size: 14px; } .sp .sh .note { font-size: 12px; color: var(--muted); line-height: 1.4; }
.sp .sh .q { width: 100%; }
.sp .sl { overflow-y: auto; padding: 4px 8px 10px; min-height: 0; }
.sp .sg { font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); font-weight: 600; padding: 10px 6px 4px; }
.srow { display: grid; grid-template-columns: 36px 1fr auto 30px auto; gap: 8px; align-items: center; padding: 5px 6px; border-radius: 9px; }
.srow:hover { background: color-mix(in srgb, var(--fill) 70%, transparent); }
.srow.cut { background: var(--fill); border-radius: 9px 9px 0 0; }
.cutbox { background: var(--fill); border-radius: 0 0 9px 9px; padding: 6px 10px 10px; margin-bottom: 4px; }
.cbar { position: relative; height: 34px; border-radius: 7px; background: var(--bg); margin: 6px 0 4px; touch-action: none; }
.cbar .tk { position: absolute; top: 0; bottom: 0; width: 1px; background: var(--line); }
.cwin { position: absolute; top: 0; bottom: 0; background: color-mix(in srgb, var(--accent) 30%, transparent); border: 1.5px solid var(--accent); border-radius: 6px; cursor: grab; }
.cwin:active { cursor: grabbing; }
.cwin i { position: absolute; top: 4px; bottom: 4px; width: 6px; border-radius: 3px; background: var(--accent); cursor: ew-resize; }
.cwin i.l { left: -4px; } .cwin i.r { right: -4px; }
.cbar .ph { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--text); border-radius: 1px; pointer-events: none; display: none; }
.cscale { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--muted); font-variant-numeric: tabular-nums; }
.crow { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; margin-top: 8px; font-size: 12.5px; }
.crow input { width: 58px; height: 28px; border: 0; border-radius: 7px; background: var(--bg); color: var(--text); text-align: center; font: inherit; font-variant-numeric: tabular-nums; outline: none; }
.crow input:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.crow .ln { color: var(--muted); }
.crow .put2 { height: 28px; padding: 0 12px; border-radius: 7px; background: var(--accent); color: var(--on); font-weight: 600; font-size: 12px; margin-left: auto; }
.crow .pv2 { height: 28px; padding: 0 10px; border-radius: 7px; background: var(--bg); font-size: 12px; }
.srow .nm { min-width: 0; } .srow .nm b { display: block; font-weight: 600; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.srow .nm span { display: block; color: var(--muted); font-size: 11.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.srow .du { color: var(--muted); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.srow .put { height: 28px; padding: 0 10px; border-radius: 7px; background: var(--fill); font-size: 12px; font-weight: 600; }
.srow .put:hover { background: var(--accent); color: var(--on); }
.vsnd { height: 30px; padding: 0 12px; border-radius: 8px; background: var(--accent); color: var(--on); font-weight: 600; }
.vsnd.alt { background: var(--fill); color: var(--text); }
.busyov { position: absolute; inset: 0; background: rgba(0,0,0,.55); display: flex; flex-direction: column; gap: 10px; align-items: center; justify-content: center; color: #fff; z-index: 5; }
.toast { position: absolute; left: 50%; bottom: 48px; transform: translateX(-50%); background: var(--text); color: var(--bg); padding: 9px 16px;
  border-radius: 10px; font-size: 13px; z-index: 70; opacity: 0; pointer-events: none; transition: opacity .2s; max-width: 80%; }
.toast.show { opacity: 1; } .toast.error { background: var(--bad); color: #fff; }
.empty { color: var(--muted); padding: 18px 6px; font-size: 13px; }
</style></head><body>
<div class="app" id="app"><div class="empty" style="padding:30px">Завантажую…</div></div>
<audio id="au" preload="none"></audio>
<script>
const PORT = __PORT__, KEY = __KEY__, MODE = __MODE__;
const W = window.parent, $ = id => document.getElementById(id), au = $('au');
const HOST = (() => { try { return W.location.hostname || '127.0.0.1'; } catch (e) { return '127.0.0.1'; } })();
const BASE = 'http://' + (HOST.includes(':') ? '[' + HOST + ']' : HOST) + ':' + PORT;
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const fmt = s => { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const size = n => n >= 1e9 ? (n / 1e9).toFixed(1) + ' ГБ' : n >= 1e6 ? (n / 1e6).toFixed(n >= 1e8 ? 0 : 1) + ' МБ' : Math.max(1, Math.round(n / 1e3)) + ' КБ';
const date = t => { if (!t) return ''; const d = new Date(t * 1000); return String(d.getDate()).padStart(2, '0') + '.' + String(d.getMonth() + 1).padStart(2, '0') + '.' + d.getFullYear() + ' ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); };
const LS = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const lget = (k, d) => { try { const v = LS && LS.getItem('mlf_fv_' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LS && LS.setItem('mlf_fv_' + k, JSON.stringify(v)); } catch (e) {} };
const IC = {
  play: '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>', pause: '<svg viewBox="0 0 24 24"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>',
  grid: '<svg viewBox="0 0 24 24"><path d="M3 3h8v8H3zm10 0h8v8h-8zM3 13h8v8H3zm10 0h8v8h-8z"/></svg>',
  list: '<svg viewBox="0 0 24 24"><path d="M3 5h18v2H3zm0 6h18v2H3zm0 6h18v2H3z"/></svg>',
  folder: '<svg viewBox="0 0 24 24"><path d="M10 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-2z"/></svg>',
  refresh: '<svg viewBox="0 0 24 24"><path d="M17.65 6.35A7.96 7.96 0 0 0 12 4a8 8 0 1 0 7.73 10h-2.08A6 6 0 1 1 12 6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35z"/></svg>',
};
const SORTS = {name: 'Ім\'я', date: 'Дата зміни', size: 'Розмір', dur: 'Тривалість'};
let S = null, view = lget('view', 'grid'), sort = lget('sort', 'name'), desc = lget('desc', false), q = '', sel = null, playing = null,
    shut = lget('shut', {}), menu = null, vlist = [], vidx = -1, onlySil = false, SND = null, sndOpen = false, sndQ = '', sndMode = lget('sndmode', 'chorus'), sndPlay = null, cut = null;
const col = new Intl.Collator('uk', {numeric: true, sensitivity: 'base'});
async function api(op, extra = {}) {
  try { const r = await fetch(BASE + '/j/' + KEY + '/fv', {method: 'POST', body: JSON.stringify(Object.assign({op}, extra))}); const j = await r.json();
    if (j.note) toast(j.note); if (j.ok === false && j.msg) toast(j.msg, 'error'); return j; }
  catch (e) { toast('Програма не відповідає — онови сторінку', 'error'); return null; }
}
function toast(t, kind) { let el = document.querySelector('.toast'); if (!el) { el = document.createElement('div'); $('app').appendChild(el); }
  el.className = 'toast ' + (kind || ''); el.textContent = t; requestAnimationFrame(() => el.classList.add('show'));
  clearTimeout(el._h); el._h = setTimeout(() => el.classList.remove('show'), 3800); }
const dur = v => (S.probe[v.rel] || {}).dur || 0;
function sorted(list, kind) {
  const f = q.toLowerCase();
  let L = list.filter(x => !f || (x.name + ' ' + (x.t || '') + ' ' + (x.a || '')).toLowerCase().includes(f));
  const key = {name: (a, b) => col.compare(kind === 'song' ? (a.a + a.t) : a.name, kind === 'song' ? (b.a + b.t) : b.name),
    date: (a, b) => a.m - b.m, size: (a, b) => a.size - b.size,
    dur: (a, b) => (kind === 'song' ? a.d - b.d : dur(a) - dur(b))}[sort];
  L = L.slice().sort(key); if (desc) L.reverse(); return L;
}
function draw() {
  if (!S || vidx >= 0) return;  // поки відкрито перегляд відео — не перемальовуємо (інакше вікно перегляду зникне)
  const keep = $('body') ? $('body').scrollTop : 0, focusQ = document.activeElement && document.activeElement.id === 'q';
  const V = sorted(S.videos, 'video').filter(v => !onlySil || (S.probe[v.rel] || {}).sil), M = sorted(S.songs, 'song'); vlist = V;
  const nSil = S.videos.filter(v => (S.probe[v.rel] || {}).sil).length;
  const vsz = S.videos.reduce((n, x) => n + x.size, 0), msz = S.songs.reduce((n, x) => n + x.size, 0);
  const bar = `<div class="bar"><div class="crumb">${IC.folder}<i>${esc(S.dirs.base)}</i> › <b>${esc(S.dirs.video)}</b> <i>і</i> <b>${esc(S.dirs.music)}</b></div>
    <input class="q" id="q" placeholder="Пошук у папках" value="${esc(q)}">
    <span class="dd" id="sortdd"><button class="tb" id="sortb">Сортувати: ${SORTS[sort]} ${desc ? '↓' : '↑'}</button><span class="ddm">
      ${Object.entries(SORTS).map(([k, l]) => `<button data-sort="${k}" class="${sort === k ? 'on' : ''}">${l}</button>`).join('')}
      <button data-desc="1" class="${desc ? 'on' : ''}">За спаданням</button></span></span>
    <span class="seg"><button data-view="grid" class="${view === 'grid' ? 'on' : ''}" title="Великі значки">${IC.grid}</button><button data-view="list" class="${view === 'list' ? 'on' : ''}" title="Таблиця">${IC.list}</button></span>
    <button class="tb" data-open="video" title="Відкрити папку video в Провіднику">${IC.folder}video</button>
    <button class="tb" data-open="music" title="Відкрити папку music в Провіднику">${IC.folder}music</button>
    <button class="tb" id="refresh" title="Перечитати папки">${IC.refresh}</button></div>`;
  const vg = `<div class="grp${shut.v ? ' shut' : ''}" data-grp="v"><span class="chev">▾</span>Відео <small>${V.length}${q || onlySil ? ' з ' + S.videos.length : ''} · ${size(vsz)}</small>${nSil ? `<span class="chipf${onlySil ? ' on' : ''}" data-sil="1" title="Показати лише відео без звуку">🔇 без звуку: ${nSil}</span>` : ''}</div>`
    + (shut.v ? '' : (V.length ? (view === 'grid' ? `<div class="grid">${V.map(vtile).join('')}</div>` : vtable(V)) : '<div class="empty">Відео немає</div>'));
  const mg = `<div class="grp${shut.m ? ' shut' : ''}" data-grp="m"><span class="chev">▾</span>Пісні <small>${M.length}${q ? ' з ' + S.songs.length : ''} · ${size(msz)}</small></div>`
    + (shut.m ? '' : (M.length ? (view === 'grid' ? `<div class="grid" style="--tile:150px">${M.map(stile).join('')}</div>` : stable(M)) : '<div class="empty">Пісень немає</div>'));
  const pick = sel && (S.videos.find(x => x.rel === sel) || S.songs.find(x => x.rel === sel));
  const status = `<div class="status"><span><b>${S.videos.length + S.songs.length}</b> елементів</span>${S.busy.length ? `<span>⏳ ще копіюються: ${S.busy.length}</span>` : ''}
    <span class="grow">${pick ? 'Вибрано: <b>' + esc(pick.name) + '</b> · ' + size(pick.size) + ' · змінено ' + date(pick.m) + (pick.dup ? ' · уже в пості черги' : '') : ''}</span>
    ${pick && S.videos.find(x => x.rel === sel) ? `<button class="sb" id="sbsnd">${(S.probe[sel] || {}).sil ? '🔊 Додати звук' : '🔊 Замінити звук'}</button>` : ''}</div>`;
  $('app').innerHTML = bar + `<div class="body" id="body">${vg}${mg}</div>` + status + `<div class="view" id="view"></div>`;
  $('body').scrollTop = keep; if (focusQ) { const e = $('q'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); }
  bind(); fit();
}
function vtile(v) {
  const p = S.probe[v.rel] || {}, th = p.th ? `style="background-image:url('${BASE + p.th}')"` : '';
  return `<div class="tile${sel === v.rel ? ' sel' : ''}${v.dup ? ' dim' : ''}" data-v="${esc(v.rel)}" title="${esc(v.name)}">
    <div class="thumb" ${th}>${th ? '' : '🎬'}<span class="lt">${p.sil ? `<span class="mute" title="${p.quiet ? 'Звукова доріжка є, але в ній тиша' : 'У відео немає звуку'}">🔇 без звуку</span>` : ''}${v.dup ? '<span>у пості</span>' : ''}</span>
    ${p.dur ? `<span class="tag">${fmt(p.dur)}</span>` : ''}<span class="pl"><i>${IC.play}</i></span></div>
    <div class="tname">${esc(v.name)}</div><div class="tsub">${size(v.size)}</div><button class="more" data-more="${esc(v.rel)}">⋯</button></div>`;
}
function stile(s) {
  const on = playing === s.u && !au.paused;
  return `<div class="tile${sel === s.rel ? ' sel' : ''}${s.dup ? ' dim' : ''}" data-s="${esc(s.rel)}" title="${esc(s.name)}">
    <div class="thumb" style="aspect-ratio:1;${s.c ? `background-image:url('${BASE + s.c}')` : ''}">${s.c ? '' : '♫'}${s.d ? `<span class="tag">${fmt(s.d)}</span>` : ''}
    <span class="pl" style="${on ? 'opacity:1' : ''}"><i>${on ? IC.pause : IC.play}</i></span></div>
    <div class="tname">${esc(s.t)}${s.e8 ? '<span class="e8">8D</span>' : ''}</div><div class="tsub">${esc(s.a || '')}</div><button class="more" data-more="${esc(s.rel)}">⋯</button></div>`;
}
const th = (k, l, w) => `<th data-sort="${k}" style="${w ? 'width:' + w : ''}">${l}${sort === k ? (desc ? ' ↓' : ' ↑') : ''}</th>`;
function vtable(V) {
  return `<table class="tbl"><tr>${th('name', 'Ім\'я')}${th('dur', 'Тривалість', '90px')}${th('size', 'Розмір', '90px')}${th('date', 'Змінено', '140px')}<th style="width:40px"></th></tr>`
    + V.map(v => { const p = S.probe[v.rel] || {};
      return `<tr class="r${sel === v.rel ? ' sel' : ''}${v.dup ? ' dim' : ''}" data-v="${esc(v.rel)}"><td><div class="n"><div class="cv cvv" ${p.th ? `style="background-image:url('${BASE + p.th}')"` : ''}>${p.th ? '' : '🎬'}</div><b>${esc(v.name)}</b>${p.sil ? '<span class="mutebd">🔇 без звуку</span>' : ''}${v.dup ? ' <span class="mu">· у пості</span>' : ''}</div></td>
      <td class="mu">${p.dur ? fmt(p.dur) : ''}</td><td class="mu">${size(v.size)}</td><td class="mu">${date(v.m)}</td><td class="x"><button class="more" data-more="${esc(v.rel)}">⋯</button></td></tr>`; }).join('') + '</table>';
}
function stable(M) {
  return `<table class="tbl"><tr><th style="width:44px"></th>${th('name', 'Назва')}<th>Виконавець</th>${th('dur', 'Тривалість', '90px')}${th('size', 'Розмір', '90px')}${th('date', 'Змінено', '140px')}<th style="width:40px"></th></tr>`
    + M.map(s => { const on = playing === s.u && !au.paused;
      return `<tr class="r${sel === s.rel ? ' sel' : ''}${s.dup ? ' dim' : ''}" data-s="${esc(s.rel)}"><td class="x"><button class="pbtn${on ? ' on' : ''}" data-play="${esc(s.rel)}">${on ? IC.pause : IC.play}</button></td>
      <td><div class="n"><div class="cv" ${s.c ? `style="background-image:url('${BASE + s.c}')"` : ''}>${s.c ? '' : '♫'}</div><b>${esc(s.t)}</b>${s.e8 ? '<span class="e8">8D</span>' : ''}</div></td>
      <td class="mu">${esc(s.a || '')}</td><td class="mu">${s.d ? fmt(s.d) : ''}</td><td class="mu">${size(s.size)}</td><td class="mu">${date(s.m)}</td><td class="x"><button class="more" data-more="${esc(s.rel)}">⋯</button></td></tr>`; }).join('') + '</table>';
}
/* ---------- прослуховування ---------- */
function playSong(rel) {
  const s = S.songs.find(x => x.rel === rel); if (!s) return;
  if (playing === s.u && !au.paused) { au.pause(); return; }
  try { W.__mlf && W.__mlf.au && W.__mlf.au.pause(); } catch (e) {}
  if (playing !== s.u) { playing = s.u; au.src = BASE + s.u; }
  au.play().catch(() => {}); sel = rel;
}
au.onplay = au.onpause = au.onended = () => { if (vidx < 0) draw(); };
/* ---------- перегляд відео ---------- */
async function openVideo(i, snd) {
  if (i < 0 || i >= vlist.length) return;
  vidx = i; const v = vlist[i]; sel = v.rel; au.pause(); if (snd !== undefined) sndOpen = !!snd;
  const sil = (S.probe[v.rel] || {}).sil;
  const box = $('view'); box.classList.add('show');
  box.innerHTML = `<div class="vwin"><div class="vtop"><b>${esc(v.name)}</b>${sil ? '<span class="mutebd">🔇 без звуку</span>' : ''}<span class="mu" style="color:var(--muted);font-size:12px">${i + 1} з ${vlist.length}</span>
    <button class="vsnd${sil ? '' : ' alt'}" id="vsnd" title="Накласти пісню чи звук із заготовлених">${sil ? '🔊 Додати звук' : '🔊 Замінити звук'}</button>
    <button class="tb" id="vrev">${IC.folder}Показати в Провіднику</button><button class="tb" id="vx" title="Закрити (Esc)">✕</button></div>
    <div class="vbody${sndOpen ? ' snd' : ''}" id="vbody"><div class="vstage" id="vstage"><div class="vload" style="display:flex;flex-direction:column;align-items:center;gap:10px;color:#ccc;font-size:12.5px;text-align:center"><div class="spin"></div><span id="vlt"></span></div><button class="vnav l" id="vl">‹</button><button class="vnav r" id="vr">›</button></div>
    ${sndOpen ? '<div class="sp" id="sp"></div>' : ''}</div></div>`;
  $('vx').onclick = closeVideo; $('vrev').onclick = () => api('reveal', {rel: v.rel});
  $('vl').onclick = () => openVideo(vidx - 1); $('vr').onclick = () => openVideo(vidx + 1);
  $('vsnd').onclick = () => { sndOpen = !sndOpen; $('vbody').classList.toggle('snd', sndOpen);
    if (sndOpen) { $('vbody').insertAdjacentHTML('beforeend', '<div class="sp" id="sp"></div>'); drawSnd(); } else { stopSnd(); const p = $('sp'); if (p) p.remove(); } };
  box.onclick = e => { if (e.target === box) closeVideo(); };
  if (sndOpen) drawSnd();
  const slow = setTimeout(() => { const t = $('vlt'); if (t && vidx === i) t.textContent = 'Це відео браузер сам не показує (напр. HEVC з айфона) — роблю легку копію для перегляду. Наступного разу відкриється одразу.'; }, 1200);
  const r = await api('vplay', {rel: v.rel}); clearTimeout(slow);
  if (vidx !== i || !$('vstage')) return;
  if (!r || !r.ok) { $('vstage').querySelector('.vload').outerHTML = '<span style="color:#ccc">Відео не відкривається</span>'; return; }
  const vid = document.createElement('video'); vid.controls = true; vid.autoplay = true; vid.playsInline = true; vid.src = BASE + r.u + '?t=' + Date.now();
  vid.onplay = () => { if (sndPlay && (!sndLen || vid.currentTime < sndLen)) { try { au.currentTime = sndOff + vid.currentTime; } catch (e) {} au.play().catch(() => {}); } };
  vid.onpause = () => { if (sndPlay && !vid.ended) au.pause(); };
  vid.onseeked = () => { if (sndPlay) { try { au.currentTime = sndOff + vid.currentTime; } catch (e) {}
    if (sndLen && vid.currentTime >= sndLen) au.pause(); else if (!vid.paused) au.play().catch(() => {}); } };
  vid.onended = () => { if (sndPlay) { au.pause(); try { vid.currentTime = 0; } catch (e) {} vid.play().catch(() => {}); } };
  vid.onerror = () => toast('Це відео тут не відкривається — «Показати в Провіднику» й відкрий у плеєрі', 'error');
  const sp = $('vstage').querySelector('.vload'); if (sp) sp.replaceWith(vid);
}
let sndOff = 0, sndLen = 0;
const vidEl = () => document.querySelector('#vstage video');
const vDur = () => { const v = vidEl(); return v && isFinite(v.duration) && v.duration > 0 ? v.duration : ((S.probe[sel] || {}).dur || 0); };
const chorusAt = (d, vd) => !d ? 0 : Math.round(Math.min(d * 0.33, Math.max(0, d - vd - 1)) * 100) / 100;
function previewWith(u) {
  // пісня грає разом із відео: відео — з початку й без свого звуку, пісня — з того місця, звідки її візьме програма
  const x = (SND ? SND.items : []).find(i => i.u === u) || {}, v = vidEl(), vd = vDur();
  const mine = sndMode === 'custom' && cut && cut.u === u;
  const off = d => mine ? cut.a : sndMode === 'start' ? 0 : chorusAt(d, vd);
  sndOff = off(x.d); sndLen = mine ? cut.b - cut.a : 0; sndPlay = u; au.src = BASE + u;
  const seek = () => { if (!x.d && isFinite(au.duration)) sndOff = off(au.duration);
    try { au.currentTime = sndOff + (vidEl() ? vidEl().currentTime : 0); } catch (e) {} };
  au.addEventListener('loadedmetadata', seek, {once: true}); au.play().catch(() => {});
  if (v) { v.muted = true; try { v.currentTime = 0; } catch (e) {} v.play().catch(() => {}); }
}
au.addEventListener('timeupdate', () => { if (!sndPlay) return;
  if (sndLen && au.currentTime >= sndOff + sndLen) au.pause();  // свій відрізок скінчився — далі відео без звуку, як і буде
  const ph = document.querySelector('.cbar .ph'); if (ph && cut && cut.u === sndPlay && cut.d) { ph.style.display = 'block'; ph.style.left = (au.currentTime / cut.d * 100) + '%'; } });
function stopSnd() { if (sndPlay) { au.pause(); sndPlay = null; const v = vidEl(); if (v) v.muted = false;
  document.querySelectorAll('[data-sp]').forEach(b => { b.classList.remove('on'); b.innerHTML = IC.play; }); } }
const mmss = t => { t = Math.max(0, t || 0); const m = Math.floor(t / 60), x = t - m * 60; return m + ':' + (x < 10 ? '0' : '') + x.toFixed(x % 1 ? 1 : 0); };
const parseT = v => { v = String(v).trim().replace(',', '.'); if (!v) return NaN; const p = v.split(':'); return p.length > 1 ? (+p[0]) * 60 + (+p[1]) : +v; };
function openCut(id) {
  const x = SND.items.find(i => i.id === id); if (!x) return;
  const setup = d => { const vd = vDur() || 15, len = Math.min(vd, d); const a = Math.min(chorusAt(d, vd), Math.max(0, d - len));
    cut = {id, u: x.u, d, a: Math.round(a * 10) / 10, b: Math.round((a + len) * 10) / 10}; stopSnd(); drawSnd(); };
  if (x.d) return setup(x.d);
  const t = new Audio(); t.preload = 'metadata'; t.onloadedmetadata = () => { x.d = t.duration; setup(t.duration); }; t.onerror = () => toast('Не вдалося прочитати пісню', 'error'); t.src = BASE + x.u;
}
function cutHtml() {
  const c = cut, vd = vDur(), len = c.b - c.a, ticks = [];
  const step = c.d > 300 ? 60 : c.d > 120 ? 30 : c.d > 40 ? 10 : 5;
  for (let t = step; t < c.d; t += step) ticks.push(`<span class="tk" style="left:${t / c.d * 100}%"></span>`);
  return `<div class="cutbox"><div class="cbar" id="cbar">${ticks.join('')}<div class="cwin" id="cwin" style="left:${c.a / c.d * 100}%;width:${len / c.d * 100}%"><i class="l" data-h="l"></i><i class="r" data-h="r"></i></div><span class="ph"></span></div>
    <div class="cscale"><span>0:00</span><span>${mmss(c.d)}</span></div>
    <div class="crow">з <input id="ca" value="${mmss(c.a)}"> по <input id="cb" value="${mmss(c.b)}"><span class="ln" id="cln">${len.toFixed(1)} с${vd && len < vd - 0.3 ? ' · далі ' + (vd - len).toFixed(1) + ' с без звуку' : ''}</span></div>
    <div class="crow"><button class="pv2" data-cpv="1">${sndPlay === c.u && !au.paused ? '⏸ Стоп' : '▶ Прослухати з відео'}</button><button class="put2" data-put="${esc(c.id)}">Накласти цей відрізок</button></div></div>`;
}
function setCut(a, b, redraw) {
  const c = cut, vd = vDur() || c.d, min = 1;
  a = Math.max(0, Math.min(a, c.d - min)); b = Math.max(a + min, Math.min(b, c.d, a + vd));
  c.a = Math.round(a * 10) / 10; c.b = Math.round(b * 10) / 10;
  if (redraw) { drawSnd(); return; }
  const w = $('cwin'); if (w) { w.style.left = c.a / c.d * 100 + '%'; w.style.width = (c.b - c.a) / c.d * 100 + '%'; }
  if ($('ca') && document.activeElement !== $('ca')) $('ca').value = mmss(c.a); if ($('cb') && document.activeElement !== $('cb')) $('cb').value = mmss(c.b);
  const ln = $('cln'), len = c.b - c.a; if (ln) ln.textContent = len.toFixed(1) + ' с' + (vd && len < vd - 0.3 ? ' · далі ' + (vd - len).toFixed(1) + ' с без звуку' : '');
  if (sndPlay === c.u) { sndOff = c.a; sndLen = len; }
}
function bindCut() {
  const bar = $('cbar'); if (!bar || !cut) return;
  bar.onpointerdown = e => { e.preventDefault(); const r = bar.getBoundingClientRect(), x0 = e.clientX, a0 = cut.a, b0 = cut.b, h = e.target.dataset.h, inWin = e.target.closest('#cwin');
    if (!inWin) { const t = (e.clientX - r.left) / r.width * cut.d, len = b0 - a0; setCut(t - len / 2, t + len / 2); return; }
    const move = ev => { const dt = (ev.clientX - x0) / r.width * cut.d;
      if (h === 'l') setCut(Math.max(Math.min(a0 + dt, b0 - 1), b0 - (vDur() || cut.d)), b0); else if (h === 'r') setCut(a0, b0 + dt);
      else { const len = b0 - a0; let a = Math.max(0, Math.min(a0 + dt, cut.d - len)); setCut(a, a + len); } };
    const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); if (sndPlay === cut.u) previewWith(cut.u); };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); };
  const onT = e => { let a = parseT($('ca').value), b = parseT($('cb').value); if (isNaN(a) || isNaN(b)) { setCut(cut.a, cut.b, true); return; }
    const len = cut.b - cut.a, vd = vDur() || cut.d;
    if (e.target.id === 'cb' && (b <= a || b - a > vd)) a = Math.max(0, b - Math.min(len, vd));  // змінили кінець — підтягуємо початок
    if (e.target.id === 'ca' && (b <= a || b - a > vd)) b = a + Math.min(len, vd);
    setCut(a, b, true); };
  ['ca', 'cb'].forEach(id => { $(id).onchange = onT; $(id).onkeydown = e => { if (e.key === 'Enter') e.target.blur(); }; });
}
let durBusy = false;
async function fillDur() {  // у деяких файлах тривалості в тегах немає — читаємо її з самого файлу, по одному
  if (durBusy || !SND) return; durBusy = true;
  try { for (const x of SND.items) { if (x.d || x.dfail) continue; if (!$('sp')) break;
      const d = await new Promise(r => { const t = new Audio(); t.preload = 'metadata'; const k = setTimeout(() => r(0), 6000);
        t.onloadedmetadata = () => { clearTimeout(k); r(isFinite(t.duration) ? t.duration : 0); }; t.onerror = () => { clearTimeout(k); r(0); }; t.src = BASE + x.u; });
      if (d) { x.d = Math.round(d); const row = document.querySelector(`[data-dur="${CSS.escape(x.id)}"]`); if (row) row.textContent = fmt(x.d); } else x.dfail = true; } }
  finally { durBusy = false; }
}
async function drawSnd() {
  const p = $('sp'); if (!p) return;
  if (!SND) { p.innerHTML = '<div class="sh"><b>Додати звук</b><div class="note">Завантажую список…</div></div>'; const j = await api('sounds'); if (!j || !j.ok) return; SND = j; if (!$('sp')) return; }
  const f = sndQ.toLowerCase(), L = SND.items.filter(x => !f || (x.t + ' ' + x.a).toLowerCase().includes(f));
  const row = x => `<div class="srow${cut && cut.id === x.id && sndMode === 'custom' ? ' cut' : ''}"><div class="cv" ${x.c ? `style="background-image:url('${BASE + x.c}')"` : ''}>${x.c ? '' : '♫'}</div>
    <div class="nm"><b>${esc(x.t)}</b><span>${esc(x.a || (x.src === 'sounds' ? 'заготовлений звук' : ''))}</span></div><span class="du" data-dur="${esc(x.id)}">${x.d ? fmt(x.d) : ''}</span>
    <button class="pbtn${sndPlay === x.u ? ' on' : ''}" data-sp="${esc(x.u)}" title="Послухати">${sndPlay === x.u ? IC.pause : IC.play}</button>${sndMode === 'custom'
      ? `<button class="put" data-cut="${esc(x.id)}">${cut && cut.id === x.id ? 'Згорнути' : '✂ Відрізок'}</button>` : `<button class="put" data-put="${esc(x.id)}">Накласти</button>`}</div>${cut && cut.id === x.id && sndMode === 'custom' ? cutHtml() : ''}`;
  const S1 = L.filter(x => x.src === 'sounds'), S2 = L.filter(x => x.src === 'music');
  const keep = p.querySelector('.sl') ? p.querySelector('.sl').scrollTop : 0, hadF = document.activeElement && document.activeElement.id === 'sq';
  p.innerHTML = `<div class="sh"><b>🔊 Додати звук</b><div class="note">Фрагмент накладеться з плавною появою й затуханням; картинка не змінюється.${(S.probe[sel] || {}).sil ? '' : ' Старий звук замінюється, а оригінал відео піде в кошик.'}</div>
    <span class="seg"><button data-sm="chorus" class="${sndMode === 'chorus' ? 'on' : ''}">З приспіву</button><button data-sm="start" class="${sndMode === 'start' ? 'on' : ''}">З початку</button><button data-sm="custom" class="${sndMode === 'custom' ? 'on' : ''}" title="Самому обрати, з якого й по який момент пісні">✂ Свій відрізок</button></span>
    ${sndMode === 'custom' ? '<div class="note">Натисни «✂ Відрізок» біля пісні й потягни рамку: вона не довша за відео (' + fmt(vDur()) + ').</div>' : ''}
    <input class="q" id="sq" placeholder="Пошук звуку чи пісні" value="${esc(sndQ)}"></div>
    <div class="sl">${S1.length ? `<div class="sg">Заготовлені · папка ${esc(SND.sounds_dir)}</div>` + S1.map(row).join('') : `<div class="sg">Заготовлені</div><div class="empty" style="padding:4px 6px 8px">Поклади звуки в папку ${esc(SND.sounds_dir)} — вони з'являться тут першими.</div>`}
    ${S2.length ? '<div class="sg">Пісні · папка music</div>' + S2.map(row).join('') : ''}</div>`;
  p.querySelector('.sl').scrollTop = keep; if (hadF) { const e = $('sq'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); }
  $('sq').oninput = e => { sndQ = e.target.value; drawSnd(); };
  bindCut(); fillDur();
  p.onclick = async e => { const t = e.target;
    const sm = t.closest('[data-sm]'); if (sm) { sndMode = sm.dataset.sm; lset('sndmode', sndMode); drawSnd(); return; }
    const pl = t.closest('[data-sp]'); if (pl) { const u = pl.dataset.sp;
      if (sndPlay === u && !au.paused) { stopSnd(); return; } try { W.__mlf && W.__mlf.au && W.__mlf.au.pause(); } catch (x) {}
      previewWith(u); drawSnd(); return; }
    const cb = t.closest('[data-cut]'); if (cb) { if (cut && cut.id === cb.dataset.cut) { cut = null; stopSnd(); drawSnd(); return; } openCut(cb.dataset.cut); return; }
    if (t.closest('[data-cpv]')) { if (sndPlay === cut.u && !au.paused) stopSnd(); else previewWith(cut.u); drawSnd(); return; }
    const put = t.closest('[data-put]'); if (put) { stopSnd(); const rel = sel, i = vidx;
      document.querySelectorAll('video').forEach(v => { v.pause(); v.removeAttribute('src'); v.load(); });
      $('vstage').insertAdjacentHTML('beforeend', '<div class="busyov"><div class="spin"></div><span>Накладаю звук…</span></div>');
      const mine = sndMode === 'custom' && cut && cut.id === put.dataset.put;
      const j = await api('addsound', Object.assign({rel, snd: put.dataset.put, mode: mine ? 'chorus' : sndMode}, mine ? {start: cut.a, end: cut.b} : {}));
      if (j && j.videos) { S = j; const k = j.probe[rel]; if (k) k.sil = false; sndOpen = false; vlist = sorted(S.videos, 'video').filter(v => !onlySil || (S.probe[v.rel] || {}).sil || v.rel === rel);
        const ni = vlist.findIndex(x => x.rel === rel); openVideo(ni >= 0 ? ni : i); setTimeout(pollProbe, 1500); }
      else { const b = document.querySelector('.busyov'); if (b) b.remove(); openVideo(i); } } };
}
function closeVideo() { stopSnd(); const b = $('view'); if (!b) return; b.querySelectorAll('video').forEach(v => v.pause()); b.classList.remove('show'); b.innerHTML = ''; vidx = -1; draw(); }
/* ---------- меню «⋯» ---------- */
function closeMenu() { if (menu) { menu.remove(); menu = null; } }
function openMenu(btn, rel) {
  closeMenu(); const it = S.videos.find(x => x.rel === rel) || S.songs.find(x => x.rel === rel); if (!it) return;
  const isV = !!S.videos.find(x => x.rel === rel);
  menu = document.createElement('div'); menu.className = 'menu';
  menu.innerHTML = `<div class="hd">${esc(it.name)}</div>` +
    `<button class="it" data-a="open">${isV ? '▶  Переглянути' : '▶  Слухати'}</button>${isV ? `<button class="it" data-a="snd">🔊  ${(S.probe[rel] || {}).sil ? 'Додати звук' : 'Замінити звук'}…</button>` : ''}<button class="it" data-a="rev">📂  Показати в Провіднику</button>` +
    `<button class="it red" data-a="del">🗑  Видалити…</button>`;
  document.body.appendChild(menu);
  const r = btn.getBoundingClientRect(), h = menu.offsetHeight, w = menu.offsetWidth;
  menu.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.right - w)) + 'px';
  menu.style.top = (r.bottom + h + 6 > innerHeight ? Math.max(6, r.top - h - 4) : r.bottom + 4) + 'px';
  menu.onclick = async e => {
    e.stopPropagation(); const b = e.target.closest('button'); if (!b) return; const a = b.dataset.a;
    if (a === 'open') { closeMenu(); if (isV) openVideo(vlist.findIndex(x => x.rel === rel)); else playSong(rel); }
    else if (a === 'snd') { closeMenu(); openVideo(vlist.findIndex(x => x.rel === rel), true); }
    else if (a === 'rev') { closeMenu(); api('reveal', {rel}); }
    else if (a === 'del') {
      menu.querySelectorAll('.it').forEach(x => x.remove());
      menu.insertAdjacentHTML('beforeend', `<div class="warn">Видалити «${esc(it.name)}»? Файл піде в кошик програми — тиждень його можна відновити.${it.dup ? '<br><b>Цей файл уже стоїть у пості черги.</b>' : ''}</div><div class="yn"><button class="yes" data-a="yes">Видалити</button><button class="no" data-a="no">Ні</button></div>`);
    }
    else if (a === 'no') closeMenu();
    else if (a === 'yes') { closeMenu(); if (!isV && playing === it.u) { au.pause(); au.removeAttribute('src'); au.load(); playing = null; }
      const j = await api('trash', {rel}); if (j && j.videos) { S = Object.assign(S, j); sel = null; draw(); } }
  };
}
/* ---------- події ---------- */
function bind() {
  $('q').oninput = e => { q = e.target.value; draw(); };
  $('sortb').onclick = e => { e.stopPropagation(); $('sortdd').classList.toggle('open'); };
  document.querySelectorAll('[data-sort]').forEach(b => b.onclick = e => { e.stopPropagation(); const k = b.dataset.sort;
    if (b.tagName === 'TH' && sort === k) desc = !desc; else sort = k; lset('sort', sort); lset('desc', desc); draw(); });
  document.querySelectorAll('[data-desc]').forEach(b => b.onclick = e => { e.stopPropagation(); desc = !desc; lset('desc', desc); draw(); });
  document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { view = b.dataset.view; lset('view', view); draw(); });
  document.querySelectorAll('[data-open]').forEach(b => b.onclick = async () => { const r = await api('open', {which: b.dataset.open}); if (r && !r.ok) toast('Відкрий вручну: ' + r.msg); });
  $('refresh').onclick = async () => { const j = await api('refresh'); if (j && j.videos) { S = j; draw(); } };
  document.querySelectorAll('[data-grp]').forEach(g => g.onclick = e => { if (e.target.closest('[data-sil]')) { onlySil = !onlySil; draw(); return; } shut[g.dataset.grp] = !shut[g.dataset.grp]; lset('shut', shut); draw(); });
  if ($('sbsnd')) $('sbsnd').onclick = () => openVideo(vlist.findIndex(x => x.rel === sel), true);
  $('body').onclick = e => {
    const m = e.target.closest('[data-more]'); if (m) { e.stopPropagation(); openMenu(m, m.dataset.more); return; }
    const pb = e.target.closest('[data-play]'); if (pb) { playSong(pb.dataset.play); return; }
    const v = e.target.closest('[data-v]'); if (v) { if (e.target.closest('.thumb') || sel === v.dataset.v) openVideo(vlist.findIndex(x => x.rel === v.dataset.v)); else { sel = v.dataset.v; draw(); } return; }
    const s = e.target.closest('[data-s]'); if (s) { if (e.target.closest('.thumb')) playSong(s.dataset.s); else { sel = s.dataset.s; draw(); } return; }
  };
  $('body').ondblclick = e => { const s = e.target.closest('[data-s]'); if (s) playSong(s.dataset.s); };
}
document.addEventListener('click', e => { if (menu && !menu.contains(e.target)) closeMenu(); const dd = $('sortdd'); if (dd && !dd.contains(e.target)) dd.classList.remove('open'); });
document.addEventListener('keydown', e => {
  if (vidx >= 0) { if (e.key === 'Escape') closeVideo(); else if (e.key === 'ArrowRight') openVideo(vidx + 1); else if (e.key === 'ArrowLeft') openVideo(vidx - 1); return; }
  if (e.target.tagName === 'INPUT') return;
  if (e.key === 'Escape') closeMenu();
  if (e.code === 'Space' && sel && S.songs.find(x => x.rel === sel)) { e.preventDefault(); playSong(sel); }
  if (e.key === 'Enter' && sel && S.videos.find(x => x.rel === sel)) openVideo(vlist.findIndex(x => x.rel === sel));
});
function fit() {
  try { const fe = window.frameElement; if (!fe) return; const z = fe.getBoundingClientRect().height / Math.max(1, fe.offsetHeight) || 1;
    const h = Math.max(520, Math.min(1400, (W.innerHeight - 28) / z));
    W.document.documentElement.style.setProperty('--mlf-fit-h', Math.round(h) + 'px'); } catch (e) {}
}
W.addEventListener('resize', fit); setInterval(fit, 1500);
async function pollProbe() {  // кадри й тривалість відео з'являються поступово
  if (!S) return; const missing = S.videos.some(v => !S.probe[v.rel]);
  if (!missing) return; const j = await api('probe'); if (j && j.probe) { S.probe = j.probe; if (vidx < 0 && !menu) draw(); }
  setTimeout(pollProbe, 1500);
}
(async () => { const j = await api('state'); if (j && j.videos) { S = j; draw(); setTimeout(pollProbe, 1200); } })();
</script></body></html>"""
