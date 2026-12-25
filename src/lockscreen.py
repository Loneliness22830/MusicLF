"""Екран блокування (PIN) — мінімалістично, у стилі вікон «Пакетно» / «Провідник»:
логотип, назва, одне поле PIN і кнопка →. PIN перевіряє лише Python (panel._pin_gate): вікно кладе введене в приховану форму Streamlit
і натискає «Розблокувати». Помилка й очікування після 5 спроб приходять назад у вікно (і воно трусить крапки).
Якщо з якоїсь причини вікно не зможе передати PIN, воно саме покаже звичайне поле.
"""
import html
import json

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
:root { --bg: #182533; --fill: #202b36; --text: #f5f5f5; --muted: #7f91a4; --line: rgba(255,255,255,.08); --accent: #5288c1; --on: #fff;
  __VARS__ --bad: #e5484d; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; background: transparent; color: var(--text); overflow: hidden; -webkit-font-smoothing: antialiased;
  font: 14px/1.4 'Segoe UI Variable Text', 'Segoe UI', 'Open Sans', Roboto, system-ui, sans-serif; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; outline: none; }
.app { height: calc(100vh - 6px); min-height: 420px; background: var(--bg); border-radius: 14px; border: 1px solid var(--line);
  display: flex; align-items: center; justify-content: center; }
.box { width: 280px; display: flex; flex-direction: column; align-items: center; gap: 10px; }
.logo { width: 52px; height: 52px; border-radius: 50%; background: var(--fill) center / cover; display: flex; align-items: center; justify-content: center;
  font-size: 20px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }
h1 { font-size: 16px; font-weight: 600; } .sub { color: var(--muted); font-size: 12.5px; margin-top: -6px; }
.f { width: 100%; position: relative; margin-top: 10px; }
.f input { width: 100%; height: 42px; border: 0; border-radius: 10px; background: var(--fill); color: var(--text); padding: 0 46px 0 14px; outline: none;
  font: inherit; font-size: 18px; letter-spacing: .35em; text-align: center; }
.f input::placeholder { letter-spacing: .2em; color: var(--muted); font-size: 14px; }
.f input:focus { box-shadow: 0 0 0 1.5px var(--accent); }
.f input::-ms-reveal, .f input::-ms-clear { display: none; }
.f input.bad { box-shadow: 0 0 0 1.5px var(--bad); }
.f button { position: absolute; right: 5px; top: 5px; width: 32px; height: 32px; border-radius: 8px; background: var(--accent); color: var(--on); font-size: 16px; }
.f button[disabled] { opacity: .35; }
.shake { animation: sh .38s cubic-bezier(.36,.07,.19,.97); } @keyframes sh { 25%, 75% { transform: translateX(-6px); } 50% { transform: translateX(6px); } }
.msg { min-height: 18px; font-size: 12.5px; color: var(--bad); text-align: center; } .msg.ok { color: var(--muted); }
.forgot { color: var(--muted); font-size: 12px; } .forgot:hover { color: var(--text); }
.hint { font-size: 12px; color: var(--muted); text-align: center; line-height: 1.5; }
.hint code { font-family: Consolas, monospace; color: var(--text); }
</style></head><body>
<div class="app"><div class="box">
  <div class="logo" __LOGO__>__INITIAL__</div><h1>__NAME__</h1><div class="sub">Введи PIN, щоб відкрити панель</div>
  <div class="f" id="f"><input id="pin" type="password" inputmode="numeric" autocomplete="off" maxlength="12" placeholder="PIN" autofocus>
    <button id="go" title="Відкрити (Enter)">→</button></div>
  <div class="msg" id="msg"></div>
  <button class="forgot" id="forgot">Забув PIN?</button><div id="hintw"></div>
</div></div>
<script>
const ST = __STATE__, W = window.parent, $ = id => document.getElementById(id), inp = $('pin');
let busy = false, wait = ST.wait || 0;
function msg(t, ok) { $('msg').textContent = t || ''; $('msg').className = 'msg' + (ok ? ' ok' : ''); }
function lock() { const on = wait > 0 || busy; inp.disabled = on; $('go').disabled = on; if (wait > 0) msg('Забагато спроб. Зачекай ' + wait + ' с.'); }
function hostEls() { try { const w = W.document.querySelector('.st-key-pin_wrap'); if (!w) return null;
  // саме кнопка форми «Розблокувати» (у полі пароля є ще своя кнопка «показати» — її не чіпаємо)
  const btn = w.querySelector('[data-testid="stFormSubmitButton"] button, [data-testid="baseButton-secondaryFormSubmit"], [data-testid="baseButton-primaryFormSubmit"], button[kind*="FormSubmit" i]')
    || [...w.querySelectorAll('button')].find(b => /Розблокувати/.test(b.textContent));
  return {w, inp: w.querySelector('input[type="password"]') || w.querySelector('input'), btn}; } catch (e) { return null; } }
function clearHost(h) { try { if (h && h.inp) { if (h.inp.type !== 'password') h.inp.type = 'password';
  Object.getOwnPropertyDescriptor(W.HTMLInputElement.prototype, 'value').set.call(h.inp, ''); h.inp.dispatchEvent(new W.Event('input', {bubbles: true})); } } catch (e) {} }
