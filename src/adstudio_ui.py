"""Вікно «Реклама» (HTML/JS). Логіка — adstudio.py."""

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { --bg: #182533; --fill: #202b36; --text: #f5f5f5; --muted: #7f91a4; --line: rgba(255,255,255,.08); --accent: #5288c1; --on: #fff;
  __VARS__ --warn: #e5a03a; --bad: #e5484d; --good: #3fb67b; --tg: #2aabee; --chat: #0e1621; --bub: #182533; }
.light { --chat: #c9d7e3; --bub: #ffffff; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text); overflow: hidden; -webkit-font-smoothing: antialiased;
  font: 13.5px/1.35 'Segoe UI Variable Text', 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; user-select: none; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; }
input, textarea, select { font: inherit; color: var(--text); }
svg { width: 16px; height: 16px; fill: currentColor; flex: none; }
.app { height: calc(100vh - 6px); min-height: 560px; display: grid; grid-template-rows: auto 1fr; background: var(--bg); border-radius: 14px;
  border: 1px solid var(--line); overflow: hidden; position: relative; }
.top { display: flex; align-items: center; gap: 8px 14px; padding: 10px 14px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.stat { display: flex; align-items: baseline; gap: 5px; color: var(--muted); font-size: 12.5px; white-space: nowrap; }
.stat b { color: var(--text); font-size: 15px; font-weight: 600; font-variant-numeric: tabular-nums; }
.stat.good b { color: var(--good); } .stat.bad b { color: var(--bad); } .stat.warn b { color: var(--warn); }
.grow { flex: 1; }
.tb { display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 30px; padding: 0 11px; border-radius: 8px; color: var(--muted); white-space: nowrap; }
.tb:hover { background: var(--fill); color: var(--text); }
.tb.solid { background: var(--fill); color: var(--text); } .tb.solid:hover { background: color-mix(in srgb, var(--text) 10%, var(--fill)); }
.tb.acc { background: var(--accent); color: var(--on); font-weight: 600; } .tb.acc:hover { filter: brightness(1.08); }
.tb.big { height: 38px; padding: 0 18px; font-size: 14px; border-radius: 10px; }
.tb.red { color: var(--bad); } .tb.red:hover { background: color-mix(in srgb, var(--bad) 14%, transparent); }
.tb.redfill { background: var(--bad); color: #fff; font-weight: 600; }
.tb[disabled] { opacity: .4; cursor: default; pointer-events: none; }
.seg { display: inline-flex; background: var(--fill); border-radius: 8px; padding: 2px; flex-wrap: wrap; }
.seg button { height: 26px; padding: 0 11px; border-radius: 6px; color: var(--muted); font-size: 12.5px; white-space: nowrap; }
.seg button.on { background: var(--bg); color: var(--text); box-shadow: 0 1px 2px rgba(0,0,0,.25); font-weight: 600; }
.q { background: var(--fill); border: 0; border-radius: 8px; height: 30px; padding: 0 11px; outline: none; width: 190px; }
.q:focus, .field:focus, textarea:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.main { display: grid; grid-template-columns: minmax(300px, 30%) 1fr; min-height: 0; }
.list { border-right: 1px solid var(--line); overflow-y: auto; padding: 4px 6px 10px; min-height: 0; }
::-webkit-scrollbar { width: 8px; } ::-webkit-scrollbar-thumb { background: var(--line); border-radius: 8px; }
.day { display: flex; align-items: center; gap: 8px; padding: 12px 8px 6px; color: var(--muted); font-size: 11.5px; font-weight: 600;
  text-transform: uppercase; letter-spacing: .05em; position: sticky; top: -4px; background: var(--bg); z-index: 2; }
.day::after { content: ""; flex: 1; height: 1px; background: var(--line); }
.day.att { color: var(--bad); } .day.live { color: var(--good); }
.row { display: grid; grid-template-columns: 46px 1fr auto; gap: 10px; align-items: center; padding: 7px 8px; border-radius: 10px; cursor: pointer; position: relative; }
.row:hover { background: color-mix(in srgb, var(--fill) 70%, transparent); }
.row.sel { background: var(--fill); } .row.sel::before { content: ""; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 3px; background: var(--accent); }
.th { width: 46px; height: 46px; border-radius: 9px; background: var(--fill) center / cover; display: flex; align-items: center; justify-content: center; color: var(--muted); font-size: 18px; }
.row.new .th { background: color-mix(in srgb, var(--accent) 22%, transparent); color: var(--accent); }
.txt { min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.txt b { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.txt span { color: var(--muted); font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.when { text-align: right; font-variant-numeric: tabular-nums; font-size: 12.5px; color: var(--accent); white-space: nowrap; }
.when.dim { color: var(--muted); } .when.bad { color: var(--bad); } .when.good { color: var(--good); }
.badges { display: flex; gap: 4px; justify-content: flex-end; margin-top: 3px; }
.bd { font-size: 10.5px; font-weight: 700; border-radius: 6px; padding: 1px 6px; white-space: nowrap; }
.bd.acc { background: color-mix(in srgb, var(--accent) 20%, transparent); color: var(--accent); }
.bd.bad { background: color-mix(in srgb, var(--bad) 20%, transparent); color: var(--bad); }
.bd.warn { background: color-mix(in srgb, var(--warn) 20%, transparent); color: var(--warn); }
.bd.good { background: color-mix(in srgb, var(--good) 20%, transparent); color: var(--good); }
.bd.mute { background: var(--fill); color: var(--muted); }
.money-ok { color: var(--good); } .money-no { color: var(--warn); }
/* ---- деталі ---- */
.detail { display: grid; grid-template-columns: minmax(0, 1fr) minmax(300px, 390px); min-height: 0; }
.ed { overflow-y: auto; padding: 14px 18px 0; min-height: 0; display: flex; flex-direction: column; }
.pv { border-left: 1px solid var(--line); overflow-y: auto; min-height: 0; background: var(--chat); display: flex; flex-direction: column; }
.dhead { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
.dhead h2 { font-size: 17px; font-weight: 650; margin-right: 4px; }
.acts { display: flex; gap: 6px; flex-wrap: wrap; margin-left: auto; align-items: center; }
.sec { background: color-mix(in srgb, var(--fill) 60%, transparent); border-radius: 12px; padding: 11px 12px; margin-bottom: 10px; }
.sec.bad { background: color-mix(in srgb, var(--bad) 12%, transparent); }
.sec.good { background: color-mix(in srgb, var(--good) 10%, transparent); }
.stt { display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: 11.5px; text-transform: uppercase; letter-spacing: .05em; margin-bottom: 8px; font-weight: 600; }
.stt .grow { flex: 1; } .stt i { font-style: normal; text-transform: none; letter-spacing: 0; font-weight: 500; }
.tools { display: flex; gap: 2px; flex-wrap: wrap; margin-bottom: 6px; align-items: center; }
.tool { min-width: 30px; height: 28px; padding: 0 7px; border-radius: 7px; color: var(--muted); font-size: 13px; }
.tool:hover { background: var(--bg); color: var(--text); }
.tsep { width: 1px; height: 18px; background: var(--line); margin: 0 4px; }
select.field { padding-right: 6px; }
textarea { width: 100%; min-height: 170px; max-height: 420px; resize: vertical; background: var(--bg); border: 0; border-radius: 9px; padding: 10px 12px;
  outline: none; line-height: 1.5; user-select: text; font-size: 14px; }
.count { font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }
.count.warn { color: var(--warn); } .count.bad { color: var(--bad); font-weight: 600; }
.linkbar { display: flex; gap: 6px; align-items: center; margin-top: 8px; background: var(--bg); border-radius: 9px; padding: 6px 6px 6px 10px; flex-wrap: wrap; }
.linkbar b { font-weight: 600; max-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.msgs { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; }
.msgs div { font-size: 12.5px; line-height: 1.4; } .msgs .e { color: var(--bad); } .msgs .w { color: var(--warn); }
.chips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.lchip { display: inline-flex; gap: 6px; align-items: center; font-size: 12px; background: var(--bg); border-radius: 7px; padding: 3px 8px; max-width: 100%; }
.lchip b { font-weight: 600; } .lchip span { color: var(--accent); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 220px; }
.lchip.bad span { color: var(--bad); }
.row2 { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.row2 + .row2 { margin-top: 8px; }
.field { background: var(--bg); border: 0; border-radius: 8px; height: 32px; padding: 0 9px; outline: none; color-scheme: dark; min-width: 0; }
.light .field { color-scheme: light; }
.field.wide { flex: 1; min-width: 140px; }
.note { font-size: 12px; color: var(--muted); line-height: 1.45; }
.drop { border: 1.5px dashed var(--line); border-radius: 10px; padding: 16px; text-align: center; color: var(--muted); cursor: pointer; font-size: 12.5px; }
.drop:hover, .drop.over { border-color: var(--accent); color: var(--text); background: color-mix(in srgb, var(--accent) 8%, transparent); }
.pic { display: flex; gap: 12px; align-items: center; }
.pic img { width: 92px; height: 92px; object-fit: cover; border-radius: 9px; background: var(--bg); }
.btnrow { display: grid; grid-template-columns: 1fr 1.3fr 30px; gap: 6px; margin-top: 6px; }
.pre { display: flex; gap: 6px; flex-wrap: wrap; }
.pre button { padding: 6px 11px; border-radius: 9px; background: var(--bg); font-size: 12.5px; color: var(--muted); display: flex; flex-direction: column; align-items: flex-start; gap: 1px; }
.pre button b { color: var(--text); font-weight: 600; font-size: 13px; }
.pre button.on { box-shadow: 0 0 0 1.5px var(--accent); background: color-mix(in srgb, var(--accent) 14%, var(--bg)); }
.sw { display: inline-flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; padding: 4px 0; }
.sw i { width: 30px; height: 18px; border-radius: 9px; background: var(--line); position: relative; transition: background .15s; flex: none; }
.sw i::after { content: ""; position: absolute; left: 2px; top: 2px; width: 14px; height: 14px; border-radius: 50%; background: #fff; transition: transform .15s; }
.sw.on i { background: var(--accent); } .sw.on i::after { transform: translateX(12px); }
.sw.dis { opacity: .45; pointer-events: none; }
.strip { position: relative; height: 40px; margin: 10px 0 2px; }
.strip .ax { position: absolute; left: 0; right: 0; top: 16px; height: 6px; border-radius: 3px; background: var(--bg); }
.strip .tk { position: absolute; top: 26px; font-size: 10px; color: var(--muted); transform: translateX(-50%); }
.strip .mk { position: absolute; top: 13px; width: 12px; height: 12px; border-radius: 50%; transform: translateX(-50%); border: 2px solid var(--bg); }
.strip .mk.post { background: var(--accent); } .strip .mk.tg { background: var(--tg); } .strip .mk.ad { background: var(--warn); }
.strip .me { position: absolute; top: 4px; width: 3px; height: 30px; border-radius: 2px; background: var(--text); transform: translateX(-50%); box-shadow: 0 0 0 3px color-mix(in srgb, var(--text) 18%, transparent); }
.strip .zone { position: absolute; top: 14px; height: 10px; border-radius: 5px; background: color-mix(in srgb, var(--text) 14%, transparent); transform: translateX(-50%); }
.legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: 11.5px; color: var(--muted); }
.legend i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 4px; vertical-align: -1px; }
.near { margin-top: 6px; font-size: 12.5px; line-height: 1.45; } .near .w { color: var(--warn); } .near .ok { color: var(--good); }
.foot { position: sticky; bottom: 0; background: var(--bg); padding: 10px 0 14px; margin-top: auto; display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
  border-top: 1px solid var(--line); z-index: 3; }
.foot .note { flex: 1; min-width: 160px; }
.ask { display: inline-flex; gap: 6px; align-items: center; background: color-mix(in srgb, var(--accent) 14%, transparent); border-radius: 10px; padding: 4px 4px 4px 12px; font-size: 13px; }
.ask.red { background: color-mix(in srgb, var(--bad) 12%, transparent); }
.kv { display: grid; grid-template-columns: auto 1fr; gap: 6px 14px; font-size: 13px; align-items: baseline; }
.kv span { color: var(--muted); } .kv b { font-weight: 600; }
.big-n { font-size: 26px; font-weight: 700; font-variant-numeric: tabular-nums; }
/* ---- прев'ю Telegram ---- */
.tgh { display: flex; align-items: center; gap: 10px; padding: 10px 14px; background: var(--bg); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 2; }
.av { width: 36px; height: 36px; border-radius: 50%; background: linear-gradient(135deg, var(--accent), color-mix(in srgb, var(--accent) 50%, #000)); color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 700; }
.tgh b { display: block; font-weight: 600; } .tgh span { font-size: 12px; color: var(--muted); }
.chat { padding: 18px 14px 24px; flex: 1; display: flex; flex-direction: column; justify-content: flex-end; }
.bub { background: var(--bub); border-radius: 14px 14px 14px 4px; overflow: hidden; max-width: 100%; box-shadow: 0 1px 1px rgba(0,0,0,.18); user-select: text; }
.bub img { display: block; width: 100%; max-height: 420px; object-fit: cover; }
.bt { padding: 8px 11px 4px; font-size: 14px; line-height: 1.42; word-wrap: break-word; color: var(--text); }
.bt a { color: var(--tg); text-decoration: none; cursor: pointer; } .bt a:hover { text-decoration: underline; }
.bt b, .bt strong { font-weight: 700; } .bt code { font-family: Consolas, monospace; font-size: 13px; background: color-mix(in srgb, var(--text) 8%, transparent); padding: 0 3px; border-radius: 4px; }
.bt blockquote { border-left: 3px solid var(--tg); padding: 2px 0 2px 9px; margin: 3px 0; background: color-mix(in srgb, var(--tg) 9%, transparent); border-radius: 0 6px 6px 0; }
.bt .sp { background: color-mix(in srgb, var(--text) 40%, transparent); color: transparent; border-radius: 4px; cursor: pointer; transition: color .2s, background .2s; }
.bt .sp.open { background: transparent; color: inherit; }
.bt.empty { color: var(--muted); font-style: italic; }
.wp { margin: 2px 11px 6px; border-left: 3px solid var(--tg); padding: 3px 9px; font-size: 12.5px; background: color-mix(in srgb, var(--tg) 8%, transparent); border-radius: 0 6px 6px 0; }
.wp b { color: var(--tg); display: block; }
.meta { text-align: right; font-size: 11.5px; color: var(--muted); padding: 0 10px 6px; }
.ib { display: flex; flex-direction: column; gap: 3px; margin-top: 3px; }
.ib a { display: block; text-align: center; padding: 9px; border-radius: 9px; background: color-mix(in srgb, var(--bub) 70%, transparent); color: var(--text); font-weight: 600;
  font-size: 13px; cursor: pointer; backdrop-filter: blur(6px); position: relative; }
.ib a::after { content: "↗"; position: absolute; right: 8px; top: 4px; font-size: 10px; color: var(--muted); }
.pvnote { font-size: 11.5px; color: var(--muted); text-align: center; padding: 0 14px 14px; }
.void { height: 100%; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 10px; color: var(--muted); text-align: center; padding: 30px; }
.void b { color: var(--text); font-size: 16px; }
.job { position: absolute; inset: 0; background: color-mix(in srgb, var(--bg) 80%, transparent); backdrop-filter: blur(3px); z-index: 40; display: flex; align-items: center; justify-content: center; }
.jbox { width: 400px; background: var(--bg); border: 1px solid var(--line); border-radius: 14px; padding: 20px 22px; box-shadow: 0 24px 60px -16px rgba(0,0,0,.6); }
.jbox h3 { font-size: 15px; margin-bottom: 6px; } .jbox p { color: var(--muted); font-size: 12.5px; display: flex; gap: 10px; align-items: center; }
.spin { width: 18px; height: 18px; border-radius: 50%; border: 2.5px solid var(--line); border-top-color: var(--accent); animation: sp .8s linear infinite; }
@keyframes sp { to { transform: rotate(360deg); } }
.toast { position: absolute; left: 50%; bottom: 22px; transform: translateX(-50%); background: var(--text); color: var(--bg); padding: 10px 16px; border-radius: 10px;
  font-size: 13px; z-index: 50; opacity: 0; pointer-events: none; transition: opacity .2s; max-width: 80%; }
.toast.show { opacity: 1; } .toast.error { background: var(--bad); color: #fff; } .toast.warn { background: var(--warn); color: #1b1b1b; }
.warnbar { background: color-mix(in srgb, var(--warn) 14%, transparent); color: var(--text); font-size: 12.5px; padding: 7px 14px; border-bottom: 1px solid var(--line); }
@media (max-width: 1360px) { .detail { grid-template-columns: minmax(0, 1fr) 300px; } .main { grid-template-columns: minmax(270px, 28%) 1fr; } }
@media (max-width: 1060px) { .detail { display: block; overflow-y: auto; } .ed { overflow: visible; min-height: 0; } .pv { border-left: 0; border-top: 1px solid var(--line); overflow: visible; min-height: 380px; } }
@media (max-width: 820px) { .main { grid-template-columns: 1fr; grid-template-rows: 260px 1fr; } .list { border-right: 0; border-bottom: 1px solid var(--line); } }
</style></head><body>
<div class="app" id="app"><div class="void">Завантажую…</div></div>
<input type="file" id="file" accept="image/*" style="display:none">
<script>
const PORT = __PORT__, KEY = __KEY__, REFRESH = __REFRESH__, MODE = __MODE__;
const W = window.parent, $ = id => document.getElementById(id);
const HOST = (() => { try { return W.location.hostname || '127.0.0.1'; } catch (e) { return '127.0.0.1'; } })();
const BASE = 'http://' + (HOST.includes(':') ? '[' + HOST + ']' : HOST) + ':' + PORT;
if (MODE === 'light') document.body.classList.add('light');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const LS = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const lget = (k, d) => { try { const v = LS && LS.getItem('mlf_as_' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LS && LS.setItem('mlf_as_' + k, JSON.stringify(v)); } catch (e) {} };
const WD = ['неділя', 'понеділок', 'вівторок', 'середа', 'четвер', "п'ятниця", 'субота'];
const MON = ['січень', 'лютий', 'березень', 'квітень', 'травень', 'червень', 'липень', 'серпень', 'вересень', 'жовтень', 'листопад', 'грудень'];
const ST = {scheduled: 'заплановано', sending: 'відправляється', sent: 'опубліковано', error: 'помилка', missed: 'пропущено'};
const NEAR = 30;
let S = null, sel = lget('sel', 'new'), flt = lget('flt', 'all'), q = '', ask = null, pollT = null;
let F = null, Fid = null, dirty = false, chk = null, chkT = null, draftT = null, linkSel = null, custom = false, clearAsk = false;
const pv = {};  // id -> результат check (для прев'ю опублікованих)

async function api(op, extra = {}) {
  try { const r = await fetch(BASE + '/j/' + KEY + '/as', {method: 'POST', body: JSON.stringify(Object.assign({op}, extra))}); const j = await r.json();
    if (j.note) toast(j.note); if (j.ok === false && j.msg) toast(j.msg, 'error'); return j; }
  catch (e) { toast('Програма не відповідає — онови сторінку', 'error'); return null; }
}
function toast(t, kind) { let el = document.querySelector('.toast'); if (!el) { el = document.createElement('div'); $('app').appendChild(el); }
  el.className = 'toast ' + (kind || ''); el.textContent = t; requestAnimationFrame(() => el.classList.add('show'));
  clearTimeout(el._h); el._h = setTimeout(() => el.classList.remove('show'), kind === 'error' ? 6000 : 3800); }
function refreshApp() { try { const b = W.document.querySelector('.st-key-' + REFRESH + ' button'); if (b) b.click(); } catch (e) {} }
async function act(op, extra = {}, refresh) { const j = await api(op, extra); if (j && j.items) { merge(j, true); if (refresh) refreshApp(); } return j; }

/* ---------- дати ---------- */
const pad = n => String(n).padStart(2, '0');
const isoOf = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + 'T' + pad(d.getHours()) + ':' + pad(d.getMinutes());
const dOf = v => new Date(v.length === 16 ? v + ':00' : v);
function dayLabel(k) { const d = new Date(k + 'T00:00'), t = new Date(); t.setHours(0, 0, 0, 0);
  const diff = Math.round((d - t) / 864e5), dm = pad(d.getDate()) + '.' + pad(d.getMonth() + 1);
  return (diff === 0 ? 'Сьогодні' : diff === 1 ? 'Завтра' : diff === -1 ? 'Вчора' : WD[d.getDay()]) + ' · ' + dm; }
function human(v) { if (!v) return ''; const d = dOf(v), t = new Date(); const diff = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date(t).setHours(0, 0, 0, 0)) / 864e5);
  return (diff === 0 ? 'сьогодні' : diff === 1 ? 'завтра' : diff === -1 ? 'вчора' : pad(d.getDate()) + '.' + pad(d.getMonth() + 1)) + ' о ' + v.slice(11, 16); }
function until(v) { const m = Math.round((dOf(v) - new Date()) / 6e4); if (m < 1) return 'зараз';
  if (m < 60) return 'через ' + m + ' хв'; if (m < 1440) return 'через ' + Math.floor(m / 60) + ' год ' + (m % 60 ? m % 60 + ' хв' : ''); return 'через ' + Math.round(m / 1440) + ' дн'; }
const money = n => (Math.round(n * 100) / 100).toLocaleString('uk-UA') + ' грн';

/* ---------- форма ---------- */
function freeSlot(fromIso, own) {
  let d = fromIso ? dOf(fromIso) : new Date(Date.now() + 60 * 6e4); d.setSeconds(0, 0);
  d.setMinutes(Math.ceil(d.getMinutes() / 15) * 15);
  const busy = (S ? S.busy : []).filter(b => b.id !== own).map(b => +dOf(b.dt));
  for (let i = 0; i < 4 * 24 * 10; i++, d = new Date(+d + 15 * 6e4)) {
    if (d < Date.now() + 5 * 6e4) continue; const h = d.getHours(); if (h < 9 || h > 22) continue;
    if (!busy.some(t => Math.abs(t - d) < NEAR * 6e4)) return isoOf(d); }
  return isoOf(d);
}
function blank() { const s = freeSlot(null); return {text: '', photo: '', photo_u: '', buttons: [], preview: false, silent: false, pin: true, unpin: 1, del: 24,
  target: 'main', mode: 'later', date: s.slice(0, 10), time: s.slice(11, 16), client: '', price: '', paid: false, note: ''}; }
function fromItem(a) { const w = a.when && dOf(a.when) > new Date() ? a.when : freeSlot(null, a.id);
  return {text: a.source, photo: a.photo, photo_u: a.photo_u, buttons: JSON.parse(JSON.stringify(a.buttons)), preview: a.preview, silent: a.silent, pin: a.pin,
    unpin: a.unpin, del: a.del, target: a.target, mode: 'later', date: w.slice(0, 10), time: w.slice(11, 16), client: a.client, price: a.price, paid: a.paid, note: a.note}; }
function cur() { return sel === 'new' ? null : (S.items.find(x => x.id === sel) || null); }
const editable = a => !a || ['scheduled', 'error', 'missed'].includes(a.status);
function loadForm(force) {
  const a = cur(); const id = a ? a.id : 'new';
  if (!force && Fid === id && F) return;
  Fid = id; dirty = false; chk = null; linkSel = null; ask = null; clearAsk = false;
  if (!a) { F = Object.assign(blank(), S.draft || {}); if (!F.date || dOf(F.date + 'T' + (F.time || '12:00')) < new Date()) { const s = freeSlot(null); F.date = s.slice(0, 10); F.time = s.slice(11, 16); } }
  else F = editable(a) ? fromItem(a) : null;
  custom = F ? !presetOf(F) : false;
  if (F || a) runCheck(true);
}
function presetOf(f) { return (S.presets || []).find(p => p[2] === !!f.pin && (p[2] ? p[3] === +f.unpin : true) && p[4] === +f.del) || null; }
function touch(structural) {
  dirty = true;
  if (sel === 'new') { clearTimeout(draftT); draftT = setTimeout(() => api('draft', {form: F}), 600); }
  clearTimeout(chkT); chkT = setTimeout(() => runCheck(), 220);
  if (structural) drawDetail(); else { updWhen(); updFoot(); }
}
async function runCheck(now) {
  const a = cur(); const form = F || (a ? {text: a.source, photo: a.photo, buttons: a.buttons} : null); if (!form) return;
  const id = Fid, j = await api('check', {form});
  if (!j || Fid !== id) return; if (F) chk = j; else pv[id] = j; updPreview(); updMsgs(); updFoot();
}

/* ---------- стан ---------- */
function merge(j, sync) {
  const wasJob = S && S.job; S = j;
  if (j.sel) { sel = j.sel; lset('sel', sel); Fid = null; dirty = false; }
  if (sel !== 'new' && !S.items.find(x => x.id === sel)) { sel = 'new'; Fid = null; }
  const editing = F && (dirty || document.activeElement && ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName));
  if (sync && editing && Fid === (cur() ? cur().id : 'new') && !j.sel) { drawTop(); drawList(); }
  else { loadForm(!!j.sel); draw(); }
  if (wasJob && !S.job && S.msg) { toast(S.msg.text, S.msg.kind); api('seen'); refreshApp(); Fid = null; loadForm(); draw(); }
  const jw = $('jobw'); if (jw) jw.innerHTML = S.job ? `<div class="job"><div class="jbox"><h3>${esc(S.job.label)}</h3><p><span class="spin"></span>${esc(S.job.step || '')}</p></div></div>` : '';
  clearTimeout(pollT); if (S.job) pollT = setTimeout(async () => { const k = await api('state'); if (k && k.items) merge(k, true); }, 800);
}
function groups() {
  const f = q.toLowerCase(), m = a => !f || (a.title + ' ' + a.source + ' ' + a.client + ' ' + a.note).toLowerCase().includes(f);
  const it = S.items.filter(m);
  return {att: it.filter(a => a.group === 'att'), up: it.filter(a => a.group === 'up').sort((a, b) => a.when.localeCompare(b.when)),
    live: it.filter(a => a.group === 'live').sort((a, b) => b.sent_at.localeCompare(a.sent_at)),
    arch: it.filter(a => a.group === 'archive').sort((a, b) => b.sent_at.localeCompare(a.sent_at))};
}
function fmtLabel(a) { const p = (S.presets || []).find(x => x[2] === a.pin && (x[2] ? x[3] === a.unpin : true) && x[4] === a.del);
  if (p && p[0] === 'plain') return ''; if (p) return p[1]; return (a.pin ? '📌' + (a.unpin || '∞') : '') + (a.del ? '/' + a.del : ''); }

/* ---------- малювання ---------- */
function draw() {
  if (!S) return;
  $('app').innerHTML = `<div id="top"></div><div class="main"><div class="list" id="list"></div><section class="detail" id="detail"></section></div><div id="jobw"></div>`;
  $('app').style.gridTemplateRows = 'auto 1fr';
  drawTop(); drawList(); drawDetail(); fit();
}
function drawTop() {
  const G = groups(), M = S.money;
  $('top').innerHTML = `<div class="top">
    <div class="stat"><b>${G.up.length}</b>заплановано</div><div class="stat good"><b>${G.live.length}</b>зараз у каналі</div>
    ${G.att.length ? `<div class="stat bad"><b>${G.att.length}</b>не вийшли</div>` : ''}
    <div class="stat" title="Реклама, що вийшла або вийде цього місяця, з вказаною ціною"><b>${money(M.month)}</b>${MON[new Date().getMonth()]}${M.month ? ` · оплачено ${money(M.paid)}` : ''}</div>
    ${M.debt ? `<div class="stat warn" title="Опублікована реклама без позначки «оплачено»"><b>${money(M.debt)}</b>ще не оплатили</div>` : ''}
    <span class="grow"></span>
    <span class="seg">${[['all', 'Усі'], ['up', 'Заплановані'], ['live', 'У каналі'], ['arch', 'Архів'], ['trash', 'Кошик' + (S.trash.length ? ' · ' + S.trash.length : '')]]
      .map(([k, l]) => `<button data-f="${k}" class="${flt === k ? 'on' : ''}">${l}</button>`).join('')}</span>
    <input class="q" id="q" placeholder="Пошук: текст, замовник" value="${esc(q)}">
    <button class="tb acc" id="newad">＋ Нова реклама</button></div>
    ${S.configured ? '' : `<div class="warnbar">⚠ ${esc(S.problem)}: Налаштування → Бот і канал. Скласти й запланувати можна вже зараз, публікація — після налаштування.</div>`}`;
  $('top').querySelectorAll('[data-f]').forEach(b => b.onclick = () => { flt = b.dataset.f; lset('flt', flt); drawTop(); drawList(); });
  $('q').oninput = e => { q = e.target.value; drawList(); };
  $('newad').onclick = () => pick('new');
}
function row(a) {
  const th = a.photo_u ? `style="background-image:url('${BASE + a.photo_u}')"` : '';
  let when = '', cls = '';
  if (a.status === 'scheduled') { when = a.when.slice(11, 16); }
  else if (a.status === 'sent') { when = a.sent_at.slice(8, 10) + '.' + a.sent_at.slice(5, 7); cls = a.group === 'live' ? ' good' : ' dim'; }
  else { when = ST[a.status]; cls = ' bad'; }
  const fl = fmtLabel(a), sub = [a.client, a.price ? (a.price.replace(/\s*грн$/i, '') + ' грн' + (a.paid ? ' ✓' : '')) : ''].filter(Boolean).join(' · ');
  const b = [];
  if (a.status === 'sent' && a.pinned) b.push('<span class="bd good">📌</span>');
  if (a.status === 'sent' && a.delete_at) b.push(`<span class="bd mute" title="Зникне з каналу">🗑 ${a.delete_at.slice(11, 16)}</span>`);
  if (a.status === 'sent' && a.deleted_at) b.push('<span class="bd mute">прибрано</span>');
  if (a.status !== 'sent' && fl) b.push(`<span class="bd acc">${esc(fl)}</span>`);
  if (a.target === 'test') b.push('<span class="bd warn">тест</span>');
  if (a.price && !a.paid) b.push('<span class="bd warn" title="Ще не оплачено">борг</span>');
  if (a.views) b.push(`<span class="bd mute">👁 ${a.views}</span>`);
  return `<div class="row${a.id === sel ? ' sel' : ''}" data-id="${esc(a.id)}"><div class="th" ${th}>${th ? '' : '📣'}</div>
    <div class="txt"><b>${esc(a.title)}</b><span>${esc(sub || a.note || (a.buttons.length ? 'кнопок: ' + a.buttons.length : ' '))}</span></div>
    <div><div class="when${cls}">${esc(when)}</div><div class="badges">${b.join('')}</div></div></div>`;
}
function drawList() {
  const G = groups(); let h = '';
  if (flt === 'trash') {
    h = S.trash.length ? '<div class="day">Кошик · зберігається 7 днів</div>' + S.trash.map(t => `<div class="row" style="cursor:default"><div class="th">🗑</div>
      <div class="txt"><b>${esc(t.label)}</b><span>ще ${t.days} дн.</span></div><button class="tb solid" data-restore="${esc(t.slot)}">↩ Відновити</button></div>`).join('')
      : '<div class="void">Кошик порожній</div>';
  } else {
    const draftTxt = (sel === 'new' && F ? F.text : (S.draft || {}).text || '').trim();
    if (flt === 'all' || flt === 'up') h += `<div class="row new${sel === 'new' ? ' sel' : ''}" data-id="new"><div class="th">＋</div><div class="txt"><b>${draftTxt ? 'Чернетка' : 'Нова реклама'}</b>
      <span>${esc(draftTxt.split('\n')[0].replace(/[*_~|+`]/g, '') || 'склади пост і обери час')}</span></div><div></div></div>`;
    if (G.att.length && (flt === 'all' || flt === 'up')) h += '<div class="day att">Не вийшли — потрібна дія</div>' + G.att.map(row).join('');
    if (flt === 'all' || flt === 'up') { let prev = null; G.up.forEach(a => { const k = a.when.slice(0, 10); if (k !== prev) { h += `<div class="day">${esc(dayLabel(k))}</div>`; prev = k; } h += row(a); }); }
    if ((flt === 'all' || flt === 'live') && G.live.length) h += '<div class="day live">Зараз у каналі</div>' + G.live.map(row).join('');
    if (flt === 'arch' || (flt === 'all' && G.arch.length)) { let prev = null; G.arch.slice(0, flt === 'arch' ? 300 : 40).forEach(a => { const k = a.sent_at.slice(0, 7);
      if (k !== prev) { h += `<div class="day">Архів · ${MON[+k.slice(5, 7) - 1]} ${k.slice(0, 4)}</div>`; prev = k; } h += row(a); }); }
    if (flt === 'live' && !G.live.length) h += '<div class="void">Зараз у каналі реклами немає</div>';
    if (flt === 'arch' && !G.arch.length) h += '<div class="void">Архів порожній</div>';
  }
  const l = $('list'), st = l.scrollTop; l.innerHTML = h; l.scrollTop = st;
  l.onclick = e => { const r = e.target.closest('[data-restore]'); if (r) return act('restore', {slot: r.dataset.restore}, true);
    const x = e.target.closest('.row[data-id]'); if (x) pick(x.dataset.id); };
}
function pick(id) {
  if (id === sel && id !== 'new') return;
  if (dirty && sel !== 'new' && !confirm('Зміни не збережено. Перейти?')) return;
  if (sel === 'new' && F) api('draft', {form: F});
  sel = id; lset('sel', sel); if (flt === 'trash') { flt = 'all'; lset('flt', flt); drawTop(); }
  Fid = null; loadForm(); drawList(); drawDetail();
  const r = document.querySelector('.row.sel'); if (r) r.scrollIntoView({block: 'nearest'});
}
function drawDetail() {
  const a = cur(), d = $('detail'); if (!d) return;
  if (sel !== 'new' && !a) { d.innerHTML = '<div class="void">Обери рекламу ліворуч</div>'; return; }
  const keep = $('ed') ? $('ed').scrollTop : 0, fid = document.activeElement && document.activeElement.id,
    selS = document.activeElement && document.activeElement.selectionStart, selE = document.activeElement && document.activeElement.selectionEnd;
  d.innerHTML = `<div class="ed" id="ed">${F ? editor(a) : sentView(a)}</div><div class="pv" id="pv"></div>`;
  $('ed').scrollTop = keep;
  if (fid && $(fid)) { const e = $(fid); e.focus(); try { if (selS != null) e.setSelectionRange(selS, selE); } catch (x) {} }
  updPreview(); updMsgs(); updWhen(); updFoot(); bindDetail();
  if (a && a.status === 'sent' && S.tg_ok && a.link && !pv['v' + a.id]) { pv['v' + a.id] = 1; api('views', {id: a.id}).then(j => { if (j && j.items) { S = j; drawList(); if (sel === a.id) drawDetail(); } }); }
}
function sw(id, on, label, dis, tip) { return `<label class="sw${on ? ' on' : ''}${dis ? ' dis' : ''}" data-sw="${id}" title="${esc(tip || '')}"><i></i>${label}</label>`; }
function hoursOpts(list, val, zero) { return list.map(n => `<option value="${n}"${+val === n ? ' selected' : ''}>${n ? 'через ' + n + ' год' + (n === 47 ? ' (максимум)' : '') : zero}</option>`).join(''); }
function editor(a) {
  const f = F, isNew = !a, pr = presetOf(f);
  const head = isNew ? '<h2>Нова реклама</h2>' : `<h2>Реклама ${a.when ? 'на ' + esc(human(a.when)) : ''}</h2><span class="bd ${a.status === 'scheduled' ? 'acc' : 'bad'}">${ST[a.status]}</span>`;
  const del = isNew ? '' : (ask === 'del' ? `<span class="ask red">У кошик? Вона не вийде. <button class="tb redfill" data-a="delyes">Так</button><button class="tb" data-a="askno">Ні</button></span>`
    : '<button class="tb red" data-a="del" title="У кошик (7 днів можна відновити)">🗑 Видалити</button>');
  const err = a && a.error ? `<div class="sec bad"><div class="stt" style="color:var(--bad)">⚠ Чому не вийшла</div><div class="note" style="color:var(--text)">${esc(a.error)}${a.retry_at ? ` · спробую ще раз о ${a.retry_at.slice(11, 16)} (спроба ${a.tries} з 3)` : ''}</div></div>` : '';
  const tpl = (S.templates || []).map(([k], i) => `<option value="${i}">${esc(k)}</option>`).join('');
  const btns = f.buttons.map((b, i) => `<div class="btnrow"><input class="field" data-bt="${i}" maxlength="64" placeholder="Напис" value="${esc(b.text)}">
    <input class="field" data-bu="${i}" placeholder="@канал або https://…" value="${esc(b.url)}"><button class="tb" data-a="brm" data-i="${i}" title="Прибрати">✕</button></div>`).join('');
  const pic = f.photo_u ? `<div class="pic"><img src="${BASE + f.photo_u}" alt=""><div class="row2"><button class="tb solid" data-a="pick">Замінити</button><button class="tb red" data-a="nopic">Прибрати</button>
      <span class="note">З картинкою текст — до ${S.caption_limit} символів.</span></div></div>`
    : `<div class="drop" id="drop">🖼 Перетягни картинку сюди, встав (Ctrl+V) або <u>обери файл</u><br><span style="font-size:11.5px">необов'язково · JPG, PNG, WEBP</span></div>`;
  const presets = (S.presets || []).map(p => `<button data-pre="${p[0]}" class="${!custom && pr && pr[0] === p[0] ? 'on' : ''}"><b>${esc(p[1])}</b><span>${p[0] === 'plain' ? 'без закріплення' : p[2] ? (p[3] ? 'закріп ' + p[3] + ' год' : 'закріп назавжди') + (p[4] ? ', зникне через ' + p[4] : '') : 'зникне через ' + p[4] + ' год'}</span></button>`).join('')
    + `<button data-pre="custom" class="${custom || !pr ? 'on' : ''}"><b>Своє</b><span>налаштувати</span></button>`;
  const cust = (custom || !pr) ? `<div class="row2" style="margin-top:10px">${sw('pin', f.pin, '📌 Закріпити')}
      <select class="field" id="unpin" ${f.pin ? '' : 'disabled'} title="Відкріпити">${hoursOpts(S.unpin_h, f.unpin, 'не відкріплювати')}</select>
      <span class="note">прибрати з каналу:</span><select class="field" id="delh" title="Бот може прибрати пост лише протягом 48 год">${hoursOpts(S.del_h, f.del, 'не прибирати')}</select></div>` : '';
  const tgt = S.test ? `<span class="seg">${['main', 'test'].map(k => `<button data-tgt="${k}" class="${f.target === k ? 'on' : ''}">${k === 'test' ? '🧪 ' : ''}${esc(S.names[k])}</button>`).join('')}</span>` : '';
  return `<div class="dhead">${head}<div class="acts">${del}</div></div>${err}
  <div class="sec"><div class="stt">✎ Текст<span class="grow"></span><span class="count" id="count"></span></div>
    <div class="tools"><select class="field" id="tpl" style="height:28px;max-width:190px"><option value="">📋 Шаблон…</option>${tpl}</select><span class="tsep"></span>
      <button class="tool" data-w="**" title="Жирний (Ctrl+B)"><b>B</b></button><button class="tool" data-w="__" title="Курсив (Ctrl+I)"><i>I</i></button>
      <button class="tool" data-w="++" title="Підкреслений (Ctrl+U)"><u>U</u></button><button class="tool" data-w="~~" title="Закреслений"><s>S</s></button>
      <button class="tool" data-w="||" title="Спойлер — розкривається по кліку">▒</button><button class="tool" data-w="\`" title="Моноширинний (зручно для промокоду)">&lt;/&gt;</button>
      <button class="tool" data-a="quote" title="Цитата">❝</button><span class="tsep"></span>
      <button class="tool" data-a="link" title="Зробити виділене посиланням (Ctrl+K)" style="color:var(--accent);font-weight:600">🔗 Посилання</button></div>
    <textarea id="text" placeholder="Встав текст від замовника. Виділи слово — і кнопкою вгорі зроби його жирним чи посиланням.">${esc(f.text)}</textarea>
    <div id="linkbar"></div><div class="chips" id="links"></div><div class="msgs" id="msgs"></div></div>
  <div class="sec"><div class="stt">🖼 Картинка і кнопки</div>${pic}
    ${btns}${f.buttons.length < 3 ? `<div class="row2" style="margin-top:8px"><button class="tb solid" data-a="badd">＋ Кнопка під постом</button>${f.buttons.length ? '' : '<span class="note">наприклад «Підписатися» → @канал</span>'}</div>` : ''}</div>
  <div class="sec"><div class="stt">📌 Формат розміщення<span class="grow"></span><i id="fmtx"></i></div><div class="pre">${presets}</div>${cust}
    <div class="row2" style="margin-top:10px">${sw('silent', f.silent, '🔕 Без звуку', false, 'Підписники отримають сповіщення без звуку')}
      ${sw('preview', f.preview && !f.photo, "Прев'ю посилання", !!f.photo, "Картка сайту чи каналу під текстом (з картинкою не працює)")}</div></div>
  <div class="sec"><div class="stt">🗓 Куди й коли</div>
    <div class="row2">${tgt}<span class="seg"><button data-mode="now" class="${f.mode === 'now' ? 'on' : ''}">🚀 Зараз</button><button data-mode="later" class="${f.mode === 'later' ? 'on' : ''}">🗓 У певний час</button></span>
      ${f.mode === 'later' ? `<input type="date" class="field" id="dd" value="${esc(f.date)}"><input type="time" class="field" id="tt" step="300" value="${esc(f.time)}">
      <button class="tb solid" data-a="free" title="Найближчий час, коли поруч (±${NEAR} хв) немає музичних постів і іншої реклами">✦ Вільне вікно</button>` : ''}</div>
    <div id="when"></div></div>
  <div class="sec"><div class="stt">💼 Замовлення<span class="grow"></span><i>у канал не йде</i></div>
    <div class="row2"><input class="field wide" id="client" placeholder="Замовник (@нік, назва)" value="${esc(f.client)}">
      <input class="field" id="price" placeholder="Ціна, грн" style="width:110px" value="${esc(f.price)}">${sw('paid', f.paid, 'Оплачено')}</div>
    <div class="row2"><input class="field wide" id="note" maxlength="300" placeholder="Нотатка: умови, контакт, що обіцяли…" value="${esc(f.note)}"></div></div>
  <div class="foot" id="foot"></div>`;
}
function sentView(a) {
  const st = a.status === 'sent', live = a.group === 'live';
  const k = [];
  if (a.sent_at) k.push(['Опубліковано', esc(human(a.sent_at)) + ' · ' + esc(a.tname)]);
  if (a.pinned) k.push(['📌 Закріплено', a.unpin_at ? 'відкріпиться ' + esc(human(a.unpin_at)) : 'без строку']);
  if (a.delete_at && !a.deleted_at) k.push(['🗑 Зникне з каналу', esc(human(a.delete_at)) + ' (' + until(a.delete_at) + ')']);
  if (a.deleted_at) k.push(['Прибрано з каналу', esc(human(a.deleted_at))]);
  const acts = [];
  if (a.link) acts.push('<button class="tb solid" data-a="open">↗ Відкрити в Telegram</button>');
  if (a.pinned) acts.push('<button class="tb solid" data-a="unpin">📌 Відкріпити</button>');
  if (a.can_delete) acts.push(ask === 'chan' ? '<span class="ask red">Прибрати пост із каналу? <button class="tb redfill" data-a="chanyes">Так</button><button class="tb" data-a="askno">Ні</button></span>'
    : '<button class="tb red" data-a="chan" title="Бот може це лише 48 год після публікації">Прибрати з каналу</button>');
  acts.push('<button class="tb acc" data-a="again" title="Скопіювати текст, картинку й кнопки в нову рекламу">↻ Повторити</button>');
  return `<div class="dhead"><h2>${live ? 'Зараз у каналі' : st ? 'Вийшла' : ST[a.status]}</h2><span class="bd ${live ? 'good' : 'mute'}">${live ? 'в ефірі' : 'архів'}</span>
    <div class="acts">${ask === 'forget' ? '<span class="ask red">Прибрати лише запис у панелі? <button class="tb redfill" data-a="forgetyes">Так</button><button class="tb" data-a="askno">Ні</button></span>'
      : '<button class="tb" data-a="forget" title="Прибрати запис зі списку. Пост у каналі лишиться.">✕ Зі списку</button>'}</div></div>
    ${a.warning ? `<div class="sec bad"><div class="note" style="color:var(--text)">⚠ ${esc(a.warning)}</div></div>` : ''}
    <div class="sec${live ? ' good' : ''}"><div class="row2" style="align-items:flex-start;gap:24px">
      <div class="kv" style="flex:1">${k.map(([x, y]) => `<span>${x}</span><b>${y}</b>`).join('')}</div>
      <div style="text-align:right"><div class="big-n">${a.views ? a.views.toLocaleString('uk-UA') : '—'}</div><div class="note">переглядів${a.views_at ? '<br>оновлено ' + esc(a.views_at.slice(11, 16)) : (S.tg_ok ? '' : '<br>потрібен Telegram-акаунт')}</div></div></div>
      <div class="row2" style="margin-top:12px">${acts.join('')}</div></div>
    <div class="sec"><div class="stt">💼 Замовлення<span class="grow"></span><i>змінюється й після публікації</i></div>
      <div class="row2"><input class="field wide" id="client" placeholder="Замовник" value="${esc(a.client)}">
        <input class="field" id="price" placeholder="Ціна, грн" style="width:110px" value="${esc(a.price)}">${sw('paid', a.paid, 'Оплачено')}</div>
      <div class="row2"><input class="field wide" id="note" maxlength="300" placeholder="Нотатка" value="${esc(a.note)}"><button class="tb acc" data-a="meta">Зберегти</button></div></div>`;
}
function updPreview() {
  const p = $('pv'); if (!p) return; const a = cur(); const c = F ? chk : (a ? pv[a.id] : null);
  const f = F || (a ? {photo_u: a.photo_u, preview: a.preview, target: a.target, mode: 'later', date: (a.sent_at || a.when || '').slice(0, 10), time: (a.sent_at || a.when || '').slice(11, 16)} : {});
  const name = S.names[f.target || 'main'] || 'Канал', t = f.mode === 'now' ? isoOf(new Date()).slice(11, 16) : (f.time || '');
  const body = c && c.body.trim() ? `<div class="bt">${c.body}</div>` : (f.photo_u ? '' : '<div class="bt empty">Тут з\'явиться рекламний пост</div>');
  const wp = c && f.preview && !f.photo_u && c.links.length ? `<div class="wp"><b>${esc((c.links[0].url.match(/^[a-z]+:\/\/([^/?#]+)/i) || [0, c.links[0].url])[1])}</b>прев'ю сторінки за першим посиланням</div>` : '';
  const ib = c && c.buttons.length ? `<div class="ib">${c.buttons.map(b => `<a data-url="${esc(b.url)}">${esc(b.text)}</a>`).join('')}</div>` : '';
  p.innerHTML = `<div class="tgh"><div class="av">${esc((name.replace(/^@/, '')[0] || 'M').toUpperCase())}</div><div><b>${esc(name)}</b><span>канал · так побачать підписники</span></div></div>
    <div class="chat"><div class="bub">${f.photo_u ? `<img src="${BASE + f.photo_u}" alt="">` : ''}${body}${wp}<div class="meta">👁 ${a && a.views ? a.views : '1,2K'} · ${esc(t)}</div></div>${ib}</div>
    <div class="pvnote">Посилання й кнопки в прев'ю відкриваються — перевір, що ведуть куди треба.</div>`;
  p.onclick = e => { const sp = e.target.closest('.sp'); if (sp) { sp.classList.toggle('open'); return; }
    const u = e.target.closest('[data-url]'); if (u) { e.preventDefault(); api('openurl', {url: u.dataset.url}); } };
}
function updMsgs() {
  if (!F || !$('msgs')) return; const c = chk;
  if (!c) { $('msgs').innerHTML = ''; return; }
  const has = F.text.trim() || F.photo;
  $('msgs').innerHTML = has ? c.errors.map(e => `<div class="e">✕ ${esc(e)}</div>`).join('') + c.warnings.map(w => `<div class="w">⚠ ${esc(w)}</div>`).join('') : '';
  $('links').innerHTML = c.links.map(l => `<span class="lchip${l.ok ? '' : ' bad'}" title="${esc(l.url)}">🔗 <b>${esc(l.label)}</b><span>${l.ok ? esc(l.url) : 'неправильна адреса'}</span></span>`).join('');
  const n = $('count'); if (n) { n.textContent = c.length + ' / ' + c.limit; n.className = 'count' + (c.length > c.limit ? ' bad' : c.length > c.limit * .9 ? ' warn' : ''); }
}
function busyFor(dateStr, own) { return (S.busy || []).filter(b => b.dt.slice(0, 10) === dateStr && b.id !== own); }
function updWhen() {
  const w = $('when'); if (!w || !F) return; const a = cur();
  const pr = presetOf(F), fx = $('fmtx');
  if (fx) fx.textContent = (F.pin ? (F.unpin ? `закріпиться на ${F.unpin} год` : 'закріпиться без строку') : 'без закріплення') + ', ' + (F.del ? `зникне з каналу через ${F.del} год` : 'лишиться в каналі');
  if (F.mode === 'now') { w.innerHTML = `<div class="near">Вийде одразу після підтвердження${S.test ? ' у <b>' + esc(S.names[F.target]) + '</b>' : ''}.</div>`; return; }
  const me = F.date && F.time ? F.date + 'T' + F.time : ''; const B = busyFor(F.date, a ? a.id : null);
  const x = v => { const d = dOf(v); return (d.getHours() * 60 + d.getMinutes()) / 1440 * 100; };
  let h = '<div class="strip"><div class="ax"></div>' + [0, 3, 6, 9, 12, 15, 18, 21, 24].map(t => `<span class="tk" style="left:${t / 24 * 100}%">${pad(t)}</span>`).join('');
  if (me) h += `<div class="zone" style="left:${x(me)}%;width:${NEAR * 2 / 1440 * 100}%"></div>`;
  h += B.map(b => `<span class="mk ${b.kind}" style="left:${x(b.dt)}%" title="${esc(b.dt.slice(11, 16) + ' — ' + b.label)}"></span>`).join('');
  if (me) h += `<span class="me" style="left:${x(me)}%" title="Ця реклама"></span>`;
  h += '</div><div class="legend"><span><i style="background:var(--accent)"></i>пост із черги</span><span><i style="background:var(--tg)"></i>відкладений у Telegram</span><span><i style="background:var(--warn)"></i>інша реклама</span><span><i style="background:var(--text)"></i>ця</span></div>';
  if (me) {
    const past = dOf(me) <= new Date(); const close = B.filter(b => Math.abs(dOf(b.dt) - dOf(me)) < NEAR * 6e4);
    h += '<div class="near">' + (past ? '<div class="w">⚠ Цей час уже минув — обери пізніший або «Зараз».</div>' : `<div>Вийде ${esc(human(me))} (${until(me)}). Програма має бути запущена в цей час.</div>`)
      + close.map(b => { const m = Math.round((dOf(b.dt) - dOf(me)) / 6e4); return `<div class="w">⚠ ${m === 0 ? 'Тоді ж' : Math.abs(m) + ' хв ' + (m > 0 ? 'до' : 'після')} — ${esc(b.label)} о ${b.dt.slice(11, 16)}. Реклама загубиться між постами — краще «✦ Вільне вікно».</div>`; }).join('')
      + (!past && !close.length && B.length ? '<div class="ok">✓ Поруч інших постів немає.</div>' : '') + '</div>';
  }
  w.innerHTML = h;
}
function updFoot() {
  const ft = $('foot'); if (!ft || !F) return; const a = cur(), c = chk;
  const empty = !(F.text.trim() || F.photo), bad = !c || c.errors.length > 0;
  const me = F.date + 'T' + F.time, past = F.mode === 'later' && (!F.date || !F.time || dOf(me) <= new Date());
  let main, why = '';
  if (empty) why = 'Додай текст або картинку.'; else if (bad && c) why = c.errors[0]; else if (past) why = 'Обери час у майбутньому.';
  if (F.mode === 'now') {
    if (!S.configured) why = why || 'Спершу вкажи бота й канал у налаштуваннях.';
    main = ask === 'pub' ? `<span class="ask">Опублікувати в <b>${esc(S.names[F.target] || 'канал')}</b> просто зараз? <button class="tb acc" data-a="pubyes">Так, опублікувати</button><button class="tb" data-a="askno">Ні</button></span>`
      : `<button class="tb acc big" data-a="pub" ${why ? 'disabled' : ''}>🚀 Опублікувати зараз</button>`;
  } else main = `<button class="tb acc big" data-a="save" ${why || (a && !dirty && a.status === 'scheduled') ? 'disabled' : ''}>${a ? (a.status === 'scheduled' ? '💾 Зберегти зміни' : '🗓 Запланувати знову') : '🗓 Запланувати'}</button>`;
  const side = a ? (dirty ? '<button class="tb" data-a="revert">Скасувати зміни</button>' : '')
    : (clearAsk ? '<span class="ask red">Очистити форму? <button class="tb redfill" data-a="clearyes">Так</button><button class="tb" data-a="clearno">Ні</button></span>'
      : (F.text || F.photo || F.client ? '<button class="tb" data-a="clear">🧹 Очистити</button>' : ''));
  ft.innerHTML = main + side + `<span class="note">${esc(why || (a && !dirty && a.status === 'scheduled' && F.mode === 'later' ? 'Змін немає.' : a && a.status !== 'scheduled' && F.mode === 'later' ? 'Підставив найближче вільне вікно — зміни час або натисни «Запланувати знову».' : F.mode === 'later' ? 'Вийде сама в цей час. Пауза черги рекламу не зупиняє.' : ''))}</span>`;
}
/* ---------- дії ---------- */
function wrapSel(mk) {
  const t = $('text'); if (!t) return; let s = t.selectionStart, e = t.selectionEnd, v = t.value;
  while (s < e && /\s/.test(v[s])) s++; while (e > s && /\s/.test(v[e - 1])) e--;
  if (s === e) { toast('Спершу виділи слово чи фразу в тексті'); return; }
  const a = mk.length;
  if (v.slice(s - a, s) === mk && v.slice(e, e + a) === mk) { v = v.slice(0, s - a) + v.slice(s, e) + v.slice(e + a); s -= a; e -= a; }
  else { v = v.slice(0, s) + mk + v.slice(s, e) + mk + v.slice(e); s += a; e += a; }
  t.value = v; F.text = v; t.focus(); t.setSelectionRange(s, e); touch();
}
function quote() {
  const t = $('text'); let s = t.selectionStart, e = t.selectionEnd, v = t.value; s = v.lastIndexOf('\n', s - 1) + 1; const en = v.indexOf('\n', e); e = en < 0 ? v.length : en;
  const block = v.slice(s, e), all = block.split('\n').every(l => l.startsWith('> '));
  const nb = block.split('\n').map(l => all ? l.slice(2) : '> ' + l).join('\n'); t.value = v.slice(0, s) + nb + v.slice(e); F.text = t.value; t.focus(); t.setSelectionRange(s, s + nb.length); touch();
}
function linkStart() {
  const t = $('text'); let s = t.selectionStart, e = t.selectionEnd, v = t.value; while (s < e && /\s/.test(v[s])) s++; while (e > s && /\s/.test(v[e - 1])) e--;
  if (s === e) { toast('Виділи слово чи фразу, яка має стати посиланням'); return; }
  linkSel = [s, e]; const lb = $('linkbar');
  lb.innerHTML = `<div class="linkbar">🔗 <b>«${esc(v.slice(s, e))}»</b> веде на <input class="field wide" id="lurl" placeholder="@канал, t.me/канал або https://сайт"><button class="tb acc" data-a="lok">Готово</button><button class="tb" data-a="lno">✕</button></div>`;
  $('lurl').focus(); $('lurl').onkeydown = ev => { if (ev.key === 'Enter') linkDo(); if (ev.key === 'Escape') { linkSel = null; lb.innerHTML = ''; $('text').focus(); } };
}
function linkDo() {
  const u = ($('lurl').value || '').trim(); if (!u || !linkSel) return; const t = $('text'), v = t.value, [s, e] = linkSel;
  const ins = '[' + v.slice(s, e) + '](' + u + ')'; t.value = v.slice(0, s) + ins + v.slice(e); F.text = t.value; linkSel = null; $('linkbar').innerHTML = ''; t.focus(); t.setSelectionRange(s, s + ins.length); touch();
}
async function addPhoto(file) {
  if (!file || !/^image\//.test(file.type)) { toast('Це не картинка', 'error'); return; }
  toast('Додаю картинку…');
  let data = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(file); });
  if (file.size > 1.5e6 || !/jpe?g|png/.test(file.type)) {
    try { const img = await new Promise((r, j) => { const i = new Image(); i.onload = () => r(i); i.onerror = j; i.src = data; });
      const k = Math.min(1, 2560 / Math.max(img.width, img.height)), c = document.createElement('canvas'); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height); data = c.toDataURL('image/jpeg', .9); } catch (e) {}
  }
  const j = await api('photo', {data}); if (!j || !j.ok) return;
  F.photo = j.path; F.photo_u = j.u; if (F.photo) F.preview = false; touch(true);
}
function bindDetail() {
  const d = $('detail'), a = cur();
  d.onclick = e => {
    const sw_ = e.target.closest('[data-sw]');
    if (sw_) { e.preventDefault(); const k = sw_.dataset.sw;
      if (F) { F[k] = !F[k]; if (k === 'pin' && F.pin && !F.unpin) F.unpin = 0; touch(true); }
      else if (k === 'paid') { sw_.classList.toggle('on'); } return; }
    const w = e.target.closest('[data-w]'); if (w) return wrapSel(w.dataset.w);
    const pre = e.target.closest('[data-pre]'); if (pre) { const p = S.presets.find(x => x[0] === pre.dataset.pre);
      if (p) { custom = false; F.pin = p[2]; F.unpin = p[3]; F.del = p[4]; } else custom = true; touch(true); return; }
    const md = e.target.closest('[data-mode]'); if (md) { F.mode = md.dataset.mode; ask = null; touch(true); return; }
    const tg = e.target.closest('[data-tgt]'); if (tg) { F.target = tg.dataset.tgt; touch(true); return; }
    if (e.target.closest('#drop')) return $('file').click();
    const b = e.target.closest('[data-a]'); if (!b) return; const op = b.dataset.a;
    if (op === 'quote') quote(); else if (op === 'link') linkStart(); else if (op === 'lok') linkDo(); else if (op === 'lno') { linkSel = null; $('linkbar').innerHTML = ''; }
    else if (op === 'pick') $('file').click();
    else if (op === 'nopic') { F.photo = ''; F.photo_u = ''; touch(true); }
    else if (op === 'badd') { F.buttons.push({text: F.buttons.length ? '' : 'Підписатися', url: ''}); touch(true); setTimeout(() => { const x = document.querySelector(`[data-bu="${F.buttons.length - 1}"]`); if (x) x.focus(); }, 0); }
    else if (op === 'brm') { F.buttons.splice(+b.dataset.i, 1); touch(true); }
    else if (op === 'free') { const s = freeSlot(F.date && F.time ? F.date + 'T' + F.time : null, a ? a.id : null); F.date = s.slice(0, 10); F.time = s.slice(11, 16); touch(true); }
    else if (op === 'del' || op === 'chan' || op === 'forget' || op === 'pub') { ask = op; drawDetailKeep(); }
    else if (op === 'askno') { ask = null; drawDetailKeep(); }
    else if (op === 'delyes' || op === 'forgetyes') { ask = null; dirty = false; act('remove', {id: a.id}, true); }
    else if (op === 'chanyes') { ask = null; act('chandel', {id: a.id}, true); }
    else if (op === 'pubyes') { clearTimeout(draftT); ask = null; dirty = false; act('publish', {id: a ? a.id : null, form: F}, true); }
    else if (op === 'save') { clearTimeout(draftT); act('save', {id: a ? a.id : null, form: F}, true); }
    else if (op === 'revert') { Fid = null; loadForm(); drawDetail(); }
    else if (op === 'clear') { clearAsk = true; updFoot(); } else if (op === 'clearno') { clearAsk = false; updFoot(); }
    else if (op === 'clearyes') { F = blank(); dirty = false; clearAsk = false; api('draft', {form: F}); chk = null; drawDetail(); runCheck(); drawList(); }
    else if (op === 'open') api('openlink', {id: a.id});
    else if (op === 'unpin') act('unpin', {id: a.id}, true);
    else if (op === 'again') { api('clone', {id: a.id}).then(j => { if (!j || !j.ok) return; sel = 'new'; lset('sel', sel); Fid = 'new';
      F = Object.assign(blank(), j.form); const s = freeSlot(null); F.date = s.slice(0, 10); F.time = s.slice(11, 16); custom = !presetOf(F); dirty = false; chk = null;
      api('draft', {form: F}); drawList(); drawDetail(); runCheck(); toast('Скопійовано в нову рекламу — обери час.'); }); }
    else if (op === 'meta') { const paid = !!d.querySelector('[data-sw="paid"].on'); act('meta', {id: a.id, client: $('client').value, price: $('price').value, note: $('note').value, paid}); }
  };
  if (!F) return;
  d.oninput = e => { const t = e.target;
    if (t.id === 'text') { F.text = t.value; touch(); }
    else if (['client', 'price', 'note'].includes(t.id)) { F[t.id] = t.value; touch(); }
    else if (t.dataset.bt !== undefined) { F.buttons[+t.dataset.bt].text = t.value; touch(); }
    else if (t.dataset.bu !== undefined) { F.buttons[+t.dataset.bu].url = t.value; touch(); } };
  d.onchange = e => { const t = e.target;
    if (t.id === 'dd') { F.date = t.value; touch(); } else if (t.id === 'tt') { F.time = t.value; touch(); }
    else if (t.id === 'unpin') { F.unpin = +t.value; touch(true); } else if (t.id === 'delh') { F.del = +t.value; touch(true); }
    else if (t.id === 'tpl' && t.value !== '') { const tp = S.templates[+t.value][1]; F.text = F.text.trim() ? F.text.trimEnd() + '\n\n' + tp : tp; touch(true); } };
  const tx = $('text');
  if (tx) { tx.onkeydown = e => { if (!(e.ctrlKey || e.metaKey)) return; const k = e.key.toLowerCase();
      const m = {b: '**', i: '__', u: '++'}[k]; if (m) { e.preventDefault(); wrapSel(m); } else if (k === 'k') { e.preventDefault(); linkStart(); } };
    tx.onpaste = e => { const it = [...(e.clipboardData || {}).items || []].find(i => i.type.startsWith('image/')); if (it) { e.preventDefault(); addPhoto(it.getAsFile()); } }; }
  const dr = $('drop');
  if (dr) { dr.ondragover = e => { e.preventDefault(); dr.classList.add('over'); }; dr.ondragleave = () => dr.classList.remove('over');
    dr.ondrop = e => { e.preventDefault(); dr.classList.remove('over'); addPhoto(e.dataTransfer.files[0]); }; }
}
function drawDetailKeep() { if (F) updFoot(); drawDetail(); }
$('file').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f && F) addPhoto(f); };
document.addEventListener('paste', e => { if (!F || ['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
  const it = [...(e.clipboardData || {}).items || []].find(i => i.type.startsWith('image/')); if (it) { e.preventDefault(); addPhoto(it.getAsFile()); } });
function fit() {
  try { const fe = window.frameElement; if (!fe) return; const z = fe.getBoundingClientRect().height / Math.max(1, fe.offsetHeight) || 1;
    const h = Math.max(560, Math.min(1400, (W.innerHeight - 28) / z));
    W.document.documentElement.style.setProperty('--mlf-fit-h', Math.round(h) + 'px'); } catch (e) {}
}
W.addEventListener('resize', fit); setInterval(fit, 1500);
setInterval(() => { if (F && F.mode === 'later') updWhen(); }, 30000);
setInterval(async () => { if (!S || S.job || ask) return; const j = await api('state'); if (j && j.items) merge(j, true); }, 30000);
window.addEventListener('beforeunload', () => { if (sel === 'new' && F) { try { navigator.sendBeacon(BASE + '/j/' + KEY + '/as', JSON.stringify({op: 'draft', form: F})); } catch (e) {} } });
(async () => { const j = await api('state'); if (j && j.items) merge(j); else $('app').innerHTML = '<div class="void"><b>Не вдалося завантажити</b>Онови сторінку.</div>'; })();
</script></body></html>"""
