"""Стиль «як у Пакетно» для решти сторінок (Черга, Новий пост, Історія, Реклама, Налаштування,
Очікування, Файли): аркуш на всю ширину, щільні панелі з тонкою рамкою, пласкі компактні кнопки,
поля-«заливки», перемикачі-сегменти. Діє лише там, де сторінка поставила позначку .studio-on
(panel.py), тож інші сторінки не змінюються. Логіка сторінок не чіпається — лише вигляд.
"""

MARK = '<div class="studio-on css-only"></div>'
PAGES = ("queue", "new", "history", "ads", "settings", "standby", "files")


def css():
    S = "html body .main .block-container:has(.studio-on), html body [data-testid='stMainBlockContainer']:has(.studio-on)"

    def sc(sel):  # правило лише для сторінок-«студій»
        return ", ".join(f"{root} {part.strip()}" for root in S.split(", ") for part in sel.split(","))

    return "".join([
        # аркуш: на всю ширину, менші поля
        f"{S} {{ max-width: none !important; width: auto !important; align-self: stretch !important; min-width: 0 !important;"
        " margin: .8rem 1rem 1.2rem !important; padding: 1.1rem 1.3rem 1.3rem !important; box-sizing: border-box !important; }",
        # заголовок сторінки компактніший
        sc("h1, .page-title") + " { font-size: 1.55rem !important; letter-spacing: -.01em; margin-bottom: .1rem !important; }",
        sc(".page-sub, .page-head p") + " { font-size: .86rem !important; }",
        # панелі (контейнери з рамкою й розгортки) — як у «Пакетно»
        sc("[data-testid='stVerticalBlockBorderWrapper']:not(:has([data-testid='stVerticalBlockBorderWrapper']))")
        + " { background: color-mix(in srgb, var(--fill) 55%, transparent) !important; border: 1px solid var(--line) !important;"
          " border-radius: 14px !important; box-shadow: none !important; }",
        sc("[data-testid='stExpander'] details, [data-testid='stExpander']")
        + " { border-radius: 14px !important; border-color: var(--line) !important; box-shadow: none !important;"
          " background: color-mix(in srgb, var(--fill) 45%, transparent) !important; }",
        sc("[data-testid='stExpander'] summary") + " { padding-top: .55rem !important; padding-bottom: .55rem !important; font-size: .9rem; }",
        # кнопки — пласкі, компактні
        sc("[data-testid='stBaseButton-secondary'], button[kind='secondary']")
        + " { background: var(--fill) !important; border: 1px solid transparent !important; box-shadow: none !important;"
          " min-height: 34px !important; border-radius: 9px !important; padding: 0 12px !important; }",
        sc("[data-testid='stBaseButton-secondary']:hover, button[kind='secondary']:hover")
        + " { background: color-mix(in srgb, var(--text) 9%, var(--fill)) !important; border-color: var(--line) !important; }",
        sc("[data-testid='stBaseButton-primary'], button[kind='primary']")
        + " { min-height: 34px !important; border-radius: 9px !important; box-shadow: none !important; font-weight: 600 !important; }",
        sc("[data-testid='stBaseButton-secondary'] p, [data-testid='stBaseButton-primary'] p, button p") + " { font-size: .86rem !important; }",
        # поля — «заливки» без рамок
        sc("[data-baseweb='input'], [data-baseweb='select'] > div, [data-baseweb='textarea'], [data-testid='stNumberInputContainer']")
        + " { background: var(--fill) !important; border-color: transparent !important; border-radius: 9px !important; }",
        sc("[data-baseweb='input']:focus-within, [data-baseweb='select'] > div:focus-within, [data-baseweb='textarea']:focus-within")
        + " { box-shadow: 0 0 0 1.5px var(--accent) !important; }",
        sc("[data-testid='stWidgetLabel'] p, label p") + " { font-size: .8rem !important; color: var(--muted) !important; }",
        # перемикачі-«таблетки» й вкладки — сегменти
        sc("[data-testid='stRadio'] [role='radiogroup']") + " { background: var(--fill); border-radius: 10px; padding: 3px !important; gap: 2px !important; width: fit-content; }",
        sc("[data-testid='stTabs'] [role='tablist']") + " { background: var(--fill); border-radius: 10px; padding: 3px; gap: 2px; border: 0 !important; width: fit-content; }",
        sc("[data-testid='stTabs'] [role='tab']") + " { border-radius: 8px !important; padding: 4px 12px !important; height: auto !important; }",
        sc("[data-testid='stTabs'] [role='tab'][aria-selected='true']") + " { background: var(--bg) !important; box-shadow: 0 1px 2px rgba(0,0,0,.25); }",
        sc("[data-testid='stTabs'] [data-baseweb='tab-highlight'], [data-testid='stTabs'] [data-baseweb='tab-border']") + " { display: none !important; }",
        # підписи й відступи
        sc("[data-testid='stCaptionContainer'], .stCaption") + " { font-size: .78rem !important; }",
        sc("[data-testid='stVerticalBlock']") + " { gap: .7rem; }",
        sc("hr") + " { margin: .6rem 0 !important; border-color: var(--line) !important; }",
    ])
