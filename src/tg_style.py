"""Стиль «Telegram»: уся панель — як Telegram Desktop.

Ліворуч — список (меню) як список чатів, праворуч — «чат»: фон із візерунком, картки — бульбашки.
Фірмові кольори Telegram (синій акцент), системний шрифт, пласкі кнопки без скла й світіння.
Накладається поверх базового CSS (theme.py); вибирається в Налаштування → Вигляд → «Стиль програми».
"""

_T = {
    "dark": {"bg": "#0e1621", "side": "#17212b", "card": "#182533", "card2": "#202b36", "field": "#242f3d",
             "line": "rgba(255, 255, 255, .06)", "line2": "rgba(255, 255, 255, .1)", "hover": "#202b36",
             "text": "#f5f5f5", "text2": "#d6dde4", "muted": "#7f91a4", "faint": "#5b6b7b",
             "accent": "#5288c1", "accent_rgb": "82, 136, 193", "accent_hover": "#5f96d0", "link": "#6ab3f3",
             "sel": "#2b5278", "pat": "rgba(255, 255, 255, .022)"},
    "light": {"bg": "#dfe5ec", "side": "#ffffff", "card": "#ffffff", "card2": "#f4f4f5", "field": "#f1f3f5",
              "line": "rgba(0, 0, 0, .08)", "line2": "rgba(0, 0, 0, .12)", "hover": "#f4f4f5",
              "text": "#000000", "text2": "#2b2f33", "muted": "#707579", "faint": "#9aa0a6",
              "accent": "#3390ec", "accent_rgb": "51, 144, 236", "accent_hover": "#2c82d6", "link": "#168acd",
              "sel": "#3390ec", "pat": "rgba(30, 60, 90, .05)"},
}
FONT = "'Segoe UI', 'Open Sans', Roboto, 'Helvetica Neue', system-ui, -apple-system, sans-serif"


def css(s):
    mode = "dark" if s.get("mode") == "dark" else "light"
    t = _T[mode]
    keep_accent = s.get("tg_own_accent", False)
    acc = "" if keep_accent else (
        f"--accent: {t['accent']}; --accent-rgb: {t['accent_rgb']}; --accent-hover: {t['accent_hover']};"
        f"--on-accent: #ffffff; --accent-ink: {t['link']}; --accent-soft: rgba({t['accent_rgb']}, .14);")
    root = (":root {"
            f"--bg: {t['bg']}; --side: {t['side']}; --sheet: transparent; --sheet-solid: {t['card']}; --sheet-line: transparent;"
            f"--card: {t['card']}; --field: {t['field']}; --fill: {t['card2']}; --fill2: {t['hover']};"
            f"--line: {t['line']}; --line2: {t['line2']}; --text: {t['text']}; --text2: {t['text2']};"
            f"--muted: {t['muted']}; --faint: {t['faint']}; --tgs-sel: {t['sel']}; --tgs-hover: {t['hover']};"
            f"--tgs-pat: {t['pat']}; --tgs-link: {t['link']};"
            f"--font-body: {FONT}; --font-head: {FONT}; --blur-sheet: none; --blur-side: none;"
            "--radius: 12px; --radius-sm: 8px; --radius-lg: 14px;" + acc + "}")
    return root + BASE + (DARK if mode == "dark" else LIGHT)


