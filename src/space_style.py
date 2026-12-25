"""Стиль «Космос»: темна диспетчерська панель.

Майже чорний фон із м'яким синім сяйвом і ледь помітними зорями, вузька темна бокова панель,
скляні картки з тонкою рамкою, синій акцент зі світінням, великі світлі цифри.
Накладається поверх базового CSS (theme.py); вибирається в Налаштування → Вигляд → «Стиль програми».
"""

_T = {
    "dark": {"bg": "#04060b", "side": "#2a2738", "card": "#101828", "card2": "#1a2438", "field": "#0c1322",
             "line": "rgba(130, 160, 215, .16)", "line2": "rgba(150, 180, 235, .30)", "hover": "rgba(255, 255, 255, .06)",
             "text": "#ffffff", "text2": "#cdd4e3", "muted": "#8d96ab", "faint": "#69728a",
             "accent": "#3d63f5", "accent_rgb": "61, 99, 245", "accent_hover": "#5679ff", "link": "#93adff",
             "glass1": "rgba(30, 43, 68, .92)", "glass2": "rgba(13, 19, 33, .94)", "sel": "#15151d", "ico": "#8f8ba6",
             "glow": "rgba(30, 88, 170, .26)", "glow2": "rgba(40, 110, 200, .12)", "star": "rgba(150, 200, 255, .30)"},
    "light": {"bg": "#e6ebf4", "side": "#ffffff", "card": "#ffffff", "card2": "#eef2f9", "field": "#f3f6fb",
              "line": "rgba(20, 40, 90, .10)", "line2": "rgba(20, 40, 90, .20)", "hover": "rgba(20, 40, 90, .06)",
              "text": "#0b1222", "text2": "#26304a", "muted": "#5f6a84", "faint": "#8b95ac",
              "accent": "#3d63f5", "accent_rgb": "61, 99, 245", "accent_hover": "#2c51e2", "link": "#2c51e2",
              "glass1": "rgba(255, 255, 255, .96)", "glass2": "rgba(246, 249, 254, .96)", "sel": "#e6ecfb", "ico": "#77809a",
              "glow": "rgba(61, 120, 245, .16)", "glow2": "rgba(61, 120, 245, .08)", "star": "rgba(20, 40, 90, 0)"},
}
GOOD, WARN, BAD, PLUM = "#8fe06a", "#ffb03a", "#ff6464", "#4d4866"
FONT = "'Manrope', 'Segoe UI Variable Text', 'Segoe UI', system-ui, sans-serif"

# Значки пунктів меню — тонкі лінії, як на екрані очікування.
ICONS = {
    "today": '<rect x="3.5" y="3.5" width="17" height="17" rx="2.500"/><path d="M12 3.500v17M12 12h8.500"/>',
    "new": '<path d="M20 12.500V18a2.500 2.500 0 0 1-2.500 2.500H6A2.500 2.500 0 0 1 3.500 18V6.500A2.500 2.500 0 0 1 6 4h5.500"/><path d="M18.300 3.700a1.800 1.800 0 0 1 2.500 2.500L13 14l-3.500 1 1-3.500 7.800-7.800Z"/>',
    "batch": '<path d="m12 3.500 8.500 4.500L12 12.500 3.500 8 12 3.500Z"/><path d="M3.500 12.200 12 16.700l8.500-4.500M3.500 16.300l8.500 4.500 8.500-4.500"/>',
    "files": '<path d="M3.500 7A2.500 2.500 0 0 1 6 4.500h3.500l2.500 2.700h6A2.500 2.500 0 0 1 20.500 9.700V17a2.500 2.500 0 0 1-2.500 2.500H6A2.500 2.500 0 0 1 3.500 17V7Z"/>',
    "queue": '<circle cx="12" cy="12" r="8.500"/><path d="M12 7v5l3.300 2"/>',
    "player": '<path d="M9 17.500V5.500l10.500-2v12"/><circle cx="6.500" cy="17.500" r="2.700"/><circle cx="17" cy="15.500" r="2.700"/>',
    "ads": '<path d="M4 10v4a1.500 1.500 0 0 0 1.500 1.500H8l9 4.500V4L8 8.500H5.500A1.500 1.500 0 0 0 4 10Z"/><path d="M8.500 15.500 10 20.500M20 10v4"/>',
    "standby": '<circle cx="12" cy="12" r="8.500"/><path d="M3.500 12h17M12 3.500c5 5.200 5 11.800 0 17M12 3.500c-5 5.200-5 11.800 0 17"/>',
    "history": '<rect x="3.500" y="4" width="17" height="4.800" rx="1.300"/><path d="M5 8.800V18a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8.800M10 13h4"/>',
    "settings": '<path d="M4 7h9.500M18.500 7H20M4 17h1.500M10.500 17H20"/><circle cx="16" cy="7" r="2.500"/><circle cx="8" cy="17" r="2.500"/>',
}


