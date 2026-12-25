"""Екран завантаження (заставка) під час запуску.

Три місця, один вигляд:
  * вікно програми (launcher.py): показується миттєво, поки стартує сервер;
    кроки й смужку прогресу оновлює лаунчер через mlfStep(...);
  * браузерний режим: локальна сторінка сама чекає на сервер і переходить у панель;
  * сама панель (panel.py): на першому відкритті закриває сторінку, поки
    вантажаться модулі, планувальник і бот, а потім плавно зникає.

Модуль легкий (лише стандартна бібліотека + palette.py), щоб заставка
з'являлась ще до того, як Python завантажить aiogram, telethon і streamlit.
"""
import html
import json

from palette import BASE, LOOK_DEFAULTS, effective_accent, hue, on_accent, rgb_str

TIPS = [
    "Хрестик ховає вікно в трей: автопублікація працює далі.",
    "Напиши боту /week, і він покаже розклад на 7 днів.",
    "Надішли боту назву пісні: він знайде її в черзі чи в архіві.",
    "У картці поста в боті є «👁 Прев'ю»: файли прийдуть тобі, а не в канал.",
    "Легкий режим у Налаштування → Вигляд пришвидшує слабкий ПК.",
    "Фон «Неон» можна налаштувати: кольори, форма, товщина й рух.",
    "Прозорість панелей регулюється в Налаштування → Вигляд → Панелі.",
    "/shift 30 у боті зсуне весь розклад черги на пів години.",
]
FONT = "'Segoe UI Variable Display', 'Segoe UI', Inter, system-ui, -apple-system, Roboto, sans-serif"
_SVG_FONT = "Segoe UI, Inter, system-ui, -apple-system, Roboto, sans-serif"


def colors(look):
    look = dict(LOOK_DEFAULTS, **{k: v for k, v in (look or {}).items() if v is not None})
    mode = look.get("mode", "light")
    base = BASE.get(mode, BASE["light"])
    acc = effective_accent(dict(look, mode=mode))
    second = hue(acc, 55, 0.7, 0.55 if mode == "dark" else 0.64)
    if look.get("ui_style") == "space":  # заставка в кольорах «Космосу» (див. space_style.py)
        if not look.get("tg_own_accent"):
            acc = second = "#3d63f5"
        if mode == "dark":
            base = dict(base, bg="#04060b", card="#101828", text="#ffffff", muted="#8d96ab",
                        line="rgba(130, 160, 215, .16)", fill="rgba(130, 160, 215, .10)")
    return dict(
        base,
        mode=mode,
        accent=acc,
        accent_rgb=rgb_str(acc),
        accent2_rgb=rgb_str(second),
        on_accent=on_accent(acc),
        motion=bool(look.get("ui_motion", True)) and not look.get("lite_mode", False),
    )


# =====================================================================
#  Картка завантаження — ОДНА й та сама картинка (SVG) у вікні програми й у самій панелі.
#  Лаунчер показує її вбудованою в сторінку й оновлює смужку та кроки; панель — фоном body::after
#  з тим самим розміром і місцем. Тож перехід із заставки програми в панель непомітний: це одна
#  заставка, що просто доходить до 100 %, а зникає вона лише тоді, коли панель домальована.
# =====================================================================
CARD_W, CARD_H = 460, 316
STEPS = ["Сервер панелі", "Модулі, планувальник і бот", "Інтерфейс"]
# кроки всередині панелі -> скільки відсотків (лаунчер доводить до 86 %)
PCT = {"Відкриваю панель…": 92, "Завантажую модулі…": 92, "Готую вигляд…": 94, "Перевіряю чергу…": 95,
       "Запускаю планувальник і чат з ботом…": 96, "Підключаю Telegram…": 97, "Малюю сторінку…": 98}
_TRACK_X, _TRACK_Y, _TRACK_W = 36, 124, 388


def _esc(t):
    return html.escape(str(t), quote=True)


