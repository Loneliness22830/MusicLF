"""Вікно «Налаштування» (HTML/JS). Логіка й схема — settingsstudio.py."""

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { --bg: #182533; --fill: #202b36; --text: #f5f5f5; --muted: #7f91a4; --line: rgba(255,255,255,.08); --accent: #5288c1; --on: #fff;
  __VARS__ --warn: #e5a03a; --bad: #e5484d; --good: #3fb67b; --tg: #2aabee; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text); overflow: hidden; -webkit-font-smoothing: antialiased;
  font: 13.5px/1.4 'Segoe UI Variable Text', 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; user-select: none; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; }
input, textarea, select { font: inherit; color: var(--text); }
.app { height: calc(100vh - 6px); min-height: 560px; display: grid; grid-template-columns: 250px 1fr; grid-template-rows: minmax(0, 1fr); background: var(--bg); border-radius: 14px;
  border: 1px solid var(--line); overflow: hidden; position: relative; }
#jobw { display: contents; }
.nav { border-right: 1px solid var(--line); display: flex; flex-direction: column; min-height: 0; }
.srch { padding: 12px 10px 8px; }
.srch input { width: 100%; background: var(--fill); border: 0; border-radius: 9px; height: 34px; padding: 0 12px; outline: none; }
.srch input:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.secs { overflow-y: auto; padding: 2px 8px 12px; flex: 1; }
.sec { display: flex; align-items: center; gap: 10px; width: 100%; padding: 8px 10px; border-radius: 9px; color: var(--muted); text-align: left; position: relative; }
.sec:hover { background: color-mix(in srgb, var(--fill) 70%, transparent); color: var(--text); }
.sec.on { background: var(--fill); color: var(--text); font-weight: 600; }
.sec.on::before { content: ""; position: absolute; left: 0; top: 9px; bottom: 9px; width: 3px; border-radius: 3px; background: var(--accent); }
.sec i { font-style: normal; width: 22px; text-align: center; font-size: 15px; }
.sec b { flex: 1; font-weight: inherit; }
.sec em { font-style: normal; font-size: 10.5px; font-weight: 700; padding: 0 6px; border-radius: 6px; }
.sec em.bad { background: color-mix(in srgb, var(--bad) 22%, transparent); color: var(--bad); }
.sec em.ch { background: color-mix(in srgb, var(--accent) 18%, transparent); color: var(--accent); }
.navfoot { padding: 10px 14px 12px; font-size: 11.5px; color: var(--muted); border-top: 1px solid var(--line); line-height: 1.45; }
.main { overflow-y: auto; min-height: 0; padding: 18px 22px 30px; }
::-webkit-scrollbar { width: 8px; } ::-webkit-scrollbar-thumb { background: var(--line); border-radius: 8px; }
.head { display: flex; align-items: flex-end; gap: 12px; margin-bottom: 14px; flex-wrap: wrap; }
.head h1 { font-size: 21px; font-weight: 700; letter-spacing: -.01em; }
.head p { color: var(--muted); font-size: 13px; margin-top: 2px; }
.head .grow { flex: 1; }
.cards { display: grid; grid-template-columns: repeat(var(--cols, 1), minmax(0, 1fr)); gap: 14px; align-items: start; }
.col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.card { background: color-mix(in srgb, var(--fill) 60%, transparent); border-radius: 14px; padding: 14px 16px; min-width: 0; }
.card.hl { box-shadow: 0 0 0 2px var(--accent); }
.card h3 { font-size: 14.5px; font-weight: 650; margin-bottom: 3px; display: flex; gap: 8px; align-items: center; }
.card .hint { color: var(--muted); font-size: 12.5px; margin-bottom: 10px; line-height: 1.45; }
.fl { padding: 8px 0; border-top: 1px solid var(--line); }
.fl:first-child, .hint + .fl, .cust + .fl { border-top: 0; }
.fls { display: flex; flex-wrap: wrap; column-gap: 14px; }
.fls > .fl { flex: 1 1 100%; }
.fls > .fl.half { flex: 1 1 calc(50% - 7px); min-width: 170px; }
.lab { display: flex; align-items: center; gap: 6px; font-size: 13px; margin-bottom: 6px; }
.lab .dot { width: 6px; height: 6px; border-radius: 50%; background: var(--accent); flex: none; }
.rs { color: var(--muted); font-size: 12px; padding: 0 5px; border-radius: 5px; margin-left: auto; }
.rs:hover { background: var(--line); color: var(--text); }
.help { color: var(--muted); font-size: 12px; margin-top: 5px; line-height: 1.4; }
.swr { display: flex; align-items: center; gap: 12px; cursor: pointer; }
.swr .lt { flex: 1; font-size: 13px; display: flex; align-items: center; gap: 6px; }
.tg { width: 36px; height: 21px; border-radius: 11px; background: var(--line); position: relative; flex: none; transition: background .15s; }
.tg::after { content: ""; position: absolute; left: 2.5px; top: 2.5px; width: 16px; height: 16px; border-radius: 50%; background: #fff; transition: transform .15s; box-shadow: 0 1px 2px rgba(0,0,0,.3); }
.tg.on { background: var(--accent); } .tg.on::after { transform: translateX(15px); }
.seg { display: inline-flex; background: var(--bg); border-radius: 9px; padding: 2px; flex-wrap: wrap; gap: 2px; }
.seg button { padding: 5px 11px; border-radius: 7px; color: var(--muted); font-size: 12.5px; }
.seg button.on { background: var(--accent); color: var(--on); font-weight: 600; }
.in { background: var(--bg); border: 0; border-radius: 8px; height: 34px; padding: 0 10px; outline: none; width: 100%; color-scheme: dark; }
.light .in { color-scheme: light; }
.in:focus, textarea.in:focus { box-shadow: 0 0 0 1.5px var(--accent); }
textarea.in { height: auto; padding: 9px 10px; line-height: 1.45; resize: vertical; user-select: text; }
.numw { display: flex; align-items: center; gap: 8px; } .numw .in { width: 110px; } .numw span { color: var(--muted); font-size: 12.5px; }
.rg { display: flex; align-items: center; gap: 12px; } .rg input { flex: 1; accent-color: var(--accent); } .rg b { min-width: 54px; text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; font-size: 12.5px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.chip { display: inline-flex; align-items: center; gap: 4px; background: var(--bg); border-radius: 8px; padding: 4px 4px 4px 10px; font-variant-numeric: tabular-nums; font-size: 13px; }
.chip button { width: 20px; height: 20px; border-radius: 5px; color: var(--muted); } .chip button:hover { background: var(--line); color: var(--bad); }
.opt { background: var(--bg); border-radius: 8px; padding: 5px 11px; font-size: 12.5px; color: var(--muted); }
.opt.on { background: color-mix(in srgb, var(--accent) 22%, var(--bg)); color: var(--text); box-shadow: inset 0 0 0 1.5px var(--accent); }
.mini { height: 30px; width: 96px; }
.tb { display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 32px; padding: 0 12px; border-radius: 8px; background: var(--bg); color: var(--text); white-space: nowrap; }
.tb:hover { background: color-mix(in srgb, var(--text) 10%, var(--bg)); }
.tb.acc { background: var(--accent); color: var(--on); font-weight: 600; } .tb.acc:hover { filter: brightness(1.08); }
.tb.red { color: var(--bad); } .tb.redfill { background: var(--bad); color: #fff; font-weight: 600; } .tb.ghost { background: none; color: var(--muted); }
.tb[disabled] { opacity: .4; pointer-events: none; }
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; } .row + .row { margin-top: 8px; }
.cust { margin: 4px 0 6px; }
.kv { display: grid; grid-template-columns: auto 1fr; gap: 5px 14px; font-size: 13px; margin-bottom: 8px; }
.kv span { color: var(--muted); } .kv b { font-weight: 600; word-break: break-all; }
.note { font-size: 12px; color: var(--muted); line-height: 1.45; }
.res { display: flex; flex-direction: column; gap: 4px; margin-top: 8px; font-size: 12.5px; }
.res div { display: grid; grid-template-columns: 20px auto 1fr; gap: 6px; } .res b { font-weight: 600; } .res span { color: var(--muted); }
.hl-row { display: grid; grid-template-columns: 22px 1fr auto; gap: 10px; align-items: center; padding: 8px 0; border-top: 1px solid var(--line); }
.hl-row:first-child { border-top: 0; }
.hl-row > span:first-child { font-weight: 800; font-size: 15px; text-align: center; }
.hl-row b { font-weight: 600; display: block; } .hl-row span { color: var(--muted); font-size: 12.5px; }
.ok { color: var(--good); } .wr { color: var(--warn); } .bd { color: var(--bad); }
.pal { display: grid; grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 6px; margin-top: 6px; }
.pal button { border-radius: 10px; background: var(--bg); padding: 8px 6px; font-size: 12px; display: flex; flex-direction: column; align-items: center; gap: 6px; }
.pal button i { width: 26px; height: 26px; border-radius: 50%; display: block; }
.pal button.on { box-shadow: inset 0 0 0 1.5px var(--accent); font-weight: 600; }
.bgs { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 6px; }
.bgs button { border-radius: 10px; background: var(--bg); padding: 9px 8px; font-size: 12.5px; text-align: left; }
.bgs button span { display: block; color: var(--muted); font-size: 11px; margin-top: 2px; line-height: 1.3; }
.bgs button.on { box-shadow: inset 0 0 0 1.5px var(--accent); font-weight: 600; }
.cg { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 10px; }
.cg button { display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 8px 4px; border-radius: 12px; background: var(--bg); }
.cg button img { width: 84px; height: 84px; border-radius: 50%; display: block; }
.cg button b { font-size: 12px; font-weight: 600; text-align: center; line-height: 1.25; } .cg button span { font-size: 10.5px; color: var(--muted); margin-top: -4px; }
.cg button.on { box-shadow: inset 0 0 0 1.5px var(--accent); background: color-mix(in srgb, var(--accent) 12%, var(--bg)); }
.cg .sep { grid-column: 1 / -1; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); font-weight: 600; margin-top: 4px; }
.img { width: 84px; height: 84px; border-radius: 10px; object-fit: cover; background: var(--bg); }
.sigp { background: var(--bg); border-radius: 10px; padding: 10px 12px; font-size: 13.5px; } .sigp a { color: var(--tg); text-decoration: none; }
.btns { display: flex; gap: 4px; margin-top: 6px; } .btns span { flex: 1; text-align: center; background: var(--bg); border-radius: 8px; padding: 7px; font-size: 12.5px; font-weight: 600; }
.ord { display: flex; flex-direction: column; gap: 3px; }
.ord div { display: grid; grid-template-columns: 22px 1fr 28px 28px; gap: 6px; align-items: center; background: var(--bg); border-radius: 8px; padding: 3px 4px 3px 10px; font-size: 13px; }
.ord span { color: var(--muted); font-size: 11.5px; } .ord button { height: 24px; border-radius: 6px; color: var(--muted); } .ord button:hover { background: var(--line); color: var(--text); }
.ord button[disabled] { opacity: .3; }
.grid7 { display: grid; grid-template-columns: 110px 1fr; gap: 5px 10px; align-items: center; } .grid7 span { color: var(--muted); font-size: 12.5px; }
details.more { margin-top: 4px; } details.more summary { cursor: pointer; font-size: 13px; padding: 4px 0; list-style: none; display: flex; gap: 6px; align-items: center; }
details.more summary::before { content: "›"; display: inline-block; transition: transform .15s; color: var(--muted); } details.more[open] summary::before { transform: rotate(90deg); }
details.more summary i { font-style: normal; color: var(--accent); font-size: 12px; }
.qr { background: #fff; border-radius: 10px; padding: 6px; width: fit-content; } .qr svg { display: block; width: 150px; height: 150px; }
code { font-family: Consolas, monospace; background: var(--bg); padding: 2px 6px; border-radius: 5px; user-select: text; }
.sres { display: flex; flex-direction: column; gap: 4px; }
.sres button { text-align: left; padding: 9px 12px; border-radius: 9px; background: color-mix(in srgb, var(--fill) 60%, transparent); }
.sres button:hover { background: var(--fill); } .sres button b { font-weight: 600; } .sres button span { color: var(--muted); font-size: 12px; margin-left: 8px; }
.void { padding: 40px; text-align: center; color: var(--muted); }
.job { position: absolute; inset: 0; background: color-mix(in srgb, var(--bg) 70%, transparent); backdrop-filter: blur(2px); z-index: 40; display: flex; align-items: center; justify-content: center; }
.jbox { background: var(--bg); border: 1px solid var(--line); border-radius: 14px; padding: 18px 22px; display: flex; gap: 12px; align-items: center; box-shadow: 0 24px 60px -16px rgba(0,0,0,.6); }
.spin { width: 18px; height: 18px; border-radius: 50%; border: 2.5px solid var(--line); border-top-color: var(--accent); animation: sp .8s linear infinite; flex: none; }
@keyframes sp { to { transform: rotate(360deg); } }
.toast { position: absolute; left: 50%; bottom: 22px; transform: translateX(-50%); background: var(--text); color: var(--bg); padding: 10px 16px; border-radius: 10px;
  font-size: 13px; z-index: 50; opacity: 0; pointer-events: none; transition: opacity .2s; max-width: 80%; }
.toast.show { opacity: 1; } .toast.error { background: var(--bad); color: #fff; }
@media (max-width: 900px) { .app { grid-template-columns: 200px 1fr; } }
</style></head><body>
<div class="app" id="app"><div class="void">Завантажую…</div></div>
<input type="file" id="file" style="display:none">
<script>
const PORT = __PORT__, KEY = __KEY__, REFRESH = __REFRESH__, MODE = __MODE__, GOTO = __SECTION__;
const W = window.parent, $ = id => document.getElementById(id);
const HOST = (() => { try { return W.location.hostname || '127.0.0.1'; } catch (e) { return '127.0.0.1'; } })();
const BASE = 'http://' + (HOST.includes(':') ? '[' + HOST + ']' : HOST) + ':' + PORT;
if (MODE === 'light') document.body.classList.add('light');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const LS = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const lget = (k, d) => { try { const v = LS && LS.getItem('mlf_ss_' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LS && LS.setItem('mlf_ss_' + k, JSON.stringify(v)); } catch (e) {} };
const WD = ['Понеділок', 'Вівторок', 'Середа', 'Четвер', "П'ятниця", 'Субота', 'Неділя'];
const FIRST = new Set(['health', 'bot', 'testch', 'tgacc', 'backgrounds', 'logo', 'autostart', 'pin', 'cover']);
let SC = null, V = null, D = null, X = null, sec = GOTO || lget('sec', 'home'), q = '', hl = null, local = {}, rerunT = null, upd = null;
async function api(op, extra = {}) {
  try { const r = await fetch(BASE + '/j/' + KEY + '/ss', {method: 'POST', body: JSON.stringify(Object.assign({op}, extra))}); const j = await r.json();
    if (j.note) toast(j.note); if (j.ok === false && j.msg) toast(j.msg, 'error'); return j; }
  catch (e) { toast('Програма не відповідає — онови сторінку', 'error'); return null; }
}
function toast(t, kind) { let el = document.querySelector('.toast'); if (!el) { el = document.createElement('div'); $('app').appendChild(el); }
  el.className = 'toast ' + (kind || ''); el.textContent = t; requestAnimationFrame(() => el.classList.add('show'));
  clearTimeout(el._h); el._h = setTimeout(() => el.classList.remove('show'), kind === 'error' ? 6000 : 3800); }
function refreshApp() { clearTimeout(rerunT); rerunT = setTimeout(() => { try { const b = W.document.querySelector('.st-key-' + REFRESH + ' button'); if (b) b.click(); } catch (e) {} }, 700); }
function take(j) { if (!j) return; if (j.schema) SC = j.schema; if (j.values) V = j.values; if (j.defaults) D = j.defaults; if (j.extra) X = j.extra;
  if (j.rerun) refreshApp();
  const jw = $('jobw'); if (jw) jw.innerHTML = j.job ? `<div class="job"><div class="jbox"><span class="spin"></span>${esc(j.job.label)}…</div></div>` : '';
  if (j.job) setTimeout(async () => { const k = await api('state'); take(k); if (k && !k.job && k.msg) { toast(k.msg.text, k.msg.kind === 'error' ? 'error' : ''); api('seen'); } drawMain(); }, 900); }
async function set(key, value) { V[key] = value; const j = await api('set', {key, value}); if (j && j.ok !== false) { take(j); } else { const k = await api('state'); take(k); } drawNav(); drawMain(); }
async function act(name, extra = {}, redraw = true) { const j = await api('act', Object.assign({}, extra, {a: name})); take(j); if (j && j.rerun) refreshApp(); if (redraw) { drawNav(); drawMain(); } return j; }
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const NORESET = new Set(['paused', 'chat_admins', 'notify_chat_id', 'test_channel', 'pin_hash', 'tours_seen', 'rubrics']);
const changed = k => D && k in D && !NORESET.has(k) && !eq(V[k], D[k]);
function shown(fl) { const c = fl.show; if (!c) return true;
  return c.split('&').every(p => { if (p === '@pin') return X.pin; if (p.startsWith('!')) return !V[p.slice(1)];
    if (p.includes('~')) { const [k, l] = p.split('~'); return l.split(',').includes(String(V[k])); }
    if (p.includes('=')) { const [k, v] = p.split('='); return String(V[k]) === v; } return !!V[p]; }); }
function secKeys(s) { return s.cards.flatMap(c => c.fields.map(f => f.key)); }
function secChanged(s) { return [...new Set(secKeys(s))].filter(changed); }
/* ---------- малювання ---------- */
function draw() {
  $('app').innerHTML = `<nav class="nav"><div class="srch"><input id="q" placeholder="🔎 Знайти налаштування" value="${esc(q)}"></div><div class="secs" id="secs"></div>
    <div class="navfoot">Зміни зберігаються одразу.<br>• — змінено, ↺ — повернути стандартне.</div></nav><main class="main" id="main"></main><div id="jobw"></div>`;
  $('q').oninput = e => { q = e.target.value; drawMain(); };
  drawNav(); drawMain(); fit();
}
function drawNav() {
  const bad = (X.health || []).filter(h => h[0] === 'bad').length;
  $('secs').innerHTML = SC.map(s => { const n = secChanged(s).length;
    return `<button class="sec${s.id === sec && !q ? ' on' : ''}" data-s="${s.id}"><i>${s.icon}</i><b>${esc(s.title)}</b>${s.id === 'home' && bad ? `<em class="bad">${bad}</em>` : n ? `<em class="ch" title="Змінено: ${n}">${n}</em>` : ''}</button>`; }).join('');
  $('secs').onclick = e => { const b = e.target.closest('[data-s]'); if (!b) return; go(b.dataset.s); };
}
function go(id, card) { sec = id; lset('sec', sec); q = ''; if ($('q')) $('q').value = ''; hl = card ?? null; drawNav(); drawMain(); $('main').scrollTop = 0;
  if (hl !== null) setTimeout(() => { const c = document.querySelector(`.card[data-i="${hl}"]`); if (c) c.scrollIntoView({block: 'center', behavior: 'smooth'}); setTimeout(() => { hl = null; document.querySelectorAll('.card.hl').forEach(x => x.classList.remove('hl')); }, 2200); }, 30); }
function drawMain() {
  const m = $('main'); if (!m || !SC) return; const keep = m.scrollTop, act_ = document.activeElement, fid = act_ && act_.dataset && act_.dataset.k;
  if (q.trim().length >= 2) { m.innerHTML = searchHtml(); bindMain(); return; }
  const s = SC.find(x => x.id === sec) || SC[0]; sec = s.id;
  const ch = secChanged(s);
  m.innerHTML = `<div class="head"><div><h1>${s.icon} ${esc(s.title)}</h1><p>${esc(s.desc)}</p></div><span class="grow"></span>
      ${ch.length ? `<button class="tb ghost" data-a="secreset" title="Повернути стандартні значення лише цього розділу">↺ Стандартні для розділу (${ch.length})</button>` : ''}</div>
    <div class="cards" style="--cols:${ncol()}">${columns(s.cards)}</div>`;
  m.scrollTop = keep; bindMain();
  if (fid) { const e = m.querySelector(`[data-k="${fid}"]:not([type=range])`); if (e && e.tagName !== 'BUTTON') { e.focus(); } }
}
function ncol() { const m = $('main'); return m && m.clientWidth >= 940 ? 2 : 1; }
function columns(cards) { const n = ncol(), cols = Array.from({length: n}, () => ({w: 0, h: ''}));
  cards.forEach((c, i) => { const w = (c.adv && hl !== i ? 1 : 2 + c.fields.filter(shown).length * 1.2 + (c.custom ? 3 : 0));
    const col = cols.reduce((a, b) => b.w < a.w ? b : a); col.h += cardHtml(c, i); col.w += w; });
  return cols.map(c => `<div class="col">${c.h}</div>`).join(''); }
let lastCols = 0; window.addEventListener('resize', () => { if (ncol() !== lastCols) { lastCols = ncol(); drawMain(); } });
function cardHtml(c, i) {
  const fl = c.fields.filter(shown), cu = c.custom ? `<div class="cust">${custom(c.custom)}</div>` : '';
  const fh = fl.length ? `<div class="fls">${fl.map(field).join('')}</div>` : '';
  const body = c.custom && FIRST.has(c.custom) ? cu + fh : fh + cu;
  if (c.adv && !(hl === i)) return `<div class="card" data-i="${i}"><details class="more"><summary><b style="font-size:14.5px;font-weight:650">${esc(c.title)}</b></summary>${c.hint ? `<div class="hint" style="margin-top:4px">${esc(c.hint)}</div>` : ''}${body}</details></div>`;
  return `<div class="card${hl === i ? ' hl' : ''}" data-i="${i}"><h3>${esc(c.title)}</h3>${c.hint ? `<div class="hint">${esc(c.hint)}</div>` : ''}${body}</div>`;
}
function lab(f, extra = '') { const c = changed(f.key);
  return `<div class="lab">${c ? '<span class="dot"></span>' : ''}<span>${esc(f.label)}</span>${extra}${c ? `<button class="rs" data-reset="${f.key}" title="Повернути стандартне">↺</button>` : ''}</div>`; }
const helpH = f => f.help ? `<div class="help">${esc(f.help)}</div>` : '';
function field(f) {
  const v = V[f.key], k = f.key, cls = 'fl' + (f.half ? ' half' : '');
  switch (f.t) {
    case 'sw': return `<div class="${cls}"><div class="swr" data-sw="${k}"><span class="lt">${changed(k) ? '<span class="dot" style="width:6px;height:6px;border-radius:50%;background:var(--accent)"></span>' : ''}${esc(f.label)}${changed(k) ? `<button class="rs" data-reset="${k}" title="Повернути стандартне">↺</button>` : ''}</span><span class="tg${v ? ' on' : ''}"></span></div>${helpH(f)}</div>`;
    case 'seg': return `<div class="${cls}">${lab(f)}<div class="seg">${f.options.map(([o, l]) => `<button data-seg="${k}" data-v="${esc(JSON.stringify(o))}" class="${eq(v, o) ? 'on' : ''}">${esc(l)}</button>`).join('')}</div>${helpH(f)}</div>`;
    case 'sel': return `<div class="${cls}">${lab(f)}<select class="in" data-k="${k}" data-sel="1">${f.options.map(([o, l]) => `<option value="${esc(JSON.stringify(o))}"${eq(v, o) ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select>${helpH(f)}</div>`;
    case 'num': return `<div class="${cls}">${lab(f)}<div class="numw"><input type="number" class="in" data-k="${k}" data-num="1" min="${f.min}" max="${f.max}" step="${f.step || 1}" value="${v}"><span>${esc(f.unit || '')}</span></div>${helpH(f)}</div>`;
    case 'range': return `<div class="${cls}">${lab(f)}<div class="rg"><input type="range" data-k="${k}" data-num="1" min="${f.min}" max="${f.max}" step="${f.step || 1}" value="${v}"><b id="rv_${k}">${v}${esc(f.unit || '')}</b></div>${helpH(f)}</div>`;
    case 'scale': return `<div class="${cls}">${lab(f)}<div class="row"><div class="numw"><input type="number" class="in" data-k="${k}" data-num="1" min="${f.min}" max="${f.max}" step="${f.step}" value="${v}" style="width:90px"><span>%</span></div>
      ${[80, 90, 100, 110, 125, 150].map(x => `<button class="opt${+v === x ? ' on' : ''}" data-setv="${k}" data-v="${x}">${x}%</button>`).join('')}</div>${helpH(f)}</div>`;
    case 'text': return `<div class="${cls}">${lab(f)}<input class="in" data-k="${k}" data-txt="1" ${f.max ? `maxlength="${f.max}"` : ''} placeholder="${esc(f.ph || '')}" value="${esc(v)}">${helpH(f)}</div>`;
    case 'area': return `<div class="${cls}">${lab(f)}<textarea class="in" data-k="${k}" data-txt="1" rows="${f.rows || 3}" placeholder="${esc(f.ph || '')}">${esc(v)}</textarea>${helpH(f)}</div>`;
    case 'time': return `<div class="${cls}">${lab(f)}<input type="time" class="in" data-k="${k}" data-txt="1" step="300" value="${esc(v)}" style="width:130px">${helpH(f)}</div>`;
    case 'color': return `<div class="${cls}">${lab(f)}<input type="color" data-k="${k}" data-txt="1" value="${esc(v)}" style="width:56px;height:34px;border:0;background:none;cursor:pointer">${helpH(f)}</div>`;
    case 'times': return `<div class="${cls}">${lab(f)}<div class="chips">${(v || []).slice().sort().map(t => `<span class="chip">${esc(t)}<button data-trm="${k}" data-v="${esc(t)}" title="Прибрати">✕</button></span>`).join('')}
      <input type="time" class="in mini" id="ta_${k}" step="300"><button class="tb" data-tadd="${k}">＋ Додати</button></div>${helpH(f)}</div>`;
    case 'multi': return `<div class="${cls}">${lab(f)}<div class="chips">${f.options.map(([o, l]) => `<button class="opt${(v || []).includes(o) ? ' on' : ''}" data-multi="${k}" data-v="${esc(o)}">${esc(l)}</button>`).join('')}</div>${helpH(f)}</div>`;
    case 'days7': return `<div class="${cls}">${lab(f)}<div class="grid7">${WD.map((d, i) => `<span>${d}</span><input class="in" data-k="${k}" data-idx="${i}" placeholder="загальний підпис" value="${esc((v || [])[i] || '')}">`).join('')}</div>${helpH(f)}</div>`;
    case 'genres': return `<div class="${cls}"><details class="more"><summary>${esc(f.label)}${Object.values(v || {}).some(Boolean) ? ' <i>· задано</i>' : ''}</summary><div class="grid7" style="margin-top:6px">${f.options.map(([g, l]) => `<span>${esc(l)}</span><input class="in" data-k="${k}" data-g="${esc(g)}" placeholder="як звичайно" value="${esc((v || {})[g] || '')}">`).join('')}</div>${helpH(f)}</details></div>`;
    case 'templates': return `<div class="${cls}">${lab(f)}<textarea class="in" data-k="${k}" data-tpl="1" rows="4" placeholder="{привітання} {виконавець} — {назва} 🎧&#10;---&#10;Музика на вечір 🌙">${esc((v || []).join('\n---\n'))}</textarea>${helpH(f)}</div>`;
    case 'order': return `<div class="${cls}"><details class="more"><summary>${esc(f.label)}${changed(k) ? ' <i>· змінено</i>' : ''}</summary><div class="ord" style="margin-top:6px">${(v || []).map((p, i) => { const o = f.options.find(x => x[0] === p);
      return `<div><span>${i + 1}</span>${esc(o ? o[1] : p)}<button data-ord="${i}" data-d="-1" ${i === 0 ? 'disabled' : ''}>↑</button><button data-ord="${i}" data-d="1" ${i === v.length - 1 ? 'disabled' : ''}>↓</button></div>`; }).join('')}</div>
      ${changed(k) ? `<button class="tb ghost" data-reset="${k}" style="margin-top:6px">↺ Порядок за замовчуванням</button>` : ''}</details></div>`;
    case 'rubrics': { const fo = X.rubric_folders || []; if (!fo.length) return `<div class="${cls}"><div class="note">Створи в папці music підпапку (напр. retro чи lofi) і поклади туди пісні — тут з'явиться вибір.</div></div>`;
      return `<div class="${cls}"><div class="grid7">${WD.map((d, i) => `<span>${d}</span><select class="in" data-k="${k}" data-rub="${i}"><option value="">—</option>${fo.map(x => `<option${(v || {})[i] === x ? ' selected' : ''}>${esc(x)}</option>`).join('')}</select>`).join('')}</div></div>`; }
  }
  return '';
}
function res(rows) { const ic = {ok: '✅', warn: '⚠️', bad: '❌'}; return `<div class="res">${rows.map(r => `<div><span>${ic[r[0]] || '•'}</span><b>${esc(r[1])}</b><span>${esc(r[2])}</span></div>`).join('')}</div>`; }
function custom(n) {
  const x = X;
  switch (n) {
    case 'health': return x.health.map(h => `<div class="hl-row"><span class="${h[0] === 'ok' ? 'ok' : h[0] === 'bad' ? 'bd' : 'wr'}">${h[0] === 'ok' ? '✓' : h[0] === 'bad' ? '✕' : '!'}</span><div><b>${esc(h[1])}</b><span>${esc(h[2])}</span></div>${h[0] !== 'ok' && h[3] !== 'home' ? `<button class="tb" data-go="${h[3]}">Налаштувати →</button>` : ''}</div>`).join('');
    case 'bot': return `<div class="kv"><span>Токен</span><b>${x.bot.has_token ? esc(x.bot.mask) : 'не заповнено'}</b><span>Канал</span><b>${esc(x.bot.channel || 'не заповнено')}</b></div>
      ${x.bot.ok ? '' : `<div class="note bd" style="margin-bottom:8px">⚠ ${esc(x.bot.problem)}</div>`}
      <div class="row"><input class="in" id="b_tok" placeholder="${x.bot.has_token ? 'Новий токен (порожньо — лишити)' : '123456789:AAH…'}" style="flex:1.4;min-width:200px"><input class="in" id="b_ch" placeholder="${esc(x.bot.channel || '@канал або t.me/…')}" style="flex:1;min-width:140px"></div>
      <div class="row"><button class="tb acc" data-a="bot_save">Перевірити й зберегти</button>${x.bot.ok ? '<button class="tb" data-a="bot_check">🔌 Перевірити зв\'язок</button>' : ''}</div>${local.bot ? res(local.bot) : ''}`;
    case 'testch': return `<div class="row"><input class="in" id="t_ch" placeholder="@мій_тестовий_канал" value="${esc(x.test)}" style="flex:1"><button class="tb acc" data-a="test_save">Зберегти</button>
      ${x.test ? '<button class="tb" data-a="test_check">🔌</button><button class="tb red" data-a="test_clear">Прибрати</button>' : ''}</div>${local.test ? res(local.test) : ''}`;
    case 'tgacc': return `<div class="note" style="color:var(--text);margin-bottom:6px">${x.tg.ok ? '✅ Підключено.' : '⚪ ' + esc(x.tg.msg)}</div>`;
    case 'sigpreview': return `<div class="lab" style="margin-top:6px">Так виглядатиме під піснею:</div><div class="sigp">${x.sig || '<span class="note">без підпису</span>'}</div>
      ${x.sig_btns.length ? `<div class="btns">${x.sig_btns.map(t => `<span>${esc(t)}</span>`).join('')}</div>` : ''}
      ${x.bot.suggest && x.bot.suggest !== V.sig_url ? `<div class="row" style="margin-top:8px"><button class="tb" data-a="use_link" data-u="${esc(x.bot.suggest)}">🔗 Підставити посилання на мій канал</button></div>` : ''}`;
    case 'capvars': return `<details class="more"><summary>✨ Змінні для підпису</summary><div class="kv" style="margin-top:6px">${x.capvars.map(([a, b]) => `<span><code>${esc(a)}</code></span><b style="font-weight:400">${esc(b)}</b>`).join('')}</div></details>`;
    case 'ab': return x.ab ? `<div class="note">📊 ${esc(x.ab)}</div>` : '';
    case 'profiles': return `${x.profiles.names.map(n => `<div class="row" style="justify-content:space-between;background:var(--bg);border-radius:9px;padding:5px 6px 5px 12px"><span>${n === x.profiles.active ? '● ' : ''}${esc(n)}</span><span class="row" style="margin:0">
        <button class="tb" data-a="profile_apply" data-n="${esc(n)}" ${n === x.profiles.active ? 'disabled' : ''}>Застосувати</button><button class="tb red" data-a="profile_del" data-n="${esc(n)}">✕</button></span></div>`).join('')}
      <div class="row" style="margin-top:8px"><input class="in" id="p_name" placeholder="Назва, напр. Відпустка" style="flex:1"><button class="tb acc" data-a="profile_save">Зберегти поточні</button></div>`;
    case 'spotify': return V.spotify_enabled ? `<div class="row" style="margin-top:4px"><span class="note" style="flex:1">Папка spotify · пісень: ${x.spotify.n}</span><button class="tb" data-a="open_spotify">📂 Відкрити</button><button class="tb" data-a="spotify_fill" title="Скопіювати пісні з усіх уже опублікованих постів">📤 З архіву</button></div>` : '';
    case 'cover': return `<div class="row">${x.cover ? `<img class="img" src="${BASE + x.cover}">` : ''}<div class="row" style="flex:1;margin:0"><button class="tb" data-a="up_cover">${x.cover ? 'Замінити' : '🖼 Завантажити обкладинку'}</button>${x.cover ? '<button class="tb red" data-a="rm_cover">Прибрати</button>' : ''}
      <div class="note" style="flex-basis:100%">${x.cover ? (V.tag_cover_mode === 'replace' && V.tag_auto ? 'Ставиться в кожну нову пісню.' : 'Збережено, але не ставиться: обери «Ставити мою».') : 'Без своєї обкладинки пісні лишаться зі своїми.'}</div></div></div>`;
    case 'covergal': { if (!local.cg) { if (!local.cgLoading) { local.cgLoading = 1; api('act', {a: 'cover_previews', fresh: false}).then(j => { local.cgLoading = 0; if (j && j.ok) { local.cg = j; drawMain(); } }); }
        return '<div class="note">Готую зразки…</div>'; }
      const it = local.cg.items, main = it.filter(x => x[0] !== 'season'), sea = it.filter(x => x[0] === 'season'), cur = V.cover_style;
      const btn = (x, sel) => `<button class="${sel ? 'on' : ''}" data-setv="cover_style" data-v="${esc(x[0])}" title="Обрати"><img src="${x[3]}" alt=""><b>${esc(x[1])}</b>${x[2] ? `<span>${esc(x[2])}</span>` : ''}</button>`;
      return `<div class="note" style="margin-bottom:8px">Рамка ставиться сама на обкладинку кожної пісні — твою (якщо «Ставити мою») або власну картинку пісні: кругла біля пісні в Telegram, квадратна — у підсумку тижня.</div>
        ${local.cg.own ? '' : '<div class="note" style="margin-bottom:8px">Своєї обкладинки ще немає — показую на зразку.</div>'}
        <div class="cg">${main.map(x => btn(x, cur === x[0])).join('')}<div class="sep">Сезонне кільце${cur === 'season' ? ' · обрано' : ''} — як буде в різні пори й на свята</div>${sea.map(x => btn(x, cur === 'season')).join('')}</div>`; }
    case 'songtools': return `${(V.audio_loudnorm || V.audio_trim) && !x.ffmpeg ? '<div class="note wr">⚠ Потрібен ffmpeg: winget install ffmpeg</div>' : ''}<div class="row" style="margin-top:6px"><button class="tb" data-a="tag_queue" title="Застосувати поточні налаштування до пісень, уже доданих у чергу">🔄 Обробити пісні в черзі</button><button class="tb" data-a="fix_songs" title="Пісні, які Telegram показує як файл (усередині не MP3), — перекодувати">🩺 Перевірити пісні черги</button></div>`;
    case 'ffmpeg': return x.ffmpeg ? '<div class="note ok">✓ ffmpeg є</div>' : '<div class="note wr">⚠ ffmpeg не знайдено, стискати нічим. Встанови: winget install ffmpeg</div>';
    case 'logo': return `<div class="row">${x.logo ? `<img class="img" src="${BASE + x.logo}" style="object-fit:contain">` : ''}<button class="tb" data-a="up_logo">${x.logo ? 'Замінити' : '🏷 Завантажити логотип'}</button>${x.logo ? '<button class="tb red" data-a="rm_logo">Прибрати</button>' : '<span class="note">PNG з прозорим тлом — найкраще.</span>'}</div>`;
    case 'notifytest': return `<div class="row" style="margin-top:6px"><button class="tb" data-a="notify_test" ${V.notify_chat_id ? '' : 'disabled'}>📨 Тестове сповіщення</button></div>`;
    case 'digest': return `<div class="row" style="margin-top:6px"><button class="tb" data-a="digest_now" ${V.notify_chat_id ? '' : 'disabled'}>📨 Надіслати зараз</button></div>`;
    case 'chat': { const st = {running: 'працює ✅', starting: 'запускається…', error: 'помилка ❌', off: 'вимкнено'};
      return `<div class="kv" style="margin-top:6px"><span>Стан</span><b>${esc(st[x.chat.state] || x.chat.state)}${x.chat.detail ? ' · ' + esc(x.chat.detail) : ''}</b>${x.chat.user ? `<span>Бот</span><b><a style="color:var(--tg);cursor:pointer" data-url="https://t.me/${esc(x.chat.user)}">@${esc(x.chat.user)}</a></b>` : ''}</div>
      <details class="more"><summary>Що вміє бот</summary><div class="kv" style="margin-top:6px">${x.chat.cmds.map(([c, d]) => `<span><code>/${esc(c)}</code></span><b style="font-weight:400">${esc(d)}</b>`).join('')}</div></details>`; }
    case 'pair': return `<div class="note" style="color:var(--text)">Відправ своєму боту: <code>/start ${esc(x.chat.code)}</code> <button class="tb ghost" data-a="pair_new">🔄 Новий код</button></div><div class="note" style="margin-top:4px">Мають доступ: ${esc(x.chat.ids.join(', ') || 'нікого')}</div>`;
    case 'qnow': return `${local.q ? `<div class="sigp" style="margin-top:6px;white-space:pre-wrap">${esc(local.q.text)}</div><div class="note">Питань у вибраних жанрах: ${local.q.count}</div>` : ''}
      <div class="row" style="margin-top:6px"><button class="tb" data-a="q_sample">👁 Приклад</button><button class="tb" data-a="q_now" ${x.bot.ok ? '' : 'disabled'}>📨 Надіслати зараз</button></div>`;
    case 'weekly': return `<div class="row" style="margin-top:6px"><button class="tb" data-a="weekly_try" ${x.bot.ok ? '' : 'disabled'}>🧪 Пробний — ${x.test ? 'у тестовий канал' : 'мені в чат'}</button></div>`;
    case 'palette': return `<div class="lab" style="margin-top:4px">Колір</div><div class="pal">${x.presets.map(([n, l, d]) => `<button class="${x.preset === n ? 'on' : ''}" data-pre="${esc(n)}"><i style="background:${V.mode === 'dark' ? d : l}"></i>${esc(n)}</button>`).join('')}
      <button class="${x.preset === 'Власна' ? 'on' : ''}" style="position:relative"><i style="background:${esc(x.accent)}"></i>Свій<input type="color" id="accent" value="${esc(x.accent)}" style="position:absolute;inset:0;opacity:0;cursor:pointer"></button></div>`;
    case 'backgrounds': return `<div class="bgs">${x.bgs.map(([k, l, h]) => `<button class="${V.bg_style === k ? 'on' : ''}" data-bg="${k}">${esc(l)}<span>${esc(h)}</span></button>`).join('')}</div>
      ${V.bg_style === 'photo' ? `<div class="row" style="margin-top:8px"><button class="tb" data-a="up_photo">${x.photo ? 'Замінити фото' : '🖼 Обрати фото'}</button>${x.photo ? '<button class="tb red" data-a="rm_photo">Прибрати фото</button>' : '<span class="note">Поки фото немає, показується «Сяйво».</span>'}</div>` : ''}
      ${V.bg_style === 'neon' ? `<div class="chips" style="margin-top:8px">${x.neon_presets.map(([n, a, b]) => `<button class="opt" data-neon="${esc(a)}|${esc(b)}"><span style="display:inline-block;width:28px;height:8px;border-radius:4px;background:linear-gradient(90deg,${a},${b});margin-right:6px"></span>${esc(n)}</button>`).join('')}</div>` : ''}`;
    case 'tours': return x.tours_seen ? '<div class="row" style="margin-top:6px"><button class="tb" data-a="tours_reset">↺ Показати всі підказки знову</button></div>' : '';
    case 'disk': return `${local.disk ? `<div class="kv">${local.disk.map(([a, b]) => `<span>${esc(a)}</span><b>${esc(b)}</b>`).join('')}</div>` : ''}<div class="row"><button class="tb" data-a="disk">💽 Що скільки займає</button><button class="tb" data-a="clean_now" title="Тимчасові файли, старі журнали, архів за правилами вище">🧹 Прибрати зараз</button><button class="tb" data-a="open_folder">📂 Папка програми</button></div>`;
    case 'cloud': return V.cloud_on ? `<div class="note" style="margin-top:4px">${x.cloud.found.length ? 'Знайдено: ' + esc(x.cloud.found.map(c => c[0]).join(', ')) + '. ' : 'Хмарних папок не знайдено — вкажи свою. '}${x.cloud.last ? 'Остання копія: ' + esc(x.cloud.last) : ''}</div>
      ${!V.cloud_dir && x.cloud.found.length ? `<div class="row" style="margin-top:6px">${x.cloud.found.map(([n, p]) => `<button class="tb" data-setv="cloud_dir" data-v="${esc(p)}">${esc(n)}</button>`).join('')}</div>` : ''}<div class="row" style="margin-top:6px"><button class="tb" data-a="cloud_now" ${V.cloud_dir ? '' : 'disabled'}>☁ Скопіювати зараз</button></div>` : '';
    case 'autostart': return x.auto.supported ? `${x.auto.stray.length ? `<div class="note bd">⚠ У «Автозавантаженні» лежить копія програми (${esc(x.auto.stray.join(', '))}) — через неї при вході в Windows помилка «Failed to load Python DLL». <button class="tb acc" data-a="stray">Прибрати</button></div>` : ''}
      <div class="fl"><div class="swr" data-a="autostart_t"><span class="lt">Запускати разом із Windows</span><span class="tg${x.auto.on ? ' on' : ''}"></span></div><div class="help">Через 10–20 секунд після входу. Без цього після перезавантаження ПК пости не вийдуть, поки не відкриєш програму.</div></div>
      <div class="fl"><div class="lab">🖥 Ярлик на робочому столі — одразу на сторінку</div><div class="row"><select class="in" id="sc_page" style="width:200px">${pageOpts().map(([p, l]) => `<option value="${p}">${esc(l)}</option>`).join('')}</select><button class="tb" data-a="shortcut">Створити ярлик</button></div></div>` : '<div class="note">Автозапуск доступний лише у Windows.</div>';
    case 'pin': return x.pin ? `<div class="note ok" style="margin-bottom:6px">✓ PIN поставлено.</div><div class="row"><input type="password" class="in" id="pin_cur" placeholder="Поточний PIN" style="width:150px"><button class="tb red" data-a="pin_off">Зняти PIN</button></div>`
      : `<div class="row"><input type="password" class="in" id="pin1" placeholder="Новий PIN (4–12 цифр)" style="width:170px" inputmode="numeric"><input type="password" class="in" id="pin2" placeholder="Ще раз" style="width:120px" inputmode="numeric"><button class="tb acc" data-a="pin_set">Поставити</button></div>`;
    case 'phone': return !x.pin ? '<div class="note">Спершу постав PIN (вище): без нього з мережі панель не відкривається.</div>'
      : V.lan_access ? (x.lan.open ? (x.lan.url ? `<div class="row" style="align-items:flex-start"><div class="qr">${x.lan.qr}</div><div style="flex:1"><code>${esc(x.lan.url)}</code><div class="note" style="margin-top:6px">Наведи камеру телефона на код або введи адресу. Панель попросить PIN.</div></div></div>` : '<div class="note wr">ПК зараз не в мережі.</div>')
        : '<div class="note">Залишився крок: перезапусти програму (трей → «Вийти» і знову). Windows може спитати дозвіл — дозволь для «Приватних мереж».</div>') : '';
    case 'selfcheck': return `<div class="row"><button class="tb acc" data-a="selfcheck">🩺 Перевірити все</button><button class="tb" data-a="fix_all" title="Папки, тимчасові файли, зайва копія з автозавантаження, планувальник">Виправити, що можна</button><button class="tb" data-a="resources">📊 Ресурси</button></div>
      ${local.check ? res(local.check) : ''}${local.fixed ? `<div class="res">${local.fixed.length ? local.fixed.map(([o, t]) => `<div><span>${o ? '✅' : '⚠️'}</span><b>${o ? '' : 'Потрібна твоя дія:'}</b><span>${esc(t)}</span></div>`).join('') : '<div><span>✅</span><b>Нічого виправляти</b><span></span></div>'}</div>` : ''}
      ${local.res ? `<div class="kv" style="margin-top:8px">${local.res.map(([a, b, c]) => `<span>${esc(a)}</span><b style="font-weight:400">${esc(b)}${c ? ' · ' + esc(c) : ''}</b>`).join('')}</div>` : ''}`;
    case 'update': return `<div class="row"><button class="tb acc" data-a="up_zip">⬆️ Обрати архів оновлення (.zip)</button>${x.upd_last ? '<button class="tb" data-a="upd_back">↩ Відкотити останнє</button>' : ''}</div>
      ${upd ? `<div class="note" style="margin-top:8px;color:var(--text)">Буде замінено: ${upd.replace.length}${upd.replace.length ? ' (' + esc(upd.replace.slice(0, 8).join(', ')) + (upd.replace.length > 8 ? ' …' : '') + ')' : ''}${upd.add.length ? ' · нових: ' + esc(upd.add.join(', ')) : ''}${upd.skipped ? ' · пропущено: ' + upd.skipped : ''}</div>
        <div class="row" style="margin-top:6px"><button class="tb acc" data-a="upd_apply">Оновити</button><button class="tb" data-a="upd_cancel">Скасувати</button></div>` : ''}
      ${x.upd_last ? `<div class="note" style="margin-top:6px">Останнє оновлення: ${esc(x.upd_last.slot.replace('_', ' '))} · файлів: ${x.upd_last.n}</div>` : ''}`;
    case 'backup': return `<div class="lab">Налаштування у файл (без токена й каналу)</div><div class="row"><button class="tb" data-a="export">⬇ Зберегти у файл</button><button class="tb" data-a="up_json">♻ Відновити з файлу</button></div>
      ${x.daily.length ? `<div class="lab" style="margin-top:12px">Щоденні копії (програма робить сама)</div><div class="row"><select class="in" id="daily" style="width:220px">${x.daily.map(([d, p]) => `<option value="${esc(p)}">${esc(d)}</option>`).join('')}</select><button class="tb" data-a="daily_restore">Відновити цей день</button></div>` : ''}
      <div class="lab" style="margin-top:12px">📦 Повна копія — налаштування, реклама, обкладинка й фон одним архівом</div>
      <div class="row"><label class="row" style="margin:0;cursor:pointer"><input type="checkbox" id="bk_sec"> <span class="note" style="color:var(--text)">з токеном і ключами Telegram</span></label><input type="password" class="in" id="bk_pw" placeholder="Пароль (раджу)" style="width:150px"><button class="tb" data-a="full_backup">Зробити копію</button><button class="tb" data-a="up_full">♻ Відновити повну</button></div>
      <div class="note" style="margin-top:4px">Файл копії з'явиться в папці програми. Пароль ніде не зберігається.</div>
      <div class="row" style="margin-top:14px">${local.reset ? '<span class="note" style="color:var(--text)">Скинути ВСІ налаштування до стандартних?</span><button class="tb redfill" data-a="reset_all">Так, скинути</button><button class="tb" data-a="reset_no">Ні</button>' : '<button class="tb red" data-a="reset_ask">🧹 Скинути всі налаштування</button>'}</div>`;
    case 'move': return `<div class="note" style="color:var(--text);line-height:1.6">1. Тут: «Повна копія» (вище) з токеном і паролем.<br>2. Скопіюй усю папку програми (на флешку чи в хмару); «done» можна не брати.<br>3. На новому ПК: запусти MusicLF.exe → Налаштування → Система → «Відновити повну» → пароль.<br>4. Тут програму після переїзду закрий, щоб два ПК не публікували одне й те саме.</div>`;
  }
  return '';
}
function pageOpts() { for (const s of SC) for (const c of s.cards) for (const f of c.fields) if (f.key === 'menu_order') return f.options; return []; }
function searchHtml() {
  const w = q.toLowerCase().split(/\s+/).filter(Boolean), out = [];
  SC.forEach(s => s.cards.forEach((c, i) => { const items = [[c.title, c.hint]].concat(c.fields.map(f => [f.label, f.help]));
    items.forEach(([l, h], n) => { const t = (l + ' ' + (h || '') + ' ' + c.title).toLowerCase(); if (w.every(x => t.includes(x))) out.push([s, i, l, n ? c.title : '']); }); }));
  const seen = new Set(), uniq = out.filter(r => { const k = r[0].id + r[1] + r[2]; if (seen.has(k)) return false; seen.add(k); return true; }).slice(0, 30);
  return `<div class="head"><div><h1>Пошук</h1><p>«${esc(q)}» — знайдено: ${uniq.length}</p></div></div>` + (uniq.length ? `<div class="sres">${uniq.map(([s, i, l, c]) => `<button data-sgo="${s.id}" data-c="${i}"><b>${esc(l)}</b><span>${s.icon} ${esc(s.title)}${c ? ' › ' + esc(c) : ''}</span></button>`).join('')}</div>` : '<div class="void">Нічого не знайдено — спробуй інше слово.</div>');
}
/* ---------- події ---------- */
let pick = null;
function chooseFile(accept, cb) { pick = cb; const f = $('file'); f.accept = accept; f.click(); }
$('file').onchange = e => { const fl = e.target.files[0]; e.target.value = ''; if (!fl || !pick) return; const fr = new FileReader(); fr.onload = () => pick(fr.result, fl); fr.readAsDataURL(fl); };
function bindMain() {
  const m = $('main');
  m.onclick = async e => { const t = e.target;
    const sg = t.closest('[data-sgo]'); if (sg) return go(sg.dataset.sgo, +sg.dataset.c);
    const rs = t.closest('[data-reset]'); if (rs) { e.stopPropagation(); const j = await api('reset', {keys: [rs.dataset.reset]}); take(j); drawNav(); drawMain(); return; }
    const sw = t.closest('[data-sw]'); if (sw) return set(sw.dataset.sw, !V[sw.dataset.sw]);
    const sgm = t.closest('[data-seg]'); if (sgm) return set(sgm.dataset.seg, JSON.parse(sgm.dataset.v));
    const sv = t.closest('[data-setv]'); if (sv) { const k = sv.dataset.setv, val = sv.dataset.v; return set(k, typeof V[k] === 'number' ? +val : val); }
    const mu = t.closest('[data-multi]'); if (mu) { const k = mu.dataset.multi, o = mu.dataset.v, cur = (V[k] || []).slice(); const i = cur.indexOf(o); if (i >= 0) cur.splice(i, 1); else cur.push(o); return set(k, cur); }
    const tr = t.closest('[data-trm]'); if (tr) { const k = tr.dataset.trm; return set(k, (V[k] || []).filter(x => x !== tr.dataset.v)); }
    const ta = t.closest('[data-tadd]'); if (ta) { const k = ta.dataset.tadd, v = $('ta_' + k).value; if (!v) { toast('Обери час'); return; } return set(k, [...new Set([...(V[k] || []), v])].sort()); }
    const od = t.closest('[data-ord]'); if (od) { const k = 'menu_order', l = V[k].slice(), i = +od.dataset.ord, j = i + +od.dataset.d; [l[i], l[j]] = [l[j], l[i]]; return set(k, l); }
    const go_ = t.closest('[data-go]'); if (go_) return go(go_.dataset.go);
    const pre = t.closest('[data-pre]'); if (pre) return act('preset', {name: pre.dataset.pre});
    const bg = t.closest('[data-bg]'); if (bg) return act('bg', {key: bg.dataset.bg});
    const ne = t.closest('[data-neon]'); if (ne) { const [c1, c2] = ne.dataset.neon.split('|'); return act('neon', {c1, c2}); }
    const u = t.closest('[data-url]'); if (u) return api('act', {a: 'openurl', url: u.dataset.url, fresh: false});
    if (t.closest('[data-a]') && t.closest('[data-a]').dataset.a === 'secreset') { const s = SC.find(x => x.id === sec); const j = await api('reset', {keys: secChanged(s)}); take(j); drawNav(); drawMain(); return; }
    const b = t.closest('[data-a]'); if (!b) return; const a = b.dataset.a;
    if (a === 'bot_save') { const j = await act('bot_save', {token: $('b_tok').value, channel: $('b_ch').value}, false); local.bot = j && j.results; drawNav(); drawMain(); }
    else if (a === 'bot_check') { b.disabled = true; const j = await api('act', {a: 'bot_check', fresh: false}); local.bot = j && j.results; drawMain(); }
    else if (a === 'test_check') { b.disabled = true; const j = await api('act', {a: 'bot_check', which: 'test', fresh: false}); local.test = j && j.results; drawMain(); }
    else if (a === 'test_save') act('test_save', {channel: $('t_ch').value}); else if (a === 'test_clear') act('test_save', {channel: ''});
    else if (a === 'use_link') act('use_link', {url: b.dataset.u});
    else if (a === 'up_cover') chooseFile('image/*', d => { local.cg = null; act('cover', {data: d}); }); else if (a === 'rm_cover') { local.cg = null; act('cover', {}); }
    else if (a === 'up_logo') chooseFile('image/*', d => act('logo', {data: d})); else if (a === 'rm_logo') act('logo', {});
    else if (a === 'up_photo') chooseFile('image/*', d => act('bgphoto', {data: d})); else if (a === 'rm_photo') act('bgphoto', {});
    else if (a === 'profile_save') act('profile_save', {name: $('p_name').value});
    else if (a === 'profile_apply' || a === 'profile_del') act(a, {name: b.dataset.n});
    else if (a === 'q_sample') { const j = await api('act', {a: 'q_sample', fresh: false}); if (j && j.ok) { local.q = j; drawMain(); } }
    else if (a === 'autostart_t') act('autostart', {on: !X.auto.on});
    else if (a === 'shortcut') act('shortcut', {page: $('sc_page').value});
    else if (a === 'pin_set') act('pin_set', {p1: $('pin1').value, p2: $('pin2').value});
    else if (a === 'pin_off') act('pin_off', {cur: $('pin_cur').value});
    else if (a === 'selfcheck') { b.disabled = true; b.textContent = 'Перевіряю… (до пів хвилини)'; const j = await api('act', {a: 'selfcheck', fresh: false}); if (j && j.ok) { const o = {bad: 0, warn: 1, ok: 2}; local.check = j.results.sort((p, r) => o[p[0]] - o[r[0]]); } drawMain(); }
    else if (a === 'fix_all') { const j = await act('fix_all', {}, false); local.fixed = j && j.fixed; drawMain(); }
    else if (a === 'resources') { const j = await api('act', {a: 'resources', fresh: false}); local.res = j && j.rows; drawMain(); }
    else if (a === 'disk') { b.disabled = true; const j = await api('act', {a: 'disk', fresh: false}); local.disk = j && j.rows; drawMain(); }
    else if (a === 'up_zip') chooseFile('.zip', async d => { const j = await api('act', {a: 'upd_preview', data: d, fresh: false}); if (j && j.ok && !j.same) { upd = Object.assign(j, {data: d}); drawMain(); } });
    else if (a === 'upd_apply') { const d = upd.data; upd = null; act('upd_apply', {data: d}); } else if (a === 'upd_cancel') { upd = null; drawMain(); }
    else if (a === 'up_json') chooseFile('.json', d => act('import', {data: d}, true).then(() => api('state').then(j => { take(j); draw(); })));
    else if (a === 'daily_restore') act('daily_restore', {path: $('daily').value}).then(() => api('state').then(j => { take(j); draw(); }));
    else if (a === 'full_backup') act('full_backup', {secrets: $('bk_sec').checked, pw: $('bk_pw').value});
    else if (a === 'up_full') { const pw = $('bk_pw').value; chooseFile('.zip,.mlfbak', d => act('full_restore', {data: d, pw})); }
    else if (a === 'reset_ask') { local.reset = 1; drawMain(); } else if (a === 'reset_no') { local.reset = 0; drawMain(); }
    else if (a === 'reset_all') { local.reset = 0; act('reset_all').then(() => api('state').then(j => { take(j); draw(); })); }
    else act(a);
  };
  m.onchange = e => { const t = e.target, k = t.dataset.k; if (t.id === 'accent') return act('accent', {color: t.value}); if (!k) return;
    if (t.dataset.sel) return set(k, JSON.parse(t.value));
    if (t.dataset.num) { let n = +t.value; const fl = SC.flatMap(s => s.cards.flatMap(c => c.fields)).find(x => x.key === k); if (fl) n = Math.max(fl.min, Math.min(fl.max, n)); return set(k, n); }
    if (t.dataset.idx !== undefined) { const l = (V[k] || []).slice(); l[+t.dataset.idx] = t.value; return set(k, l); }
    if (t.dataset.g !== undefined) { const o = Object.assign({}, V[k] || {}); if (t.value.trim()) o[t.dataset.g] = t.value; else delete o[t.dataset.g]; return set(k, o); }
    if (t.dataset.rub !== undefined) { const o = Object.assign({}, V[k] || {}); if (t.value) o[t.dataset.rub] = t.value; else delete o[t.dataset.rub]; return set(k, o); }
    if (t.dataset.tpl) return set(k, t.value.split(/\n\s*-{3,}\s*\n/).map(x => x.trim()).filter(Boolean));
    if (t.dataset.txt) { if (t.value !== V[k]) return set(k, t.value); } };
  m.oninput = e => { const t = e.target; if (t.type === 'range') { const fl = SC.flatMap(s => s.cards.flatMap(c => c.fields)).find(x => x.key === t.dataset.k); const b = $('rv_' + t.dataset.k); if (b) b.textContent = t.value + ((fl && fl.unit) || ''); } };
  m.onkeydown = e => { if (e.key === 'Enter' && e.target.tagName === 'INPUT' && (e.target.dataset.txt || e.target.dataset.num)) e.target.blur();
    if (e.key === 'Enter' && e.target.id && e.target.id.startsWith('ta_')) { const b = document.querySelector(`[data-tadd="${e.target.id.slice(3)}"]`); if (b) b.click(); } };
}
function fit() {
  try { const fe = window.frameElement; if (!fe) return; const z = fe.getBoundingClientRect().height / Math.max(1, fe.offsetHeight) || 1;
    const h = Math.max(560, Math.min(1400, (W.innerHeight - 28) / z));
    W.document.documentElement.style.setProperty('--mlf-fit-h', Math.round(h) + 'px'); } catch (e) {}
}
W.addEventListener('resize', fit); setInterval(fit, 1500);
(async () => { const j = await api('state'); if (j && j.schema) { take(j); if (GOTO) lset('sec', GOTO); draw(); } else $('app').innerHTML = '<div class="void">Не вдалося завантажити. Онови сторінку.</div>'; })();
</script></body></html>"""