def _uri(inner, width="1.7"):
    import urllib.parse

    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#000' stroke-linecap='round' "
           f"stroke-linejoin='round' stroke-width='{width}'>" + inner.replace('"', "'") + "</svg>")
    return "url(\"data:image/svg+xml," + urllib.parse.quote(svg, safe="/:=' ") + "\")"


def nav_css(visible):
    """Значок для кожного пункту меню (порядок і приховані пункти — з налаштувань)."""
    base = '[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > '
    return " ".join(f"{base}:nth-child({n}) {{ --ico: {_uri(ICONS[k])}; }}" for n, k in enumerate(visible, 1) if k in ICONS)


def fonts():
    """Шрифт лежить у програмі — працює без інтернету."""
    try:
        import globe_data

        return globe_data.font_css()
    except Exception:
        return ""


def tokens(s):
    return _T["dark" if s.get("mode", "dark") == "dark" else "light"]


def css(s):
    mode = "dark" if s.get("mode", "dark") == "dark" else "light"
    t = _T[mode]
    keep_accent = s.get("tg_own_accent", False)
    acc = "" if keep_accent else (
        f"--accent: {t['accent']}; --accent-rgb: {t['accent_rgb']}; --accent-hover: {t['accent_hover']};"
        f"--on-accent: #ffffff; --accent-ink: {t['link']}; --accent-soft: rgba({t['accent_rgb']}, .16);")
    root = (":root {"
            f"--bg: {t['bg']}; --side: {t['side']}; --sheet: transparent; --sheet-solid: {t['card']}; --sheet-line: transparent;"
            f"--card: {t['card']}; --field: {t['field']}; --fill: {t['card2']}; --fill2: {t['hover']};"
            f"--line: {t['line']}; --line2: {t['line2']}; --text: {t['text']}; --text2: {t['text2']};"
            f"--muted: {t['muted']}; --faint: {t['faint']}; --sp-hover: {t['hover']}; --sp-link: {t['link']};"
            f"--sp-g1: {t['glass1']}; --sp-g2: {t['glass2']}; --sp-glow: {t['glow']}; --sp-glow2: {t['glow2']}; --sp-star: {t['star']};"
            f"--sp-good: {GOOD}; --sp-warn: {WARN}; --sp-sel: {t['sel']}; --sp-ico: {t['ico']};"
            f"--font-body: {FONT}; --font-head: {FONT}; --blur-sheet: none; --blur-side: none;"
            "--radius: 14px; --radius-sm: 10px; --radius-lg: 18px;" + acc + "}")
    return fonts() + root + BASE + RAIL + HEAD + DIALOG + (DARK if mode == "dark" else LIGHT)