def _eq_bars(c, motion, x0, y0, size):
    """Чотири смужки еквалайзера в квадраті логотипа."""
    k = size / 64
    out = []
    for i, (h, low) in enumerate(((18, 8), (32, 14), (24, 10), (12, 22))):
        x = x0 + (16 + i * 9) * k
        hh, ll = h * k, low * k
        cy = y0 + 32 * k
        anim = ""
        if motion:
            begin = f"-{i * 0.35:.2f}s"
            anim = (f"<animate attributeName='height' values='{hh:.1f};{ll:.1f};{hh:.1f}' dur='1.4s' begin='{begin}' repeatCount='indefinite'/>"
                    f"<animate attributeName='y' values='{cy - hh / 2:.1f};{cy - ll / 2:.1f};{cy - hh / 2:.1f}' dur='1.4s' begin='{begin}' repeatCount='indefinite'/>")
        out.append(f"<rect x='{x:.1f}' y='{cy - hh / 2:.1f}' width='{5 * k:.1f}' height='{hh:.1f}' rx='{2.5 * k:.1f}' fill='{c['on_accent']}'>{anim}</rect>")
    return "".join(out)


def card_svg(c, pct=12, step=0, status="Запускаю панель…", ids=False):
    """Картка завантаження. ids=True — з id для оновлення з JS (сторінка лаунчера)."""
    motion = c["motion"]
    pct = max(4, min(100, float(pct)))
    w = _TRACK_W * pct / 100
    card = c.get("card", c["bg"])
    def i(name):
        return f" id='{name}'" if ids else ""
    shim = ""
    if motion:
        shim = ("<rect x='-120' y='0' width='120' height='6' fill='url(#mlfsh)'>"
                "<animate attributeName='x' values='-120;400' dur='1.6s' repeatCount='indefinite'/></rect>")
    rows = []
    for k, name in enumerate(STEPS):
        y = 196 + k * 32
        if k < step:
            dot = (f"<circle cx='46' cy='{y}' r='9' fill='{c['accent']}'/>"
                   f"<path d='M41.5 {y} l3 3 l6 -6' fill='none' stroke='{c['on_accent']}' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/>")
            col = c["text"]
        elif k == step:
            pulse = ("<animate attributeName='r' values='3;5;3' dur='1.2s' repeatCount='indefinite'/>" if motion else "")
            dot = (f"<circle cx='46' cy='{y}' r='8.5' fill='none' stroke='{c['accent']}' stroke-width='2'/>"
                   f"<circle cx='46' cy='{y}' r='3.5' fill='{c['accent']}'>{pulse}</circle>")
            col = c["text"]
        else:
            dot = f"<circle cx='46' cy='{y}' r='8.5' fill='none' stroke='{c['muted']}' stroke-opacity='.45' stroke-width='1.6'/>"
            col = c["muted"]
        rows.append(f"<g{i(f'mlfs{k}')}>{dot}<text x='66' y='{y + 4.5}' font-family='{_SVG_FONT}' font-size='13' "
                    f"font-weight='{600 if k == step else 500}' fill='{col}'>{_esc(name)}</text></g>")
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{CARD_W}' height='{CARD_H}' viewBox='0 0 {CARD_W} {CARD_H}'>"
        f"<defs><linearGradient id='mlfsh' x1='0' x2='1'><stop offset='0' stop-color='#fff' stop-opacity='0'/>"
        f"<stop offset='.5' stop-color='#fff' stop-opacity='.55'/><stop offset='1' stop-color='#fff' stop-opacity='0'/></linearGradient>"
        f"<clipPath id='mlfclip'><rect x='0' y='0' width='{w:.1f}' height='6' rx='3'{i('mlfclipr')}/></clipPath></defs>"
        f"<rect x='.5' y='.5' width='{CARD_W - 1}' height='{CARD_H - 1}' rx='24' fill='{card}' stroke='{c['line']}'/>"
        f"<rect x='36' y='36' width='56' height='56' rx='17' fill='{c['accent']}'/>{_eq_bars(c, motion, 36, 36, 56)}"
        f"<text x='110' y='61' font-family='{_SVG_FONT}' font-size='22' font-weight='700' fill='{c['text']}'>Music L.F.</text>"
        f"<text x='110' y='83' font-family='{_SVG_FONT}' font-size='13' fill='{c['muted']}'>панель каналу</text>"
        f"<text x='424' y='61' text-anchor='end' font-family='{_SVG_FONT}' font-size='22' font-weight='600' "
        f"fill='{c['accent']}'{i('mlfpct')}>{round(pct)}%</text>"
        f"<g transform='translate({_TRACK_X} {_TRACK_Y})'><rect width='{_TRACK_W}' height='6' rx='3' fill='{c['text']}' fill-opacity='.09'/>"
        f"<g clip-path='url(#mlfclip)'><rect width='{_TRACK_W}' height='6' fill='{c['accent']}'/>{shim}</g></g>"
        f"<text x='36' y='160' font-family='{_SVG_FONT}' font-size='13.5' font-weight='500' fill='{c['muted']}'{i('mlfst')}>"
        f"{_esc(status)}</text>"
        + "".join(rows) + "</svg>"
    )


