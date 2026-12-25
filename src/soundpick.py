"""«Обрати звук» для відео без звуку: список пісень у стилі плеєра (обкладинка, назва, тривалість,
послухати), з папки sounds (туди пісні кладуться заздалегідь, з неї нічого не забирається)
або з папки music. Вибір повертається в Python через локальний сервер плеєра (audioserve)
і приховану кнопку на сторінці.
"""
import html
import json
from pathlib import Path

import streamlit.components.v1 as components

APPLY_KEY = "snd_apply"  # прихована кнопка: її «натискає» вікно вибору
MODES = {"chorus": "З приспіву", "start": "З початку"}


def _items(rows, with_covers=80):
    import audioserve
    import tagger

    out = []
    for i, r in enumerate(rows):
        cover = ""
        if i < with_covers and str(r["path"]).lower().endswith(".mp3"):
            try:
                th = tagger.thumb_file(r["path"])
                cover = f"/f/{audioserve.register(th)}/c.jpg" if th else ""
            except Exception:
                cover = ""
        tok = audioserve.register(r["path"])
        out.append({"u": f"/f/{tok}/a{Path(r['path']).suffix.lower()}", "c": cover, "t": r.get("title") or Path(r["path"]).stem,
                    "a": r.get("artist") or "", "d": int(r.get("dur") or 0), "id": tok, "p": str(Path(r["path"]).resolve())})
    return out


def sources(lib=None):
    """-> {"sounds": [...], "music": [...]} для вікна вибору."""
    import library

    lib = lib or library.scan()
    snd = library.sound_files()
    mus = [{"path": s["path"], "title": s.get("title"), "artist": s.get("artist"), "dur": s.get("dur")}
           for s in lib["songs"] if not s.get("is8d")][:600]
    return {"sounds": _items(snd), "music": _items(mus)}


def render(ctx, video_name, video_dur, chosen=None, mode="chorus", pal=None, lan=False):
    """Малює вікно вибору (iframe) і приховану кнопку-«міст». ctx — ключ (шлях відео в папці)."""
    import audioserve
    import library
    import playerbar

    port = audioserve.ensure(lan=lan)
    data = sources()
    pal = pal or {}
    body = (PICKER.replace("__LOADER__", playerbar.loader_js(pal) if pal else "")
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__PORT__", str(int(port))).replace("__KEY__", json.dumps(audioserve.KEY))
            .replace("__CTX__", json.dumps(ctx, ensure_ascii=False)).replace("__APPLY__", json.dumps(APPLY_KEY))
            .replace("__VNAME__", json.dumps(video_name, ensure_ascii=False))
            .replace("__VDUR__", json.dumps(float(video_dur or 0)))
            .replace("__CHOSEN__", json.dumps(str(Path(chosen).resolve()) if chosen else "", ensure_ascii=False))
            .replace("__MODE__", json.dumps(mode if mode in MODES else "chorus"))
            .replace("__SDIR__", json.dumps(str(library.sounds_dir()), ensure_ascii=False))
            .replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items())))
    import space_style
    components.html(space_style.skin(body, {"ui_style": __import__("appsettings").load().get("ui_style", "space")}), height=520, scrolling=False)
    return data


PICKER = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { --bg: #182533; --fill: #202b36; --text: #f5f5f5; --muted: #7f91a4; --line: rgba(255,255,255,.08); --accent: #5288c1; --on: #fff; __VARS__ }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text); overflow: hidden;
  font-family: 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; }