function plain(why) { const h = hostEls(); if (!h) return; clearHost(h); h.w.classList.add('pin-plain'); msg(why || 'Введи PIN у полі нижче.', true); }
function shake() { const f = $('f'); f.classList.remove('shake'); void f.offsetWidth; f.classList.add('shake'); }
function go() {
  const pin = inp.value.replace(/\D/g, '');
  if (busy || wait > 0) return; if (pin.length < 4) { shake(); msg('PIN — від 4 цифр'); return; }
  const h = hostEls(); if (!h || !h.inp || !h.btn) { plain(); return; }
  busy = true; lock(); msg('Перевіряю…', true);
  try { const set = Object.getOwnPropertyDescriptor(W.HTMLInputElement.prototype, 'value').set; set.call(h.inp, pin);
    h.inp.dispatchEvent(new W.Event('input', {bubbles: true})); h.inp.dispatchEvent(new W.Event('change', {bubbles: true}));
    setTimeout(() => h.btn.click(), 60); } catch (e) { busy = false; lock(); plain(); return; }
  setTimeout(() => { if (busy) { busy = false; lock(); inp.value = ''; plain('Не вийшло передати PIN — введи його ще раз у полі нижче.'); } }, 6000);
}
inp.addEventListener('keydown', e => { if (e.key === 'Enter') go(); else if (e.key === 'Escape') inp.value = ''; });
inp.addEventListener('input', () => { inp.classList.remove('bad'); if (!wait) msg(''); inp.value = inp.value.replace(/\D/g, ''); });
$('go').onclick = go;
$('forgot').onclick = () => { $('hintw').innerHTML = $('hintw').innerHTML ? '' : '<div class="hint">Закрий програму, у папці програми відкрий <code>settings.json</code> і зроби <code>"pin_hash": ""</code>.</div>'; };
if (ST.err) { msg(ST.err + (ST.left ? ' · лишилось спроб: ' + ST.left : '')); inp.classList.add('bad'); setTimeout(shake, 30); }
if (wait > 0) { lock(); const t = setInterval(() => { wait--; if (wait <= 0) { clearInterval(t); msg(''); inp.focus(); } lock(); }, 1000); }
if (ST.plain) plain();
setTimeout(() => inp.focus(), 50); setTimeout(() => inp.focus(), 400);
function fit() { try { const fe = window.frameElement; if (!fe) return; const z = fe.getBoundingClientRect().height / Math.max(1, fe.offsetHeight) || 1;
  const top = Math.max(0, fe.getBoundingClientRect().top + (W.scrollY || 0));
  const h = Math.max(380, Math.min(1400, (W.innerHeight - top - 16) / z)); W.document.documentElement.style.setProperty('--mlf-fit-h', Math.round(h) + 'px'); } catch (e) {} }
W.addEventListener('resize', fit); fit(); setTimeout(fit, 300);
</script></body></html>"""

HIDE_CSS = ('<style>.st-key-pin_wrap:not(.pin-plain) { position: absolute !important; left: -9999px !important; opacity: 0 !important; '
            'height: 1px !important; overflow: hidden !important; pointer-events: none; top: 0; }'
            # на екрані PIN «аркуш» програми не малюємо: картка — саме вікно PIN, на всю висоту (інакше фон коротший за вікно)
            '.main .block-container:has(.st-key-pin_wrap), [data-testid="stMain"] .block-container:has(.st-key-pin_wrap), '
            '[data-testid="stMainBlockContainer"]:has(.st-key-pin_wrap) '
            '{ max-width: none !important; width: auto !important; align-self: stretch !important; margin: 0 !important; '
            'padding: 14px 16px !important; background: transparent !important; box-shadow: none !important; border: 0 !important; '
            'backdrop-filter: none !important; -webkit-backdrop-filter: none !important; min-height: 0 !important; }'
            '.main .block-container:has(.st-key-pin_wrap)::before, .main .block-container:has(.st-key-pin_wrap)::after, '
            '[data-testid="stMainBlockContainer"]:has(.st-key-pin_wrap)::before, '
            '[data-testid="stMainBlockContainer"]:has(.st-key-pin_wrap)::after { display: none !important; }'
            'input::-ms-reveal, input::-ms-clear { display: none !important; }'
            # запасне поле (якщо вікно не змогло передати PIN) — теж просте: без підказки «Press Enter…» і «ока»
            '.st-key-pin_wrap.pin-plain { position: fixed !important; left: 50% !important; bottom: 14vh; transform: translateX(-50%);'
            ' width: 280px; z-index: 50; opacity: 1 !important; height: auto !important; overflow: visible !important; pointer-events: auto !important; }'
            '.st-key-pin_wrap [data-testid="InputInstructions"], .st-key-pin_wrap [data-testid="stTextInputRootElement"] button,'
            '.st-key-pin_wrap [title="Show password text"], .st-key-pin_wrap [aria-label*="password" i] { display: none !important; }'
            '.st-key-pin_wrap input { text-align: center; letter-spacing: .35em; }'
            '.pin-orb { display: none !important; }'
            # під час перевірки Streamlit на мить лишає стару копію форми (розмиту) — на екрані PIN її не показуємо
            '[data-stale="true"], .stale-element { display: none !important; }'
            '</style><div class="css-only"></div>')


def render(S, err="", left=0, wait=0, nonce=0, plain=False):
    import streamlit.components.v1 as components

    import playerbar
    import ui

    pal = playerbar.palette(S)
    name = (S.get("sig_text") or "Music L.F.").strip() or "Music L.F."
    logo = ui.logo_uri()
    state = {"err": err, "left": left, "wait": int(max(0, wait)), "n": nonce, "plain": plain}
    body = (PAGE.replace("__VARS__", "".join(f"--{k}: {html.escape(str(v))};" for k, v in pal.items()))
            .replace("__LOGO__", f'style="background-image:url(\'{logo}\')"' if logo else "")
            .replace("__INITIAL__", "" if logo else html.escape(name[:1].upper()))
            .replace("__NAME__", html.escape(name)).replace("__STATE__", json.dumps(state, ensure_ascii=False)))
    import space_style
    components.html(space_style.skin(body, S), height=560, scrolling=False)