def _svg_url(svg):
    return 'url("data:image/svg+xml;utf8,' + svg.replace("%", "%25").replace("#", "%23").replace('"', "'") \
        .replace("<", "%3C").replace(">", "%3E") + '")'


def _glow(c):
    return (f"radial-gradient(60% 50% at 12% 8%, rgba({c['accent_rgb']}, .16), transparent 70%),"
            f" radial-gradient(55% 45% at 92% 96%, rgba({c['accent2_rgb']}, .13), transparent 70%), {c['bg']}")


def _reveal_css(motion):
    """Поява самої програми, коли заставка зникає: меню виїжджає зліва, аркуш сторінки м'яко
    випливає знизу (з розмиттям, що розчиняється); без руху — просто плавно проявляється."""
    side = '[data-testid="stSidebar"]'
    sheet = '.main .block-container, [data-testid="stMainBlockContainer"]'
    if not motion:
        return ("@keyframes mlf-app-fade { from { opacity: 0; } to { opacity: 1; } }"
                f"body.mlf-ready {side}, body.mlf-ready {sheet.replace(', ', ', body.mlf-ready ')} "
                "{ animation: mlf-app-fade .45s ease both; }")
    return (
        "@keyframes mlf-app-side { from { opacity: 0; transform: translateX(-18px); } to { opacity: 1; transform: none; } }"
        "@keyframes mlf-app-sheet { from { opacity: 0; transform: translateY(22px) scale(.985); filter: blur(8px); }"
        " to { opacity: 1; transform: none; filter: none; } }"
        f"body.mlf-ready {side} {{ animation: mlf-app-side .7s cubic-bezier(.16, 1, .3, 1) both; }}"
        f"body.mlf-ready {sheet.replace(', ', ', body.mlf-ready ')} "
        "{ animation: mlf-app-sheet .85s cubic-bezier(.16, 1, .3, 1) .04s both; }"
    )


def inline_css(look, status="", done=False, pct=None):
    """Заставка всередині панелі: та сама картка, що й у вікні програми, на body::after (поверх
    усієї сторінки). done=True — 100 %; зникає, коли сторінка справді домальована (READY_JS додає
    body.mlf-ready), а запобіжник ховає її сам через 10 с."""
    c = colors(look)
    pct = 100 if done else (pct if pct is not None else PCT.get(status, 90))
    card = card_svg(c, pct, 3 if done else 2, "Готово" if done else (status or "Відкриваю панель…"))
    safety = "animation: mlf-splash-out .45s ease 10s forwards;" if done else "animation: mlf-splash-out .6s ease 25s forwards;"
    return (
        "<style>"
        "@keyframes mlf-splash-out { to { opacity: 0; visibility: hidden; transform: scale(1.04); } }"
        "body::after { content: ''; position: fixed; inset: 0; z-index: 2147483646; pointer-events: all;"
        f" background: {_svg_url(card)} center center / {CARD_W}px {CARD_H}px no-repeat, {_glow(c)}; {safety} }}"
        "body.mlf-ready::after { animation: mlf-splash-out .6s cubic-bezier(.45, 0, .55, 1) .08s forwards !important; pointer-events: none; }"
        + _reveal_css(c["motion"]) +
        "body.mlf-gone::after { content: none !important; display: none !important; }"
        '[data-testid="stElementContainer"]:has(.css-only), .element-container:has(.css-only) { display: none; }'
        "</style>"
    )