BASE = """
/* ---------- фон: глибокий космос із синім сяйвом ---------- */
.stApp::before, .stApp::after { display: none !important; }
.stApp, [data-testid="stAppViewContainer"] { background-color: var(--bg) !important; }
[data-testid="stAppViewContainer"] {
    background-image:
        radial-gradient(1000px 760px at 54% 46%, var(--sp-glow), transparent 64%),
        radial-gradient(620px 460px at 12% 100%, var(--sp-glow2), transparent 62%),
        radial-gradient(var(--sp-star) 1px, transparent 1.2px),
        radial-gradient(var(--sp-star) .8px, transparent 1px) !important;
    background-size: 100% 100%, 100% 100%, 190px 190px, 117px 117px !important;
    background-position: 0 0, 0 0, 13px 41px, 71px 9px !important;
    background-attachment: fixed !important;
}
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp li { font-family: var(--font-body) !important; }

/* ---------- вміст без «аркуша»: картки висять просто в просторі ---------- */
.main .block-container, [data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] {
    background: transparent !important; border: 0 !important; box-shadow: none !important;
    backdrop-filter: none !important; -webkit-backdrop-filter: none !important; max-width: 1520px !important;
    margin-top: .6rem !important; padding-top: 1.2rem !important;
}
.main .block-container::before, [data-testid="stMainBlockContainer"]::before { display: none !important; }

.sec-label { color: var(--text) !important; font-weight: 700 !important; font-size: .74rem !important; letter-spacing: .1em !important;
    text-transform: uppercase !important; }

/* ---------- скляні картки ---------- */
.stApp [data-testid="stVerticalBlockBorderWrapper"], .stApp [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .bx-mark) {
    background: linear-gradient(155deg, var(--sp-g1), var(--sp-g2) 70%) !important;
    border: 1px solid var(--line) !important; border-radius: 14px !important;
    box-shadow: 0 24px 48px -28px rgba(0, 0, 0, .75), inset 0 1px 0 rgba(255, 255, 255, .035) !important;
    backdrop-filter: blur(14px) !important; -webkit-backdrop-filter: blur(14px) !important;
}
.stApp [data-testid="stVerticalBlockBorderWrapper"]:hover { border-color: var(--line2) !important; }
.mini, .rail-card, .sb-card {
    background: linear-gradient(155deg, var(--sp-g1), var(--sp-g2) 70%) !important; border: 1px solid var(--line) !important;
    border-radius: 14px !important; box-shadow: 0 20px 40px -26px rgba(0, 0, 0, .7) !important;
}
.mini:hover, .sb-card:hover { transform: none !important; border-color: var(--line2) !important; }
.sb-card.hero { background: linear-gradient(135deg, rgba(var(--accent-rgb), .9), rgba(var(--accent-rgb), .55)) !important;
    box-shadow: 0 20px 44px -18px rgba(var(--accent-rgb), .6) !important; }
.sb-card.hero .sb-title, .sb-card.hero .sb-big, .sb-card.hero .sb-sub, .sb-card.hero .sb-sub b { color: #fff !important; }
.stApp [data-testid="stExpander"] details { background: linear-gradient(155deg, var(--sp-g1), var(--sp-g2) 70%) !important;
    border: 1px solid var(--line) !important; border-radius: 14px !important; }
.stApp [data-testid="stAlert"] { border-radius: 12px !important; border: 1px solid var(--line) !important; }

/* ---------- великі цифри, як на диспетчерській панелі ---------- */
.stApp [data-testid="stMetricValue"] { font-size: 1.9rem !important; font-weight: 500 !important; letter-spacing: -.02em !important; color: var(--text) !important; }
.stApp [data-testid="stMetricLabel"] p { color: var(--muted) !important; font-size: .8rem !important; }
.stApp [data-testid="stMetricDelta"] svg { fill: var(--sp-good) !important; }

/* ---------- кнопки ---------- */
.stApp button[kind="secondary"], .stApp button[kind="secondaryFormSubmit"] {
    background: var(--field) !important; border: 1px solid var(--line) !important; border-radius: 10px !important;
    box-shadow: none !important; color: var(--text) !important; transform: none !important;
}
.stApp button[kind="secondary"] p, .stApp button[kind="secondaryFormSubmit"] p { color: var(--text) !important; font-weight: 500 !important; }
.stApp button[kind="secondary"]:hover, .stApp button[kind="secondaryFormSubmit"]:hover { border-color: var(--line2) !important;
    background: var(--fill) !important; }
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] {
    background: var(--accent) !important; border: 0 !important; border-radius: 10px !important; transform: none !important;
    box-shadow: 0 8px 22px -8px rgba(var(--accent-rgb), .8) !important;
}
.stApp button[kind="primary"]:hover, .stApp button[kind="primaryFormSubmit"]:hover { background: var(--accent-hover) !important; }
.stApp button[kind="primary"] p, .stApp button[kind="primaryFormSubmit"] p { color: #fff !important; font-weight: 600 !important; }
.stApp button[kind="primary"]::after, .stApp button[kind="primaryFormSubmit"]::after { display: none !important; }

/* ---------- поля ---------- */
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div {
    background: var(--field) !important; border: 1px solid var(--line) !important; border-radius: 10px !important; box-shadow: none !important;
}
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="textarea"]:focus-within, .stApp [data-baseweb="select"] > div:focus-within {
    border-color: rgba(var(--accent-rgb), .8) !important; box-shadow: 0 0 0 3px rgba(var(--accent-rgb), .15) !important;
}

/* ---------- вкладки й перемикачі: як «3D / 2D» ---------- */
.stApp [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid var(--line); }
.stApp [data-baseweb="tab"] { background: transparent !important; font-weight: 500; }
.stApp [data-baseweb="tab"][aria-selected="true"] p { color: var(--text) !important; }
.stApp [data-baseweb="tab-highlight"] { background: var(--accent) !important; height: 2px !important; border-radius: 2px;
    box-shadow: 0 0 12px rgba(var(--accent-rgb), .8) !important; }
.stApp [data-testid="stRadio"] [role="radiogroup"] { background: var(--field) !important; border: 1px solid var(--line) !important;
    border-radius: 12px !important; padding: 3px !important; }
.stApp [data-testid="stRadio"] label { border-radius: 9px !important; }
.stApp [data-testid="stRadio"] label:has(input:checked) { background: var(--accent) !important; border-color: transparent !important;
    box-shadow: 0 6px 16px -6px rgba(var(--accent-rgb), .8) !important; }
.stApp [data-testid="stRadio"] label:has(input:checked) p { color: #fff !important; }
.stApp [data-testid="stCheckbox"] label:has(input:checked) span:first-child,
.stApp [data-baseweb="checkbox"] input:checked + div { background: var(--accent) !important; border-color: var(--accent) !important; }
.stApp [data-testid="stSlider"] [role="slider"] { background: var(--accent) !important; box-shadow: 0 0 0 4px rgba(var(--accent-rgb), .2) !important; }
.stApp [data-testid="stProgress"] > div > div > div > div { background: var(--accent) !important; }

/* ---------- стрічка Telegram — без зайвої рамки ---------- */
[class*="st-key-tgfeed_"] { background: transparent !important; box-shadow: none !important; padding: 4px 0 12px !important; }

/* ---------- екран PIN ---------- */
.pin-box .ph-title { font-size: 1.5rem !important; }
.pin-box { background: transparent !important; box-shadow: none !important; }
"""
# Меню: вузька смуга з іконками (як на екрані очікування). Наводиш — виїжджає з назвами, сторінка під ним не рухається.
_SB = '[data-testid="stSidebar"]:is([data-collapsed="false"], [aria-expanded="true"])'
_OPEN = ":is(:hover, :has(.st-key-power_off))"
_FADE = ":is(.brand > div:last-child, .rail-title, .rail-card, .rail-foot, .rail-alert, .st-key-evt_box, .st-key-w_paused, .st-key-w_pause_today)"
_NAV = '[data-testid="stSidebar"] [data-testid="stRadio"]'
RAIL = f"""
[data-testid="stSidebar"] {{ background: var(--side) !important; border-right: 1px solid var(--line) !important; backdrop-filter: none !important; }}
{_NAV} [role="radiogroup"] {{ background: transparent !important; border: 0 !important; padding: 0 !important; gap: 6px !important; }}
{_NAV} [role="radiogroup"] > *::after {{ display: none !important; }}
{_NAV} [role="radiogroup"] label {{ height: 46px !important; min-height: 46px !important; padding: 0 14px 0 54px !important; margin: 0 !important; border: 0 !important; border-radius: 11px !important;
    display: flex !important; align-items: center !important; box-shadow: none !important; background: transparent !important; transition: background .15s !important; }}
{_NAV} [role="radiogroup"] label > *, {_NAV} [role="radiogroup"] label [data-testid="stMarkdownContainer"] {{ width: 100%; }}
{_NAV} [role="radiogroup"] label::before {{ content: "" !important; display: block !important; position: absolute !important; left: 12px !important; right: auto !important; top: 12px !important; bottom: auto !important;
    width: 22px !important; height: 22px !important; border-radius: 0 !important; animation: none !important; box-shadow: none !important; background: var(--sp-ico) !important;
    -webkit-mask: var(--ico, linear-gradient(transparent, transparent)) center / 22px no-repeat; mask: var(--ico, linear-gradient(transparent, transparent)) center / 22px no-repeat; transition: background .15s; }}
{_NAV} [role="radiogroup"] label p {{ font-size: .95rem !important; color: var(--text2) !important; transform: none !important; white-space: nowrap; font-weight: 500 !important; line-height: 22px !important; }}
{_NAV} [role="radiogroup"] label:hover {{ background: var(--sp-hover) !important; }} {_NAV} [role="radiogroup"] label:hover::before {{ background: var(--text) !important; }}
{_NAV} [role="radiogroup"] label:has(input:checked) {{ background: var(--sp-sel) !important; }} {_NAV} [role="radiogroup"] label:has(input:checked)::before {{ background: var(--text) !important; }}
{_NAV} [role="radiogroup"] label:has(input:checked) p {{ color: var(--text) !important; font-weight: 600 !important; }}
.stApp .st-key-pwr_btn button {{ background: transparent !important; border: 0 !important; }}
{_NAV} [role="radiogroup"] > * p::after {{ background: rgba(var(--accent-rgb), .9) !important; color: #fff !important; }}
html body .stApp .st-key-pwr_box .st-key-power_off button {{ background: #e5484d !important; box-shadow: none !important; }} html body .stApp .st-key-pwr_box .st-key-power_off button:hover {{ background: #d63c41 !important; }}
html body [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] {{ gap: 1rem !important; }}
.rail-title {{ color: var(--muted) !important; text-transform: uppercase !important; letter-spacing: .08em !important; font-size: .7rem !important; font-weight: 700 !important; }}
.rail-card {{ background: rgba(0, 0, 0, .22) !important; border: 0 !important; box-shadow: none !important; }}
.mark {{ background: var(--accent) !important; border-radius: 11px !important; box-shadow: none !important; }}
.brand-name {{ font-weight: 700 !important; letter-spacing: -.01em; }}
/* поки сторінка перемальовується, меню не блимає */
html body .stApp [data-testid="stSidebar"] [data-stale="true"] {{ opacity: 1 !important; filter: none !important; }}
/* Панель завжди повної ширини й нерухома, видно лише її смугу (clip-path): коли вона розкривається, нічого всередині
   не змінює ширини й не стрибає. Розміри множимо на масштаб інтерфейсу (--uiz), бо вміст панелі теж масштабується. */
@media (min-width: 901px) {{
:root {{ --rail: calc(72px * var(--uiz, 1)); --railw: calc(272px * var(--uiz, 1)); --rt: .24s cubic-bezier(.3, .7, .2, 1); --rd: .16s; }}
{_SB} {{ position: fixed !important; left: 0 !important; top: 0 !important; bottom: 0 !important; height: 100vh !important; width: var(--railw) !important; min-width: 0 !important; max-width: none !important;
    flex: none !important; transform: none !important; animation: none !important; overflow: visible !important; z-index: 1000 !important; border: 0 !important; box-shadow: 24px 0 60px -10px rgba(0, 0, 0, .7) !important;
    clip-path: inset(0 calc(100% - var(--rail)) 0 0); transition: clip-path var(--rt) var(--rd) !important; }}
{_SB}{_OPEN} {{ --rd: .09s; clip-path: inset(0 -70px 0 0); }}
{_SB} [data-testid="stSidebarHeader"], {_SB} [data-testid="stSidebarResizeHandle"], {_SB} > div:nth-child(2) {{ display: none !important; }}
{_SB} > div:first-child, {_SB} [data-testid="stSidebarContent"] {{ width: var(--railw) !important; min-width: 0 !important; height: 100% !important; overflow-x: hidden !important; padding: 0 !important; scrollbar-width: none; }}
{_SB} [data-testid="stSidebarContent"]::-webkit-scrollbar {{ display: none; }}
{_SB} [data-testid="stSidebarUserContent"] {{ width: 272px !important; box-sizing: border-box !important; padding: 52px 13px 24px !important; }}
{_SB} .brand {{ padding: 0 7px 20px !important; }}
{_SB} .st-key-pwr_box:not(:has(.st-key-power_off)) {{ top: 10px !important; right: auto !important; left: 20px !important; position: absolute !important; }}
{_SB} [role="radiogroup"] label {{ clip-path: inset(0 calc(100% - 46px) 0 0 round 11px); transition: clip-path var(--rt) var(--rd), background .15s !important; }}
{_SB}{_OPEN} [role="radiogroup"] label {{ clip-path: inset(0 0 0 0 round 11px); }}
{_SB} {_FADE} {{ opacity: 0 !important; transition: opacity .16s ease var(--rd) !important; }}
{_SB}{_OPEN} {_FADE} {{ opacity: 1 !important; }}
[data-testid="stAppViewContainer"]:has({_SB}) {{ padding-left: var(--rail) !important; box-sizing: border-box !important; }}
}}
"""

