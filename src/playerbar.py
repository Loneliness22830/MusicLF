"""Плеєр, що грає на всіх сторінках: рушій і смужка зверху (як у Telegram Desktop).

Рушій живе у головному вікні програми (не в iframe сторінки), тож музика не зупиняється, коли
Streamlit перемальовує сторінку чи ти переходиш на іншу вкладку. Сторінка «Плеєр» лише керує ним.

Python тільки вставляє маленький завантажувач (`inject`) — сам рушій ставиться один раз.
"""
import html
import json

import streamlit.components.v1 as components

V = "pb5"  # нова версія рушія замінює стару (музика при цьому зупиняється)


def loader_js(pal, player_name="Плеєр"):
    """JS для iframe: ставить рушій у головне вікно (якщо ще немає) і оновлює кольори смужки."""
    eng = json.dumps(ENGINE.replace("__V__", V), ensure_ascii=False).replace("</", "<\\/")
    return (
        "(function(){try{const W=window.parent;"
        f"W.__mlfPal={json.dumps(pal)};W.__mlfPlayerName={json.dumps(player_name, ensure_ascii=False)};"
        f"if(!W.__mlf||W.__mlf.v!=={json.dumps(V)}){{if(W.__mlf&&W.__mlf.destroy)W.__mlf.destroy();"
        f"const s=W.document.createElement('script');s.textContent={eng};W.document.head.appendChild(s);}}"
        "else W.__mlf.theme(W.__mlfPal);}catch(e){}})();"
    )


def inject(pal, player_name="Плеєр"):
    """Невидимий iframe із завантажувачем — викликається на кожній сторінці."""
    components.html("<script>" + loader_js(pal, player_name) + "</script>", height=0)


def palette(S):
    """Кольори для плеєра (ті самі, що у стилі програми)."""
    import theme

    t = theme.tokens(S)
    pal = {"bg": t["card"], "fill": t["fill"], "text": t["text"], "muted": t["muted"], "line": t["line"],
           "accent": theme.effective_accent(S), "on": t["on_accent"]}
    if S.get("ui_style", "space") == "space":
        import space_style

        tt = space_style.tokens(S)
        pal.update(bg=tt["card"], fill=tt["card2"], text=tt["text"], muted=tt["muted"], line=tt["line"])
        if not S.get("tg_own_accent"):
            pal.update(accent=tt["accent"], on="#ffffff")
    elif S.get("ui_style") == "telegram":
        import tg_style

        tt = tg_style._T["dark" if S.get("mode") == "dark" else "light"]
        pal.update(bg=tt["card"], fill=tt["card2"], text=tt["text"], muted=tt["muted"], line=tt["line"])
        if not S.get("tg_own_accent"):
            pal.update(accent=tt["accent"], on="#ffffff")
    return {k: html.escape(str(v)) for k, v in pal.items()}


