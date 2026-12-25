"""Стиль «Майбутнє»: мінімалізм із відчуттям інтерфейсу з майбутнього.

Тонкі світні лінії замість важких тіней, глибокий фон із ледь помітною сіткою, заголовки шрифтом
Unbounded, цифри — моноширинним JetBrains Mono, акцент світиться лише там, де важливо.
Перехід між сторінками (splash.page_css): стара сторінка м'яко гасне, нова випливає з розмиття, блоки — по черзі.
Шар накладається поверх базового CSS (theme.py), тож усі налаштування вигляду працюють і далі.
"""

STYLES = {"space": "◉ Космос", "telegram": "✈ Telegram", "future": "✦ Майбутнє (мінімал)", "classic": "Класичний"}
FONTS_IMPORT = ("@import url('https://fonts.googleapis.com/css2?family=Unbounded:wght@300;400;500"
                "&family=JetBrains+Mono:wght@400;500&display=swap');")

_TOKENS = {
    "dark": {"bg": "#05060a", "sheet": "rgba(10, 12, 18, .58)", "side": "rgba(7, 8, 13, .72)",
             "card": "rgba(255, 255, 255, .022)", "field": "rgba(255, 255, 255, .03)",
             "line": "rgba(255, 255, 255, .07)", "line2": "rgba(255, 255, 255, .12)",
             "text": "#e8ebf2", "text2": "#c3c8d4", "muted": "#8b91a1", "faint": "#5d6373",
             "grid": "rgba(255, 255, 255, .035)"},
    "light": {"bg": "#eceef3", "sheet": "rgba(255, 255, 255, .6)", "side": "rgba(248, 249, 252, .7)",
              "card": "rgba(255, 255, 255, .66)", "field": "rgba(255, 255, 255, .8)",
              "line": "rgba(16, 20, 36, .08)", "line2": "rgba(16, 20, 36, .14)",
              "text": "#0c0f1a", "text2": "#2b3142", "muted": "#626a7e", "faint": "#9aa1b2",
              "grid": "rgba(16, 20, 36, .045)"},
}


def css(s, motion=True):
    """CSS шару «Майбутнє» (без тегу <style>) або "" для класичного стилю."""
    if s.get("ui_style", "space") == "space":
        import space_style

        return space_style.css(s) + (MOTION_TG if motion and s.get("ui_motion", True) and not s.get("lite_mode") else "")
    if s.get("ui_style") == "telegram":
        import tg_style

        return tg_style.css(s) + (MOTION_TG if motion and s.get("ui_motion", True) and not s.get("lite_mode") else "")
    if s.get("ui_style") != "future":
        return ""
    mode = "dark" if s.get("mode") == "dark" else "light"
    t = _TOKENS[mode]
    plain_bg = s.get("bg_style") in ("plain", "glow", "grid", "dots")
    root = (":root {"
            f"--bg: {t['bg']}; --card: {t['card']}; --field: {t['field']};"
            f"--line: {t['line']}; --line2: {t['line2']}; --sheet-line: {t['line']};"
            f"--text: {t['text']}; --text2: {t['text2']}; --muted: {t['muted']}; --faint: {t['faint']};"
            f"--fut-grid: {t['grid']};"
            "--font-head: 'Unbounded', var(--font-body);"
            "--font-mono: 'JetBrains Mono', ui-monospace, 'Cascadia Mono', Consolas, monospace;"
            "--ease-out: cubic-bezier(.16, 1, .3, 1);"
            "}")
    if s.get("sheet_transp", 18) >= 10 and not s.get("lite_mode"):
        root += f":root {{ --sheet: {t['sheet']}; --side: {t['side']}; }}"
    grid = ""
    if plain_bg:
        grid = """
[data-testid="stAppViewContainer"]::before {
    content: ""; position: fixed; inset: 0; pointer-events: none; z-index: -1;
    background-image: linear-gradient(var(--fut-grid) 1px, transparent 1px), linear-gradient(90deg, var(--fut-grid) 1px, transparent 1px);
    background-size: 56px 56px; background-position: -1px -1px;
    -webkit-mask-image: radial-gradient(ellipse 80% 70% at 50% 0%, #000 20%, transparent 75%);
    mask-image: radial-gradient(ellipse 80% 70% at 50% 0%, #000 20%, transparent 75%);
}"""
    anim = MOTION if motion and s.get("ui_motion", True) and not s.get("lite_mode") else ""
    return root + BASE + grid + anim


