"""Вікно «Черга» (HTML/JS). Логіка — queuestudio.py."""

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { --bg: #182533; --fill: #202b36; --text: #f5f5f5; --muted: #7f91a4; --line: rgba(255,255,255,.08); --accent: #5288c1; --on: #fff;
  __VARS__ --warn: #e5a03a; --bad: #e5484d; --good: #3fb67b; --tg: #2aabee; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text); overflow: hidden; -webkit-font-smoothing: antialiased;
  font: 13.5px/1.35 'Segoe UI Variable Text', 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; user-select: none; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; }
input, textarea { font: inherit; color: var(--text); }
svg { width: 16px; height: 16px; fill: currentColor; flex: none; }
.app { height: calc(100vh - 6px); min-height: 540px; display: grid; grid-template-rows: auto 1fr; background: var(--bg); border-radius: 14px;
  border: 1px solid var(--line); overflow: hidden; position: relative; }
.top { display: flex; align-items: center; gap: 8px 14px; padding: 10px 14px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.stat { display: flex; align-items: baseline; gap: 5px; color: var(--muted); font-size: 12.5px; white-space: nowrap; }
.stat b { color: var(--text); font-size: 15px; font-weight: 600; font-variant-numeric: tabular-nums; }
.stat.warn b { color: var(--warn); } .stat.bad b { color: var(--bad); } .stat.tg b { color: var(--tg); }
.grow { flex: 1; }
.tb { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 11px; border-radius: 8px; color: var(--muted); white-space: nowrap; }
.tb:hover { background: var(--fill); color: var(--text); }
.tb.solid { background: var(--fill); color: var(--text); } .tb.solid:hover { background: color-mix(in srgb, var(--text) 10%, var(--fill)); }
.tb.acc { background: var(--accent); color: var(--on); font-weight: 600; } .tb.acc:hover { filter: brightness(1.08); }
.tb.red { color: var(--bad); } .tb.red:hover { background: color-mix(in srgb, var(--bad) 14%, transparent); }
.tb.redfill { background: var(--bad); color: #fff; font-weight: 600; }
.tb[disabled] { opacity: .4; cursor: default; }
.seg { display: inline-flex; background: var(--fill); border-radius: 8px; padding: 2px; }
.seg button { height: 26px; padding: 0 11px; border-radius: 6px; color: var(--muted); font-size: 12.5px; white-space: nowrap; }
.seg button.on { background: var(--bg); color: var(--text); box-shadow: 0 1px 2px rgba(0,0,0,.25); font-weight: 600; }
.q { background: var(--fill); border: 0; border-radius: 8px; height: 30px; padding: 0 11px; outline: none; width: 200px; }
.q:focus, .field:focus, textarea:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.main { display: grid; grid-template-columns: minmax(330px, 36%) 1fr; min-height: 0; }
.list { border-right: 1px solid var(--line); overflow-y: auto; padding: 4px 6px 10px; min-height: 0; }
.list::-webkit-scrollbar, .detail::-webkit-scrollbar { width: 8px; } .list::-webkit-scrollbar-thumb, .detail::-webkit-scrollbar-thumb { background: var(--line); border-radius: 8px; }
.day { display: flex; align-items: center; gap: 8px; padding: 12px 8px 6px; color: var(--muted); font-size: 11.5px; font-weight: 600;
  text-transform: uppercase; letter-spacing: .05em; position: sticky; top: -4px; background: var(--bg); z-index: 2; }
.day::after { content: ""; flex: 1; height: 1px; background: var(--line); }
.day.today { color: var(--accent); }
.row { display: grid; grid-template-columns: 54px 1fr auto; gap: 10px; align-items: center; padding: 7px 8px; border-radius: 10px; cursor: pointer; position: relative; }
.row:hover { background: color-mix(in srgb, var(--fill) 70%, transparent); }
.row.sel { background: var(--fill); } .row.sel::before { content: ""; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 3px; background: var(--accent); }
.th { width: 54px; height: 54px; border-radius: 8px; background: var(--fill) center / cover; display: flex; align-items: center; justify-content: center;
  color: var(--muted); font-size: 18px; position: relative; }
.txt { min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.txt b { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.txt span { color: var(--muted); font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.when { text-align: right; font-variant-numeric: tabular-nums; font-size: 12.5px; color: var(--accent); white-space: nowrap; }
.when.late { color: var(--bad); } .when.none { color: var(--muted); }
.badges { display: flex; gap: 4px; justify-content: flex-end; margin-top: 3px; }
.bd { font-size: 10.5px; font-weight: 700; border-radius: 6px; padding: 1px 6px; }
.bd.tg { background: color-mix(in srgb, var(--tg) 20%, transparent); color: var(--tg); }
.bd.err { background: color-mix(in srgb, var(--bad) 20%, transparent); color: var(--bad); }
.bd.test { background: color-mix(in srgb, var(--warn) 20%, transparent); color: var(--warn); }
.bd.mute { background: var(--fill); color: var(--muted); }
.detail { overflow-y: auto; padding: 14px 18px 18px; min-height: 0; }
.dhead { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
.dhead h2 { font-size: 17px; font-weight: 650; margin-right: 4px; }
.acts { display: flex; gap: 6px; flex-wrap: wrap; margin-left: auto; }
.media { display: grid; grid-template-columns: auto 1fr; gap: 16px; align-items: start; }
.vbox { width: clamp(230px, 22vw, 300px); aspect-ratio: 9 / 16; max-height: 460px; background: #000; border-radius: 12px; overflow: hidden; position: relative; }
.vbox.wide { width: clamp(340px, 34vw, 540px); aspect-ratio: 16 / 9; }
.vbox video { width: 100%; height: 100%; object-fit: contain; display: block; background: #000; }
.ph { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 8px; color: #cfd6de;
  font-size: 12.5px; background: #000 center / cover; text-align: center; padding: 12px; }
.ph button { background: rgba(0,0,0,.55); color: #fff; border-radius: 50%; width: 56px; height: 56px; display: flex; align-items: center; justify-content: center; }
.ph button svg { width: 26px; height: 26px; }
.spin { width: 24px; height: 24px; border-radius: 50%; border: 2.5px solid rgba(255,255,255,.25); border-top-color: #fff; animation: sp .8s linear infinite; }
@keyframes sp { to { transform: rotate(360deg); } }
.side { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.sec { background: color-mix(in srgb, var(--fill) 60%, transparent); border-radius: 12px; padding: 10px 12px; }
.sec.bad { background: color-mix(in srgb, var(--bad) 12%, transparent); }
.sec.tg { background: color-mix(in srgb, var(--tg) 10%, transparent); }
.stt { display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: 11.5px; text-transform: uppercase; letter-spacing: .05em; margin-bottom: 7px; font-weight: 600; }
.stt .grow { flex: 1; }
.lnk { text-transform: none; letter-spacing: 0; font-weight: 500; color: var(--accent); font-size: 12.5px; padding: 2px 6px; border-radius: 6px; }
.lnk:hover { background: var(--line); }
.song { display: grid; grid-template-columns: 40px 1fr auto 32px; gap: 10px; align-items: center; padding: 3px 0; }
.cv { width: 40px; height: 40px; border-radius: 7px; background: var(--fill) center / cover; display: flex; align-items: center; justify-content: center; color: var(--muted); }
.nm { min-width: 0; } .nm b { display: block; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nm span { display: block; color: var(--muted); font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dur { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
.pbtn { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: var(--fill); }
.pbtn:hover, .pbtn.on { background: var(--accent); color: var(--on); }
.e8 { font-size: 10px; font-weight: 700; color: var(--accent); border: 1px solid var(--accent); border-radius: 4px; padding: 0 3px; margin-left: 6px; }
textarea { width: 100%; min-height: 96px; max-height: 260px; resize: vertical; background: var(--bg); border: 0; border-radius: 9px; padding: 9px 11px;
  outline: none; line-height: 1.45; user-select: text; }
.capro { white-space: pre-wrap; line-height: 1.45; font-size: 13px; color: var(--text); user-select: text; }
.row2 { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 8px; }
.field { background: var(--bg); border: 0; border-radius: 8px; height: 32px; padding: 0 9px; outline: none; color-scheme: dark; }
.light .field { color-scheme: light; }
.note { font-size: 12px; color: var(--muted); line-height: 1.45; }
.ask { display: inline-flex; gap: 6px; align-items: center; background: color-mix(in srgb, var(--bad) 12%, transparent); border-radius: 9px; padding: 3px 3px 3px 10px; font-size: 12.5px; }
.void { height: 100%; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 10px; color: var(--muted); text-align: center; padding: 30px; }
.void b { color: var(--text); font-size: 16px; }
.job { position: absolute; inset: 0; background: color-mix(in srgb, var(--bg) 80%, transparent); backdrop-filter: blur(3px); z-index: 40; display: flex; align-items: center; justify-content: center; }
.jbox { width: 420px; background: var(--bg); border: 1px solid var(--line); border-radius: 14px; padding: 20px 22px; box-shadow: 0 24px 60px -16px rgba(0,0,0,.6); }
.jbox h3 { font-size: 15px; margin-bottom: 6px; } .jbox p { color: var(--muted); font-size: 12.5px; display: flex; gap: 10px; align-items: center; }
.jbox .spin { border-color: var(--line); border-top-color: var(--accent); width: 18px; height: 18px; }
.toast { position: absolute; left: 50%; bottom: 22px; transform: translateX(-50%); background: var(--text); color: var(--bg); padding: 10px 16px; border-radius: 10px;
  font-size: 13px; z-index: 50; opacity: 0; pointer-events: none; transition: opacity .2s; max-width: 80%; }
.toast.show { opacity: 1; } .toast.error { background: var(--bad); color: #fff; } .toast.warn { background: var(--warn); color: #1b1b1b; }
@media (max-width: 1250px) { .media { grid-template-columns: 1fr; } .vbox, .vbox.wide { width: 100%; height: 320px; aspect-ratio: auto; } }
@media (max-width: 760px) { .main { grid-template-columns: 1fr; grid-template-rows: 320px 1fr; } .list { border-right: 0; border-bottom: 1px solid var(--line); } }
</style></head><body>
<div class="app" id="app"><div class="void">Завантажую…</div></div>
<audio id="au" preload="none"></audio>
<script>
const PORT = __PORT__, KEY = __KEY__, REFRESH = __REFRESH__, MODE = __MODE__;
const W = window.parent, $ = id => document.getElementById(id), au = $('au');
const HOST = (() => { try { return W.location.hostname || '127.0.0.1'; } catch (e) { return '127.0.0.1'; } })();
const BASE = 'http://' + (HOST.includes(':') ? '[' + HOST + ']' : HOST) + ':' + PORT;
if (MODE === 'light') document.body.classList.add('light');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const fmt = s => { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const LS = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const lget = (k, d) => { try { const v = LS && LS.getItem('mlf_qs_' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LS && LS.setItem('mlf_qs_' + k, JSON.stringify(v)); } catch (e) {} };
const IC = { play: '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>', pause: '<svg viewBox="0 0 24 24"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>' };
const WD = ['неділя', 'понеділок', 'вівторок', 'середа', 'четвер', "п'ятниця", 'субота'];
let S = null, sel = lget('sel', null), flt = lget('flt', 'all'), q = '', playing = null, ask = null, vcache = {}, pollT = null, capDirty = false;
async function api(op, extra = {}) {
  try { const r = await fetch(BASE + '/j/' + KEY + '/qs', {method: 'POST', body: JSON.stringify(Object.assign({op}, extra))}); const j = await r.json();
    if (j.note) toast(j.note); if (j.ok === false && j.msg) toast(j.msg, 'error'); return j; }
  catch (e) { toast('Програма не відповідає — онови сторінку', 'error'); return null; }
}
function toast(t, kind) { let el = document.querySelector('.toast'); if (!el) { el = document.createElement('div'); $('app').appendChild(el); }
  el.className = 'toast ' + (kind || ''); el.textContent = t; requestAnimationFrame(() => el.classList.add('show'));
  clearTimeout(el._h); el._h = setTimeout(() => el.classList.remove('show'), kind === 'error' ? 6000 : 3800); }
function refreshApp() { try { const b = W.document.querySelector('.st-key-' + REFRESH + ' button'); if (b) b.click(); } catch (e) {} }
async function act(op, extra = {}, refresh) { const j = await api(op, extra); if (j && j.items) { merge(j); if (refresh) refreshApp(); } return j; }
function merge(j) { const wasJob = S && S.job; S = j; if (!S.items.find(x => x.id === sel)) sel = (S.items[0] || {}).id || null; draw();
  if (wasJob && !S.job && S.msg) { toast(S.msg.text, S.msg.kind); api('seen'); refreshApp(); } schedule(); }
function schedule() { clearTimeout(pollT); const need = S && (S.job || S.items.some(x => x.vpath && !x.probe));
  if (need) pollT = setTimeout(async () => { const j = await api('state'); if (j && j.items) merge(j); }, S.job ? 700 : 1600); }
function dayKey(v) { return v ? v.slice(0, 10) : 'none'; }
function dayLabel(k) {
  if (k === 'none') return 'Без часу — за чергою';
  const d = new Date(k + 'T00:00'), t = new Date(); t.setHours(0, 0, 0, 0);
  const diff = Math.round((d - t) / 864e5), dm = String(d.getDate()).padStart(2, '0') + '.' + String(d.getMonth() + 1).padStart(2, '0');
  return (diff === 0 ? 'Сьогодні' : diff === 1 ? 'Завтра' : diff === -1 ? 'Вчора' : WD[d.getDay()]) + ' · ' + dm;
}
function songLine(p) { const s = p.songs.filter(x => !x.e8); const first = s[0] || p.songs[0];
  return first ? (first.a ? first.a + ' — ' : '') + first.t + (p.songs.length > 1 ? ' +' + (p.songs.length - 1) : '') : (p.video ? '🎬 лише відео' : 'порожній пост'); }
function visible() {
  const f = q.toLowerCase();
  return S.items.filter(p => (flt === 'all' || (flt === 'queue' && p.kind === 'queue') || (flt === 'tg' && p.kind === 'tg') || (flt === 'err' && (p.err || p.late)))
    && (!f || (p.name + ' ' + p.songs.map(s => s.t + ' ' + s.a).join(' ') + ' ' + p.caption).toLowerCase().includes(f)))
    .sort((a, b) => (a.dt === null) - (b.dt === null) || String(a.dt).localeCompare(String(b.dt)) || a.name.localeCompare(b.name));
}
function draw() {
  if (!S) return;
  const keep = {l: $('list') ? $('list').scrollTop : 0, d: $('detail') ? $('detail').scrollTop : 0};
  const oldVid = document.querySelector('#vbox video'), focusQ = document.activeElement && document.activeElement.id === 'q';
  const capTA = $('cap'), capVal = capTA ? capTA.value : null, capFocus = document.activeElement === capTA;
  const Q = S.items.filter(x => x.kind === 'queue'), T = S.items.filter(x => x.kind === 'tg');
  const withT = Q.filter(x => x.dt), errs = Q.filter(x => x.err).length, late = Q.filter(x => x.late).length;
  const top = `<div class="top">
    <div class="stat"><b>${Q.length}</b>у черзі</div><div class="stat"><b>${withT.length}</b>з часом</div>
    ${Q.length - withT.length ? `<div class="stat warn"><b>${Q.length - withT.length}</b>без часу</div>` : ''}
    ${errs ? `<div class="stat bad"><b>${errs}</b>з помилкою</div>` : ''}${late ? `<div class="stat bad"><b>${late}</b>прострочено</div>` : ''}
    <div class="stat tg"><b>${T.length}</b>у Telegram</div>
    <span class="grow"></span>
    <span class="seg">${[['all', 'Усі'], ['queue', 'Черга'], ['tg', 'Telegram'], ['err', 'Проблеми']].map(([k, l]) => `<button data-f="${k}" class="${flt === k ? 'on' : ''}">${l}</button>`).join('')}</span>
    <input class="q" id="q" placeholder="Пошук: пісня, №, підпис" value="${esc(q)}">
    ${S.tg_ok && withT.length ? `<button class="tb solid" id="pushall" title="Усі пости з часом — відкладеними в Telegram: вийдуть, навіть коли ПК вимкнений">☁ Усі з часом у Telegram (${withT.length})</button>` : ''}
  </div>`;
  const V = visible();
  if (!S.items.length) { $('app').innerHTML = top + '<div class="void"><b>Черга порожня</b>Склади пости в «Пакетно» або «Новий пост».</div>'; bindTop(); return; }
  let rows = '', prev = null; const today = new Date().toISOString().slice(0, 10);
  V.forEach(p => {
    const k = dayKey(p.dt); if (k !== prev) { rows += `<div class="day${k === today ? ' today' : ''}">${esc(dayLabel(k))}</div>`; prev = k; }
    const th = p.probe && p.probe.th ? `style="background-image:url('${BASE + p.probe.th}')"` : (p.songs[0] && p.songs[0].c ? `style="background-image:url('${BASE + p.songs[0].c}')"` : '');
    rows += `<div class="row${p.id === sel ? ' sel' : ''}" data-id="${esc(p.id)}"><div class="th" ${th}>${th ? '' : '♫'}</div>
      <div class="txt"><b>${p.kind === 'tg' ? '☁ ' : '№' + esc(p.name) + ' · '}${esc(songLine(p))}</b><span>${esc((p.caption || '').split('\n')[0] || ' ')}</span></div>
      <div><div class="when${p.late ? ' late' : ''}${p.dt ? '' : ' none'}">${p.dt ? p.dt.slice(11, 16) : '—'}</div><div class="badges">
      ${p.kind === 'tg' ? '<span class="bd tg">Telegram</span>' : ''}${p.err ? '<span class="bd err">помилка</span>' : ''}${p.target === 'test' ? '<span class="bd test">тест</span>' : ''}
      ${p.probe && p.probe.sil ? '<span class="bd mute">🔇</span>' : ''}</div></div></div>`;
  });
  $('app').innerHTML = top + `<div class="main"><div class="list" id="list">${rows || '<div class="void">Нічого не знайдено</div>'}</div><section class="detail" id="detail">${detail()}</section></div>`
    + (S.job ? `<div class="job"><div class="jbox"><h3>${esc(S.job.label)}</h3><p><span class="spin"></span>${esc(S.job.step || '')}</p></div></div>` : '');
  $('list').scrollTop = keep.l; $('detail').scrollTop = keep.d;
  if (focusQ) { const e = $('q'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); }
  if (capVal !== null && capDirty && $('cap')) { $('cap').value = capVal; if (capFocus) $('cap').focus(); }
  const p = S.items.find(x => x.id === sel);
  if (oldVid && p && oldVid.dataset.v === p.vpath && $('vbox')) { const ph = $('vph'); if (ph) ph.remove(); $('vbox').appendChild(oldVid); }
  if (p && $('vbox')) { const pr = p.probe; if (pr && pr.th) { const im = new Image(); im.onload = () => { if (im.width > im.height && $('vbox')) $('vbox').classList.add('wide'); }; im.src = BASE + pr.th; } }
  bindTop(); bind(); fit();
}
function detail() {
  const p = S.items.find(x => x.id === sel);
  if (!p) return '<div class="void">Обери пост ліворуч</div>';
  const tg = p.kind === 'tg', d = p.dt || '';
  const pr = p.probe;
  const vb = p.vpath ? `<div class="vbox" id="vbox"><div class="ph" id="vph" ${pr && pr.th ? `style="background-image:url('${BASE + pr.th}')"` : ''}><button id="vplay" title="Переглянути">${IC.play}</button></div></div>` : '';
  const askNow = ask === 'now', askDel = ask === 'del';
  const acts = tg ? `<button class="tb" id="reveal">📂 Папка</button>` : `
    ${askNow ? `<span class="ask">Опублікувати №${esc(p.name)} зараз${p.tname ? ' у ' + esc(p.tname) : ''}? <button class="tb redfill" id="nowyes">Так</button><button class="tb" id="askno">Ні</button></span>`
      : `<button class="tb acc" id="now" title="Опублікувати просто зараз (з підтвердженням)">▶ Зараз</button>`}
    ${S.tg_ok && p.dt ? `<button class="tb solid" id="push" title="Відкласти в Telegram на цей час — вийде, навіть коли ПК вимкнений">☁ У Telegram</button>` : ''}
    <button class="tb solid" id="up" title="Вище в черзі">↑</button><button class="tb solid" id="down" title="Нижче в черзі">↓</button>
    <button class="tb" id="reveal" title="Відкрити папку поста">📂</button>
    ${askDel ? `<span class="ask">У кошик? <button class="tb redfill" id="delyes">Так</button><button class="tb" id="askno">Ні</button></span>` : `<button class="tb red" id="del" title="Прибрати в кошик (тиждень можна відновити)">🗑</button>`}`;
  const songs = p.songs.map((s, i) => { const on = playing === s.u && !au.paused;
    return `<div class="song"><div class="cv" ${s.c ? `style="background-image:url('${BASE + s.c}')"` : ''}>${s.c ? '' : '♫'}</div>
      <div class="nm"><b>${esc(s.t)}${s.e8 ? '<span class="e8">8D</span>' : ''}</b><span>${esc(s.a || '')}</span></div><span class="dur">${s.d ? fmt(s.d) : ''}</span>
      <button class="pbtn${on ? ' on' : ''}" data-play="${esc(s.u)}" title="Послухати">${on ? IC.pause : IC.play}</button></div>`; }).join('') || '<div class="note">Пісень немає</div>';
  const cap = tg ? `<div class="capro">${esc(p.caption || '—')}</div>`
    : `<textarea id="cap" placeholder="Підпис до відео">${esc(p.caption)}</textarea><div class="row2"><button class="tb acc" id="capsave">Зберегти підпис</button>
       ${p.own_caption ? '<button class="tb" id="capreset" title="Повернути стандартний підпис із налаштувань">Стандартний</button>' : '<span class="note">зараз — стандартний із налаштувань</span>'}</div>`;
  const when = tg ? `<div class="note">Відкладено в Telegram на <b style="color:var(--text)">${esc(d.replace('T', ' о '))}</b>. Змінити час чи скасувати — у самому Telegram або в старому вигляді Черги.</div>`
    : `<div class="row2" style="margin-top:0"><input type="date" class="field" id="dd" value="${d.slice(0, 10)}"><input type="time" class="field" id="dt" step="300" value="${d.slice(11, 16)}">
       ${d ? '<button class="tb" id="notime" title="Без часу — вийде за чергою">без часу</button>' : '<span class="note">без часу — вийде за чергою</span>'}${p.late ? '<span class="bd err">час минув</span>' : ''}</div>`;
  return `<div class="dhead"><h2>${tg ? '☁ Відкладений пост' : 'Пост №' + esc(p.name)}</h2>
      ${p.tname ? `<span class="bd ${p.target === 'test' ? 'test' : 'mute'}">${esc(p.tname)}</span>` : ''}${tg ? '<span class="bd tg">у Telegram</span>' : ''}
      <div class="acts">${acts}</div></div>
    ${p.err ? `<div class="sec bad" style="margin-bottom:12px"><div class="stt" style="color:var(--bad)">⚠ Помилка</div><div class="note" style="color:var(--text)">${esc(p.err)}</div></div>` : ''}
    <div class="media">${vb}<div class="side">
      <div class="sec"><div class="stt">♫ Пісні · ${p.songs.length}</div>${songs}</div>
      <div class="sec${tg ? ' tg' : ''}"><div class="stt">✎ Підпис</div>${cap}</div>
      <div class="sec"><div class="stt">🗓 Коли</div>${when}</div>
    </div></div>`;
}
async function playVideo() {
  const p = S.items.find(x => x.id === sel); if (!p || !p.vpath) return;
  const ph = $('vph'); if (ph) ph.innerHTML = '<div class="spin"></div><span>Готую перегляд…</span>';
  const r = vcache[p.vpath] || await api('vplay', {path: p.vpath});
  if (!r || !r.ok) { if ($('vph')) $('vph').innerHTML = '<span>Відео не відкривається — «📂» і відкрий у плеєрі</span>'; return; }
  vcache[p.vpath] = r;
  if (!$('vbox') || (S.items.find(x => x.id === sel) || {}).vpath !== p.vpath) return;
  const v = document.createElement('video'); v.controls = true; v.autoplay = true; v.playsInline = true; v.dataset.v = p.vpath; v.src = BASE + r.u;
  v.onplay = () => { au.pause(); try { W.__mlf && W.__mlf.au.pause(); } catch (e) {} };
  v.onerror = () => toast('Відео не відкривається тут — «📂» і відкрий у плеєрі Windows', 'error');
  const x = $('vph'); if (x) x.replaceWith(v); else $('vbox').appendChild(v);
}
function playSong(u) {
  if (playing === u && !au.paused) { au.pause(); return; }
  try { W.__mlf && W.__mlf.au.pause(); } catch (e) {}
  document.querySelectorAll('video').forEach(v => v.pause());
  if (playing !== u) { playing = u; au.src = BASE + u; } au.play().catch(() => {});
}
au.onplay = au.onpause = au.onended = () => document.querySelectorAll('[data-play]').forEach(b => { const on = b.dataset.play === playing && !au.paused; b.classList.toggle('on', on); b.innerHTML = on ? IC.pause : IC.play; });
function bindTop() {
  document.querySelectorAll('[data-f]').forEach(b => b.onclick = () => { flt = b.dataset.f; lset('flt', flt); draw(); });
  if ($('q')) $('q').oninput = e => { q = e.target.value; draw(); };
  if ($('pushall')) $('pushall').onclick = () => { const b = $('pushall'); if (b.dataset.ask) { act('pushall', {}, true); return; }
    b.dataset.ask = 1; b.classList.add('acc'); b.textContent = 'Точно передати всі з часом у Telegram? Натисни ще раз'; setTimeout(() => { if ($('pushall')) draw(); }, 4500); };
}
function bind() {
  $('list').onclick = e => { const r = e.target.closest('.row'); if (!r) return; if (capDirty && !confirm('Підпис не збережено. Перейти до іншого поста?')) return;
    sel = r.dataset.id; lset('sel', sel); ask = null; capDirty = false; au.pause(); draw(); };
  const det = $('detail'); const p = S.items.find(x => x.id === sel); if (!p) return;
  det.onclick = e => {
    const t = e.target, id = t.closest('button') ? t.closest('button').id : '';
    if (t.closest('#vplay')) return playVideo();
    const pl = t.closest('[data-play]'); if (pl) return playSong(pl.dataset.play);
    if (id === 'now') { ask = 'now'; draw(); } else if (id === 'del') { ask = 'del'; draw(); } else if (id === 'askno') { ask = null; draw(); }
    else if (id === 'nowyes') { ask = null; act('now', {id: p.id}, true); }
    else if (id === 'delyes') { ask = null; act('trash', {id: p.id}, true); }
    else if (id === 'up' || id === 'down') act('move', {id: p.id, dir: id}, true);
    else if (id === 'push') act('push', {id: p.id}, true);
    else if (id === 'reveal') api('reveal', {id: p.id});
    else if (id === 'notime') act('time', {id: p.id, dt: null}, true);
    else if (id === 'capsave') { capDirty = false; act('caption', {id: p.id, text: $('cap').value}); }
    else if (id === 'capreset') { capDirty = false; act('caption', {id: p.id, text: ''}); }
  };
  det.oninput = e => { if (e.target.id === 'cap') capDirty = true; };
  det.onchange = e => { if (e.target.id === 'dd' || e.target.id === 'dt') { const d = $('dd').value, t = $('dt').value || '12:00'; if (d) act('time', {id: p.id, dt: d + 'T' + t}, true); } };
}
document.addEventListener('keydown', e => {
  if (!S || ['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); const V = visible(); let i = V.findIndex(x => x.id === sel);
    i = Math.max(0, Math.min(V.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1))); if (V[i]) { sel = V[i].id; lset('sel', sel); ask = null; draw();
    const r = document.querySelector('.row.sel'); if (r) r.scrollIntoView({block: 'nearest'}); } }
});
function fit() {
  try { const fe = window.frameElement; if (!fe) return; const z = fe.getBoundingClientRect().height / Math.max(1, fe.offsetHeight) || 1;
    const h = Math.max(540, Math.min(1400, (W.innerHeight - 28) / z));
    W.document.documentElement.style.setProperty('--mlf-fit-h', Math.round(h) + 'px'); } catch (e) {}
}
W.addEventListener('resize', fit); setInterval(fit, 1500);
setInterval(async () => { const pv = document.querySelector('#vbox video'); if (!S || S.job || capDirty || (pv && !pv.paused)) return; const j = await api('state'); if (j && j.items) merge(j); }, 30000);
(async () => { const j = await api('state'); if (j && j.items) merge(j); else $('app').innerHTML = '<div class="void"><b>Не вдалося завантажити</b>Онови сторінку.</div>'; })();
</script></body></html>"""