# Додається, коли перший прохід панелі завершено: ховає заставку лише тоді, коли сторінка вже
# домальована (шрифти завантажені, DOM перестав мінятися), — без «бліків» недомальованої сторінки.
READY_JS = """<script>
(function () {
  const W = window.parent, D = W.document, B = D.body;
  if (!B || B.classList.contains('mlf-gone')) return;
  let last = Date.now(), done = false;
  const mo = new MutationObserver(() => { last = Date.now(); });
  try { mo.observe(D.querySelector('[data-testid="stAppViewContainer"]') || B, {childList: true, subtree: true}); } catch (e) {}
  const t0 = Date.now();
  function finish() {
    if (done) return; done = true; mo.disconnect();
    B.classList.add('mlf-ready'); setTimeout(() => B.classList.add('mlf-gone'), 800);
    try { if (W.parent && W.parent !== W) W.parent.postMessage('mlf-ready', '*'); } catch (e) {}  // заставці вікна програми
  }
  function check() {
    const busy = D.querySelector('[data-stale="true"]') || D.querySelector('[data-testid="stSkeleton"]');
    if ((Date.now() - last > 350 && !busy) || Date.now() - t0 > 7000) { finish(); return; }
    setTimeout(check, 120);
  }
  (D.fonts && D.fonts.ready ? D.fonts.ready : Promise.resolve()).then(() => setTimeout(check, 150));
})();
</script>"""


