"""Вікно «Історія» (HTML/JS). Логіка — historystudio.py. Базові стилі — ті самі, що в «Черзі»."""
import queuestudio_ui as _q

_BASE_CSS = _q.PAGE[_q.PAGE.index("<style>") + 7:_q.PAGE.index("</style>")]

_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>__BASECSS__
.vbar { height: 4px; border-radius: 2px; background: var(--line); margin-top: 5px; width: 64px; margin-left: auto; overflow: hidden; }
.vbar i { display: block; height: 100%; background: var(--accent); border-radius: 2px; }
.vnum { font-size: 11.5px; color: var(--muted); font-variant-numeric: tabular-nums; }
.when.dim { color: var(--muted); }
.row.gone { opacity: .55; }
.pass { display: flex; flex-direction: column; gap: 6px; }
.pass div { display: grid; grid-template-columns: 82px 1fr; gap: 8px; font-size: 12.5px; line-height: 1.4; }
.pass span { color: var(--muted); font-variant-numeric: tabular-nums; }
.big-n { font-size: 26px; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.1; }
.kv { display: grid; grid-template-columns: auto 1fr; gap: 5px 14px; font-size: 13px; }
.kv span { color: var(--muted); } .kv b { font-weight: 600; }
/* статистика */
.ov { overflow-y: auto; padding: 14px 16px 18px; min-height: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 12px; align-content: start; }
.card { background: color-mix(in srgb, var(--fill) 60%, transparent); border-radius: 12px; padding: 12px 14px; min-width: 0; }
.card.wide { grid-column: 1 / -1; }
.card h4 { font-size: 11.5px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); font-weight: 600; margin-bottom: 10px; display: flex; gap: 8px; align-items: center; }
.card h4 .grow { flex: 1; }
.cal { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; }
.cal b { font-size: 10.5px; color: var(--muted); text-align: center; font-weight: 600; }
.cal span { aspect-ratio: 1.25; border-radius: 7px; background: var(--bg); display: flex; flex-direction: column; align-items: center; justify-content: center; font-size: 12px; position: relative; }
.cal span i { font-style: normal; font-size: 10px; color: var(--text); font-weight: 700; }
.cal span.now { box-shadow: inset 0 0 0 1.5px var(--accent); }
.cal span.e { background: transparent; }
.bars { display: flex; flex-direction: column; gap: 6px; }
.bar { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 3px 10px; font-size: 12.5px; cursor: default; }
.bar.click { cursor: pointer; } .bar.click:hover .bl { color: var(--accent); }
.bl { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bv { color: var(--muted); font-variant-numeric: tabular-nums; }
.bt { grid-column: 1 / -1; height: 6px; background: var(--bg); border-radius: 3px; overflow: hidden; }
.bt i { display: block; height: 100%; background: var(--accent); border-radius: 3px; }
.cols { display: flex; align-items: flex-end; gap: 6px; height: 120px; padding-top: 8px; }
.cols div { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; justify-content: flex-end; min-width: 0; }
.cols i { width: 100%; max-width: 34px; background: var(--accent); border-radius: 5px 5px 2px 2px; min-height: 2px; }
.cols span { font-size: 10px; color: var(--muted); white-space: nowrap; }
.cols em { font-style: normal; font-size: 10.5px; font-weight: 600; }
pre.log { font: 11.5px/1.45 Consolas, 'Cascadia Mono', monospace; white-space: pre-wrap; word-break: break-word; max-height: 320px; overflow: auto; background: var(--bg); border-radius: 9px; padding: 10px; user-select: text; color: var(--muted); }
.empty { color: var(--muted); font-size: 12.5px; }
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
const lget = (k, d) => { try { const v = LS && LS.getItem('mlf_hs_' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LS && LS.setItem('mlf_hs_' + k, JSON.stringify(v)); } catch (e) {} };
const IC = { play: '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>', pause: '<svg viewBox="0 0 24 24"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>' };
const WD = ['неділя', 'понеділок', 'вівторок', 'середа', 'четвер', "п'ятниця", 'субота'];
const num = n => (n ?? 0).toLocaleString('uk-UA');
let S = null, sel = lget('sel', null), view = lget('view', 'posts'), flt = lget('flt', 'all'), q = '', ask = null, P = null, playing = null;
let COV = {}, OV = null, mIdx = 0, shown = 150, cleanN = null, cleanDays = lget('cdays', 180), pollT = null;
async function api(op, extra = {}) {
  try { const r = await fetch(BASE + '/j/' + KEY + '/hs', {method: 'POST', body: JSON.stringify(Object.assign({op}, extra))}); const j = await r.json();
    if (j.note) toast(j.note); if (j.ok === false && j.msg) toast(j.msg, 'error'); return j; }
  catch (e) { toast('Програма не відповідає — онови сторінку', 'error'); return null; }
}
function toast(t, kind) { let el = document.querySelector('.toast'); if (!el) { el = document.createElement('div'); $('app').appendChild(el); }
  el.className = 'toast ' + (kind || ''); el.textContent = t; requestAnimationFrame(() => el.classList.add('show'));
  clearTimeout(el._h); el._h = setTimeout(() => el.classList.remove('show'), kind === 'error' ? 6000 : 3800); }
function refreshApp() { try { const b = W.document.querySelector('.st-key-' + REFRESH + ' button'); if (b) b.click(); } catch (e) {} }
async function act(op, extra = {}, refresh) { const j = await api(op, extra); if (j && j.items) { merge(j); if (refresh) refreshApp(); } return j; }
function merge(j) { const wasJob = S && S.job; S = j;
  if (sel && !S.items.find(x => x.id === sel)) { sel = null; P = null; }
  if (!sel && S.items.length) sel = S.items[0].id;
  draw(); if (sel && (!P || P.id !== sel)) loadPost();
  if (wasJob && !S.job && S.msg) { toast(S.msg.text, S.msg.kind); api('seen'); loadPost(); OV = null; if (view === 'stats') loadOv(); }
  clearTimeout(pollT); if (S.job) pollT = setTimeout(async () => { const k = await api('state'); if (k && k.items) merge(k); }, 800); }
async function loadPost() { if (!sel) return; const id = sel, j = await api('post', {id}); if (!j || !j.ok || sel !== id) return; P = j.post; drawDetail();
  if (P.vpath && !P.probe) setTimeout(async () => { const k = await api('probe', {paths: [P.vpath]}); if (k && k.probe && P && P.vpath in k.probe) { P.probe = k.probe[P.vpath]; if ($('vph') && P.probe && P.probe.th) $('vph').style.backgroundImage = `url('${BASE + P.probe.th}')`; } }, 1500); }
async function loadOv() { const j = await api('overview'); if (j && j.ok) { OV = j; if (view === 'stats') drawMain(); } }
const dayKey = v => v.slice(0, 10);
function dayLabel(k) { const d = new Date(k + 'T00:00'), t = new Date(); t.setHours(0, 0, 0, 0);
  const diff = Math.round((t - d) / 864e5), dm = String(d.getDate()).padStart(2, '0') + '.' + String(d.getMonth() + 1).padStart(2, '0') + (d.getFullYear() !== t.getFullYear() ? '.' + d.getFullYear() : '');
  return (diff === 0 ? 'Сьогодні' : diff === 1 ? 'Вчора' : WD[d.getDay()]) + ' · ' + dm; }
function visible() { const f = q.toLowerCase();
  return S.items.filter(p => (flt === 'all' || (flt === 'bot' && p.via === 'бот') || (flt === 'tg' && p.via === 'Telegram') || (flt === 'gone' && p.removed) || (flt === 'top' && p.views))
    && (!f || (p.title + ' ' + p.dt.replace('T', ' ') + ' ' + p.dt.slice(8, 10) + '.' + p.dt.slice(5, 7)).toLowerCase().includes(f)))
    .sort((a, b) => flt === 'top' ? (b.views || 0) - (a.views || 0) : b.dt.localeCompare(a.dt)); }
function draw() {
  if (!S) return;
  const I = S.items, now = Date.now(), d7 = I.filter(p => now - new Date(p.dt) < 7 * 864e5).length, d30 = I.filter(p => now - new Date(p.dt) < 30 * 864e5).length;
  const vw = I.filter(p => p.views && now - new Date(p.dt) < 30 * 864e5), avg = vw.length ? Math.round(vw.reduce((s, p) => s + p.views, 0) / vw.length) : null;
  $('app').innerHTML = `<div class="top">
    <div class="stat"><b>${num(I.length)}</b>усього</div><div class="stat"><b>${d7}</b>за 7 днів</div><div class="stat"><b>${d30}</b>за 30 днів</div>
    ${avg ? `<div class="stat" title="Середні перегляди постів за 30 днів"><b>${num(avg)}</b>👁 у середньому</div>` : ''}
    ${S.subs ? `<div class="stat ${S.subs_week > 0 ? 'tg' : S.subs_week < 0 ? 'bad' : ''}"><b>${num(S.subs)}</b>підписників${S.subs_week ? ` (${S.subs_week > 0 ? '+' : ''}${S.subs_week} за тиждень)` : ''}</div>` : ''}
    <span class="grow"></span>
    <span class="seg"><button data-v="posts" class="${view === 'posts' ? 'on' : ''}">Пости</button><button data-v="stats" class="${view === 'stats' ? 'on' : ''}">📊 Статистика</button></span>
    ${view === 'posts' ? `<span class="seg">${[['all', 'Усі'], ['top', 'За переглядами'], ['bot', 'Бот'], ['tg', 'Telegram'], ['gone', 'Прибрані']].map(([k, l]) => `<button data-f="${k}" class="${flt === k ? 'on' : ''}">${l}</button>`).join('')}</span>
      <input class="q" id="q" placeholder="Пошук: пісня, дата (12.12)" value="${esc(q)}">` : ''}
    ${S.tg_ok ? '<button class="tb solid" id="views" title="Запитати в Telegram свіжі перегляди за 3 тижні">↻ Перегляди</button>' : ''}
    <button class="tb" id="csv" title="Уся історія таблицею для Excel — файл history.csv у папці програми">⬇ CSV</button></div>
    <div class="main" id="main"></div>` + (S.job ? `<div class="job"><div class="jbox"><h3>${esc(S.job.label)}</h3><p><span class="spin"></span>${esc(S.job.step || '')}</p></div></div>` : '');
  document.querySelectorAll('[data-v]').forEach(b => b.onclick = () => { view = b.dataset.v; lset('view', view); draw(); if (view === 'stats' && !OV) loadOv(); });
  document.querySelectorAll('[data-f]').forEach(b => b.onclick = () => { flt = b.dataset.f; lset('flt', flt); shown = 150; drawList(); });
  if ($('q')) $('q').oninput = e => { q = e.target.value; shown = 150; drawList(); };
  if ($('views')) $('views').onclick = () => act('views');
  $('csv').onclick = () => api('export');
  drawMain(); fit();
}
function drawMain() {
  const m = $('main'); if (!m) return;
  if (view === 'stats') { m.style.gridTemplateColumns = '1fr'; m.innerHTML = `<div class="ov" id="ov">${OV ? overviewHtml() : '<div class="void">Рахую…</div>'}</div>`; bindOv(); return; }
  m.style.gridTemplateColumns = '';
  if (!S.items.length) { m.style.gridTemplateColumns = '1fr'; m.innerHTML = '<div class="void"><b>Опублікованих постів ще немає</b>Тут з\'явиться історія після першої публікації.</div>'; return; }
  m.innerHTML = '<div class="list" id="list"></div><section class="detail" id="detail"></section>'; drawList(); drawDetail();
}
function drawList() {
  const l = $('list'); if (!l) return; const V = visible(), top = Math.max(1, ...V.map(p => p.views || 0));
  let h = '', prev = null; const need = [];
  V.slice(0, shown).forEach(p => {
    const k = dayKey(p.dt); if (flt !== 'top' && k !== prev) { h += `<div class="day">${esc(dayLabel(k))}</div>`; prev = k; }
    const c = COV[p.id]; if (c === undefined) need.push(p.id);
    const b = [];
    if (p.via === 'Telegram') b.push('<span class="bd tg">☁</span>'); if (p.test) b.push('<span class="bd test">тест</span>');
    if (p.removed) b.push('<span class="bd mute">прибрано</span>'); if (p.best) b.push('<span class="bd tg">📌 топ</span>'); if (p.keep && S.auto_del) b.push('<span class="bd mute" title="Не прибирати автоматично">🔒</span>');
    h += `<div class="row${p.id === sel ? ' sel' : ''}${p.removed ? ' gone' : ''}" data-id="${esc(p.id)}"><div class="th" ${c ? `style="background-image:url('${BASE + c}')"` : ''}>${c ? '' : '♫'}</div>
      <div class="txt"><b>${esc(p.title)}</b><span>${flt === 'top' ? esc(p.dt.slice(8, 10) + '.' + p.dt.slice(5, 7) + ' · ') : ''}через ${esc(p.via === 'бот' ? 'бота' : 'Telegram')}</span></div>
      <div><div class="when dim">${p.dt.slice(11, 16)}</div>${p.views ? `<div class="vnum" style="text-align:right">👁 ${num(p.views)}</div><div class="vbar"><i style="width:${p.views / top * 100}%"></i></div>` : ''}<div class="badges">${b.join('')}</div></div></div>`;
  });
  if (V.length > shown) h += `<div style="padding:10px"><button class="tb solid" id="more" style="width:100%">Показати ще (${shown} з ${V.length})</button></div>`;
  if (!V.length) h = '<div class="void">Нічого не знайдено</div>';
  const st = l.scrollTop; l.innerHTML = h; l.scrollTop = st;
  l.onclick = e => { if (e.target.id === 'more') { shown += 150; drawList(); return; } const r = e.target.closest('.row'); if (!r) return; pick(r.dataset.id); };
  if (need.length) { need.forEach(i => COV[i] = ''); api('covers', {ids: need}).then(j => { if (j && j.covers) { Object.assign(COV, j.covers); if (Object.values(j.covers).some(Boolean)) drawList(); } }); }
}
function pick(id) { if (id === sel) return; sel = id; lset('sel', sel); ask = null; P = null; au.pause(); drawList(); drawDetail(); loadPost(); }
function drawDetail() {
  const d = $('detail'); if (!d) return; const it = S.items.find(x => x.id === sel);
  if (!it) { d.innerHTML = '<div class="void">Обери пост ліворуч</div>'; return; }
  if (!P || P.id !== sel) { d.innerHTML = '<div class="void"><span class="spin" style="border-color:var(--line);border-top-color:var(--accent)"></span></div>'; return; }
  const p = P, dt = p.dt, pr = p.probe;
  const vb = p.vpath ? `<div class="vbox" id="vbox"><div class="ph" id="vph" ${pr && pr.th ? `style="background-image:url('${BASE + pr.th}')"` : ''}><button id="vplay" title="Переглянути">${IC.play}</button></div></div>` : '';
  const acts = [];
  if (p.link) acts.push('<button class="tb solid" data-a="open">↗ У Telegram</button>');
  acts.push('<button class="tb acc" data-a="again" title="Копія в кінець черги, без часу">🔁 У чергу</button><button class="tb solid" data-a="month" title="Копія в чергу на той самий час через 30 днів (або найближчий вільний)">через місяць</button>');
  if (p.in_chan && !p.removed) acts.push(ask === 'chan' ? '<span class="ask">Прибрати з каналу? Підписники його більше не побачать. <button class="tb redfill" data-a="chanyes">Так</button><button class="tb" data-a="no">Ні</button></span>'
    : '<button class="tb red" data-a="chan">Прибрати з каналу</button>');
  acts.push('<button class="tb" data-a="reveal" title="Відкрити папку поста">📂</button>');
  acts.push(ask === 'del' ? '<span class="ask">Прибрати з архіву (у кошик на 7 днів)? Канал не зміниться. <button class="tb redfill" data-a="delyes">Так</button><button class="tb" data-a="no">Ні</button></span>'
    : '<button class="tb red" data-a="del" title="Прибрати з архіву програми (у кошик). Пост у каналі лишиться.">🗑</button>');
  const songs = p.songs.map(s => { const on = playing === s.u && !au.paused;
    return `<div class="song"><div class="cv" ${s.c ? `style="background-image:url('${BASE + s.c}')"` : ''}>${s.c ? '' : '♫'}</div>
      <div class="nm"><b>${esc(s.t)}${s.e8 ? '<span class="e8">8D</span>' : ''}</b><span>${esc(s.a || '')}</span></div><span class="dur">${s.d ? fmt(s.d) : ''}</span>
      <button class="pbtn${on ? ' on' : ''}" data-play="${esc(s.u)}" title="Послухати">${on ? IC.pause : IC.play}</button></div>`; }).join('') || '<div class="note">Пісень немає</div>';
  const keep = S.auto_del && p.in_chan && !p.removed ? `<label class="row2" style="margin-top:8px;cursor:pointer"><input type="checkbox" id="keep" ${p.keep ? 'checked' : ''}> <span class="note" style="color:var(--text)">🔒 Не прибирати автоматично</span><span class="note">(інші зникають через ${S.auto_del} дн.)</span></label>` : '';
  const pass = p.passport.length ? `<div class="pass">${p.passport.map(([t, x]) => `<div><span>${esc(t)}</span>${esc(x)}</div>`).join('')}</div>` : '<div class="note">Паспорт порожній: пост створено до того, як програма це запам\'ятовувала.</div>';
  d.innerHTML = `<div class="dhead"><h2>Пост від ${esc(dt.slice(8, 10) + '.' + dt.slice(5, 7) + '.' + dt.slice(0, 4))} о ${esc(dt.slice(11, 16))}</h2>
      <span class="bd ${p.test ? 'test' : 'mute'}">${esc(p.tname || '')}</span>${p.via === 'Telegram' ? '<span class="bd tg">через Telegram</span>' : ''}${p.removed ? '<span class="bd mute">прибрано з каналу</span>' : ''}
      <div class="acts">${acts.join('')}</div></div>
    <div class="media">${vb}<div class="side">
      <div class="sec"><div class="row2" style="margin-top:0;align-items:flex-start;gap:24px"><div><div class="big-n">${p.views != null ? num(p.views) : '—'}</div><div class="note">переглядів${p.views == null ? (S.tg_ok ? ' · ще не відомо' : ' · видно лише з Telegram-акаунтом') : ''}</div></div>
        <div class="kv" style="flex:1"><span>Вийшов</span><b>${esc(dayLabel(dt.slice(0, 10)).toLowerCase())} о ${esc(dt.slice(11, 16))}</b><span>Куди</span><b>${esc(p.tname || '—')}</b><span>Займає</span><b>${esc(p.size)}</b></div></div>${keep}</div>
      <div class="sec"><div class="stt">♫ Пісні · ${p.songs.length}</div>${songs}</div>
      ${p.caption ? `<div class="sec"><div class="stt">✎ Підпис</div><div class="capro">${esc(p.caption)}</div></div>` : ''}
      <div class="sec"><div class="stt">ℹ Паспорт поста</div>${pass}</div>
    </div></div>`;
  if (pr && pr.th) { const im = new Image(); im.onload = () => { if (im.width > im.height && $('vbox')) $('vbox').classList.add('wide'); }; im.src = BASE + pr.th; }
  d.onclick = e => { const t = e.target;
    if (t.closest('#vplay')) return playVideo();
    const pl = t.closest('[data-play]'); if (pl) return playSong(pl.dataset.play);
    const b = t.closest('[data-a]'); if (!b) return; const op = b.dataset.a;
    if (op === 'chan' || op === 'del') { ask = op; drawDetail(); } else if (op === 'no') { ask = null; drawDetail(); }
    else if (op === 'chanyes') { ask = null; act('chan', {id: p.id}); } else if (op === 'delyes') { ask = null; act('delete', {id: p.id}, true); }
    else if (op === 'again' || op === 'month') act(op, {id: p.id}, true);
    else if (op === 'reveal') api('reveal', {id: p.id}); else if (op === 'open') api('openlink', {id: p.id}); };
  d.onchange = e => { if (e.target.id === 'keep') act('keep', {id: p.id, on: e.target.checked}).then(() => loadPost()); };
}
async function playVideo() {
  const p = P; if (!p || !p.vpath) return; const ph = $('vph'); if (ph) ph.innerHTML = '<div class="spin"></div><span>Готую перегляд…</span>';
  const r = await api('vplay', {path: p.vpath});
  if (!r || !r.ok) { if ($('vph')) $('vph').innerHTML = '<span>Відео не відкривається — «📂» і відкрий у плеєрі</span>'; return; }
  if (!$('vbox') || !P || P.vpath !== p.vpath) return;
  const v = document.createElement('video'); v.controls = true; v.autoplay = true; v.playsInline = true; v.src = BASE + r.u;
  v.onplay = () => { au.pause(); try { W.__mlf && W.__mlf.au.pause(); } catch (e) {} };
  const x = $('vph'); if (x) x.replaceWith(v); else $('vbox').appendChild(v);
}
function playSong(u) { if (playing === u && !au.paused) { au.pause(); return; } try { W.__mlf && W.__mlf.au.pause(); } catch (e) {}
  document.querySelectorAll('video').forEach(v => v.pause()); if (playing !== u) { playing = u; au.src = BASE + u; } au.play().catch(() => {}); }
au.onplay = au.onpause = au.onended = () => document.querySelectorAll('[data-play]').forEach(b => { const on = b.dataset.play === playing && !au.paused; b.classList.toggle('on', on); b.innerHTML = on ? IC.pause : IC.play; });
/* ---------- статистика ---------- */
function bars(rows, click) { const mx = Math.max(1, ...rows.map(r => r[1] || 0));
  return '<div class="bars">' + rows.map(r => `<div class="bar${click && r[2] ? ' click' : ''}" ${click && r[2] ? `data-go="${esc(r[2])}"` : ''}><span class="bl" title="${esc(r[0])}">${esc(r[0])}</span><span class="bv">${esc(r[3] ?? num(r[1]))}</span><span class="bt"><i style="width:${(r[1] || 0) / mx * 100}%"></i></span></div>`).join('') + '</div>'; }
function overviewHtml() {
  const o = OV, m = o.months[mIdx], mx = Math.max(1, ...Object.values(m.per)), today = new Date();
  let cal = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд'].map(x => `<b>${x}</b>`).join('') + '<span class="e"></span>'.repeat(m.first);
  for (let d = 1; d <= m.days; d++) { const n = m.per[d] || 0, now = mIdx === 0 && d === today.getDate();
    cal += `<span class="${now ? 'now' : ''}" style="${n ? `background:color-mix(in srgb, var(--accent) ${Math.round(18 + 62 * n / mx)}%, var(--bg))` : ''}" title="${n} пост.">${d}${n ? `<i>${n}</i>` : ''}</span>`; }
  const tot = Object.values(m.per).reduce((a, b) => a + b, 0);
  const noViews = !o.viewed ? `<div class="empty">${S.tg_ok ? 'Переглядів ще немає — натисни «↻ Перегляди» вгорі.' : 'Перегляди видно лише з Telegram-акаунтом (бот їх не бачить).'}</div>` : '';
  const wk = o.weeks, wmx = Math.max(1, ...wk.map(w => w[1]));
  const subs = o.subs.length >= 2 ? (() => { const v = o.subs.map(s => s[1]), lo = Math.min(...v), hi = Math.max(...v), r = Math.max(1, hi - lo);
    const pts = v.map((x, i) => `${(i / (v.length - 1) * 300).toFixed(1)},${(70 - (x - lo) / r * 60).toFixed(1)}`).join(' ');
    return `<div class="row2" style="margin-top:0"><div class="big-n">${num(v[v.length - 1])}</div><span class="note">${v[v.length - 1] - v[0] >= 0 ? '+' : ''}${v[v.length - 1] - v[0]} з ${esc(o.subs[0][0].slice(8, 10) + '.' + o.subs[0][0].slice(5, 7))}</span></div>
      <svg viewBox="0 0 300 76" style="width:100%;height:76px;margin-top:6px" preserveAspectRatio="none"><polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="2.2" vector-effect="non-scaling-stroke"/></svg>`; })()
    : '<div class="empty">Ще мало даних — програма записує кількість підписників раз на день.</div>';
  return `<div class="card"><h4>📅 ${esc(m.title)} · ${tot} пост.<span class="grow"></span><button class="tb" data-m="1" ${mIdx >= o.months.length - 1 ? 'disabled' : ''}>‹</button><button class="tb" data-m="-1" ${mIdx === 0 ? 'disabled' : ''}>›</button></h4>
      <div class="cal">${cal}</div><div class="row2"><button class="tb solid" data-png="${m.y}-${m.m}" title="Картинка з підсумками місяця для каналу чи сторіз">🖼 Підсумок місяця картинкою</button></div></div>
    <div class="card"><h4>🏆 Топ тижня</h4>${o.top.length ? bars(o.top.map(t => [t[1] + ' · ' + t[2], t[3], t[0], num(t[3]) + ' 👁']), true) : noViews || '<div class="empty">За тиждень переглядів ще немає.</div>'}</div>
    <div class="card"><h4>🥇 Топ місяця</h4>${o.top30.length ? bars(o.top30.map(t => [t[1] + ' · ' + t[2], t[3], t[0], num(t[3]) + ' 👁']), true) : noViews || '<div class="empty">—</div>'}</div>
    <div class="card"><h4>⏰ Коли заходить найкраще</h4>${o.best_hours.length ? bars(o.best_hours.map(h => [String(h[0]).padStart(2, '0') + ':00 · ' + h[2] + ' пост.', h[1], null, num(h[1]) + ' 👁 у середньому'])) : noViews || '<div class="empty">Потрібно хоча б по 2 пости з переглядами на годину.</div>'}</div>
    <div class="card"><h4>📈 Пости по тижнях</h4><div class="cols">${wk.map(w => `<div title="тиждень з ${esc(w[0])}: ${w[1]} пост.${w[2] ? ', ' + num(w[2]) + ' 👁' : ''}"><em>${w[1] || ''}</em><i style="height:${w[1] / wmx * 100}%"></i><span>${esc(w[0])}</span></div>`).join('')}</div></div>
    <div class="card"><h4>👥 Підписники</h4>${subs}</div>
    <div class="card"><h4>🎤 Виконавці, яких ставиш найчастіше</h4>${o.artists.length ? bars(o.artists.map(a => [a[0] + (a[2] ? ' · 👁 ' + num(a[2]) : ''), a[1], null, a[1] + ' пост.'])) : '<div class="empty">—</div>'}</div>
    ${o.ab ? `<div class="card"><h4>🆎 Підпис А чи Б</h4><div class="note" style="color:var(--text)">${esc(o.ab)}</div></div>` : ''}
    <div class="card"><h4>🗄 Архів</h4><div class="kv"><span>Постів в архіві</span><b>${num(o.archive.n)}</b><span>Займають</span><b>${esc(o.archive.size)}</b></div>
      <div class="row2"><span class="note">Видалити назавжди пости, старші за</span><input type="number" class="field" id="cdays" min="7" max="3650" value="${cleanDays}" style="width:80px"><span class="note">днів</span>
      ${cleanN === null ? '<button class="tb solid" id="ccount">Порахувати</button>' : cleanN.count ? `<span class="ask">${cleanN.count} пост. (${esc(cleanN.size)}) — видалити без відновлення? <button class="tb redfill" id="cgo">Так</button><button class="tb" id="cno">Ні</button></span>` : '<span class="note">Таких постів немає.</span>'}</div>
      <div class="note" style="margin-top:6px">Пости в каналі лишаються. Автоматично — «Налаштування → Архів і місце».</div></div>
    <div class="card wide"><h4>📋 Журнал подій<span class="grow"></span><button class="tb" id="logr">↻</button></h4><pre class="log" id="log">${esc(o.log || 'Журнал порожній.')}</pre></div>`;
}
function bindOv() {
  const o = $('ov'); if (!o) return; const lg = $('log'); if (lg) lg.scrollTop = lg.scrollHeight;
  o.onclick = e => { const t = e.target;
    const m = t.closest('[data-m]'); if (m) { mIdx = Math.max(0, Math.min(OV.months.length - 1, mIdx + +m.dataset.m)); drawMain(); return; }
    const pg = t.closest('[data-png]'); if (pg) { const [y, mm] = pg.dataset.png.split('-'); api('month_png', {y, m: mm}); return; }
    const g = t.closest('[data-go]'); if (g) { view = 'posts'; lset('view', view); flt = 'all'; sel = g.dataset.go; lset('sel', sel); P = null; draw(); loadPost(); setTimeout(() => { const r = document.querySelector('.row.sel'); if (r) r.scrollIntoView({block: 'center'}); }, 50); return; }
    if (t.id === 'ccount') { cleanDays = +$('cdays').value || 180; lset('cdays', cleanDays); api('cleanup', {days: cleanDays}).then(j => { if (j && j.ok) { cleanN = j; drawMain(); } }); }
    else if (t.id === 'cno') { cleanN = null; drawMain(); }
    else if (t.id === 'cgo') { cleanN = null; act('cleanup', {days: cleanDays, go: true}, true).then(() => loadOv()); }
    else if (t.id === 'logr') loadOv(); };
  o.oninput = e => { if (e.target.id === 'cdays') { cleanN = null; cleanDays = +e.target.value || 180; } };
}
document.addEventListener('keydown', e => {
  if (!S || view !== 'posts' || ['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); const V = visible(); let i = V.findIndex(x => x.id === sel);
    i = Math.max(0, Math.min(V.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1))); if (V[i]) { pick(V[i].id); const r = document.querySelector('.row.sel'); if (r) r.scrollIntoView({block: 'nearest'}); } }
});
function fit() {
  try { const fe = window.frameElement; if (!fe) return; const z = fe.getBoundingClientRect().height / Math.max(1, fe.offsetHeight) || 1;
    const h = Math.max(540, Math.min(1400, (W.innerHeight - 28) / z));
    W.document.documentElement.style.setProperty('--mlf-fit-h', Math.round(h) + 'px'); } catch (e) {}
}
W.addEventListener('resize', fit); setInterval(fit, 1500);
setInterval(async () => { const pv = document.querySelector('#vbox video'); if (!S || S.job || ask || (pv && !pv.paused)) return; const j = await api('state'); if (j && j.items && j.items.length !== S.items.length) merge(j); }, 60000);
(async () => { const j = await api('state'); if (j && j.items) { merge(j); if (view === 'stats') loadOv(); } else $('app').innerHTML = '<div class="void"><b>Не вдалося завантажити</b>Онови сторінку.</div>'; })();
</script></body></html>"""

PAGE = _PAGE.replace("__BASECSS__", _BASE_CSS)
