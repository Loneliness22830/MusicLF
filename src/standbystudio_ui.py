"""Вигляд екрана очікування: глобус (WebGL) на весь екран, картки навколо. Дані — standbystudio.py."""

# Вікно займає все місце праворуч від меню, а не «колонку» сторінки. Правила діють лише доки в iframe саме цей екран.
_SEL = 'iframe[srcdoc*="mlf-standby"]'
HOST_CSS = (
    "<style>"
    f"html body {_SEL} {{ position: fixed !important; inset: 0 0 0 var(--mlf-side, var(--rail, 0px)) !important; width: calc(100vw - var(--mlf-side, var(--rail, 0px))) !important;"
    " height: 100vh !important; z-index: 90 !important; border: 0 !important; border-radius: 0 !important; display: block; background: #04060b; }"
    f"html body.mlf-bar-on {_SEL} {{ top: 46px !important; height: calc(100vh - 46px) !important; }}"
    # «position: fixed» рахується від вікна лише коли жоден предок не має зсувів, фільтрів і анімацій
    f"html body div:has({_SEL}), html body section:has({_SEL}) {{ transform: none !important; filter: none !important; animation: none !important;"
    " backdrop-filter: none !important; -webkit-backdrop-filter: none !important; contain: none !important; will-change: auto !important;"
    " perspective: none !important; container-type: normal !important; opacity: 1 !important; }"
    # екран сам підлаштовується під вікно, тож «Масштаб інтерфейсу» його не стискає (інакше він не на все вікно)
    f"html body [data-testid='stMainBlockContainer']:has({_SEL}), html body .main .block-container:has({_SEL}) {{ zoom: 1 !important; }}"
    f"html body:has({_SEL}) [data-testid='stMain'] {{ overflow: hidden !important; }}"
    f"html body:has({_SEL}) [data-testid='stHeader'] {{ display: none !important; }}"
    ".st-key-sbx_box { display: none !important; }"
    "</style>"
)

# світла тема «Космосу»: поруч із глобусом меню теж темне
DARK_RAIL_CSS = (f"<style>html body:has({_SEL}) [data-testid='stSidebar'] {{ background: #2a2738 !important; --sp-ico: #8f8ba6; --sp-sel: #15151d; --sp-hover: rgba(255, 255, 255, .06);"
                 " --text: #fff; --text2: #cdd4e3; --muted: #8d96ab; --faint: #69728a; --line: rgba(130, 160, 215, .16); color: #fff; }</style>")

