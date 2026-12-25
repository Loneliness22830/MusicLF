"""Сторінка «Плеєр»: пісні черги, відкладених у Telegram, папки music чи архіву — у зручному плеєрі
як у Spotify: обкладинка, перемотування, без порядку, повтор усього / однієї пісні, гучність, пошук,
клавіші й медіакнопки клавіатури (через Media Session).
"""
import html
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from playerstudio import COVER_LIMIT, SOURCES, act_reveal, act_trash, tracks


def _register_actions():
    import audioserve

    audioserve.on_action("trash", act_trash)
    audioserve.on_action("reveal", act_reveal)


def _palette(S):
    import playerbar

    return playerbar.palette(S)


def render(S):
    import audioserve
    import lan
    import tagger

    ss = st.session_state
    if ss.get("pl_src") not in SOURCES:
        ss["pl_src"] = "queue"
    st.radio("Що слухати", list(SOURCES), format_func=SOURCES.get, key="pl_src", horizontal=True,
             label_visibility="collapsed")
    items = tracks(ss["pl_src"])
    if not items:
        st.info({"all": "Пісень поки немає ні в черзі, ні в папці music, ні серед опублікованих.", "queue": "У черзі й у Telegram поки немає пісень.", "music": "У папці music поки немає пісень.",
                 "done": "Опублікованих постів із піснями ще немає."}[ss["pl_src"]])
        return
    try:
        lan_on = lan.is_open(st.get_option("server.address")) and bool(S.get("lan_access"))
    except Exception:
        lan_on = False
    port = audioserve.ensure(lan=lan_on)
    _register_actions()
    data = []
    for i, r in enumerate(items):
        path = r["path"]
        cover = ""
        if i < COVER_LIMIT:
            try:
                th = tagger.thumb_file(path)
                cover = f"/f/{audioserve.register(th)}/c.jpg" if th else ""
            except Exception:
                cover = ""
        tok = audioserve.register(path)
        data.append({"u": f"/f/{tok}/a.mp3", "c": cover, "t": r["t"], "a": r["a"], "s": r["s"], "d": r["d"],
                     "e": r["e"], "k": r["k"], "n": r["n"], "id": tok, "fn": Path(path).name})
    import space_style
    components.html(space_style.skin(player_html(data, port, _palette(S), ss["pl_src"]), S), height=690, scrolling=False)
    st.caption("Пробіл — пауза, ← → — перемотати на 5 с, Shift + ← → — попередня / наступна пісня. "
               "Музика грає й на інших сторінках — керуй нею зі смужки зверху; працюють і медіакнопки клавіатури.")


def player_html(data, port, pal, source):
    import audioserve
    import playerbar

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    css_vars = "".join(f"--{k}: {html.escape(v)};" for k, v in pal.items())
    return (PLAYER.replace("__LOADER__", playerbar.loader_js(pal))
            .replace("__DATA__", payload).replace("__PORT__", str(int(port)))
            .replace("__VARS__", css_vars).replace("__SRC__", json.dumps(source))
            .replace("__KEY__", json.dumps(audioserve.KEY)))


PLAYER = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { __VARS__ }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text);
  font-family: 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; overflow: hidden; }
.app { display: grid; grid-template-columns: 330px 1fr; gap: 18px; height: 680px; padding: 2px; }
.now { background: var(--bg); border-radius: 16px; padding: 22px; display: flex; flex-direction: column; gap: 14px;
  box-shadow: 0 1px 3px rgba(0,0,0,.18); }
.art { width: 100%; aspect-ratio: 1; border-radius: 14px; background: linear-gradient(135deg, var(--accent), var(--fill));
  background-size: cover; background-position: center; box-shadow: 0 14px 34px -14px rgba(0,0,0,.6);
  display: flex; align-items: center; justify-content: center; font-size: 64px; color: rgba(255,255,255,.85);
  transition: transform .4s cubic-bezier(.16,1,.3,1); }