BASE = """
/* ---------- аркуш: тонка рамка й світна лінія згори замість важкої тіні ---------- */
.main .block-container, [data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] {
    box-shadow: 0 0 0 1px var(--line), 0 30px 80px -40px rgba(0, 0, 0, .45) !important; border: 0 !important;
    position: relative;
}
.main .block-container::before, [data-testid="stMainBlockContainer"]::before {
    content: ""; position: absolute; left: 8%; right: 8%; top: 0; height: 1px; pointer-events: none;
    background: linear-gradient(90deg, transparent, rgba(var(--accent-rgb), .75), transparent);
}

/* ---------- заголовок сторінки ---------- */
.ph { margin-bottom: 2rem !important; }
.ph-eyebrow { font-family: var(--font-mono); font-size: .7rem !important; letter-spacing: .14em; text-transform: uppercase;
    color: var(--faint) !important; }
.ph-eyebrow::before { width: 5px !important; height: 5px !important; box-shadow: 0 0 10px 2px rgba(var(--accent-rgb), .55) !important; }
.ph-title { font-weight: 400 !important; letter-spacing: -.02em !important; font-size: 1.85rem !important; }
.ph-sub { font-size: .9rem !important; color: var(--muted) !important; }

/* ---------- цифри, час, лічильники — моноширинним ---------- */
.rail-row b, .mini b, .mini-v, .post-num, .sb-big:not(:has(.sb-next)), .tl-time, .kv span:last-child, [data-testid="stMetricValue"],
.hcal-g span, .hbars b, .ph-eyebrow, .rail-foot, code { font-family: var(--font-mono) !important; font-variant-numeric: tabular-nums; }
.rail-title, .sec-label { font-family: var(--font-mono); letter-spacing: .16em !important; font-size: .64rem !important;
    text-transform: uppercase; color: var(--faint) !important; }
.sec-label::after { content: ""; display: inline-block; vertical-align: middle; margin-left: 10px; width: 36px; height: 1px;
    background: linear-gradient(90deg, rgba(var(--accent-rgb), .7), transparent); }

/* ---------- картки ---------- */
.stApp [data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--card) !important; border: 1px solid var(--line) !important; border-radius: 16px !important;
    transition: border-color .3s, box-shadow .3s, transform .3s var(--ease-out) !important;
}
.stApp [data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: rgba(var(--accent-rgb), .32) !important;
    box-shadow: 0 0 0 1px rgba(var(--accent-rgb), .08), 0 18px 40px -26px rgba(var(--accent-rgb), .55) !important;
}
.mini, .sb-card, .rail-card { background: var(--card) !important; border: 1px solid var(--line) !important; box-shadow: none !important; }
.sb-card.hero { background: linear-gradient(135deg, var(--accent), var(--accent-hover)) !important; border: 0 !important; }

/* ---------- кнопки ---------- */
.stApp button[kind="secondary"], .stApp button[kind="secondaryFormSubmit"], .stApp [data-testid^="stBaseButton-secondary"] {
    background: transparent !important; border: 1px solid var(--line2) !important; box-shadow: none !important;
    transition: border-color .2s, background .2s, box-shadow .25s, transform .2s var(--ease-out) !important;
}
.stApp button[kind="secondary"]:hover, .stApp button[kind="secondaryFormSubmit"]:hover {
    border-color: rgba(var(--accent-rgb), .55) !important; background: rgba(var(--accent-rgb), .06) !important;
    box-shadow: 0 0 18px -6px rgba(var(--accent-rgb), .55) !important;
}
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] {
    background: linear-gradient(135deg, var(--accent), var(--accent-hover)) !important; border: 0 !important;
    box-shadow: 0 0 0 1px rgba(var(--accent-rgb), .5), 0 10px 28px -10px rgba(var(--accent-rgb), .85) !important;
}
.stApp button[kind="primary"]:hover, .stApp button[kind="primaryFormSubmit"]:hover {
    box-shadow: 0 0 0 1px rgba(var(--accent-rgb), .7), 0 12px 34px -8px rgba(var(--accent-rgb), 1) !important;
}
.stApp button p { letter-spacing: .01em; }

/* ---------- поля ---------- */
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div {
    background: var(--field) !important; border-color: var(--line2) !important; border-radius: 12px !important;
    transition: border-color .2s, box-shadow .25s !important;
}
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="textarea"]:focus-within, .stApp [data-baseweb="select"] > div:focus-within {
    border-color: rgba(var(--accent-rgb), .7) !important; box-shadow: 0 0 0 3px rgba(var(--accent-rgb), .14), 0 0 22px -8px rgba(var(--accent-rgb), .7) !important;
}

/* ---------- вкладки й сегменти ---------- */
.stApp [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid var(--line); }
.stApp [data-baseweb="tab"] { background: transparent !important; font-family: var(--font-mono); font-size: .78rem; letter-spacing: .04em; }
.stApp [data-baseweb="tab-highlight"] { background: var(--accent) !important; box-shadow: 0 0 12px rgba(var(--accent-rgb), .9); height: 2px !important; }
.stApp [data-testid="stRadio"] [role="radiogroup"] { background: transparent !important; border: 1px solid var(--line); }
.stApp [data-testid="stRadio"] label:has(input:checked) { background: rgba(var(--accent-rgb), .12) !important; border-color: rgba(var(--accent-rgb), .35) !important; box-shadow: none !important; }

/* ---------- бокова панель: меню ---------- */
[data-testid="stSidebar"] { border-right: 1px solid var(--line) !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] { border: 0 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { border-radius: 10px !important; transition: background .25s, padding .25s var(--ease-out) !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
    background: linear-gradient(90deg, rgba(var(--accent-rgb), .16), rgba(var(--accent-rgb), 0) 85%) !important;
    border-color: transparent !important; box-shadow: none !important; padding-left: 18px !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked)::before {
    box-shadow: 0 0 12px 1px rgba(var(--accent-rgb), .9); left: 4px !important; top: 22% !important; bottom: 22% !important; width: 2px !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p { color: var(--text) !important; }
.mark { border-radius: 9px !important; box-shadow: 0 0 22px -4px rgba(var(--accent-rgb), .8) !important; }
.brand-name { font-family: var(--font-head); font-weight: 400 !important; letter-spacing: .02em; }
.brand-sub { font-family: var(--font-mono); font-size: .66rem !important; letter-spacing: .1em; text-transform: uppercase; }

/* ---------- розкривні блоки, повідомлення ---------- */
.stApp [data-testid="stExpander"] details { border: 1px solid var(--line) !important; border-radius: 14px !important; background: transparent !important; }
.stApp [data-testid="stExpander"] summary:hover { color: var(--accent-ink); }
.stApp [data-testid="stAlert"] { border-radius: 12px !important; border: 1px solid var(--line) !important; backdrop-filter: blur(8px); }

/* ---------- екран PIN ---------- */
.pin-box { margin: 10vh 0 1.4rem !important; display: flex; flex-direction: column; align-items: center; gap: 14px; }
.pin-orb { display: block !important; position: relative; width: 92px; height: 92px; }
.pin-orb i { position: absolute; inset: 0; border-radius: 50%; border: 1px solid rgba(var(--accent-rgb), .35); }
.pin-orb i:nth-child(2) { inset: 12px; border-color: rgba(var(--accent-rgb), .55); border-top-color: transparent; border-left-color: transparent; }
.pin-orb i:nth-child(3) { inset: 30px; background: radial-gradient(circle, rgba(var(--accent-rgb), .95), rgba(var(--accent-rgb), .15) 70%);
    border: 0; box-shadow: 0 0 30px 6px rgba(var(--accent-rgb), .45); }
.pin-box .ph-title { font-size: 1.25rem !important; letter-spacing: .32em !important; text-transform: uppercase; }
.pin-box .ph-sub { font-family: var(--font-mono); font-size: .74rem !important; letter-spacing: .12em; text-transform: uppercase; }
.st-key-pin_wrap input { text-align: center; font-family: var(--font-mono) !important; font-size: 1.4rem !important; letter-spacing: .6em; }
.st-key-pin_wrap [data-testid="stForm"] { border: 0 !important; padding: 0 !important; }
.pin-hint { text-align: center; margin-top: 1.4rem; font-family: var(--font-mono); font-size: .68rem; color: var(--faint); letter-spacing: .04em; }
"""