# =====================================================================
#  Окрема сторінка заставки (вікно програми й браузерний режим)
# =====================================================================
PAGE = """<!doctype html>
<html lang="uk"><head><meta charset="utf-8"><title>Music L.F.</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
html, body { margin: 0; height: 100%; overflow: hidden; user-select: none; -webkit-font-smoothing: antialiased; color-scheme: __SCHEME__;
  background: __GLOW__; font-family: __FONT__; }
.wrap { position: fixed; inset: 0; display: flex; align-items: center; justify-content: center; z-index: 10; background: __GLOW__; }
body.in .wrap { animation: mlf-wrap-out .6s cubic-bezier(.45, 0, .55, 1) .05s forwards; pointer-events: none; }
@keyframes mlf-wrap-out { to { opacity: 0; transform: scale(1.04); visibility: hidden; } }
.card { width: __W__px; height: __H__px; flex: none; }
.card svg { display: block; }
.err { position: fixed; left: 50%; top: calc(50% + __HALF__px + 18px); transform: translateX(-50%); width: min(520px, 90vw);
  text-align: center; color: __MUTED__; font-size: 13px; line-height: 1.6; display: none; }
.fail .err { display: block; z-index: 11; }
</style></head>
<body>
<div class="wrap"><div class="card" id="card">__CARD__</div></div>
<div class="err" id="err"></div>
<script>
const ACC = __ACC__, TRACK = __TRACK__, STEPS = __NSTEPS__, C = __COLORS__;
window.mlfStep = function (i, text, pct) {
  try {
    if (pct !== undefined && pct !== null) {
      pct = Math.max(4, Math.min(100, pct));
      const r = document.getElementById('mlfclipr'), from = +r.getAttribute('width'), to = TRACK * pct / 100, t0 = performance.now();
      const pe = document.getElementById('mlfpct'), p0 = parseFloat(pe.textContent) || 0;
      cancelAnimationFrame(window._mlfRaf);
      (function tick(now) {  // смужка доїжджає плавно, а не стрибає
        const k = Math.min(1, (now - t0) / 550), e = 1 - Math.pow(1 - k, 3);
        r.setAttribute('width', (from + (to - from) * e).toFixed(1));
        pe.textContent = Math.round(p0 + (pct - p0) * e) + '%';
        if (k < 1) window._mlfRaf = requestAnimationFrame(tick);
      })(t0);
    }
    if (text) document.getElementById('mlfst').textContent = text;
    for (let k = 0; k < STEPS; k++) {
      const g = document.getElementById('mlfs' + k); if (!g) continue;
      const [ring, dotOrPath] = [g.children[0], g.children[1]];
      const label = g.querySelector('text');
      const y = +label.getAttribute('y') - 4.5;
      let inner;
      if (k < i) inner = `<circle cx='46' cy='${y}' r='9' fill='${ACC}'/><path d='M41.5 ${y} l3 3 l6 -6' fill='none' stroke='${C.on}' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/>`;
      else if (k === i) inner = `<circle cx='46' cy='${y}' r='8.5' fill='none' stroke='${ACC}' stroke-width='2'/><circle cx='46' cy='${y}' r='3.5' fill='${ACC}'>${C.motion ? "<animate attributeName='r' values='3;5;3' dur='1.2s' repeatCount='indefinite'/>" : ''}</circle>`;
      else inner = `<circle cx='46' cy='${y}' r='8.5' fill='none' stroke='${C.muted}' stroke-opacity='.45' stroke-width='1.6'/>`;
      const ns = 'http://www.w3.org/2000/svg', tmp = document.createElementNS(ns, 'g'); tmp.innerHTML = inner;
      while (g.firstChild !== label) g.removeChild(g.firstChild);
      Array.from(tmp.childNodes).forEach(n => g.insertBefore(n, label));
      label.setAttribute('fill', k <= i ? C.text : C.muted); label.setAttribute('font-weight', k === i ? 600 : 500);
    }
  } catch (e) {}
};
window.mlfFail = function (msg) {
  document.body.classList.add('fail');
  try {
    document.getElementById('mlfst').textContent = 'Панель не запустилась';
    document.getElementById('mlfst').setAttribute('fill', '#dc2626');
    document.querySelector('#card svg rect[fill="' + ACC + '"]').setAttribute('fill', '#dc2626');
  } catch (e) {}
  document.getElementById('err').innerHTML = msg;
};
/* Панель відкривається ПРЯМО ТУТ — у вікні під карткою (без переходу на іншу сторінку, тож немає сірого
   «скелета» Streamlit і миготіння). Картка зникає, коли панель сама скаже, що домальована (mlf-ready). */
const WARM = __WARM__;
let frame = null, revealed = false, goTimer = null, loadT = 0;
function ensureFrame(url) {
  if (!frame) {
    frame = document.createElement('iframe');
    frame.id = 'panel';
    frame.setAttribute('allow', 'fullscreen; autoplay; clipboard-read; clipboard-write; microphone');
    frame.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;border:0;z-index:0;background:transparent';
    frame.onload = () => { loadT = Date.now(); };
    document.body.insertBefore(frame, document.body.firstChild);
    frame.src = url;
  } else if (url && frame.dataset.url !== url) frame.src = url;
  frame.dataset.url = url;
}
function reveal() {
  if (revealed) return; revealed = true; clearInterval(goTimer);
  mlfStep(3, 'Готово', 100);
  const w = document.querySelector('.wrap');
  document.body.classList.add('in');
  setTimeout(() => { if (w) w.remove(); document.body.style.background = 'transparent'; try { frame.focus(); } catch (e) {} }, 650);
}
window.addEventListener('message', e => { if (e.data === 'mlf-ready') reveal(); });
window.mlfGo = function (url) {
  ensureFrame(url);
  const stages = ['Завантажую модулі…', 'Запускаю планувальник…', 'Підключаю бота й Telegram…', 'Малюю сторінку…'];
  const t0 = Date.now();
  clearInterval(goTimer);
  goTimer = setInterval(() => {
    const s = (Date.now() - t0) / 1000;
    // запобіжник: якщо панель не відгукнулась — показуємо її однаково (вона вже під карткою)
    if (s > 60 || (loadT && Date.now() - loadT > 25000)) { reveal(); return; }
    mlfStep(2, stages[Math.min(stages.length - 1, Math.floor(s / 3))], 86 + 12 * (1 - Math.exp(-s / 7)));
  }, 500);
};
if (WARM) (function early() {  // сервер уже відповідає? — починаємо вантажити панель ще до сигналу лаунчера
  let done = false;
  async function probe() {
    if (done || frame) return;
    try { await fetch(WARM + '/_stcore/health', {mode: 'no-cors', cache: 'no-store'}); done = true; if (!frame) ensureFrame(WARM + '/'); }
    catch (e) { setTimeout(probe, 400); }
  }
  setTimeout(probe, 300);
})();
mlfStep(0, null, 12);
__EXTRA__
</script>
</body></html>"""