.box { height: 510px; background: var(--bg); border-radius: 14px; display: flex; flex-direction: column; border: 1px solid var(--line); }
.head { padding: 12px 14px 10px; border-bottom: 1px solid var(--line); display: flex; flex-direction: column; gap: 9px; }
.vline { display: flex; align-items: center; gap: 8px; font-size: .85rem; color: var(--muted); white-space: nowrap; overflow: hidden; }
.vline b { color: var(--text); font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
.bar { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
button { font-family: inherit; border: 0; cursor: pointer; background: none; color: var(--text); }
.chip { background: var(--fill); color: var(--muted); border-radius: 14px; padding: 5px 12px; font-size: .78rem; }
.chip:hover { color: var(--text); } .chip.on { background: var(--accent); color: var(--on); }
.sep { width: 1px; height: 18px; background: var(--line); margin: 0 4px; }
.q { margin-left: auto; background: var(--fill); border: 0; border-radius: 16px; padding: 6px 12px; color: var(--text);
  font-family: inherit; font-size: .8rem; width: 190px; outline: none; }
.rows { flex: 1; overflow-y: auto; padding: 6px; }
.rows::-webkit-scrollbar { width: 8px; } .rows::-webkit-scrollbar-thumb { background: var(--line); border-radius: 8px; }
.row { display: grid; grid-template-columns: 34px 40px 1fr 44px auto; gap: 10px; align-items: center; padding: 5px 8px; border-radius: 10px; }
.row:hover { background: var(--fill); }
.row.sel { background: color-mix(in srgb, var(--accent) 16%, transparent); }
.pl { width: 32px; height: 32px; border-radius: 50%; color: var(--muted); display: flex; align-items: center; justify-content: center; }
.pl:hover { color: var(--text); background: var(--line); }
.pl.on { color: var(--accent); }
svg { width: 18px; height: 18px; fill: currentColor; }
.th { width: 40px; height: 40px; border-radius: 6px; background: var(--fill) center / cover; display: flex; align-items: center;
  justify-content: center; color: var(--muted); font-size: 15px; }
.nm { min-width: 0; } .nm b { display: block; font-size: .88rem; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row.sel .nm b { color: var(--accent); }
.nm span { color: var(--muted); font-size: .76rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; }
.dur { color: var(--muted); font-size: .78rem; text-align: right; font-variant-numeric: tabular-nums; }
.pick { background: var(--fill); color: var(--text); border-radius: 14px; padding: 6px 14px; font-size: .8rem; font-weight: 600; }
.pick:hover { background: var(--accent); color: var(--on); }
.row.sel .pick { background: var(--accent); color: var(--on); }
.prog { height: 2px; background: var(--line); margin: 0 14px; border-radius: 2px; overflow: hidden; }
.prog i { display: block; height: 100%; width: 0; background: var(--accent); }
.empty { color: var(--muted); text-align: center; padding: 40px 30px; font-size: .86rem; line-height: 1.5; }
.empty code { background: var(--fill); padding: 2px 6px; border-radius: 6px; color: var(--text); font-size: .8rem; }
.msg { color: #e5484d; font-size: .78rem; padding: 0 14px 6px; min-height: 0; }
</style></head><body>
<div class="box">
  <div class="head">
    <div class="vline">🔇 <b id="vname"></b><span id="vdur"></span></div>
    <div class="bar">
      <button class="chip" data-src="sounds">Папка sounds</button><button class="chip" data-src="music">Папка music</button>
      <span class="sep"></span>
      <button class="chip" data-mode="chorus">З приспіву</button><button class="chip" data-mode="start">З початку</button>
      <input class="q" id="q" placeholder="Пошук пісні">
    </div>
  </div>
  <div class="prog"><i id="pg"></i></div>
  <div class="msg" id="msg"></div>
  <div class="rows" id="rows"></div>
</div>
<audio id="au" preload="none"></audio>
<script>__LOADER__</script>
<script>
const D = __DATA__, PORT = __PORT__, KEY = __KEY__, CTX = __CTX__, APPLY = __APPLY__, VNAME = __VNAME__, VDUR = __VDUR__,
      CHOSEN = __CHOSEN__, SDIR = __SDIR__;
let MODE = __MODE__;
const W = window.parent, $ = id => document.getElementById(id), au = $('au');
const HOST = (() => { try { return W.location.hostname || '127.0.0.1'; } catch (e) { return '127.0.0.1'; } })();
const BASE = 'http://' + (HOST.includes(':') ? '[' + HOST + ']' : HOST) + ':' + PORT;
const esc = s => String(s || '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const fmt = s => { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
let src = (() => { try { return W.localStorage.getItem('mlf_snd_src') || ''; } catch (e) { return ''; } })();
if (!D[src] || (!D[src].length && D[src === 'sounds' ? 'music' : 'sounds'].length)) src = D.sounds.length ? 'sounds' : 'music';
if (CHOSEN) { for (const k of ['sounds', 'music']) if (D[k].some(t => t.p === CHOSEN)) src = k; }
let filter = '', playing = null;
$('vname').textContent = VNAME; $('vdur').textContent = VDUR ? ' · ' + fmt(VDUR) + ' · у відео немає звуку' : ' · у відео немає звуку';
const PLAY = '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>', PAUSE = '<svg viewBox="0 0 24 24"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>';
function startAt(t) {  // так само, як videosound.start_at
  if (MODE === 'start' || !t.d) return 0;
  return Math.max(0, Math.min(t.d * 0.33, t.d - VDUR - 1));
}
function draw() {
  document.querySelectorAll('[data-src]').forEach(b => { b.classList.toggle('on', b.dataset.src === src); b.textContent = (b.dataset.src === 'sounds' ? 'Папка sounds' : 'Папка music') + ' · ' + D[b.dataset.src].length; });
  document.querySelectorAll('[data-mode]').forEach(b => b.classList.toggle('on', b.dataset.mode === MODE));
  const f = filter.toLowerCase(), L = D[src];
  if (!L.length) {
    $('rows').innerHTML = src === 'sounds'
      ? `<div class="empty">У папці sounds поки порожньо.<br>Поклади туди пісні, які хочеш накладати на відео:<br><code>${esc(SDIR)}</code><br>З неї нічого не забирається — одну пісню можна брати для багатьох відео.</div>`
      : '<div class="empty">У папці music немає пісень.</div>';
    return;
  }
  let h = '';
  L.forEach((t, i) => {
    if (f && !(t.t + ' ' + t.a).toLowerCase().includes(f)) return;
    const sel = t.p === CHOSEN, on = playing === t.u && !au.paused;
    h += `<div class="row${sel ? ' sel' : ''}"><button class="pl${on ? ' on' : ''}" data-p="${i}" title="Послухати (з того місця, що й піде на відео)">${on ? PAUSE : PLAY}</button>` +
         (t.c ? `<div class="th" style="background-image:url('${BASE + t.c}')"></div>` : '<div class="th">♫</div>') +
         `<div class="nm"><b>${esc(t.t)}</b><span>${esc(t.a)}</span></div><div class="dur">${t.d ? fmt(t.d) : ''}</div>` +
         `<button class="pick" data-k="${i}">${sel ? '✓ Обрано' : 'Обрати'}</button></div>`;
  });
  $('rows').innerHTML = h || '<div class="empty">Нічого не знайдено</div>';
}
document.querySelectorAll('[data-src]').forEach(b => b.onclick = () => { src = b.dataset.src; try { W.localStorage.setItem('mlf_snd_src', src); } catch (e) {} draw(); });
document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { MODE = b.dataset.mode; draw(); });
$('q').oninput = e => { filter = e.target.value; draw(); };
$('rows').onclick = async e => {
  const p = e.target.closest('[data-p]'), k = e.target.closest('[data-k]');
  if (p) {
    const t = D[src][+p.dataset.p];
    if (playing === t.u && !au.paused) { au.pause(); draw(); return; }
    try { W.__mlf && W.__mlf.au && W.__mlf.au.pause(); } catch (err) {}
    playing = t.u; au.src = BASE + t.u;
    au.onloadedmetadata = () => { if (!t.d && isFinite(au.duration)) t.d = Math.round(au.duration); au.currentTime = startAt(t); au.play().catch(() => {}); };
    au.load(); draw();
  } else if (k) {
    const t = D[src][+k.dataset.k];
    k.textContent = '…';
    try {
      const r = await fetch(BASE + '/a/' + KEY + '/pick/' + t.id + '?c=' + encodeURIComponent(CTX) + '&m=' + MODE, {method: 'POST'});
      const j = await r.json();
      if (!j.ok) throw new Error(j.msg);
      au.pause();
      const btn = W.document.querySelector('.st-key-' + APPLY + ' button');
      if (btn) btn.click(); else $('msg').textContent = 'Обрано — онови сторінку.';
    } catch (err) { $('msg').textContent = 'Не вдалося обрати: ' + err.message; draw(); }
  }
};
au.ontimeupdate = () => { const t = D[src].find(x => x.u === playing); const s0 = t ? startAt(t) : 0;
  $('pg').style.width = VDUR ? Math.min(100, 100 * (au.currentTime - s0) / VDUR) + '%' : '0';
  if (VDUR && au.currentTime - s0 >= VDUR) { au.pause(); draw(); } };
au.onpause = au.onplay = () => draw();
draw();
</script></body></html>"""