# Заголовок сторінки: квадратна «←», велика назва, під нею — шлях.
HEAD = """
.ph { display: flex !important; flex-direction: column; margin-bottom: 1.1rem !important; background: transparent !important; border: 0 !important; box-shadow: none !important; padding: 0 !important; min-height: 36px; }
.ph-title { order: 1; font-family: var(--font-head) !important; font-size: 2.05rem !important; font-weight: 500 !important; letter-spacing: -.03em !important; line-height: 36px !important; color: var(--text) !important; }
.ph-eyebrow { order: 2; font-size: .84rem !important; color: var(--text2) !important; letter-spacing: 0 !important; text-transform: none !important; font-weight: 500 !important; margin: 12px 0 0 !important; }
.ph-eyebrow::before { display: none !important; }
.ph-sub { order: 3; font-size: .86rem !important; color: var(--muted) !important; margin-top: .3rem !important; max-width: 90ch !important; }
html body [data-testid="stMainBlockContainer"] .st-key-ph_back { height: 0 !important; min-height: 0 !important; width: 36px !important; margin-bottom: -1rem !important; overflow: visible !important; position: relative !important; z-index: 5; }
html body [data-testid="stMainBlockContainer"]:has(.studio-on) .st-key-ph_back { margin-bottom: -.7rem !important; }
html body .stApp [data-testid="stMainBlockContainer"] .st-key-ph_back button { width: 36px !important; min-width: 36px !important; height: 36px !important; min-height: 36px !important; padding: 0 !important; border-radius: 9px !important;
    background: var(--fill) !important; border: 1px solid var(--line) !important; display: grid !important; place-items: center !important; }
html body .stApp [data-testid="stMainBlockContainer"] .st-key-ph_back button > * { display: none !important; }
html body .stApp [data-testid="stMainBlockContainer"] .st-key-ph_back button::before { content: "" !important; display: block !important; position: static !important; width: 17px; height: 17px; background: var(--text);
    -webkit-mask: ARROW center / contain no-repeat; mask: ARROW center / contain no-repeat; }
[data-testid="stVerticalBlock"]:has(> .st-key-ph_back) .ph-title { padding-left: 54px; }
[data-testid="stMainMenu"] { display: none !important; }
"""