def _guess_port():
    """Порт панелі: з параметрів запуску (--port N), інакше стандартний 8501."""
    import sys

    argv = list(sys.argv)
    for k, a in enumerate(argv):
        if a == "--port" and k + 1 < len(argv) and argv[k + 1].isdigit():
            return int(argv[k + 1])
        if a.startswith("--port=") and a[7:].isdigit():
            return int(a[7:])
    return 8501


def page_html(look, status="Запускаю панель…", extra_js="", warm=True, port=None):
    c = colors(look)
    port = (port or _guess_port()) if warm else None
    return (
        PAGE.replace("__SCHEME__", c["mode"]).replace("__GLOW__", _glow(c)).replace("__FONT__", FONT)
        .replace("__W__", str(CARD_W)).replace("__H__", str(CARD_H)).replace("__HALF__", str(CARD_H // 2))
        .replace("__MUTED__", c["muted"]).replace("__CARD__", card_svg(c, 12, 0, status, ids=True))
        .replace("__ACC__", json.dumps(c["accent"])).replace("__TRACK__", str(_TRACK_W))
        .replace("__NSTEPS__", str(len(STEPS)))
        .replace("__COLORS__", json.dumps({"on": c["on_accent"], "text": c["text"], "muted": c["muted"], "motion": c["motion"]}))
        .replace("__WARM__", json.dumps(f"http://localhost:{port}" if port else ""))
        .replace("__EXTRA__", extra_js)
    )


def error_js(message):
    """JS-рядок для mlfFail з екранованим текстом (HTML дозволено лише наш)."""
    text = html.escape(message) + "<br>Подробиці дивись у файлі launcher.log поруч із програмою."
    return f"mlfFail({json.dumps(text, ensure_ascii=False)})"


def error_html(look, message):
    return page_html(look, "Помилка запуску", error_js(message) + ";", warm=False)


def browser_html(look, url, timeout=120):
    """Сторінка для браузерного режиму: сама чекає, поки сервер відповість, і переходить у панель."""
    js = (
        f"const url = {json.dumps(url)}; const started = Date.now(); let stage = 0;\n"
        "async function probe() {\n"
        "  try { await fetch(url + '/_stcore/health', {mode: 'no-cors', cache: 'no-store'});\n"
        "    mlfStep(2, 'Відкриваю панель…', 92); setTimeout(() => location.replace(url), 250); return;\n"
        "  } catch (e) {}\n"
        "  const s = (Date.now() - started) / 1000;\n"
        "  if (s > 4 && stage === 0) { stage = 1; mlfStep(1, 'Завантажую модулі й планувальник…', 45); }\n"
        f"  if (s > {timeout}) {{ mlfFail('Сервер панелі не відповів за {timeout} с.<br>Подробиці дивись у вікні запуску або в launcher.log.'); return; }}\n"
        "  setTimeout(probe, 500);\n"
        "}\n"
        "mlfStep(0, 'Запускаю сервер панелі…', 18); probe();"
    )
    return page_html(look, "Запускаю сервер панелі…", js, warm=False)


# =====================================================================
#  Перехід між сторінками панелі
# =====================================================================
_CONTENT = ".main .block-container > div, [data-testid='stMainBlockContainer'] > div"
_SHEET = ".main .block-container, [data-testid='stMainBlockContainer']"


def page_css(state, motion=True):
    """state="hide": поки нова сторінка будується, її не видно (старі й нові
    елементи не змішуються), а вгорі аркуша біжить тонка смужка. Через 6 с
    вміст однаково з'явиться (запобіжник, якщо сторінка впала з помилкою).
    state="show": готова сторінка з'являється разом, одним плавним рухом."""
    if state == "hide":
        line = (
            f"{_SHEET} {{ position: relative; }}"
            f"{_SHEET.replace(', ', '::after, ')}::after {{ content: ''; position: absolute; top: 14px; left: 50%; width: 140px;"
            " margin-left: -70px; height: 3px; border-radius: 3px; pointer-events: none;"
            " background: linear-gradient(90deg, transparent, var(--accent, #888), transparent);"
            + (" animation: mlf-page-load 1s ease-in-out infinite alternate;" if motion else "")
            + " }"
            "@keyframes mlf-page-load { from { transform: translateX(-60px); opacity: .5; } to { transform: translateX(60px); opacity: 1; } }"
        )
        if not motion:
            return (
                "<style>@keyframes mlf-page-wait { 0%, 99% { opacity: 0; } 100% { opacity: 1; } }"
                f"{_CONTENT} {{ animation: mlf-page-wait 6s linear both; }}{line}</style>"
            )
        # стара сторінка не зникає різко: за ~0,2 с м'яко гасне з легким розмиттям і відступає вгору
        return (
            "<style>@keyframes mlf-page-wait { 0% { opacity: 1; transform: none; filter: none; }"
            " 3.5% { opacity: 0; transform: translateY(-6px) scale(.995); filter: blur(4px); }"
            " 99% { opacity: 0; transform: translateY(-6px); filter: blur(4px); } 100% { opacity: 1; transform: none; filter: none; } }"
            f"{_CONTENT} {{ animation: mlf-page-wait 6s cubic-bezier(.4, 0, .2, 1) both; }}{line}</style>"
        )
    if state == "show" and motion:
        # нова — випливає: прозорість, зсув, розмиття; блоки сторінки — один за одним
        kids = "[data-testid='stMainBlockContainer'] > div > [data-testid='stVerticalBlock'] > *"
        stagger = "".join(f"{kids}:nth-child({i}) {{ animation-delay: {0.03 * (i - 1):.2f}s; }}" for i in range(2, 11))
        return (
            "<style>@keyframes mlf-page-in { from { opacity: 0; transform: translateY(16px) scale(.992); filter: blur(8px); }"
            " to { opacity: 1; transform: none; filter: none; } }"
            "@keyframes mlf-block-in { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }"
            f"{_CONTENT} {{ animation: mlf-page-in .55s cubic-bezier(.16, 1, .3, 1) both; }}"
            f"{kids} {{ animation: mlf-block-in .6s cubic-bezier(.16, 1, .3, 1) both; }}"
            f"{kids}:nth-child(n+11) {{ animation-delay: .3s; }}{stagger}</style>"
        )
    return ""


SCROLL_TOP_JS = """<script>/*__NONCE__*/
try {
  const d = window.parent.document;
  for (const sel of ['[data-testid="stMain"]', 'section.main', '[data-testid="stAppViewContainer"]', '[data-testid="stMainBlockContainer"]']) {
    const el = d.querySelector(sel); if (el && el.scrollTop) el.scrollTop = 0;
  }
  window.parent.scrollTo(0, 0);
} catch (e) {}
</script>"""