BASE = """
/* ---------- фон як у чаті Telegram (замість фону теми) ---------- */
.stApp::before, .stApp::after { display: none !important; }
.stApp, [data-testid="stAppViewContainer"] { background-color: var(--bg) !important; }
[data-testid="stAppViewContainer"] {
    background-image: radial-gradient(var(--tgs-pat) 1.5px, transparent 1.7px), radial-gradient(var(--tgs-pat) 1.5px, transparent 1.7px) !important;
    background-size: 28px 28px !important; background-position: 0 0, 14px 14px !important;
}
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button { font-family: var(--font-body) !important; }

/* ---------- вміст: без «аркуша» — картки лежать просто на фоні чату ---------- */
.main .block-container, [data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] {
    background: transparent !important; border: 0 !important; box-shadow: none !important;
    backdrop-filter: none !important; -webkit-backdrop-filter: none !important; max-width: 1480px !important;
    margin-top: 1rem !important; padding-top: 1.2rem !important;
}
.ph { margin-bottom: 1.2rem !important; background: var(--card); border-radius: 12px; padding: 14px 18px 14px;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .12); }
.ph-eyebrow { font-size: .74rem !important; color: var(--muted) !important; letter-spacing: 0; text-transform: none; }
.ph-eyebrow::before { display: none !important; }
.ph-title { font-family: var(--font-head) !important; font-size: 1.35rem !important; font-weight: 600 !important; letter-spacing: 0 !important; }
.ph-sub { font-size: .86rem !important; color: var(--muted) !important; margin-top: .2rem !important; }
.sec-label { color: var(--tgs-link) !important; font-weight: 600 !important; font-size: .82rem !important; letter-spacing: 0 !important;
    text-transform: none !important; }

/* ---------- картки = бульбашки ---------- */
.stApp [data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--card) !important; border: 0 !important; border-radius: 12px !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .14) !important;
}
.stApp [data-testid="stVerticalBlockBorderWrapper"]:hover { box-shadow: 0 2px 8px rgba(0, 0, 0, .18) !important; border: 0 !important; }
.mini, .rail-card { background: var(--card) !important; border: 0 !important; border-radius: 12px !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .12) !important; }
.mini:hover { transform: none !important; }
.stApp [data-testid="stExpander"] details { background: var(--card) !important; border: 0 !important; border-radius: 12px !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .12); }
.stApp [data-testid="stAlert"] { border-radius: 12px !important; }

/* ---------- екран очікування ---------- */
.sb-card { background: var(--card) !important; border-radius: 12px !important; box-shadow: 0 1px 2px rgba(0, 0, 0, .14) !important; }
.sb-card.hero { background: var(--accent) !important; }
.sb-card.hero .sb-title, .sb-card.hero .sb-big, .sb-card.hero .sb-sub, .sb-card.hero .sb-sub b { color: #fff !important; }
.sb-card:hover { transform: none !important; }

/* ---------- кнопки: пласкі, як у Telegram ---------- */
.stApp button[kind="secondary"], .stApp button[kind="secondaryFormSubmit"] {
    background: var(--card) !important; border: 0 !important; border-radius: 10px !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .12) !important; color: var(--tgs-link) !important; transform: none !important;
}
.stApp button[kind="secondary"] p, .stApp button[kind="secondaryFormSubmit"] p { color: var(--tgs-link) !important; font-weight: 500 !important; }
.stApp button[kind="secondary"]:hover, .stApp button[kind="secondaryFormSubmit"]:hover { background: var(--tgs-hover) !important; }
.stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] {
    background: var(--accent) !important; border: 0 !important; border-radius: 10px !important; box-shadow: none !important;
    transform: none !important;
}
.stApp button[kind="primary"]:hover, .stApp button[kind="primaryFormSubmit"]:hover { background: var(--accent-hover) !important; box-shadow: none !important; }
.stApp button[kind="primary"] p, .stApp button[kind="primaryFormSubmit"] p { color: #fff !important; font-weight: 600 !important; }
.stApp button[kind="primary"]::after, .stApp button[kind="primaryFormSubmit"]::after { display: none !important; }

/* ---------- поля ---------- */
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div {
    background: var(--field) !important; border: 1px solid transparent !important; border-radius: 10px !important; box-shadow: none !important;
}
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="textarea"]:focus-within, .stApp [data-baseweb="select"] > div:focus-within {
    border-color: var(--accent) !important; box-shadow: none !important;
}

/* ---------- вкладки й перемикачі — як папки чатів ---------- */
.stApp [data-baseweb="tab-list"] { gap: 2px; border-bottom: 1px solid var(--line); }
.stApp [data-baseweb="tab"] { background: transparent !important; font-weight: 500; }
.stApp [data-baseweb="tab"][aria-selected="true"] p { color: var(--tgs-link) !important; }
.stApp [data-baseweb="tab-highlight"] { background: var(--accent) !important; height: 3px !important; border-radius: 3px 3px 0 0; box-shadow: none !important; }
.stApp [data-testid="stRadio"] [role="radiogroup"] { background: var(--card) !important; border: 0 !important; border-radius: 12px !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .12); padding: 3px !important; }
.stApp [data-testid="stRadio"] label { border-radius: 9px !important; }
.stApp [data-testid="stRadio"] label:has(input:checked) { background: var(--accent) !important; border-color: transparent !important; box-shadow: none !important; }
.stApp [data-testid="stRadio"] label:has(input:checked) p { color: #fff !important; }

/* ---------- бокова панель = список чатів ---------- */
[data-testid="stSidebar"] { background: var(--side) !important; border-right: 1px solid var(--line) !important; backdrop-filter: none !important; }
/* поля всередині бокової панелі: нічого не впирається в край */
[data-testid="stSidebarUserContent"] { padding: 12px 20px 24px !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] details, [data-testid="stSidebar"] .rail-card { margin-left: 0; margin-right: 0; }
[data-testid="stSidebar"] .rail-row { padding-left: 2px; padding-right: 2px; gap: 10px; }
[data-testid="stSidebar"] .rail-row b { text-align: right; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary { padding: 10px 12px !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] { background: transparent !important; box-shadow: none !important; padding: 0 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding: 11px 14px !important; border-radius: 10px !important; transition: background .15s !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: var(--tgs-hover) !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label p { font-size: .95rem !important; color: var(--text) !important; transform: none !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) { background: var(--tgs-sel) !important; padding-left: 14px !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p { color: #fff !important; font-weight: 500 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked)::before { display: none !important; }
.rail-title { color: var(--tgs-link) !important; text-transform: none !important; letter-spacing: 0 !important; font-size: .82rem !important; font-weight: 600 !important; }
.mark { background: var(--accent) !important; border-radius: 50% !important; box-shadow: none !important; }
.brand-name { font-weight: 600 !important; }

/* ---------- стрічка «як у Telegram» — на весь фон, без зайвої рамки ---------- */
[class*="st-key-tgfeed_"] { background: transparent !important; box-shadow: none !important; padding: 4px 0 12px !important; }

/* ---------- екран PIN ---------- */
.pin-box .ph-title { font-size: 1.4rem !important; }
.pin-box { background: transparent !important; box-shadow: none !important; }
"""
DARK = """
.stApp [data-testid="stCaptionContainer"], .stApp .stCaption { color: var(--muted) !important; }
"""
LIGHT = """
.stApp [data-testid="stVerticalBlockBorderWrapper"], .mini, .ph, .sb-card { box-shadow: 0 1px 2px rgba(16, 35, 47, .15) !important; }
"""