# Рушій: виконується у головному вікні. Без "</" всередині (вставляється як текст скрипта).
ENGINE = r"""
(function () {
const W = window, D = document, V = '__V__';
const LS = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const load = (k, d) => { try { const v = LS && LS.getItem('mlf_pl_' + k); return v === null || v === undefined ? d : JSON.parse(v); } catch (e) { return d; } };
const save = (k, v) => { try { LS && LS.setItem('mlf_pl_' + k, JSON.stringify(v)); } catch (e) {} };
const RATES = [1, 1.25, 1.5, 2, 0.75];
let au = D.getElementById('mlf-au');
if (!au) { au = D.createElement('audio'); au.id = 'mlf-au'; au.preload = 'metadata'; D.body.appendChild(au); }
const M = {v: V, au, list: [], src: '', base: '', idx: -1, order: [], shuffle: load('shuffle', false), repeat: load('repeat', 0),
           rate: load('rate', 1), err: '', subs: new Set()};
W.__mlf = M;
au.volume = Math.min(1, Math.max(0, load('vol', 80) / 100)); au.playbackRate = M.rate;
const fmt = s => { s = Math.max(0, Math.floor(s || 0)); const m = Math.floor(s / 60); return String(m).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0'); };
const esc = s => String(s || '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
M.fmt = fmt;
M.baseFor = port => { const h = W.location.hostname || '127.0.0.1'; return 'http://' + (h.includes(':') ? '[' + h + ']' : h) + ':' + port; };
M.sub = fn => { M.subs.add(fn); return () => M.subs.delete(fn); };
function emit(type) {
  M.subs.forEach(fn => { try { fn(type); } catch (e) { M.subs.delete(fn); } });
  if (type === 'time') paintTime(); else paint();
}
M.cur = () => (M.idx >= 0 && M.list[M.idx]) || null;
function makeOrder(keepCur) {
  M.order = M.list.map((_, i) => i);
  if (M.shuffle) {
    for (let i = M.order.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [M.order[i], M.order[j]] = [M.order[j], M.order[i]]; }
    if (keepCur && M.idx >= 0) { M.order.splice(M.order.indexOf(M.idx), 1); M.order.unshift(M.idx); }
  }
}
const sig = (T, src) => src + '|' + T.length + '|' + (T[0] && T[0].u) + '|' + (T.length && T[T.length - 1].u);
function setList(T, src, base, i) {
  if (sig(T, src) !== sig(M.list, M.src) || base !== M.base) {
    M.list = T.slice(); M.src = src; M.base = base; M.idx = i; makeOrder(true);
  }
}
let errs = 0;
function start(i, play, at) {
  if (i < 0 || i >= M.list.length) return;
  M.idx = i; const t = M.list[i]; M.err = '';
  au.src = M.base + t.u; au.playbackRate = M.rate;
  if (at) au.currentTime = at;
  if (play) { pauseOthers(); au.play().catch(() => {}); }
  save('last', {src: M.src, k: t.t + '|' + t.a + '|' + t.s});
  if ('mediaSession' in navigator) { try {
    navigator.mediaSession.metadata = new MediaMetadata({title: t.t, artist: t.a, album: 'Music L.F.',
      artwork: t.c ? [{src: M.base + t.c, sizes: '512x512', type: 'image/jpeg'}] : []});
  } catch (e) {} }
  emit('state');
}
M.playList = (T, i, src, base) => {
  setList(T, src, base, i);
  if (i === undefined || i === null || i < 0) { makeOrder(false); i = M.order[0]; }
  else if (M.shuffle && M.order[0] !== i) { M.idx = i; makeOrder(true); }
  errs = 0; start(i, true);
};
M.cue = (T, i, src, base) => { if (M.cur()) return; setList(T, src, base, i); start(i, false); };
M.toggle = () => { if (!M.cur()) return; if (au.paused) { pauseOthers(); au.play().catch(() => {}); } else au.pause(); };
M.step = (dir, auto) => {
  if (!M.list.length) return;
  if (M.idx < 0) { start(M.order[0], true); return; }
  if (auto && M.repeat === 2) { au.currentTime = 0; au.play().catch(() => {}); return; }
  let p = M.order.indexOf(M.idx) + dir;
  if (p >= M.order.length) {
    if (M.repeat === 1 || !auto) { if (M.shuffle) makeOrder(false); p = 0; } else { au.pause(); emit('state'); return; }
  }
  if (p < 0) p = M.order.length - 1;
  start(M.order[p], true);
};
M.next = () => M.step(1);
M.prev = () => { if (au.currentTime > 3) au.currentTime = 0; else M.step(-1); };
M.seek = s => { if (au.duration) au.currentTime = Math.max(0, Math.min(au.duration - 0.05, s)); };
M.seekFrac = f => { if (au.duration) au.currentTime = au.duration * Math.max(0, Math.min(1, f)); };
M.setVol = v => { au.volume = Math.max(0, Math.min(1, v)); au.muted = false; save('vol', Math.round(au.volume * 100)); emit('state'); };
M.mute = () => { au.muted = !au.muted; emit('state'); };
M.toggleShuffle = () => { M.shuffle = !M.shuffle; save('shuffle', M.shuffle); makeOrder(true); emit('state'); };
M.cycleRepeat = () => { M.repeat = (M.repeat + 1) % 3; save('repeat', M.repeat); emit('state'); };
M.cycleRate = () => { M.rate = RATES[(RATES.indexOf(M.rate) + 1) % RATES.length] || 1; au.playbackRate = M.rate; save('rate', M.rate); emit('state'); };
M.playNext = t => {  // «Грати наступною»: після поточної, не збиваючи решту порядку
  if (!M.cur()) { M.list = [t]; M.order = [0]; start(0, true); return; }
  let i = M.list.findIndex(x => x.u === t.u);
  if (i < 0) { M.list.push(t); i = M.list.length - 1; } else if (i === M.idx) return;
  M.order = M.order.filter(x => x !== i);
  M.order.splice(M.order.indexOf(M.idx) + 1, 0, i); emit('state');
};
M.remove = u => {  // пісню видалено з диска — прибрати зі списку (поточну — перемкнути на наступну)
  const i = M.list.findIndex(x => x.u === u); if (i < 0) return;
  const wasCur = i === M.idx, wasPlaying = !au.paused;
  let nt = null;
  if (wasCur && M.list.length > 1) { const p = M.order.indexOf(i); nt = M.list[M.order[(p + 1) % M.order.length]]; }
  if (wasCur) { au.pause(); au.removeAttribute('src'); au.load(); }
  M.list.splice(i, 1);
  M.order = M.order.filter(x => x !== i).map(x => (x > i ? x - 1 : x));
  if (M.idx > i) M.idx--;
  if (wasCur) { if (nt) start(M.list.indexOf(nt), wasPlaying); else { M.idx = -1; emit('state'); } }
  else emit('state');
};
M.close = () => { au.pause(); au.removeAttribute('src'); au.load(); M.idx = -1; emit('state'); };
function pauseOthers() { D.querySelectorAll('audio, video').forEach(m => { if (m !== au && !m.paused) { try { m.pause(); } catch (e) {} } }); }
const onOtherPlay = e => { if (e.target !== au && (e.target.tagName === 'AUDIO' || e.target.tagName === 'VIDEO') && !au.paused) au.pause(); };
D.addEventListener('play', onOtherPlay, true);
au.ontimeupdate = () => emit('time');
au.onloadedmetadata = () => { const t = M.cur(); if (t && !t.d) t.d = au.duration; emit('state'); };
au.onplay = au.onpause = () => emit('state');
au.onplaying = () => { errs = 0; };
au.onended = () => M.step(1, true);
au.onerror = () => {
  if (!au.getAttribute('src')) return;
  M.err = 'Цю пісню не вдалося відкрити — перемикаю на наступну.'; emit('state');
  if (++errs < Math.max(2, M.list.length)) setTimeout(() => M.step(1, true), 1200); else au.pause();
};
if ('mediaSession' in navigator) { try {
  navigator.mediaSession.setActionHandler('play', () => M.toggle()); navigator.mediaSession.setActionHandler('pause', () => au.pause());
  navigator.mediaSession.setActionHandler('nexttrack', () => M.next()); navigator.mediaSession.setActionHandler('previoustrack', () => M.prev());
  navigator.mediaSession.setActionHandler('seekto', d => M.seek(d.seekTime));
} catch (e) {} }

/* ---------- смужка зверху ---------- */
const host = D.createElement('div'); host.id = 'mlf-bar';
host.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:1000001;display:none';
D.body.appendChild(host);
const R = host.attachShadow({mode: 'open'});
const IC = {
  prev: '<path d="M6 6h2v12H6zm3.5 6 8.5 6V6z"/>', next: '<path d="M6 18l8.5-6L6 6v12zM16 6v12h2V6h-2z"/>',
  play: '<path d="M8 5v14l11-7z"/>', pause: '<path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/>',
  vol: '<path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3A4.5 4.5 0 0 0 14 8v8a4.47 4.47 0 0 0 2.5-4zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z"/>',
  mute: '<path d="M16.5 12A4.5 4.5 0 0 0 14 8v2.18l2.45 2.45c.03-.2.05-.41.05-.63zM19 12c0 .94-.2 1.82-.54 2.64l1.51 1.51A8.8 8.8 0 0 0 21 12c0-4.28-2.99-7.86-7-8.77v2.06c2.89.86 5 3.54 5 6.71zM4.27 3 3 4.27 7.73 9H3v6h4l5 5v-6.73l4.25 4.25c-.67.52-1.42.93-2.25 1.18v2.06a8.99 8.99 0 0 0 3.69-1.81L19.73 21 21 19.73l-9-9L4.27 3zM12 4 9.91 6.09 12 8.18V4z"/>',
  shuf: '<path d="M10.59 9.17 5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z"/>',
  rep: '<path d="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z"/>',
  x: '<path d="M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/>',
};
const svg = p => '<svg viewBox="0 0 24 24">' + p + '</svg>';
R.innerHTML = '<style>' +
  ':host{all:initial}' +
  '.bar{position:relative;display:flex;align-items:center;gap:4px;height:46px;padding:0 10px;background:var(--bg);color:var(--text);' +
  'border-bottom:1px solid var(--line);box-shadow:0 1px 6px rgba(0,0,0,.12);font:14px "Segoe UI","Open Sans",Roboto,system-ui,sans-serif;' +
  'box-sizing:border-box;animation:in .25s cubic-bezier(.16,1,.3,1)}' +
  '@keyframes in{from{transform:translateY(-100%);opacity:0}to{transform:none;opacity:1}}' +
  'button{background:none;border:0;padding:0;margin:0;color:var(--muted);cursor:pointer;display:flex;align-items:center;justify-content:center;' +
  'width:32px;height:32px;border-radius:8px;transition:color .15s,background .15s;font:inherit;position:relative;flex:none}' +
  'button:hover{color:var(--text);background:color-mix(in srgb,var(--text) 7%,transparent)}' +
  'button.ac{color:var(--accent)} button.ac:hover{color:var(--accent)}' +
  'button.on{color:var(--accent)}' +
  'svg{width:20px;height:20px;fill:currentColor}' +
  '.pp svg{width:24px;height:24px}' +
  '.info{flex:1;min-width:0;display:flex;align-items:baseline;gap:6px;padding:0 10px;cursor:pointer;white-space:nowrap;overflow:hidden}' +
  '.info b{font-weight:600;overflow:hidden;text-overflow:ellipsis;flex:0 1 auto;min-width:0}' +
  '.info span{color:var(--muted);overflow:hidden;text-overflow:ellipsis;flex:0 1 auto;min-width:0}' +
  '.info i{font-style:normal;color:var(--accent);font-size:12px;flex:none}' +
  '.time{color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums;padding:0 8px;flex:none}' +
  '.one{position:absolute;right:3px;bottom:3px;font-size:9px;font-weight:700}' +
  '.rate{width:auto;padding:0 6px;font-size:12px;font-weight:700;letter-spacing:.02em;border:1.5px dashed currentColor;height:22px;border-radius:5px;margin:0 4px}' +
  '.rate:hover{background:none}' +
  '.volw{position:relative;display:flex}' +
  '.pop{position:absolute;top:36px;left:50%;transform:translateX(-50%);background:var(--bg);border:1px solid var(--line);border-radius:10px;' +
  'padding:10px 12px;box-shadow:0 10px 30px -8px rgba(0,0,0,.45);display:none}' +
  '.volw:hover .pop,.pop:hover{display:block}' +
  '.volw::after{content:"";position:absolute;top:30px;left:-10px;right:-10px;height:10px}' +
  'input{-webkit-appearance:none;appearance:none;width:110px;height:4px;border-radius:4px;cursor:pointer;outline:none;margin:0;' +
  'background:linear-gradient(90deg,var(--accent) var(--p,0%),var(--line) var(--p,0%));display:block}' +
  'input::-webkit-slider-thumb{-webkit-appearance:none;width:12px;height:12px;border-radius:50%;background:var(--accent)}' +
  '.prog{position:absolute;left:0;right:0;bottom:-1px;height:8px;cursor:pointer;display:flex;align-items:flex-end}' +
  '.prog div{height:2px;width:100%;background:transparent;position:relative;transition:height .12s}' +
  '.prog:hover div{height:4px}' +
  '.prog em{position:absolute;left:0;top:0;bottom:0;background:var(--accent);width:0}' +
  '.err{color:#e5484d;font-size:12px;padding:0 6px;white-space:nowrap}' +
  '@media (max-width:620px){.time,.rate,.sh{display:none}}' +
  '</style>' +
  '<div class="bar">' +
  '<button class="ac" data-a="prev" title="Попередня">' + svg(IC.prev) + '</button>' +
  '<button class="ac pp" data-a="play" title="Грати / пауза"></button>' +
  '<button class="ac" data-a="next" title="Наступна">' + svg(IC.next) + '</button>' +
  '<div class="info" title="Відкрити плеєр"><b></b><span></span><i></i></div>' +
  '<span class="err"></span>' +
  '<span class="time">00:00</span>' +
  '<div class="volw"><button data-a="mute" title="Гучність (коліщатко миші)" class="vb"></button>' +
  '<div class="pop"><input type="range" min="0" max="100" class="vol"></div></div>' +
  '<button data-a="shuf" class="sh" title="Без порядку">' + svg(IC.shuf) + '</button>' +
  '<button data-a="rep" title="Повтор: вимк. / усі / одна">' + svg(IC.rep) + '<span class="one"></span></button>' +
  '<button data-a="rate" class="rate" title="Швидкість">1X</button>' +
  '<button data-a="close" title="Закрити плеєр">' + svg(IC.x) + '</button>' +
  '<div class="prog" title="Перемотати"><div><em></em></div></div>' +
  '</div>';
const q = s => R.querySelector(s);
const ACT = {prev: M.prev, play: M.toggle, next: M.next, mute: M.mute, shuf: M.toggleShuffle, rep: M.cycleRepeat, rate: M.cycleRate, close: M.close};
R.addEventListener('click', e => { const b = e.target.closest('button[data-a]'); if (b) { e.stopPropagation(); ACT[b.dataset.a](); } });
q('.info').onclick = () => {
  const name = W.__mlfPlayerName || 'Плеєр';
  const l = Array.from(D.querySelectorAll('[data-testid="stSidebar"] [role="radiogroup"] label')).find(x => x.innerText.includes(name));
  if (l) l.click();
};
const vol = q('.vol');
const paintRange = el => el.style.setProperty('--p', (100 * (el.value - el.min) / (el.max - el.min)) + '%');
vol.oninput = () => { M.setVol(vol.value / 100); };
q('.volw').addEventListener('wheel', e => { e.preventDefault(); M.setVol(au.volume + (e.deltaY < 0 ? 0.05 : -0.05)); }, {passive: false});
const prog = q('.prog');
let drag = false;
const seekAt = e => { const r = prog.getBoundingClientRect(); M.seekFrac((e.clientX - r.left) / r.width); };
prog.addEventListener('pointerdown', e => { drag = true; prog.setPointerCapture(e.pointerId); seekAt(e); });
prog.addEventListener('pointermove', e => { if (drag) seekAt(e); });
prog.addEventListener('pointerup', () => { drag = false; });
function paintTime() {
  q('.time').textContent = fmt(au.currentTime);
  q('.prog em').style.width = au.duration ? (100 * au.currentTime / au.duration) + '%' : '0';
}
function paint() {
  const t = M.cur();
  host.style.display = t ? 'block' : 'none';
  D.body.classList.toggle('mlf-bar-on', !!t);
  if (!t) return;
  q('[data-a="play"]').innerHTML = svg(au.paused ? IC.play : IC.pause);
  q('.info b').textContent = t.t; q('.info span').textContent = t.a ? '– ' + t.a : '';
  q('.info i').textContent = (t.k === 'queue' || t.k === 'tg' || M.src === 'queue') ? (t.s || '').split(' · ')[0] : (t.e ? '8D' : '');
  q('.err').textContent = M.err || '';
  q('.vb').innerHTML = svg(au.muted || au.volume === 0 ? IC.mute : IC.vol);
  vol.value = Math.round(au.volume * 100); paintRange(vol);
  q('[data-a="shuf"]').classList.toggle('on', M.shuffle);
  q('[data-a="rep"]').classList.toggle('on', M.repeat > 0); q('.one').textContent = M.repeat === 2 ? '1' : '';
  const r = q('.rate'); r.textContent = (M.rate + 'X').replace('0.', '.'); r.classList.toggle('on', M.rate !== 1);
  paintTime(); place();
}
function place() {
  if (host.style.display === 'none') return;
  let left = 0;
  const sb = D.querySelector('[data-testid="stSidebar"]'), vc = D.querySelector('[data-testid="stAppViewContainer"]');
  const pad = vc ? parseFloat(getComputedStyle(vc).paddingLeft) || 0 : 0;  // вузьке меню: сторінка починається після його смуги
  if (pad > 20) left = pad;
  else if (sb) { const r = sb.getBoundingClientRect(); if (r.width > 40 && r.right > 40) left = r.right; }
  if (!left) { const c = D.querySelector('[data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"]');
    if (c) { const r = c.getBoundingClientRect(); if (r.width) left = r.right + 6; } }
  host.style.left = Math.round(left) + 'px';
}
const placer = setInterval(place, 400);
W.addEventListener('resize', place);
M.theme = pal => { if (!pal) return; Object.entries(pal).forEach(([k, v]) => host.style.setProperty('--' + k, v)); };
M.theme(W.__mlfPal);
const st = D.createElement('style'); st.id = 'mlf-bar-css';
st.textContent = 'body.mlf-bar-on [data-testid="stMainBlockContainer"], body.mlf-bar-on [data-testid="stMain"] .block-container, ' +
  'body.mlf-bar-on section.main .block-container { margin-top: 46px !important; }';
D.head.appendChild(st);
M.destroy = () => { try { au.pause(); clearInterval(placer); host.remove(); st.remove(); D.removeEventListener('play', onOtherPlay, true);
  D.body.classList.remove('mlf-bar-on'); M.subs.clear(); } catch (e) {} };
paint();
})();
"""