.art.playing { transform: scale(1.015); }
.ttl { font-size: 1.15rem; font-weight: 700; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.art-name { color: var(--muted); font-size: .92rem; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sub { color: var(--accent); font-size: .8rem; margin-top: 4px; }
.seek { display: flex; align-items: center; gap: 10px; font-size: .74rem; color: var(--muted); font-variant-numeric: tabular-nums; }
input[type=range] { -webkit-appearance: none; appearance: none; width: 100%; height: 4px; border-radius: 4px; cursor: pointer;
  background: linear-gradient(90deg, var(--accent) var(--p, 0%), var(--line) var(--p, 0%)); outline: none; }
input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 13px; height: 13px; border-radius: 50%;
  background: var(--text); box-shadow: 0 1px 3px rgba(0,0,0,.4); opacity: 0; transition: opacity .15s; }
input[type=range]:hover::-webkit-slider-thumb { opacity: 1; }
.ctrls { display: flex; align-items: center; justify-content: center; gap: 14px; }
button { background: none; border: 0; color: var(--text); cursor: pointer; display: flex; align-items: center; justify-content: center;
  border-radius: 50%; transition: transform .15s, color .15s, background .15s; font-family: inherit; }
button:hover { transform: scale(1.08); }
button.ic { width: 38px; height: 38px; color: var(--muted); }
button.ic:hover { color: var(--text); }
button.ic.on { color: var(--accent); position: relative; }
button.ic.on::after { content: ""; position: absolute; bottom: 3px; width: 4px; height: 4px; border-radius: 50%; background: var(--accent); }
button.big { width: 56px; height: 56px; background: var(--accent); color: var(--on); box-shadow: 0 6px 18px -6px var(--accent); }
svg { width: 22px; height: 22px; fill: currentColor; }
button.big svg { width: 26px; height: 26px; }
.badge1 { position: absolute; top: 3px; right: 3px; font-size: 9px; font-weight: 700; }
.vol { display: flex; align-items: center; gap: 8px; color: var(--muted); }
.vol input { width: 120px; }
.list { background: var(--bg); border-radius: 16px; display: flex; flex-direction: column; min-height: 0;
  box-shadow: 0 1px 3px rgba(0,0,0,.18); }
.lhead { display: flex; align-items: center; gap: 10px; padding: 14px 16px 10px; border-bottom: 1px solid var(--line); }
.lhead b { font-size: .95rem; }
.lhead span { color: var(--muted); font-size: .8rem; }
.search { margin-left: auto; background: var(--fill); border: 0; border-radius: 18px; padding: 7px 14px; color: var(--text);
  font-family: inherit; font-size: .85rem; width: 220px; outline: none; }
.rows { overflow-y: auto; padding: 6px; flex: 1; }
.rows::-webkit-scrollbar { width: 8px; } .rows::-webkit-scrollbar-thumb { background: var(--line); border-radius: 8px; }
.row { display: grid; grid-template-columns: 28px 40px 1fr auto 44px 30px; gap: 12px; align-items: center; padding: 6px 10px;
  border-radius: 10px; cursor: pointer; }
.row:hover { background: var(--fill); }
.row.cur { background: color-mix(in srgb, var(--accent) 16%, transparent); }
.num { color: var(--muted); font-size: .82rem; text-align: center; font-variant-numeric: tabular-nums; }
.row.cur .num { color: var(--accent); }
.th { width: 40px; height: 40px; border-radius: 6px; background: var(--fill) center / cover; display: flex; align-items: center;
  justify-content: center; color: var(--muted); font-size: 16px; }
.nm { min-width: 0; } .nm b { display: block; font-size: .9rem; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row.cur .nm b { color: var(--accent); }
.nm span { color: var(--muted); font-size: .78rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; }
.tag { color: var(--muted); font-size: .74rem; white-space: nowrap; }
.dur { color: var(--muted); font-size: .8rem; text-align: right; font-variant-numeric: tabular-nums; }
.eq { display: inline-flex; gap: 2px; align-items: flex-end; height: 14px; }
.eq i { width: 3px; background: var(--accent); border-radius: 1px; animation: eq 0.9s ease-in-out infinite; }
.eq i:nth-child(2) { animation-delay: -.3s; } .eq i:nth-child(3) { animation-delay: -.6s; }
.paused .eq i { animation-play-state: paused; }
@keyframes eq { 0%, 100% { height: 3px; } 50% { height: 14px; } }
.tools { display: flex; align-items: center; gap: 6px; padding: 8px 16px 10px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.chip { background: var(--fill); color: var(--muted); border-radius: 14px; padding: 5px 12px; font-size: .8rem; width: auto; height: auto; }
.chip:hover { transform: none; color: var(--text); }
.chip.on { background: var(--accent); color: var(--on); }
.dd { margin-left: auto; position: relative; }
.sort { background: var(--fill); color: var(--text); border-radius: 14px; padding: 5px 12px; font-size: .8rem; width: auto; height: auto;
  gap: 8px; }
.sort:hover { transform: none; } .sort i { font-style: normal; color: var(--muted); font-size: .7rem; }
.ddm { position: absolute; right: 0; top: calc(100% + 6px); z-index: 40; min-width: 190px; background: var(--bg); border: 1px solid var(--line);
  border-radius: 12px; padding: 6px; box-shadow: 0 18px 44px -10px rgba(0,0,0,.6); display: none; }
.dd.open .ddm { display: block; animation: pop .14s ease-out; }
.ddm button { display: flex; width: 100%; justify-content: space-between; padding: 8px 10px; border-radius: 8px; font-size: .84rem;
  color: var(--text); height: auto; text-align: left; }
.ddm button:hover { background: var(--fill); transform: none; }
.ddm button.on { color: var(--accent); } .ddm button.on::after { content: "✓"; }
.e8 { display: inline-block; font-size: .62rem; font-weight: 700; color: var(--accent); border: 1px solid var(--accent);
  border-radius: 4px; padding: 0 3px; margin-left: 6px; vertical-align: 1px; }
.more { width: 28px; height: 28px; color: var(--muted); opacity: 0; font-size: 18px; letter-spacing: 1px; }
.row:hover .more, .more.open { opacity: 1; }
.more:hover { background: var(--line); color: var(--text); transform: none; }
.menu { position: fixed; z-index: 50; min-width: 250px; background: var(--bg); border: 1px solid var(--line); border-radius: 12px;
  padding: 6px; box-shadow: 0 18px 44px -10px rgba(0,0,0,.6); animation: pop .14s ease-out; }
@keyframes pop { from { opacity: 0; transform: scale(.97); } to { opacity: 1; transform: none; } }
.menu .it { display: flex; align-items: center; gap: 10px; width: 100%; padding: 8px 10px; border-radius: 8px; font-size: .86rem;
  color: var(--text); justify-content: flex-start; height: auto; text-align: left; }
.menu .it:hover { background: var(--fill); transform: none; }
.menu .it.dis { color: var(--muted); cursor: default; } .menu .it.dis:hover { background: none; }
.menu .it.red { color: #e5484d; }
.menu .hd { padding: 6px 10px 8px; font-size: .78rem; color: var(--muted); border-bottom: 1px solid var(--line); margin-bottom: 4px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 290px; }
.menu .warn { padding: 4px 10px 8px; font-size: .78rem; color: var(--muted); max-width: 290px; line-height: 1.35; }
.menu .yn { display: flex; gap: 6px; padding: 0 6px 4px; }
.menu .yn button { flex: 1; border-radius: 8px; padding: 7px; font-size: .84rem; height: auto; }
.menu .yn .yes { background: #e5484d; color: #fff; } .menu .yn .no { background: var(--fill); }
.toast { position: fixed; left: 50%; bottom: 16px; transform: translateX(-50%); background: var(--text); color: var(--bg);
  padding: 9px 16px; border-radius: 10px; font-size: .84rem; z-index: 60; box-shadow: 0 10px 30px -8px rgba(0,0,0,.5);
  transition: opacity .25s; max-width: 80%; }
.empty { color: var(--muted); text-align: center; padding: 30px; font-size: .9rem; }
.err { color: #e5484d; font-size: .78rem; min-height: 1em; }
@media (max-width: 760px) { .app { grid-template-columns: 1fr; height: auto; } .list { height: 420px; } html, body { overflow: auto; } }
</style></head><body>
<div class="app" id="app">
  <div class="now">
    <div class="art" id="art">♫</div>
    <div><div class="ttl" id="ttl">—</div><div class="art-name" id="artist"></div><div class="sub" id="sub"></div></div>
    <div class="seek"><span id="cur">0:00</span><input type="range" id="pos" min="0" max="1000" value="0"><span id="tot">0:00</span></div>
    <div class="ctrls">
      <button class="ic" id="shuf" title="Без порядку (S)"><svg viewBox="0 0 24 24"><path d="M10.59 9.17 5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z"/></svg></button>
      <button class="ic" id="prev" title="Попередня (Shift+←)"><svg viewBox="0 0 24 24"><path d="M6 6h2v12H6zm3.5 6 8.5 6V6z"/></svg></button>
      <button class="big" id="play" title="Грати / пауза (пробіл)"><svg viewBox="0 0 24 24" id="playic"><path d="M8 5v14l11-7z"/></svg></button>
      <button class="ic" id="next" title="Наступна (Shift+→)"><svg viewBox="0 0 24 24"><path d="M6 18l8.5-6L6 6v12zM16 6v12h2V6h-2z"/></svg></button>
      <button class="ic" id="rep" title="Повтор: вимкнено / усі / одна (R)"><svg viewBox="0 0 24 24"><path d="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z"/></svg><span class="badge1" id="rep1"></span></button>
    </div>
    <div class="vol"><button class="ic" id="mute" title="Без звуку (M)"><svg viewBox="0 0 24 24" id="volic"><path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3A4.5 4.5 0 0 0 14 8v8a4.47 4.47 0 0 0 2.5-4z"/></svg></button>
      <input type="range" id="vol" min="0" max="100" value="80"></div>
    <div class="err" id="err"></div>
  </div>
  <div class="list">
    <div class="lhead"><b>Пісні</b><span id="count"></span><input class="search" id="q" placeholder="Пошук пісні чи виконавця"></div>
    <div class="tools">
      <button class="chip" data-f="all">Усі</button><button class="chip" data-f="no8d">Усі, крім 8D</button><button class="chip" data-f="only8d">Лише 8D</button>
      <div class="dd" id="sortdd"><button class="sort" id="sort" title="Сортування"><span id="sortl"></span><i>▾</i></button>
        <div class="ddm" id="sortm"></div></div>
    </div>
    <div class="rows" id="rows"></div>
  </div>
</div>
<script>__LOADER__</script>
<script>
const T = __DATA__, PORT = __PORT__, SRC = __SRC__;
const W = window.parent, $ = id => document.getElementById(id);
let M = null, BASE = '', filter = '', unsub = null, lastCur = null, V = [];
const KEY = __KEY__;
const LSP = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const lget = (k, d) => { try { const v = LSP && LSP.getItem('mlf_pl_' + k); return v === null || v === undefined ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LSP && LSP.setItem('mlf_pl_' + k, JSON.stringify(v)); } catch (e) {} };
let flt = lget('flt', 'all'), srt = lget('sort', 'list');
const SORTS = {list: 'Як у списку', title: 'Назва А–Я', artist: 'Виконавець А–Я', long: 'Довші спершу', short: 'Коротші спершу', rev: 'Навпаки'};
if (!SORTS[srt]) srt = 'list';
if (!['all', 'no8d', 'only8d'].includes(flt)) flt = 'all';
const SRCK = () => SRC + '|' + flt + '|' + srt;
const col = new Intl.Collator('uk', {sensitivity: 'base', numeric: true});
function view() {  // які пісні й у якому порядку (фільтр 8D + сортування) — так само їх і гратиме плеєр
  let v = T.map((_, i) => i);
  if (flt === 'no8d') v = v.filter(i => !T[i].e); else if (flt === 'only8d') v = v.filter(i => T[i].e);
  const by = {title: (a, b) => col.compare(T[a].t, T[b].t), artist: (a, b) => col.compare(T[a].a || '\uffff', T[b].a || '\uffff') || col.compare(T[a].t, T[b].t),
              long: (a, b) => (T[b].d || 0) - (T[a].d || 0), short: (a, b) => (T[a].d || 1e9) - (T[b].d || 1e9)}[srt];
  if (by) v.sort(by); else if (srt === 'rev') v.reverse();
  V = v;
}
function toast(msg) {
  let t = document.querySelector('.toast'); if (!t) { t = document.createElement('div'); t.className = 'toast'; document.body.appendChild(t); }
  t.textContent = msg; t.style.opacity = 1; clearTimeout(t._h); t._h = setTimeout(() => { t.style.opacity = 0; }, 3200);
}
const esc = s => String(s || '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const fmt = s => { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const curU = () => { const t = M && M.cur(); return t ? t.u : null; };
const paused = () => !M || M.au.paused;
function rows() {
  view();
  const box = $('rows'); const f = filter.toLowerCase(); let html = '', n = 0; const cu = curU();
  V.forEach((i, pos) => {
    const t = T[i];
    if (f && !(t.t + ' ' + t.a + ' ' + t.s).toLowerCase().includes(f)) return; n++;
    const cur = t.u === cu;
    const num = cur ? '<span class="eq"><i></i><i></i><i></i></span>' : (pos + 1);
    const th = t.c ? `<div class="th" style="background-image:url('${BASE + t.c}')"></div>` : '<div class="th">♫</div>';
    html += `<div class="row${cur ? ' cur' : ''}" data-i="${i}"><div class="num">${num}</div>${th}` +
            `<div class="nm"><b>${esc(t.t)}${t.e ? '<span class="e8">8D</span>' : ''}</b><span>${esc(t.a)}</span></div><div class="tag">${esc(t.s)}</div>` +
            `<div class="dur">${t.d ? fmt(t.d) : ''}</div><button class="more" data-m="${i}" title="Що зробити з піснею">⋯</button></div>`;
  });
  box.innerHTML = html || '<div class="empty">Нічого не знайдено</div>';
  $('count').textContent = (f || V.length !== T.length ? n + ' з ' : '') + T.length;
  document.querySelectorAll('.chip').forEach(c => c.classList.toggle('on', c.dataset.f === flt));
  $('sortl').textContent = SORTS[srt] || SORTS.list;
  $('sortm').innerHTML = Object.entries(SORTS).map(([k, l]) => `<button data-s="${k}" class="${k === srt ? 'on' : ''}">${l}</button>`).join('');
  box.classList.toggle('paused', paused());
}
function paintRange(el) { el.style.setProperty('--p', (100 * (el.value - el.min) / (el.max - el.min)) + '%'); }
function now() {
  const t = M && M.cur(), au = M && M.au;
  $('ttl').textContent = t ? t.t : '—'; $('artist').textContent = t ? t.a : '';
  $('sub').textContent = t ? (String(M.src).split('|')[0] === SRC ? t.s : t.s + ' · інший список') : 'Обери пісню праворуч або натисни ▶';
  const art = $('art');
  if (t && t.c) { art.style.backgroundImage = `url('${M.base + t.c}')`; art.textContent = ''; } else { art.style.backgroundImage = ''; art.textContent = '♫'; }
  $('playic').innerHTML = paused() ? '<path d="M8 5v14l11-7z"/>' : '<path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/>';
  art.classList.toggle('playing', !paused());
  $('shuf').classList.toggle('on', !!(M && M.shuffle));
  $('rep').classList.toggle('on', !!(M && M.repeat > 0)); $('rep1').textContent = M && M.repeat === 2 ? '1' : '';
  $('volic').innerHTML = (au && (au.muted || au.volume === 0)) ? '<path d="M16.5 12A4.5 4.5 0 0 0 14 8v2.18l2.45 2.45c.03-.2.05-.41.05-.63zM19 12c0 .94-.2 1.82-.54 2.64l1.51 1.51A8.8 8.8 0 0 0 21 12c0-4.28-2.99-7.86-7-8.77v2.06c2.89.86 5 3.54 5 6.71zM4.27 3 3 4.27 7.73 9H3v6h4l5 5v-6.73l4.25 4.25c-.67.52-1.42.93-2.25 1.18v2.06a8.99 8.99 0 0 0 3.69-1.81L19.73 21 21 19.73l-9-9L4.27 3zM12 4 9.91 6.09 12 8.18V4z"/>' : '<path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3A4.5 4.5 0 0 0 14 8v8a4.47 4.47 0 0 0 2.5-4z"/>';
  if (au) { $('vol').value = Math.round(au.volume * 100); paintRange($('vol')); }
  $('err').textContent = (M && M.err) || '';
  time();
}
function time() {
  const au = M && M.au; const t = M && M.cur();
  $('cur').textContent = fmt(au && t ? au.currentTime : 0);
  $('tot').textContent = fmt(au && t && au.duration ? au.duration : (t && t.d) || 0);
  $('pos').value = au && t && au.duration ? 1000 * au.currentTime / au.duration : 0; paintRange($('pos'));
}
function onState(type) {
  if (type === 'time') { time(); return; }
  const cu = curU(); now();
  if (cu !== lastCur) { lastCur = cu; rows(); const r = document.querySelector('.row.cur'); if (r) r.scrollIntoView({block: 'nearest', behavior: 'smooth'}); }
  else $('rows').classList.toggle('paused', paused());
}
const playFrom = i => { view(); const L = V.map(k => T[k]); M.playList(L, i < 0 ? -1 : V.indexOf(i), SRCK(), BASE); };
$('play').onclick = () => { if (!M) return; if (M.cur()) M.toggle(); else playFrom(-1); };
document.querySelectorAll('.chip').forEach(c => c.onclick = () => { flt = c.dataset.f; lset('flt', flt); rows(); });
$('sort').onclick = e => { e.stopPropagation(); closeMenu(); $('sortdd').classList.toggle('open'); };
$('sortm').onclick = e => { const b = e.target.closest('button[data-s]'); if (!b) return; e.stopPropagation();
  srt = b.dataset.s; lset('sort', srt); $('sortdd').classList.remove('open'); rows(); };
document.addEventListener('click', e => { if (!e.target.closest('#sortdd')) $('sortdd').classList.remove('open'); });
/* ---------- меню «⋯» ---------- */
let menu = null;
function closeMenu() { if (menu) { menu.remove(); menu = null; document.querySelectorAll('.more.open').forEach(b => b.classList.remove('open')); } }
async function act(name, t) {
  try {
    const r = await fetch(BASE + '/a/' + KEY + '/' + name + '/' + t.id, {method: 'POST'});
    return await r.json();
  } catch (e) { return {ok: false, msg: 'сервер плеєра не відповідає'}; }
}
function copyText(text) {
  try { navigator.clipboard.writeText(text).then(() => toast('Скопійовано: ' + text), () => fallback()); } catch (e) { fallback(); }
  function fallback() { const a = document.createElement('textarea'); a.value = text; document.body.appendChild(a); a.select();
    try { document.execCommand('copy'); toast('Скопійовано: ' + text); } catch (e) { toast(text); } a.remove(); }
}
function dropTrack(i) {  // пісню видалено — прибрати зі списку сторінки
  const u = T[i].u; T.splice(i, 1); lastCur = null; rows(); return u;
}
function openMenu(btn, i) {
  closeMenu(); const t = T[i]; btn.classList.add('open');
  const isCur = t.u === curU(); const tg = t.k === 'tg';
  const from = {queue: 'черга програми', tg: 'відкладено в Telegram', music: 'папка music', done: 'опубліковане'}[t.k] || '';
  menu = document.createElement('div'); menu.className = 'menu';
  const items = [
    ['play', isCur && !paused() ? '⏸  Пауза' : '▶  Грати', ''],
    ['next', '⏭  Грати наступною', ''],
    ['copy', '📋  Скопіювати назву', ''],
    ['reveal', '📂  Показати у Провіднику', ''],
    ['del', tg ? '🗑  Видалити — не можна (уже в Telegram)' : '🗑  Видалити з папки…', tg ? 'dis' : 'red'],
  ];
  menu.innerHTML = `<div class="hd">${esc(t.fn)} · ${esc(from)}</div>` +
    items.map(([a, l, c]) => `<button class="it ${c}" data-a="${a}">${l}</button>`).join('');
  document.body.appendChild(menu);
  const r = btn.getBoundingClientRect(), h = menu.offsetHeight, w = menu.offsetWidth;
  menu.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.right - w)) + 'px';
  menu.style.top = (r.bottom + h + 6 > innerHeight ? Math.max(6, r.top - h - 4) : r.bottom + 4) + 'px';
  menu.onclick = async e => {
    e.stopPropagation();
    const b = e.target.closest('button'); if (!b) return; const a = b.dataset.a;
    if (a === 'play') { closeMenu(); if (isCur) M.toggle(); else playFrom(i); }
    else if (a === 'next') { closeMenu(); if (!M.cur()) playFrom(i); else { M.playNext(t); toast('Заграє після поточної: ' + t.t); } }
    else if (a === 'copy') { closeMenu(); copyText((t.a ? t.a + ' — ' : '') + t.t); }
    else if (a === 'reveal') { closeMenu(); const r = await act('reveal', t); toast(r.ok ? 'Відкрито в Провіднику' : 'Не вдалося: ' + r.msg); }
    else if (a === 'del' && !tg) {
      const lone = t.k === 'queue' && t.n <= 1;
      menu.querySelectorAll('.it').forEach(x => x.remove());
      menu.insertAdjacentHTML('beforeend', `<div class="warn">Видалити «${esc(t.t)}»? Файл піде в Кошик програми — тиждень його можна відновити.` +
        (lone ? '<br><b>У цьому пості це єдина пісня — пост залишиться без музики.</b>' : '') + `</div>` +
        '<div class="yn"><button class="yes" data-a="yes">Видалити</button><button class="no" data-a="no">Ні</button></div>');
    }
    else if (a === 'no') closeMenu();
    else if (a === 'yes') {
      closeMenu();
      const wasCur = t.u === curU(); M.remove(t.u);
      if (wasCur) await new Promise(res => setTimeout(res, 400));  // відпустити файл, поки він грав
      const r = await act('trash', t);
      if (r.ok) { dropTrack(T.indexOf(t)); toast('Видалено: ' + t.t + ' (є в Кошику)'); } else toast('Не видалено: ' + r.msg);
    }
  };
}
document.addEventListener('click', e => { if (menu && !menu.contains(e.target)) closeMenu(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeMenu(); });
$('rows').addEventListener('scroll', closeMenu);
$('next').onclick = () => M && (M.cur() ? M.next() : playFrom(-1));
$('prev').onclick = () => M && M.cur() && M.prev();
$('shuf').onclick = () => M && M.toggleShuffle();
$('rep').onclick = () => M && M.cycleRepeat();
$('mute').onclick = () => M && M.mute();
$('vol').oninput = e => { M && M.setVol(e.target.value / 100); paintRange(e.target); };
$('pos').oninput = e => M && M.seekFrac(e.target.value / 1000);
$('q').oninput = e => { filter = e.target.value; rows(); };
$('rows').onclick = e => {
  const mb = e.target.closest('.more'); if (mb) { e.stopPropagation(); if (mb.classList.contains('open')) closeMenu(); else openMenu(mb, +mb.dataset.m); return; }
  const r = e.target.closest('.row'); if (!r || !M) return; const i = +r.dataset.i;
  if (T[i].u === curU()) M.toggle(); else playFrom(i); };
document.addEventListener('keydown', e => {
  if (!M || (e.target.tagName === 'INPUT' && e.target.type === 'text')) return;
  const au = M.au;
  if (e.code === 'Space') { e.preventDefault(); $('play').click(); }
  else if (e.code === 'ArrowRight') { e.shiftKey ? $('next').click() : M.seek(au.currentTime + 5); }
  else if (e.code === 'ArrowLeft') { e.shiftKey ? $('prev').click() : M.seek(au.currentTime - 5); }
  else if (e.code === 'KeyS') M.toggleShuffle(); else if (e.code === 'KeyR') M.cycleRepeat(); else if (e.code === 'KeyM') M.mute();
});
function boot() {
  M = W.__mlf;
  if (!M) { setTimeout(boot, 60); return; }
  BASE = M.baseFor(PORT);
  unsub = M.sub(onState);
  window.addEventListener('pagehide', () => unsub && unsub());
  if (!M.cur()) {  // повертаємось до пісні, на якій зупинились (без автозапуску)
    let last = null; try { last = JSON.parse(W.localStorage.getItem('mlf_pl_last')); } catch (e) {}
    if (last && String(last.src).split('|')[0] === SRC) { view(); const i = T.findIndex(t => t.t + '|' + t.a + '|' + t.s === last.k); if (i >= 0 && V.indexOf(i) >= 0) M.cue(V.map(k => T[k]), V.indexOf(i), SRCK(), BASE); }
  }
  lastCur = curU(); rows(); now();
}
boot();
</script></body></html>"""