HEAD = HEAD.replace("ARROW", _uri('<path d="M20 12H4m6-6-6 6 6 6"/>', "2"))

# Вікна поверх сторінки, списки, підказки, тости.
DIALOG = """
[data-testid="stDialog"] [role="dialog"], [role="dialog"][data-testid="stDialog"] { background: linear-gradient(155deg, var(--fill), var(--card) 70%) !important; color: var(--text) !important;
    border: 1px solid var(--line2) !important; border-radius: 18px !important; box-shadow: 0 40px 90px -30px rgba(0, 0, 0, .9) !important; }
[data-testid="stDialog"] * { font-family: var(--font-body); }
[data-baseweb="popover"] > div, [data-baseweb="menu"], [data-baseweb="popover"] ul { background: var(--card) !important; border-radius: 12px !important; }
[data-testid="stToast"] { background: var(--fill) !important; border-radius: 12px !important; }
"""

DARK = """
.stApp [data-testid="stCaptionContainer"], .stApp .stCaption { color: var(--muted) !important; }
.stApp ::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, .08) !important; border-radius: 8px; }
"""
LIGHT = """
.stApp [data-testid="stVerticalBlockBorderWrapper"], .mini, .sb-card { box-shadow: 0 10px 30px -20px rgba(16, 35, 70, .35) !important; }
"""