PAGE = r"""<!doctype html><html lang="uk"><head><meta charset="utf-8"><title>mlf-standby</title><style>
__FONT__
:root { __VARS__ --blue: var(--accent); --green: #8fe06a; --amber: #ffb03a; --plum: #4d4866; --dim: #8d96ab;
  --g1: rgba(30, 43, 68, .92); --g2: rgba(13, 19, 33, .92); --edge: rgba(130, 160, 215, .17); }
* { box-sizing: border-box; margin: 0; padding: 0; }
html { font-size: 10px; } /* 1rem = 10 точок макета 1360×990; розмір рахує fit() */
html, body { height: 100%; overflow: hidden; background: #04060b; color: #fff; -webkit-font-smoothing: antialiased;
  font-family: 'Manrope', 'Segoe UI Variable Text', 'Segoe UI', system-ui, sans-serif; user-select: none; }
body { font-size: 1.45rem; line-height: 1.3; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; text-align: inherit; }
button:focus-visible, input:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
svg { display: block; } .ic { width: 1.8rem; height: 1.8rem; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; flex: none; }
#gl, #fallback { position: fixed; inset: 0; width: 100%; height: 100%; display: block; }
#gl { cursor: grab; transition: opacity .35s; } #gl.drag { cursor: grabbing; } #gl.off { opacity: 0; }
#fallback { display: none; }
#pin { position: fixed; left: 0; top: 0; width: 7.6rem; height: 7.6rem; margin: -3.8rem 0 0 -3.8rem; border-radius: 50%; pointer-events: none;
  border: 1.5px solid rgba(150, 200, 255, .75); background: radial-gradient(circle, rgba(150, 200, 255, .28), rgba(150, 200, 255, .05) 60%, transparent 72%); opacity: 0; transition: opacity .3s; }
#pin::before { content: ""; position: absolute; left: 50%; top: 50%; width: 2rem; height: 2rem; margin: -1rem; border-radius: 50%; background: #fff; box-shadow: 0 0 1.8rem rgba(190, 220, 255, .9); }
#pin i { position: absolute; inset: 0; border-radius: 50%; border: 1px solid rgba(150, 200, 255, .5); animation: ping 3.6s ease-out infinite; }
@keyframes ping { from { transform: scale(1); opacity: .8; } to { transform: scale(1.9); opacity: 0; } }
.still #pin i { animation: none; opacity: 0; }

.card { position: relative; background: linear-gradient(155deg, var(--g1), var(--g2) 70%); border: 1px solid var(--edge); border-radius: 1.3rem;
  box-shadow: 0 2.4rem 5rem -2rem rgba(0, 0, 0, .8); }
.cap { color: var(--dim); font-size: 1.4rem; }
.num { font-weight: 500; letter-spacing: -.02em; font-variant-numeric: tabular-nums; line-height: 1.05; }
.up { color: var(--green); font-weight: 600; } .down { color: var(--amber); font-weight: 600; }

/* ---- шапка ---- */
header { position: absolute; left: 2.8rem; right: 3rem; top: 3rem; display: flex; align-items: center; height: 4rem; z-index: 6; pointer-events: none; }
header > * { pointer-events: auto; }
.back { width: 3.6rem; height: 3.6rem; border-radius: .9rem; background: #1a2235; border: 1px solid var(--edge); display: grid; place-items: center; margin-right: 1.8rem; }
.back:hover { background: #232e48; }
h1 { font-size: 3.5rem; font-weight: 500; letter-spacing: -.03em; line-height: 1; white-space: nowrap; }
.mid { position: absolute; left: 50%; transform: translateX(-50%); display: flex; gap: 1rem; }
.chip { display: flex; align-items: center; gap: .9rem; height: 4rem; min-width: 18rem; padding: 0 1.3rem; border-radius: .9rem; border: 1px solid var(--edge);
  background: linear-gradient(155deg, var(--g1), var(--g2) 70%); font-size: 1.35rem; color: var(--dim); white-space: nowrap; }
.chip b { margin-left: auto; color: #fff; font-weight: 600; font-variant-numeric: tabular-nums; } .chip .ic { width: 1.6rem; height: 1.6rem; }
.find { position: relative; } .find .chip { background: rgba(8, 12, 21, .7); }
.find input { width: 11.5rem; background: none; border: 0; outline: none !important; color: #fff; font: inherit; user-select: text; } .find input::placeholder { color: var(--dim); }
.drop { position: absolute; top: calc(100% + .7rem); left: 0; min-width: 100%; padding: .6rem; border-radius: 1.2rem; background: #121a2b; border: 1px solid var(--edge);
  box-shadow: 0 3rem 6rem -1.5rem rgba(0, 0, 0, .9); display: none; z-index: 20; max-height: 42rem; overflow-y: auto; }
.open > .drop { display: block; }
.drop button { display: flex; gap: 1.4rem; align-items: center; width: 100%; padding: .9rem 1.1rem; border-radius: .8rem; white-space: nowrap; font-size: 1.4rem; }
.drop button:hover, .drop button.on { background: rgba(255, 255, 255, .07); } .drop small { margin-left: auto; color: var(--dim); font-size: 1.25rem; }
.drop p { padding: .9rem 1.1rem; color: var(--dim); font-size: 1.35rem; white-space: nowrap; }
.who { margin-left: auto; display: flex; align-items: center; gap: 1.5rem; }
.badge { display: flex; align-items: center; gap: .7rem; height: 2.7rem; padding: 0 1rem; border-radius: .6rem; font-size: 1.12rem; font-weight: 700; letter-spacing: .05em; text-transform: uppercase; }
.badge i { width: .8rem; height: .8rem; border-radius: 50%; background: currentColor; }
.badge.ok { background: rgba(74, 150, 40, .32); color: var(--green); } .badge.warn { background: rgba(255, 176, 58, .18); color: var(--amber); } .badge.bad { background: rgba(255, 93, 93, .2); color: #ff8585; }
.me { position: relative; } .me > button { display: flex; align-items: center; gap: 1.1rem; font-size: 1.5rem; font-weight: 600; white-space: nowrap; }
.ava { width: 3.9rem; height: 3.9rem; border-radius: 50%; overflow: hidden; display: grid; place-items: center; background: linear-gradient(140deg, var(--blue), #6f4fd8); font-weight: 700; font-size: 1.5rem; }
.ava img { width: 100%; height: 100%; object-fit: cover; } .me .drop { left: auto; right: 0; }
.crumbs { position: absolute; left: 2.8rem; top: 9.1rem; display: flex; gap: .9rem; font-size: 1.45rem; color: #b9c1d2; z-index: 5; } .crumbs b { font-weight: 600; color: #fff; }
.crumbs button:hover { color: #fff; } .crumbs span { opacity: .6; }
.modes { position: absolute; right: 3rem; top: 10.6rem; display: flex; gap: 1.1rem; z-index: 5; }
.seg { display: flex; border-radius: .9rem; background: rgba(20, 27, 43, .85); border: 1px solid var(--edge); overflow: hidden; }
.seg button { display: flex; align-items: center; gap: .7rem; height: 4rem; padding: 0 1.4rem; color: #69728a; font-size: 1.35rem; font-weight: 600; }
.seg button:hover { color: #c4ccdd; } .seg button.on { background: var(--blue); color: #fff; }

/* ---- ліва колонка ---- */
.left { position: absolute; left: 2.8rem; top: 18.8rem; bottom: 3.6rem; width: 25.4rem; display: flex; flex-direction: column; justify-content: space-between; z-index: 3; }
.total { height: 11.4rem; padding: 2rem 2.2rem 1.6rem; }
.total .row { display: flex; justify-content: space-between; align-items: center; } .total .num { font-size: 3.3rem; }
.total .row + .row { margin-top: .9rem; align-items: flex-end; } .total svg.sp { width: 6.2rem; height: 3.6rem; overflow: visible; }
.per { position: relative; } .per > button { color: #c3cadb; font-size: 1.35rem; display: flex; align-items: center; gap: .6rem; } .per .ic { width: 1.2rem; height: 1.2rem; } .per .drop { left: auto; right: 0; min-width: 14rem; }
.kinds { display: grid; gap: 2.2rem; }
.kind { display: flex; align-items: center; gap: 1.6rem; } .kind > span:first-child { width: 5.2rem; height: 5.2rem; border-radius: 1rem; display: grid; place-items: center; color: #0a0f1c; transition: transform .15s; }
.kind:hover > span:first-child { transform: scale(1.05); } .kind .ic { width: 2.4rem; height: 2.4rem; stroke-width: 1.8; } .kind em { display: block; font-style: normal; color: var(--dim); font-size: 1.35rem; margin-bottom: .2rem; } .kind b { font-size: 1.95rem; font-weight: 600; letter-spacing: -.01em; }
.sum h2 { font-size: 1.6rem; font-weight: 700; letter-spacing: .06em; margin-bottom: 1.6rem; } .sum .line { height: 1px; background: rgba(255, 255, 255, .14); margin: 1.7rem 0 1.6rem; width: 17.6rem; }
.sum .big { display: flex; align-items: baseline; gap: 1.2rem; margin: .8rem 0 .8rem; white-space: nowrap; } .sum .big .num { font-size: 4rem; } .sum .big span:last-child { font-size: 1.45rem; } .sum small { font-size: 1.2rem; color: #717a90; display: block; }

/* ---- картка «наступний пост» і кільця ---- */
.next { position: absolute; left: 29.8rem; bottom: 12.4rem; width: 28rem; padding: 1.9rem 2.1rem 1.9rem; z-index: 4; background: linear-gradient(155deg, rgba(30, 43, 68, .86), rgba(11, 16, 28, .9) 70%); backdrop-filter: blur(6px); }
.next .t { display: flex; align-items: center; gap: 1rem; font-size: 1.4rem; font-weight: 600; } .next .t i { width: 1rem; height: 1rem; border-radius: 50%; background: var(--green); } .next.none .t i { background: var(--amber); }
.next .num { font-size: 3.9rem; margin: 1.9rem 0 1.3rem; } .next p { font-size: 1.4rem; color: #aeb7ca; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } .next p b { color: #fff; font-weight: 600; }
.info { position: absolute; right: 1.6rem; top: 1.7rem; color: var(--dim); } .info .ic { width: 1.9rem; height: 1.9rem; } .info:hover { color: #fff; }
.info .tip { position: absolute; right: -.4rem; top: calc(100% + .8rem); width: max-content; max-width: 34rem; padding: 1.1rem 1.4rem; border-radius: 1rem; background: #121a2b; border: 1px solid var(--edge); font-size: 1.32rem; color: #c9d1e2;
  display: none; z-index: 20; line-height: 1.6; box-shadow: 0 2rem 5rem rgba(0, 0, 0, .7); } .info:hover .tip { display: block; } .next .info .tip { top: auto; bottom: calc(100% + .8rem); }
.tip div { display: flex; gap: 2rem; justify-content: space-between; } .tip div span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 18rem; }
.rings { position: absolute; right: 27.6rem; bottom: 2.8rem; display: flex; gap: 1.8rem; z-index: 3; }
.ring { position: relative; width: 9.8rem; height: 9.8rem; display: grid; place-content: center; text-align: center; border-radius: 50%; background: rgba(5, 8, 15, .72); } .ring svg { position: absolute; inset: 0; width: 100%; height: 100%; transform: rotate(-90deg); }
.ring circle { fill: none; stroke-width: 3.6; } .ring .bg { stroke: rgba(255, 255, 255, .2); } .ring .fg { stroke-linecap: round; transition: stroke-dasharray .8s; } .ring b { font-size: 2.6rem; font-weight: 500; letter-spacing: -.02em; line-height: 1; } .ring b small { font-size: 1.5rem; } .ring em { font-style: normal; font-size: 1.12rem; color: #a4adc0; margin-top: .3rem; }

/* ---- права колонка ---- */
.right { position: absolute; right: 3rem; top: 18.8rem; bottom: 2.8rem; width: 21.6rem; display: flex; flex-direction: column; justify-content: space-between; gap: 2rem; z-index: 3; }
.area { height: 21.8rem; padding: 2rem 2.2rem 0; } .area .plot { position: absolute; inset: 0; border-radius: inherit; overflow: hidden; } .area .num { font-size: 3.3rem; margin-top: .8rem; } .area .plot svg { position: absolute; left: 0; right: 0; bottom: 0; width: 100%; height: 12.4rem; }
.area > *:not(.plot):not(.flag):not(.info) { position: relative; } .area .info { z-index: 3; }
.flag { position: absolute; padding: .5rem .9rem; border-radius: .6rem; background: var(--green); color: #0d1a08; font-size: 1.2rem; font-weight: 700; transform: translate(-100%, -100%); white-space: nowrap; } .flag.neg { background: var(--amber); }
.flag::after { content: ""; position: absolute; left: calc(100% + .6rem); top: calc(100% + .1rem); width: .9rem; height: .9rem; border-radius: 50%; background: #dff6ff; border: 2px solid #17324a; }
.qty { flex: 0 1 43rem; min-height: 34rem; display: flex; flex-direction: column; } .qty .top { padding: 2.4rem 2.2rem 0; } .qty h2 { font-size: 2rem; white-space: nowrap; font-weight: 500; display: flex; align-items: center; justify-content: space-between; letter-spacing: -.01em; } .qty h2 button { color: #dfe5f2; } .qty h2 button:hover { color: var(--blue); }
.qty .top .cap { margin-top: .8rem; } .bars { flex: 1; display: grid; grid-template-columns: repeat(4, 1fr); gap: 1.3rem; padding: 1.2rem 2.2rem 1.9rem; min-height: 0; align-items: stretch; }
.bar { display: flex; flex-direction: column; justify-content: flex-end; align-items: center; min-height: 0; } .bar span { font-size: 1.28rem; font-weight: 600; margin-bottom: .9rem; white-space: nowrap; } .bar i { width: 100%; border-radius: .5rem; transition: height .8s cubic-bezier(.2, .8, .2, 1); min-height: .4rem; }
.leg { border-top: 1px solid rgba(255, 255, 255, .1); padding: 1.5rem 2.2rem 1.7rem; display: grid; gap: 1.05rem; } .leg div { display: flex; align-items: center; gap: 1.1rem; font-size: 1.35rem; } .leg i { width: .8rem; height: .8rem; border-radius: 50%; } .leg em { margin-left: auto; font-style: normal; color: var(--dim); font-size: 1.25rem; font-variant-numeric: tabular-nums; }
.c0 { background: var(--blue); } .c1 { background: var(--green); } .c2 { background: var(--plum); } .c3 { background: var(--amber); }
.ui { position: fixed; inset: 0; overflow: hidden; pointer-events: none; } .ui .card, .ui button, .ui input, .ui .chip, .ui .badge { pointer-events: auto; }
.wait .num, .wait .kind b, .wait .ring b { opacity: .25; }

/* ---- телефон або вузьке вікно: ті самі блоки одним стовпчиком під глобусом ---- */
.narrow, .narrow body { overflow-y: auto; height: auto; } .narrow #gl, .narrow #fallback { position: absolute; height: 46rem; } .narrow #pin { position: absolute; }
.narrow .ui { position: relative; inset: auto; overflow: visible; padding: 0 1.6rem 2.4rem; display: grid; gap: 1.6rem; padding-top: 42rem; }
.narrow header { position: absolute; left: 1.6rem; right: 1.6rem; top: 1.6rem; } .narrow .mid, .narrow .me > button > span:nth-child(2) { display: none; } .narrow .crumbs { display: none; } .narrow .modes { left: 1.6rem; right: auto; top: 6.8rem; } .narrow h1 { font-size: 2.4rem; } .narrow .back { flex: none; margin-right: 1.2rem; } .narrow .who { gap: 1rem; } .narrow #name, .narrow .me > button > svg { display: none; }
.narrow .left, .narrow .right, .narrow .next, .narrow .rings { position: relative; inset: auto; width: auto; gap: 1.6rem; } .narrow .rings { justify-content: center; order: 2; } .narrow .next { order: 1; } .narrow .left { order: 3; } .narrow .right { order: 4; } .narrow .qty { flex: none; height: 40rem; }
@media (prefers-reduced-motion: reduce) { #pin i { animation: none; opacity: 0; } }
</style></head><body>
<canvas id="gl"></canvas><canvas id="fallback"></canvas><div id="pin"><i></i></div>
<div class="ui wait" id="ui">
  <header>
    <button class="back" id="back" title="Назад" aria-label="Назад"><svg class="ic" viewBox="0 0 24 24"><path d="M20 12H4m6-6-6 6 6 6"/></svg></button>
    <h1>Очікування</h1>
    <div class="mid">
      <div class="find" id="find"><label class="chip"><svg class="ic" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg><input id="q" placeholder="Пошук" autocomplete="off" aria-label="Пошук сторінки або поста"></label><div class="drop" id="found"></div></div>
      <div class="chip" title="Точний час"><svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>Зараз<b id="clock">--:--:--</b></div>
      <div class="chip" id="todayc" title="Скільки постів уже вийшло сьогодні і скільки має вийти за день"><svg class="ic" viewBox="0 0 24 24"><path d="M7 17 17 7M9 7h8v8"/></svg>Сьогодні<b id="today">—</b></div>
    </div>
    <div class="who">
      <button class="badge ok" id="badge"><i></i><span>…</span></button>
      <div class="me" id="me"><button aria-haspopup="true"><span class="ava" id="ava"></span><span id="name"></span><svg class="ic" viewBox="0 0 24 24" style="width:1.4rem;height:1.4rem"><path d="m5 9 7 7 7-7"/></svg></button><div class="drop" id="menu"></div></div>
    </div>
  </header>
  <nav class="crumbs" id="crumbs"></nav>
  <div class="modes">
    <div class="seg" id="light"><button data-v="0" title="Ніч: видно вогні міст" aria-label="Ніч"><svg class="ic" viewBox="0 0 24 24"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z"/></svg></button><button data-v="1" title="День: видно рельєф" aria-label="День"><svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 3v2m0 14v2M3 12h2m14 0h2M5.6 5.6 7 7m10 10 1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4"/></svg></button></div>
    <div class="seg" id="dim"><button data-v="0"><svg class="ic" viewBox="0 0 24 24"><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Zm0 9 8-4.5M12 12v9m0-9L4 7.5"/></svg>3D</button><button data-v="1"><svg class="ic" viewBox="0 0 24 24"><path d="m12 4 9 5-9 5-9-5 9-5Zm-9 10 9 5 9-5"/></svg>2D</button></div>
  </div>

  <section class="left">
    <div class="card total"><div class="row"><span class="cap" id="tcap">Перегляди</span><div class="per" id="per"><button><span id="pname"></span><svg class="ic" viewBox="0 0 24 24"><path d="m5 9 7 7 7-7"/></svg></button><div class="drop" id="pdrop"></div></div></div>
      <div class="row"><span class="num" id="total">—</span><svg class="sp" id="spark" viewBox="0 0 62 36" preserveAspectRatio="none"></svg></div></div>
    <div class="kinds">
      <button class="kind" data-go="queue" title="Уже відкладено в Telegram — вийдуть самі, навіть без комп'ютера"><span class="c0" style="color:#fff"><svg class="ic" viewBox="0 0 24 24"><path d="M21 4 3 11l6 2.5L18 7l-6.5 7.5V20l3-3.5 4 3L21 4Z"/></svg></span><span><em>У Telegram</em><b id="k0">—</b></span></button>
      <button class="kind" data-go="history" title="Усього вийшло в канал"><span class="c1"><svg class="ic" viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2.5"/><path d="m8.5 12 2.5 2.5 4.5-5"/></svg></span><span><em>Опубліковано</em><b id="k1">—</b></span></button>
      <button class="kind" data-go="queue" title="Чекають у черзі програми"><span class="c3"><svg class="ic" viewBox="0 0 24 24"><path d="m12 4 8.5 4.5L12 13 3.5 8.5 12 4Zm-8.500 8.500L12 17l8.500-4.500M3.500 16.500 12 21l8.500-4.500"/></svg></span><span><em>У черзі</em><b id="k2">—</b></span></button>
    </div>
    <div class="sum"><h2>ПОСТИ</h2><div class="cap">За 30 днів</div><div class="big"><span class="num" id="m">—</span><span id="md"></span></div><small id="mp">&nbsp;</small>
      <div class="line"></div><div class="cap">За рік</div><div class="big"><span class="num" id="y">—</span><span id="yd"></span></div><small id="yp">&nbsp;</small></div>
  </section>

  <section class="card next" id="next"><div class="t"><i></i><span id="nt">Наступний пост</span></div><button class="info" aria-label="Найближчі пости"><svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8.200v.1"/></svg><span class="tip" id="ntip"></span></button><div class="num" id="left">—</div><p id="np">&nbsp;</p></section>

  <section class="rings"><div class="ring" id="r0"><svg viewBox="0 0 98 98"><circle class="bg" cx="49" cy="49" r="45"/><circle class="fg" cx="49" cy="49" r="45" stroke="#ffb03a"/></svg><b></b><em>Сьогодні</em></div><div class="ring" id="r1"><svg viewBox="0 0 98 98"><circle class="bg" cx="49" cy="49" r="45"/><circle class="fg" cx="49" cy="49" r="45" stroke="#8fe06a"/></svg><b></b><em>Тиждень</em></div></section>

  <section class="right">
    <div class="card area" id="area"><div class="plot"><svg id="plot" viewBox="0 0 216 124" preserveAspectRatio="none"></svg></div><div class="cap" id="at">…</div><div class="num" id="av">—</div><button class="info" aria-label="Пояснення"><svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8.200v.1"/></svg><span class="tip" id="atip"></span></button><div class="flag" id="flag"></div></div>
    <div class="card qty"><div class="top"><h2>Коли виходить<button data-go="history" title="Відкрити історію" aria-label="Відкрити історію"><svg class="ic" viewBox="0 0 24 24"><path d="M7 17 17 7M9 7h8v8"/></svg></button></h2><div class="cap">Пости за часом доби</div></div><div class="bars" id="bars"></div><div class="leg" id="leg"></div></div>
  </section>
</div>
<script>
const C = __CONF__, W = window.parent, $ = id => document.getElementById(id);
const BASE = 'http://' + ((h => h.includes(':') ? '[' + h + ']' : h)(W.location.hostname || '127.0.0.1')) + ':' + C.port;
const LS = (() => { try { return W.localStorage; } catch (e) { return null; } })();
const lget = (k, d) => { try { const v = LS && LS.getItem('mlf_sb_' + k); return v === null || v === undefined ? d : JSON.parse(v); } catch (e) { return d; } };
const lset = (k, v) => { try { LS && LS.setItem('mlf_sb_' + k, JSON.stringify(v)); } catch (e) {} };
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const nf = n => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 1 : 2).replace('.', ',') + ' млн' : String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
const p2 = n => String(n).padStart(2, '0');
async function api(op, x) { try { const r = await fetch(BASE + '/j/' + C.key + '/sb', {method: 'POST', body: JSON.stringify({op, ...x})}); return await r.json(); } catch (e) { return null; } }
let S = null, skew = 0, per = lget('per', '7');
document.documentElement.classList.toggle('still', C.still);

/* ---------- переходи: натискаємо справжнє меню програми ---------- */
const nameOf = k => (C.pages.find(p => p[0] === k) || [])[1];
function go(k) { const n = nameOf(k); if (!n) return;
  const l = [...W.document.querySelectorAll('[data-testid="stSidebar"] [role="radiogroup"] label')].find(x => x.textContent.includes(n));
  if (l) l.click(); else { lset('goto', k); press(C.kiosk); } }
const press = k => { const b = W.document.querySelector('.st-key-' + k + ' button'); if (b) b.click(); };
document.querySelectorAll('[data-go]').forEach(b => b.onclick = () => go(b.dataset.go));
$('back').onclick = () => C.is_kiosk ? press(C.kiosk) : go(C.back);
if (!C.is_kiosk) { const k = lget('goto', null); if (k) { lset('goto', null); setTimeout(() => go(k), 300); } }
const crumb = (k, n) => k ? `<button data-c="${k}">${esc(n)}</button><span>/</span>` : `<b>${esc(n)}</b>`;
$('crumbs').innerHTML = (nameOf('history') ? crumb('history', 'Канал') : '') + (nameOf('queue') ? crumb('queue', 'Черга') : '') + crumb('', 'Стан');
$('crumbs').querySelectorAll('[data-c]').forEach(b => b.onclick = () => go(b.dataset.c));
$('name').textContent = C.name; $('ava').innerHTML = C.logo ? `<img src="${C.logo}" alt="">` : esc((C.name.match(/[\p{L}\d]/u) || ['M'])[0].toUpperCase());
$('menu').innerHTML = (C.chan ? `<p>${esc(C.chan)}</p>` : '') + [['new', 'Новий пост'], ['queue', 'Черга'], ['settings', 'Налаштування']].filter(x => nameOf(x[0])).map(x => `<button data-m="${x[0]}">${x[1]}</button>`).join('')
  + `<button data-full="1">${C.is_kiosk ? 'Повернути меню' : 'На весь екран'}</button>`;
$('menu').querySelectorAll('[data-m]').forEach(b => b.onclick = () => go(b.dataset.m));
$('menu').querySelector('[data-full]').onclick = () => { const d = W.document;
  try { if (C.is_kiosk) { if (d.fullscreenElement) d.exitFullscreen(); } else if (!d.fullscreenElement) { const r = d.documentElement.requestFullscreen(); if (r && r.catch) r.catch(() => {}); } } catch (e) {}
  press(C.kiosk); };
for (const id of ['me', 'per']) $(id).querySelector('button').onclick = e => { e.stopPropagation(); const o = $(id).classList.contains('open'); closeAll(); if (!o) $(id).classList.add('open'); };
const closeAll = () => document.querySelectorAll('.open').forEach(x => x.classList.remove('open'));
document.addEventListener('click', e => { if (!e.target.closest('.find')) closeAll(); });

/* ---------- пошук: сторінки й заплановані пости ---------- */
let hits = [], hi = 0;
function search() { const q = $('q').value.trim().toLowerCase(); closeAll(); if (!q) return;
  hits = C.pages.filter(p => p[0] !== 'standby' && p[1].toLowerCase().includes(q)).map(p => ({t: p[1], s: 'сторінка', k: p[0]}))
    .concat(((S && S.up) || []).filter(u => (u.title + ' ' + u.id).toLowerCase().includes(q)).map(u => ({t: u.title, s: u.when, k: 'queue', id: u.id}))).slice(0, 9); hi = 0;
  $('find').classList.add('open'); paintHits(); }
function paintHits() { $('found').innerHTML = hits.length ? hits.map((h, i) => `<button data-i="${i}" class="${i === hi ? 'on' : ''}"><span>${esc(h.t)}</span><small>${esc(h.s)}</small></button>`).join('') : '<p>Нічого не знайшлося</p>';
  $('found').querySelectorAll('[data-i]').forEach(b => b.onclick = () => pick(hits[+b.dataset.i])); }
function pick(h) { if (!h) return; if (h.id) { try { LS.setItem('mlf_qs_sel', JSON.stringify(h.id)); } catch (e) {} } go(h.k); }
$('q').oninput = search; $('q').onkeydown = e => { if (e.key === 'Escape') { $('q').value = ''; closeAll(); $('q').blur(); } else if (e.key === 'Enter') pick(hits[hi]);
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (hits.length) { hi = (hi + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; paintHits(); } } e.stopPropagation(); };

/* ---------- дані ---------- */
function smooth(P) { if (P.length < 2) return ''; let d = `M${P[0][0]},${P[0][1]}`; for (let i = 0; i < P.length - 1; i++) { const a = P[Math.max(0, i - 1)], b = P[i], c = P[i + 1], e = P[Math.min(P.length - 1, i + 2)], k = .16;
  d += `C${(b[0] + (c[0] - a[0]) * k).toFixed(1)},${(b[1] + (c[1] - a[1]) * k).toFixed(1)} ${(c[0] - (e[0] - b[0]) * k).toFixed(1)},${(c[1] - (e[1] - b[1]) * k).toFixed(1)} ${c[0].toFixed(1)},${c[1].toFixed(1)}`; } return d; }
function scale(v, w, top, bot) { const lo = Math.min(...v), hi = Math.max(...v), r = hi - lo || 1; return v.map((x, i) => [v.length > 1 ? i / (v.length - 1) * w : 0, hi === lo ? (top + bot) / 2 : bot - (x - lo) / r * (bot - top)]); }
const trend = d => d === null || d === undefined ? '' : d >= 0 ? `<span class="up">▲ +${d}%</span>` : `<span class="down">▼ ${d}%</span>`.replace('-', '−');
const PN = {7: '7 днів', 30: '30 днів', 365: 'Рік'};
function paintTotal() { const [n, sp] = S.h.periods[per]; $('tcap').textContent = S.h.has_views ? 'Перегляди' : 'Вийшло'; $('total').textContent = nf(n); $('pname').textContent = PN[per];
  $('spark').innerHTML = `<path d="${smooth(scale(sp, 62, 3, 33))}" fill="none" stroke="#8fe06a" stroke-width="1.6" vector-effect="non-scaling-stroke" stroke-linecap="round"/>`;
  $('pdrop').innerHTML = Object.keys(PN).map(k => `<button data-p="${k}" class="${k === per ? 'on' : ''}">${PN[k]}</button>`).join(''); $('pdrop').querySelectorAll('[data-p]').forEach(b => b.onclick = () => { per = b.dataset.p; lset('per', per); closeAll(); paintTotal(); }); }
function ring(el, pct, title) { el.title = title; el.querySelector('b').innerHTML = `${pct}<small>%</small>`; const L = 2 * Math.PI * 45; el.querySelector('.fg').style.strokeDasharray = `${pct ? Math.max(1, L * pct / 100) : 0} ${L}`; el.querySelector('.fg').style.opacity = pct ? 1 : 0; }
function paint() {
  $('ui').classList.remove('wait'); paintTotal(); const h = S.h;
  $('k0').textContent = nf(S.tg); $('k1').textContent = nf(S.total); $('k2').textContent = nf(S.queue);
  $('m').textContent = nf(h.month.n); $('md').innerHTML = trend(h.month.d); $('mp').textContent = h.month.prev ? `Було ${nf(h.month.prev)} за попередні 30 днів` : 'Порівняння з\u2019явиться за місяць';
  $('y').textContent = nf(h.year.n); $('yd').innerHTML = trend(h.year.d); $('yp').textContent = h.year.prev ? `Було ${nf(h.year.prev)} роком раніше` : h.first ? `Перший пост — ${h.first}` : 'Публікацій ще не було';
  $('today').textContent = S.today_all ? `${S.today} із ${S.today_all}` : 'немає';
  const b = $('badge'); b.className = 'badge ' + S.status.k; b.title = S.status.tip; b.querySelector('span').textContent = S.status.t; b.onclick = () => go('queue');
  ring($('r0'), S.today_all ? Math.round(S.today / S.today_all * 100) : 0, `Сьогодні вийшло ${S.today} із ${S.today_all}`); ring($('r1'), Math.round(S.week_days / 7 * 100), `Пости заплановано на ${S.week_days} із 7 найближчих днів`);
  const a = S.area, P = scale(a.pts, 216, 30, 84), line = smooth(P), k = P.length > 1 ? Math.max(1, Math.round((P.length - 1) * .72)) : 0;
  $('at').textContent = a.title; $('av').textContent = nf(a.value);
  $('plot').innerHTML = `<defs><linearGradient id="ga" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8fe06a" stop-opacity=".34"/><stop offset="1" stop-color="#8fe06a" stop-opacity="0"/></linearGradient></defs><path d="${line}L216,124L0,124Z" fill="url(#ga)"/><path d="${line}" fill="none" stroke="#8fe06a" stroke-width="1.6" vector-effect="non-scaling-stroke"/>`;
  const f = $('flag'); f.style.display = a.d === null || !P.length ? 'none' : ''; f.className = 'flag' + (a.d < 0 ? ' neg' : ''); f.textContent = (a.d < 0 ? '↓ ' : '↑ ') + Math.abs(a.d) + '%';
  if (P.length) { f.style.left = `calc(${(P[k][0] / 216 * 100).toFixed(1)}% - 1rem)`; f.style.top = `calc(21.8rem - 12.4rem + ${(P[k][1] / 124 * 12.4).toFixed(2)}rem - .6rem)`; }
  $('atip').innerHTML = `${esc(a.tip)}: ${a.diff >= 0 ? '+' : '−'}${nf(Math.abs(a.diff))}<br>${esc(a.days[0] || '')} — ${esc(a.days[a.days.length - 1] || '')}`;
  const mx = Math.max(1, ...h.parts.map(p => p.pct));
  $('bars').innerHTML = h.parts.map((p, i) => `<div class="bar" title="${esc(p.name)}: ${p.n} постів за 90 днів"><span>${String(p.pct).replace('.', ',')}%</span><i class="c${i}" style="height:${(p.pct / mx * 84).toFixed(1)}%"></i></div>`).join('');
  $('leg').innerHTML = h.parts.map((p, i) => `<div><i class="c${i}"></i>${esc(p.name)}<em>${p.avg !== null ? '≈ ' + nf(p.avg) + ' перегл.' : p.n + ' пост.'}</em></div>`).join('');
  $('next').classList.toggle('none', !S.next);
  $('np').title = S.next ? S.next.title : ''; $('np').innerHTML = S.next ? `<b>${esc(S.next.when)}</b> · ${esc(S.next.title)}` : 'Додай пост або признач йому час';
  $('ntip').innerHTML = S.up.length ? S.up.slice(0, 6).map(u => `<div><span>${esc(u.title)}</span><b>${esc(u.when)}</b></div>`).join('') : 'Нічого не заплановано'; tick();
}
function tick() { const n = new Date(); $('clock').textContent = `${p2(n.getHours())}:${p2(n.getMinutes())}:${p2(n.getSeconds())}`; if (!S) return;
  if (!S.next) { $('nt').textContent = 'Наступний пост'; $('left').textContent = 'немає'; return; }
  let s = Math.round((S.next.ts - Date.now() - skew) / 1000); $('nt').textContent = s > 0 ? 'Наступний пост через' : 'Наступний пост'; if (s <= 0) { $('left').textContent = 'виходить'; if (s === -3 || s === -20) load(); return; }
  const d = Math.floor(s / 86400); s -= d * 86400; $('left').textContent = (d ? d + ' дн. ' : '') + `${p2(Math.floor(s / 3600))}:${p2(Math.floor(s / 60) % 60)}` + (d ? '' : ':' + p2(s % 60)); }
async function load() { const j = await api('state'); if (j && j.ok) { S = j; skew = j.now - Date.now(); if (Math.abs(skew) < 3000) skew = 0; paint(); } else if (!S) setTimeout(load, 2000); }
load(); setInterval(load, 15000); setInterval(tick, 1000); tick();

/* ---------- розмір: усе масштабується разом, як на макеті ---------- */
let R = 1, cx = 0, cy = 0, narrow = false;
function side() {  // де закінчується меню програми: вузька смуга (відступ сторінки) або звичайна бокова панель
  try { if (W.innerWidth < 760) return 0; const vc = W.document.querySelector('[data-testid="stAppViewContainer"]'), sb = W.document.querySelector('[data-testid="stSidebar"]');
    const pad = vc ? parseFloat(W.getComputedStyle(vc).paddingLeft) || 0 : 0; if (pad > 20) return Math.round(pad);
    if (sb) { const r = sb.getBoundingClientRect(); if (r.width > 30 && r.right > 30) return Math.round(r.right); } } catch (e) {} return 0; }
function fit() {
  const x = side(); W.document.documentElement.style.setProperty('--mlf-side', x + 'px');
  const w = innerWidth, h = innerHeight; narrow = w < 820; const u = narrow ? 1 : Math.max(.62, Math.min(w / 1360, h / 990));
  document.documentElement.classList.toggle('narrow', narrow); document.documentElement.style.fontSize = (10 * u) + 'px';
  if (narrow) { R = Math.min(w * .42, 170); cx = w / 2; cy = 260; } else { R = 35 * 10 * u; const l = (2.8 + 25.4) * 10 * u, r = (3 + 21.6) * 10 * u; cx = l + (w - l - r) / 2 + 12 * u; cy = h * .52; R = Math.min(R, (w - l - r) * .45); if (h > 990 * u * 1.02) cy = h * .5; }
  if (window.globe) globe.size(); }
addEventListener('resize', fit); let was = -1; setInterval(() => { const x = side(); if (x !== was) { was = x; fit(); } }, 700);

/* ================= ГЛОБУС =================
   Один прямокутник на весь екран; куля, рельєф, вогні, лінії й сяйво рахуються у шейдері. */
const VS = `#version 300 es
in vec2 a; void main() { gl_Position = vec4(a, 0., 1.); }`;
const FS = `#version 300 es
precision highp float; out vec4 O;
uniform vec2 uRes, uC; uniform float uR, uT, uDay, uFlat, uReady; uniform vec2 uRot; uniform sampler2D tL, tC, tH;
const float PI = 3.14159265;
float hash(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float vn(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * f * (f * (f * 6. - 15.) + 10.);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z); }
float h2(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
vec3 geo(vec3 v) { float c = cos(uRot.y), s = sin(uRot.y); v = vec3(v.x, v.y * c + v.z * s, -v.y * s + v.z * c);
  c = cos(uRot.x); s = sin(uRot.x); return vec3(v.x * c + v.z * s, v.y, -v.x * s + v.z * c); } // y — полюс, z — довгота 0
vec2 uvOf(vec3 g) { return vec2(atan(g.x, g.z) / (2. * PI) + .5, .5 - asin(clamp(g.y, -1., 1.)) / PI); }
vec3 ofUv(vec2 u) { float lo = (u.x - .5) * 2. * PI, la = (.5 - u.y) * PI; return vec3(sin(lo) * cos(la), sin(la), cos(lo) * cos(la)); }
float coast(vec2 u) { return textureLod(tC, u, 0.).r - .5; }
float topo(vec2 u, float l) { return textureLod(tH, u, l).r; }
float height(vec2 u) { float c = coast(u); return c > 0. ? .016 + .030 * topo(u, 1.) * smoothstep(0., .12, c) : 0.; }
float fbm(vec3 p) { return vn(p) * .62 + vn(p * 2.03 + 5.1) * .26 + vn(p * 4.1 + 9.7) * .12; }
// ізолінії, як на морській карті: замкнені кільця навколо «вершин» шуму, товщина — один піксель
float lines(float v, float n, float lo) { float l = v * n, w = max(fwidth(l), 1e-4); float f = abs(fract(l) - .5); return smoothstep(1.15, .25, (.5 - f) / w) * smoothstep(.62, .22, w) * smoothstep(lo, lo + .012, v); }
vec3 landCol(vec2 u, vec3 g, vec3 n, vec3 v, float c, float px) {
  float t = topo(u, 0.), d = 1.6 / 2048.; float dx = topo(u + vec2(d, 0.), 1.) - topo(u - vec2(d, 0.), 1.), dy = topo(u + vec2(0., d * 2.), 1.) - topo(u - vec2(0., d * 2.), 1.);
  float rel = clamp((-dx * .8 + dy * .9) * 3.2, -1., 1.); float ndv = max(n.z, 0.);
  float key = pow(clamp(dot(n, normalize(vec3(-.45, .55, .55))), 0., 1.), 1.2);
  vec3 col = mix(vec3(.010, .020, .090), vec3(.040, .080, .300), key * .8 + .10) * (1. + rel * 1.0);
  col += vec3(.16, .24, .42) * max(rel, 0.) * (.35 + .5 * key) + vec3(.05, .08, .16) * smoothstep(.25, .8, t);
  col += vec3(.42, .55, .72) * smoothstep(.10, 0., c) * (.30 + .4 * key);                                  // світлий край берега
  float L = textureLod(tL, u, .4).r, G = textureLod(tL, u, 3.4).r;
  vec2 su = u * vec2(1500., 750.), si = floor(su); float cl = smoothstep(.42, .74, vn(g * 9. + 3.3)); // іскри — купками, а не рівно по всій суші
  float sp = step(.975 - .085 * cl, h2(si)) * smoothstep(.5, .12, length((su - si - .5) * vec2(max(.3, cos((u.y - .5) * PI)), 1.))) * step(abs(u.y - .5), .36) * (.30 + .9 * cl) * (.35 + 1.0 * h2(si + 3.1));
  float tw = .75 + .25 * sin(uT * 1.3 + h2(floor(u * 700.)) * 40.);
  vec3 lights = vec3(1., .93, .80) * (pow(L, .9) * 1.05 + sp * 1.25 * tw) + vec3(1., .74, .42) * G * .30;
  col += lights * mix(1., .16, uDay);
  vec3 day = mix(vec3(.13, .22, .34), vec3(.50, .61, .72), clamp(t * 1.7 + .1, 0., 1.)) * (.30 + 1.05 * key) * (1. + rel * 1.3);
  col = mix(col, day, uDay * .85);
  return col * mix(.55, 1., smoothstep(0., .5, ndv)) + vec3(.10, .26, .48) * pow(1. - ndv, 3.) * .8; }
vec3 seaCol(vec2 u, vec3 g, vec3 n, float px, float c, float ln) {
  float f = 1. - max(n.z, 0.); float side = dot(normalize(n.xy + 1e-4), normalize(vec2(-1., -.12)));      // світло зліва і праворуч знизу
  float side2 = dot(normalize(n.xy + 1e-4), normalize(vec2(.80, -.60)));
  float a = pow(f, 1.15) * smoothstep(-.05, 1., side), b = pow(f, 1.35) * smoothstep(.25, 1., side2), e = pow(f, 4.) * .35;
  vec3 col = vec3(.014, .030, .050) + vec3(.012, .030, .048) * (1. - f);
  col += vec3(.30, .50, .62) * a * .95 + vec3(.24, .47, .62) * b * .95 + vec3(.07, .22, .36) * e;
  col += vec3(.50, .72, .84) * pow(f, 5.) * smoothstep(.25, 1., max(side, side2)) * .40;
  float gr = (.5 + .5 * cos(g.y * 430.)) * (.5 + .5 * cos(atan(g.x, g.z) * 360.)); col *= 1. + (gr - .25) * .34 * smoothstep(.0052, .0026, px);
  col += vec3(.17, .47, .68) * ln * (.80 - .3 * a);
  col += vec3(.16, .42, .58) * smoothstep(-.16, 0., c) * .20;
  return mix(col, col * 1.5 + vec3(.02, .06, .10), uDay * .7); }
const float SH = 1.075;
float shellV(vec2 p, float zs) { float z2 = max(SH * SH - dot(p, p), 0.); return fbm(geo(vec3(p, zs * sqrt(z2)) / SH) * 1.75 + 11.4); }
void main() {
  vec2 fc = vec2(gl_FragCoord.x, gl_FragCoord.y), p = (fc - uC) / uR; float px = 1. / uR, r = length(p);
  vec3 bg = vec3(.008, .011, .020); vec2 sc = floor(fc / 3.), cell = floor(fc / 46.); 
  vec2 so = vec2(h2(cell), h2(cell + 9.7)) * 40. + 3.; float sd = length(fc - cell * 46. - so); float st = smoothstep(1.5, .3, sd) * step(.62, h2(cell + 3.3)) * (.35 + .65 * h2(cell + 5.1));
  bg += vec3(.5, .75, 1.) * st * smoothstep(2.3, 1., r) * .55;
  vec3 col = bg; vec3 gs = geo(vec3(p, sqrt(max(1. - r * r, 0.)))); // шум для ліній рахуємо поза розгалуженнями — інакше похідні неправильні
  vec2 fq = p / vec2(1.30, .65), fu = vec2(fq.x * .5 + .5 + uRot.x / (2. * PI), .5 - fq.y * .5);
  float vSea = fbm((uFlat > .5 ? ofUv(fu) : gs) * 1.9 + 3.1), lSea = lines(vSea, 30., .545), lBack = 0., lFront = 0.;
  if (uFlat < .5) { float vb = shellV(p, -1.), vf = shellV(p, 1.); lBack = lines(vb, 30., .52); lFront = lines(vf, 30., .52); }
  if (uFlat > .5) {
    vec2 q = p / vec2(1.30, .65); vec2 u = vec2(fract(q.x * .5 + .5 + uRot.x / (2. * PI)), .5 - q.y * .5); float inb = step(abs(q.x), 1.) * step(abs(q.y), 1.);
    float fade = smoothstep(1., .90, abs(q.x)) * smoothstep(1., .88, abs(q.y)); vec3 g = ofUv(u); vec3 n = normalize(vec3(q.x * -.25, q.y * .25, 1.)); float c = coast(u);
    vec3 sea = vec3(.014, .034, .068) + vec3(.05, .15, .26) * pow(clamp(1. - length(q * vec2(.7, .8)), 0., 1.), 1.4) + vec3(.17, .47, .68) * lSea * .75; sea = mix(sea, sea * 1.5 + .03, uDay);
    vec3 la = landCol(u, g, normalize(vec3(-.3, .35, .9)), vec3(0,0,1), c, px); float m = smoothstep(-.02, .02, c);
    vec3 mapc = mix(sea, la, m); col = mix(bg, mapc, inb * fade * uReady); col += vec3(.08, .24, .48) * exp(-pow(max(0., length(max(abs(p) - vec2(1.15, .5), 0.))), 1.) * 5.) * .22;
  } else {
    float d = max(r - 1., 0.); vec2 dir = p / max(r, 1e-3); float s1 = smoothstep(-.6, 1., dot(dir, normalize(vec2(-1., .15)))), s2 = smoothstep(-.2, 1., dot(dir, normalize(vec2(.7, -.7))));
    float lit = .42 + .55 * s1 + .45 * s2;
    vec3 glow = vec3(.07, .21, .34) * exp(-d * 13.) * .80 * lit + vec3(.028, .085, .165) * exp(-d * 2.6) * .85 * lit;
    col = bg + glow * step(1., r); float rim = smoothstep(SH, SH - .012, r);
    col += vec3(.16, .40, .56) * lBack * .60 * rim;
    const float TOP = 1.046;
    if (r < TOP) { // крокуємо від вершини рельєфу до рівня моря — виходять справжні товсті береги
      float hit = 0., rad = TOP, prev = TOP; vec3 v; vec2 u; const int N = 18;
      for (int i = 0; i <= N; i++) { rad = mix(TOP, 1., float(i) / float(N)); float z2 = rad * rad - r * r; if (z2 <= 0.) break; v = vec3(p, sqrt(z2)) / rad; u = uvOf(geo(v)); float h = height(u); if (h > 0. && 1. + h >= rad) { hit = 1.; break; } }
      vec3 surf; float cov = 1.;
      if (hit > .5) { vec3 g = geo(v); float c = coast(u), h = height(u); surf = landCol(u, g, v, vec3(0,0,1), c, px);
        float wall = smoothstep(.0012, .006, 1. + h - rad); float rk = .55 + .9 * vn(g * 260.); float lm = .45 + .55 * clamp(dot(v, normalize(vec3(-.5, .3, .6))), 0., 1.);
        surf = mix(surf, mix(vec3(.07, .10, .18), vec3(.78, .72, .68), pow(vn(g * 170.), 2.2)) * lm * mix(1., 1.25, uDay) + vec3(.9, .8, .68) * step(.80, vn(g * 210. + 4.)) * .45, wall * .88); }
      else if (r < 1.) { v = vec3(p, sqrt(1. - r * r)); vec3 g = geo(v); u = uvOf(g); surf = seaCol(u, g, v, px, coast(u), lSea); cov = smoothstep(1., 1. - 1.6 * px, r); }
      else cov = 0.;
      col = mix(col, mix(vec3(.012, .026, .052), surf, uReady), cov); }
    col += vec3(.18, .46, .64) * lFront * .55 * rim * smoothstep(.72, 1., r);
    vec2 dc = floor(fc / 21.); vec2 dof = vec2(h2(dc + 1.7), h2(dc + 4.1)) * 17. + 2.; float dd = length(fc - dc * 21. - dof); col += vec3(.75, .9, 1.) * smoothstep(1.3, .2, dd) * step(.90, h2(dc + 8.8)) * .42 * smoothstep(1.25, .9, r) * smoothstep(.15, .7, r);
  }
  col += (h2(fc) - .5) / 255.; O = vec4(pow(max(col, 0.), vec3(.86)), 1.);
}`;
const HOME = [-72, 7], globe = (() => {
  const cv = $('gl'); let gl = null, pr, U = {}, q = 1, lag = -1, lon = HOME[0], lat = HOME[1], vx = 0, drag = null, day = +lget('day', 0), flat = +lget('flat', 0), ready = 0, last = 0, slow = 0, frames = 0, idle = 0, dirty = true, t0 = performance.now(), dead = false;
  let pin = lget('pin', [-62, 2]);
  function fail() { dead = true; cv.style.display = 'none'; const f = $('fallback'); f.style.display = 'block'; const c = f.getContext('2d'), k = devicePixelRatio || 1; const draw = () => { f.width = f.clientWidth * k; f.height = f.clientHeight * k; c.scale(k, k);
    c.fillStyle = '#04060b'; c.fillRect(0, 0, f.width, f.height); let g = c.createRadialGradient(cx, cy, R * .9, cx, cy, R * 1.6); g.addColorStop(0, 'rgba(40,110,190,.5)'); g.addColorStop(1, 'rgba(40,110,190,0)'); c.fillStyle = g; c.fillRect(0, 0, f.width, f.height);
    g = c.createRadialGradient(cx + R * .35, cy - R * .3, R * .1, cx, cy, R); g.addColorStop(0, '#050a14'); g.addColorStop(.7, '#0b2238'); g.addColorStop(1, '#5d9cc6'); c.fillStyle = g; c.beginPath(); c.arc(cx, cy, R, 0, 7); c.fill(); }; draw(); api_.size = draw; }
  function init() {
    try { gl = cv.getContext('webgl2', {antialias: false, alpha: false, powerPreference: 'high-performance'}); } catch (e) {}
    if (!gl) return fail();
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    try { pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr)); } catch (e) { console.warn('globe', e); return fail(); }
    gl.useProgram(pr); const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); const a = gl.getAttribLocation(pr, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    for (const n of ['uRes', 'uC', 'uR', 'uT', 'uDay', 'uFlat', 'uReady', 'uRot', 'tL', 'tC', 'tH']) U[n] = gl.getUniformLocation(pr, n);
    api('assets').then(function go_(j) { if (!j || !j.coast) { setTimeout(() => api('assets').then(go_), 2500); return; }
      Promise.all([j.lights, j.coast, j.topo].map(s => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = s; }))).then(im => { im.forEach((i, k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
        gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, gl.RED, gl.UNSIGNED_BYTE, i); gl.generateMipmap(gl.TEXTURE_2D);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); }); ready = .001; dirty = true; }).catch(() => {}); });
    cv.addEventListener('webglcontextlost', e => { e.preventDefault(); fail(); });
    size(); requestAnimationFrame(loop); }
  function size() { if (dead || !gl) return; const k = Math.min(devicePixelRatio || 1, 1.5) * q, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; } api_.k = k; dirty = true; }
  const rad = Math.PI / 180;
  function project(lo, la) { if (flat) { let d = ((lo - lon + 540) % 360 + 360) % 360 - 180; return [cx + d / 180 * 1.3 * R, cy - la / 90 * .65 * R, Math.abs(d) < 165]; }
    const L = (lo - lon) * rad, a = la * rad, b = lat * rad; const x = Math.cos(a) * Math.sin(L), y0 = Math.sin(a), z0 = Math.cos(a) * Math.cos(L); const y = y0 * Math.cos(b) - z0 * Math.sin(b), z = y0 * Math.sin(b) + z0 * Math.cos(b); return [cx + x * R * 1.012, cy - y * R * 1.012, z > .12]; }
  function unproject(X, Y) { const x = (X - cx) / R, y = -(Y - cy) / R; if (flat) { const qx = x / 1.3, qy = y / .65; return Math.abs(qx) < 1 && Math.abs(qy) < 1 ? [((lon + qx * 180 + 540) % 360 + 360) % 360 - 180, qy * 90] : null; }
    const r2 = x * x + y * y; if (r2 >= 1) return null; const z = Math.sqrt(1 - r2), b = lat * rad; const y1 = y * Math.cos(b) + z * Math.sin(b), z1 = -y * Math.sin(b) + z * Math.cos(b); return [((lon + Math.atan2(x, z1) / rad + 540) % 360 + 360) % 360 - 180, Math.asin(Math.max(-1, Math.min(1, y1))) / rad]; }
  function loop(ts) { if (dead) return; requestAnimationFrame(loop); if (document.hidden) { last = 0; return; }
    if (ts - last < 31) return; const dt = last ? Math.min(100, ts - last) : 33; if (last) { slow += ts - last; if (++frames === 30) { const av = slow / 30; frames = 0; slow = 0; lag = av > 62 ? lag + 1 : Math.min(lag, 0); // гальмує двічі поспіль (не лише на старті) — менше деталей
      if (lag >= 2 && ready >= 1 && !window.keepQ) { lag = 0; if (q > .5) { q = Math.max(.5, q * .78); size(); } else C.still = true; } } } last = ts;
    if (ready > 0 && ready < 1) { ready = Math.min(1, ready + dt / 900); dirty = true; }
    if (!drag) { if (Math.abs(vx) > .002) { lon += vx * dt; vx *= Math.pow(.994, dt); dirty = true; idle = ts; }
      else if (!C.still && ready) { if (ts - idle > 9000) { const home = pin[0] - 9 + 9 * Math.sin(ts / 21000); let d = ((home - lon + 540) % 360 + 360) % 360 - 180; lon += d * Math.min(1, dt / 2600); lat += ((Math.max(-30, Math.min(38, pin[1] + 5))) - lat) * Math.min(1, dt / 2600); } else lon += Math.sin((ts - idle) / 9000 * Math.PI) * .0012 * dt * .5; dirty = true; } }
    if (!dirty) return; dirty = false; const k = api_.k; gl.viewport(0, 0, cv.width, cv.height); gl.uniform2f(U.uRes, cv.width, cv.height); gl.uniform2f(U.uC, cx * k, cv.height - cy * k); gl.uniform1f(U.uR, R * k); gl.uniform1f(U.uT, C.still ? 0 : ts / 1000); gl.uniform1f(U.uDay, day); gl.uniform1f(U.uFlat, flat); gl.uniform1f(U.uReady, ready * ready * (3 - 2 * ready));
    gl.uniform2f(U.uRot, lon * rad, lat * rad); gl.uniform1i(U.tL, 0); gl.uniform1i(U.tC, 1); gl.uniform1i(U.tH, 2); gl.drawArrays(gl.TRIANGLES, 0, 3);
    const P = project(pin[0], pin[1]); $('pin').style.transform = `translate(${P[0].toFixed(1)}px,${P[1].toFixed(1)}px)`; $('pin').style.opacity = P[2] && ready > .5 ? 1 : 0; }
  cv.addEventListener('pointerdown', e => { drag = [e.clientX, e.clientY, lon, lat, performance.now()]; vx = 0; cv.classList.add('drag'); cv.setPointerCapture(e.pointerId); });
  cv.addEventListener('pointermove', e => { if (!drag) return; const k = flat ? 180 / (1.3 * R) : 57.3 / R, n = performance.now(), nl = drag[2] - (e.clientX - drag[0]) * k; vx = (nl - lon) / Math.max(8, n - drag[4]) * .6 + vx * .4; drag[4] = n; lon = nl; if (!flat) lat = Math.max(-75, Math.min(75, drag[3] + (e.clientY - drag[1]) * k)); dirty = true; });
  const up = () => { if (!drag) return; if (performance.now() - drag[4] > 80) vx = 0; vx = Math.max(-.12, Math.min(.12, vx)); drag = null; idle = last; cv.classList.remove('drag'); }; cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
  cv.addEventListener('dblclick', e => { const g = unproject(e.clientX, e.clientY + (narrow ? scrollY : 0)); if (g) { pin = g.map(v => +v.toFixed(2)); lset('pin', pin); dirty = true; } });
  function seg(id, val, set) { const paintSeg = () => $(id).querySelectorAll('button').forEach(b => { const on = +b.dataset.v === val(); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); }); $(id).querySelectorAll('button').forEach(b => b.onclick = () => { if (+b.dataset.v === val()) return; cv.classList.add('off'); $('pin').style.opacity = 0; setTimeout(() => { set(+b.dataset.v); dirty = true; cv.classList.remove('off'); }, dead ? 0 : 260); paintSeg.v = +b.dataset.v; $(id).querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); }); paintSeg(); }
  seg('light', () => day, v => { day = v; lset('day', v); }); seg('dim', () => flat, v => { flat = v; lset('flat', v); });
  const api_ = {size, init, k: 1, set: (a, b) => { lon = a; lat = b; idle = 1e12; dirty = true; }}; return api_;
})();
window.globe = globe; fit(); globe.init();
</script></body></html>"""