MOTION_TG = """
.stApp [data-stale="true"] { opacity: .4 !important; transition: opacity .2s ease; }
"""

MOTION = """
/* ---------- плавна зміна сторінок ---------- */
@keyframes fut-spin { to { transform: rotate(360deg); } }
@keyframes fut-breathe { 0%, 100% { transform: scale(1); opacity: .9; } 50% { transform: scale(1.08); opacity: 1; } }
@keyframes fut-scan { from { transform: translateX(-100%); } to { transform: translateX(100%); } }
/* поки сторінка перемальовується — старий вміст м'яко гасне, а не «стрибає» */
.stApp [data-stale="true"] { opacity: .35 !important; filter: blur(1.5px); transition: opacity .25s ease, filter .25s ease; }
.stApp [data-stale="false"] { transition: opacity .35s ease, filter .35s ease; }
/* світна лінія аркуша повільно «пробігає» */
.main .block-container::before, [data-testid="stMainBlockContainer"]::before {
    background-size: 200% 100%; animation: fut-glide 9s linear infinite; }
@keyframes fut-glide { 0% { background-position: 100% 0; } 100% { background-position: -100% 0; } }
.pin-orb i:nth-child(1) { animation: fut-spin 14s linear infinite; border-style: dashed; }
.pin-orb i:nth-child(2) { animation: fut-spin 3.2s linear infinite reverse; }
.pin-orb i:nth-child(3) { animation: fut-breathe 3s ease-in-out infinite; }
.stApp [data-baseweb="tab-highlight"] { transition: transform .45s var(--ease-out), width .45s var(--ease-out) !important; }
@media (prefers-reduced-motion: reduce) {
    .pin-orb i, .main .block-container::before { animation: none !important; }
}
"""