# Вікна-студії (Пакетно, Провідник, Черга, Реклама, Історія, Налаштування, плеєр, PIN):
# той самий шрифт, скляна панель, синє світіння на головних кнопках і вибраному.
STUDIO = """
html, body { font-family: 'Manrope', 'Segoe UI Variable Text', 'Segoe UI', system-ui, sans-serif !important; }
:root { --warn: #ffb03a !important; --bad: #ff6464 !important; --good: #8fe06a !important; }
.app { background: linear-gradient(155deg, color-mix(in srgb, var(--fill) 70%, var(--bg)), var(--bg) 55%) !important;
  border: 1px solid var(--line) !important; border-radius: 16px !important; box-shadow: 0 24px 50px -30px rgba(0, 0, 0, .8) !important; }
.tb.acc, .pbtn.acc, button.acc, .btn.acc { background: var(--accent) !important; color: #fff !important; border-radius: 9px !important; box-shadow: none !important; }
.seg { border: 1px solid var(--line); border-radius: 9px !important; padding: 0 !important; overflow: hidden; background: color-mix(in srgb, var(--fill) 70%, var(--bg)) !important; }
.seg button { border-radius: 0 !important; }
.seg button.on { background: var(--accent) !important; color: #fff !important; box-shadow: none !important; }
.row.sel { background: color-mix(in srgb, var(--accent) 20%, var(--fill)) !important; }
.row.sel::before { background: var(--accent) !important; }
.card, .mini { border: 1px solid var(--line) !important; border-radius: 13px !important; background: linear-gradient(155deg, var(--fill), var(--bg) 75%) !important; }
::-webkit-scrollbar-thumb { background: color-mix(in srgb, var(--text) 14%, transparent) !important; border-radius: 8px; }
"""


def studio_css(s):
    return (fonts() + STUDIO) if s.get("ui_style", "space") == "space" else ""


def skin(body, s):
    """Додає стиль «Космос» у сторінку вікна-студії (окремим <style> одразу після першого)."""
    extra = studio_css(s)
    if not extra or "</style>" not in body:
        return body
    return body.replace("</style>", "</style><style>" + extra + "</style>", 1)
