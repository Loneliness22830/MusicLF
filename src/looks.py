"""Стилі програми. Кожен задає все одразу: кольори, шрифти, форму карток і кнопок, фон, вигляд меню, планету, значок.
Вікно (native/Theme.qml) бере вигляд лише звідси, тому стиль міняє всю програму, а не окремі сторінки.

Як додати стиль: запис у LOOKS — спільне (форма, шрифти, меню) + "dark" і "light" (кольори)."""

DEFAULT = "brut"

# Що не вказано у стилі — береться звідси
BASE = {
    "rk": 1.0, "font": "Manrope", "head": "Manrope", "hw": 700, "label": "Manrope", "lw": 600, "tagf": "Manrope", "tagw": 700,
    "caps": 0, "hcaps": 0, "ws": 0, "ls": 0.0, "hk": 1.0,
    "invert": False,        # кнопка під мишкою міняє кольори місцями
    "nav": "rail",          # меню: rail — смуга, tiles — плитки з підписами, float — плаваюча панель, top — зверху
    "back": 0,              # фон вікна: 0 рівний, 1 сяйво, 2 зорі, 3 голограма, 4 переливи, 5 кулі зі скла
    "deco": "",             # картки: "" рамка, shadow — тінь, glow — неонова рамка, glass — скло
    "globe": 1, "want": "",  # яка тема на фото; globe 0 — друкарська планета
}


def _look(name, sub, dark, light, **k):
    return {"name": name, "sub": sub, "dark": dark, "light": light, **k}


def _pal(bg, side, card, box, fill, field, line, line2, edge, text, text2, muted, faint, accent, link, **k):
    p = dict(bg=bg, side=side, card=card, box=box, fill=fill, field=field, line=line, line2=line2, edge=edge, text=text,
             text2=text2, muted=muted, faint=faint, accent=accent, link=link)
    p.update(card2=card, pop=card, ico=muted, accent2=accent, pick=accent, pickInk="", meter=accent, good="#8fe06a", warn="#ffb03a", bad="#ff6464",
             goodInk="", warnInk="", badInk="", selK=.16, btn=fill, btnEdge="#00000000",
             rink=text, rink2=text2, rdim=muted, rhair=line, rhot=fill, ron=accent, ronInk="",
             ga="#0a1430", gb="#ffffff", gk=0.0)
    p.update(k)
    return p


# екран очікування й підказки: завжди темні (n…)
def _night(bg="#04060b", card="#e6101828", edge="#29829fd7", ink="#ffffff", ink2="#cdd4e3", dim="#8d96ab", hot="#1a2438", tone="#4d4866"):
    return dict(nbg=bg, ncard=card, nedge=edge, nink=ink, nink2=ink2, ndim=dim, nhot=hot, ntone=tone)


_N_SPACE = _night()
_PULSE_N = _night("#09071b", "#ed18142e", "#6852ae", "#f9f7ff", "#ddd9f6", "#b6addb", "#322559", "#f566e2")
_BRUT_N = _night("#0a0a0a", "#0a0a0a", "#4a4a4a", "#f3f2ed", "#c9c8c2", "#a3a29c", "#262626", "#f3f2ed")
_BRUT_RAIL = dict(rink="#f3f2ed", rink2="#c9c8c2", rdim="#8f8e88", rhair="#3a3a3a", rhot="#1c1c1c", ron="#c8f000", good="#8fd400",
                  warn="#ff9d1e", bad="#ff4a3d", accent2="#5b3df5", **_BRUT_N)

LOOKS = {
    "brut": _look(
        "Бруталізм", "Папір, чорнило й лайм",
        _pal("#0a0a0a", "#0a0a0a", "#111111", "#1a1a1a", "#262626", "#0a0a0a", "#26f3f2ed", "#8f8e88", "#454545", "#f3f2ed", "#d5d4ce", "#9a9993", "#6d6c67",
             "#c8f000", "#c8f000", ico="#f3f2ed", btn="#111111", btnEdge="#454545", **_BRUT_RAIL),
        _pal("#eceae4", "#0a0a0a", "#f5f4ef", "#e6e4dd", "#dddbd3", "#fbfaf6", "#330a0a0a", "#0a0a0a", "#0a0a0a", "#0a0a0a", "#2c2b28", "#5f5d57", "#8a8880",
             "#c8f000", "#5b3df5", ico="#0a0a0a", pick="#0a0a0a", pickInk="#f5f4ef", meter="#0a0a0a", goodInk="#3f6f00", warnInk="#a35400",
             badInk="#cf1f12", selK=.42, btn="#f5f4ef", btnEdge="#0a0a0a", **_BRUT_RAIL),
        rk=0, head="Brut Head", hw=400, label="Brut Label", lw=400, tagf="Brut Label", tagw=400, caps=1, hcaps=1, ws=2, ls=.3, invert=True, globe=0),
    "pulse": _look(
        "Неонова хвиля", "Ультрафіолет, рожевий і ціан",
        _pal("#0b0918", "#100e21", "#1d1934", "#131128", "#302950", "#100e22", "#363051", "#63538f", "#3c345e",
             "#f7f5ff", "#dedaf5", "#b2abce", "#8c86ae", "#8546fa", "#c7aaff",
             pulseStart="#7136ee", pulseEnd="#ae2dcd", card2="#17142c", pop="#211c3a", accent2="#48e6ff", meter="#50defe", ico="#aba3ce",
             good="#42e6b3", warn="#ffbf60", bad="#ff6695", pickInk="#ffffff",
             btn="#2b2546", btnEdge="#473c6d", ron="#392264", ronInk="#64ebff", rhot="#241d42",
             ga="#160936", gb="#67edff", gk=.84,
             **_PULSE_N),
        _pal("#f2efff", "#faf9ff", "#ffffff", "#f2efff", "#e6e0ff", "#faf9ff", "#dcd5f2", "#b7a9df", "#d6ccef",
             "#1c1539", "#403558", "#62587f", "#7c7198", "#6733dc", "#5823be",
             pulseStart="#592bd1", pulseEnd="#9a23ac", card2="#fcfbff", pop="#ffffff", accent2="#007d9a", meter="#007d9a", ico="#6e6197",
             good="#0eaf8a", goodInk="#007459", warn="#ed8a24", warnInk="#984700", bad="#ec426d", badInk="#b41a49",
             btn="#f4f0ff", btnEdge="#d7ccf6", ron="#e6ddff", ronInk="#5322c5", rhot="#eee8ff",
             ga="#160936", gb="#67edff", gk=.84,
             **_PULSE_N),
        rk=1.14, font="MLF Inter", label="MLF Inter", tagf="MLF Inter", tagw=600, globe=2, deco="pulse", want="dark"),
    "orbit": _look(
        "Орбіта", "Зорі, тонкі лінії, бурштин",
        _pal("#05080f", "#e6070b13", "#d90a101a", "#99131c2a", "#1b2636", "#b30a101a", "#1f8fb4d8", "#408fb4d8", "#2b8fb4d8", "#eef3f8", "#c3ceda", "#8493a5", "#56657a",
             "#8fbfe6", "#9cc9ec", pop="#0c131e", accent2="#efb165", meter="#efb165", good="#8fcbb0", warn="#efb165", bad="#f0776c", pickInk="#07101c",
             btn="#cc131d2b", btnEdge="#268fb4d8", ron="#1f8fbfe6", ronInk="#eef3f8", ga="#050b16", gb="#dceeff", gk=.12,
             **_night("#05080f", "#cc0a101a", "#338fb4d8", "#eef3f8", "#c3ceda", "#8493a5", "#1b2636", "#3a5a78")),
        _pal("#e9eef4", "#f2f7fafd", "#f0fbfdff", "#e3eaf2", "#dce5ee", "#ffffff", "#24345a80", "#4d345a80", "#2e345a80", "#0d1826", "#2c3c4f", "#54657a", "#8796a7",
             "#2a75ad", "#23669a", pop="#ffffff", accent2="#c67f1f", meter="#c67f1f", goodInk="#2c7a57", warnInk="#96600f", badInk="#c23b30", btn="#e6eef6", btnEdge="#24345a80",
             ron="#262f7db8", ronInk="#0d1826", ga="#050b16", gb="#dceeff", gk=.12,
             **_night("#05080f", "#cc0a101a", "#338fb4d8", "#eef3f8", "#c3ceda", "#8493a5", "#1b2636", "#3a5a78")),
        rk=.8, font="MLF Inter", head="MLF Inter", hw=300, hk=1.08, label="MLF Inter", lw=500, tagf="MLF Mono", tagw=400, nav="top", back=2, want="dark"),
    "neon": _look(
        "Неон", "Голограма, бірюзове сяйво",
        _pal("#01060b", "#cc020b12", "#d9031019", "#b3062231", "#0a2b3b", "#b3020c14", "#3322d3ee", "#8022d3ee", "#6622c8e6", "#f0fbff", "#bfe3ee", "#7fa9b8", "#4d7484",
             "#22d8f2", "#5fe6fa", pop="#041019", accent2="#ff8a1f", meter="#22d8f2", good="#43d17a", warn="#ff9f38", bad="#ff5c66", pickInk="#00131a",
             btn="#99052130", btnEdge="#5922c8e6", ron="#2622d8f2", ronInk="#ffffff", ico="#bfe3ee", ga="#00121c", gb="#9df4ff", gk=.92,
             **_night("#01060b", "#cc031019", "#6622c8e6", "#f0fbff", "#bfe3ee", "#7fa9b8", "#0a2b3b", "#0f6f86")),
        _pal("#dff1f6", "#e6f1fbfe", "#ebf8fdff", "#d3ebf2", "#c8e5ee", "#ffffff", "#330a7f96", "#800a7f96", "#590a93ad", "#03222d", "#17414f", "#3f6a79", "#7a9ca8",
             "#00a7c4", "#00778c", pop="#f8fdff", accent2="#d9660a", goodInk="#17733c", warnInk="#9a5200", badInk="#c42833", btn="#e0f3f8", btnEdge="#590a93ad",
             ron="#3300a7c4", ronInk="#03222d", ga="#00121c", gb="#9df4ff", gk=.92,
             **_night("#01060b", "#cc031019", "#6622c8e6", "#f0fbff", "#bfe3ee", "#7fa9b8", "#0a2b3b", "#0f6f86")),
        rk=1.0, font="MLF Exo", head="MLF Exo", hw=400, hk=1.08, label="MLF Exo", lw=500, tagf="MLF Exo", tagw=600, nav="tiles", back=3, deco="glow", want="dark"),
    "ocean": _look(
        "Океан", "Глибокий синій, м'які тіні, бірюза",
        _pal("#021226", "#021c31", "#04243c", "#0b3354", "#0d3a5c", "#031b30", "#267fc4e8", "#407fc4e8", "#1a5fb0dc", "#f2faff", "#c5dcec", "#82a6bf", "#557a95",
             "#19e3e6", "#4fdcf0", card2="#0a2f5a", pop="#062a47", accent2="#4f7cf7", meter="#19c8dc", good="#3fd9b0", warn="#ffbe55", bad="#ff6b7d", pickInk="#01222c",
             btn="#0d3a5c", ron="#0b4f78", ronInk="#f2faff", ga="#021a3a", gb="#a8f4ff", gk=.45,
             **_night("#020f20", "#d904243c", "#405fb0dc", "#f2faff", "#c5dcec", "#82a6bf", "#0d3a5c", "#4f7cf7")),
        _pal("#dfeaf4", "#fbfdff", "#f3f8fc", "#e1ecf6", "#d7e6f3", "#ffffff", "#1f1b4f86", "#3d1b4f86", "#141b4f86", "#12213f", "#2f4263", "#526585", "#93a4bd",
             "#1276b4", "#0f6da8", card2="#e6f1f9", pop="#fbfdff", accent2="#4467e8", goodInk="#107a68", warnInk="#925800", badInk="#c22c42", meter="#1aa6c4",
             btn="#dceaf6", ron="#6fa8dc", ronInk="#0d1c38", ga="#021a3a", gb="#a8f4ff", gk=.45,
             **_night("#020f20", "#d904243c", "#405fb0dc", "#f2faff", "#c5dcec", "#82a6bf", "#0d3a5c", "#4f7cf7")),
        rk=1.25, font="MLF Source", head="MLF Source", hw=700, hk=1.05, label="MLF Source", lw=600, tagf="MLF Source", tagw=700, nav="top", back=4, deco="shadow"),
    "dusk": _look(
        "Сутінки", "Сіро-блакитний, білі картки",
        _pal("#333d5e", "#20233f", "#272c4c", "#343b61", "#3b4470", "#22274a", "#26c3d4f5", "#40c3d4f5", "#1fc3d4f5", "#f7f9ff", "#d2daef", "#a3aecd", "#74809f",
             "#25dff0", "#6be9f5", pop="#2b3154", accent2="#5b7cf5", meter="#25cfe0", good="#45d6b2", warn="#ffc05c", bad="#ff7383", pickInk="#02222b",
             btn="#3b4470", ron="#0c5c86", ronInk="#ffffff", ga="#0b1236", gb="#b4e8ff", gk=.5,
             **_night("#171a33", "#d9272c4c", "#40c3d4f5", "#f7f9ff", "#d2daef", "#a3aecd", "#3b4470", "#5b7cf5")),
        _pal("#97a6c4", "#23264a", "#f7f9fe", "#e6ebf6", "#dde4f2", "#ffffff", "#21203260", "#40203260", "#14203260", "#161b36", "#343c5e", "#535d80", "#8d97b4",
             "#0f73ab", "#0d6496", pop="#ffffff", accent2="#4a63df", goodInk="#0f7565", warnInk="#8f5600", badInk="#bd2a40", meter="#1b9dbb", outInk="#1b2140", outMuted="#343d60",
             btn="#e3e9f5", rink="#f7f9ff", rink2="#d2daef", rdim="#a3aecd", rhair="#33c3d4f5", rhot="#343a68", ron="#0c5c86", ronInk="#ffffff",
             ga="#0b1236", gb="#b4e8ff", gk=.5,
             **_night("#171a33", "#d9272c4c", "#40c3d4f5", "#f7f9ff", "#d2daef", "#a3aecd", "#3b4470", "#5b7cf5")),
        rk=1.25, font="MLF Source", head="MLF Source", hw=700, hk=1.05, label="MLF Source", lw=600, tagf="MLF Source", tagw=700, nav="top", back=4, deco="shadow", want="light"),
    "glass": _look(
        "Скло", "Прозорі картки й кольорові кулі",
        _pal("#2c3252", "#59181c3a", "#73202548", "#26ffffff", "#2effffff", "#401a1f42", "#33ffffff", "#66ffffff", "#40ffffff", "#ffffff", "#e3e6fb", "#bfc5e6", "#8d94bd",
             "#8f94ff", "#c3c6ff", pop="#2c325c", accent2="#6fe3d2", meter="#8ff0dc", good="#7ff0cf", warn="#ffcf7d", bad="#ff8f9d",
             pickInk="#12143a", btn="#2effffff", btnEdge="#26ffffff", ron="#4dffffff", ronInk="#ffffff", ico="#e3e6fb", ga="#1a1d4e", gb="#e9f5ff", gk=.72,
             **_night("#1b1f3f", "#80262b54", "#4dffffff", "#ffffff", "#e3e6fb", "#bfc5e6", "#4a5088", "#6fe3d2")),
        _pal("#aab4d8", "#80ffffff", "#a3ffffff", "#66ffffff", "#73ffffff", "#a6ffffff", "#2e343c78", "#59ffffff", "#bfffffff", "#171b3f", "#2e3462", "#4b5283", "#7a81ad",
             "#3f3fd1", "#3535b8", pop="#eef1fc", accent2="#1f9f92", meter="#4a4bd8", outMuted="#383f6e", goodInk="#0d6b5c", warnInk="#854d00", badInk="#b3203a", btn="#80ffffff", btnEdge="#99ffffff",
             ron="#d9ffffff", ronInk="#171b3f", ga="#1a1d4e", gb="#e9f5ff", gk=.72,
             **_night("#1b1f3f", "#80262b54", "#4dffffff", "#ffffff", "#e3e6fb", "#bfc5e6", "#4a5088", "#6fe3d2")),
        rk=1.15, hw=600, lw=600, nav="float", back=5, deco="glass", want="light"),
    "clay": _look(
        "М’який рельєф", "Claymorphism · об’ємний блакитно-сірий інтерфейс",
        _pal("#222f40", "#192635", "#35495b", "#293c4d", "#425a6b", "#26394a", "#557082", "#7092a5", "#577183",
             "#edf5fa", "#cfdee8", "#a4bac9", "#7897aa", "#79c5ca", "#9bdae1",
             card2="#2b3e50", pop="#334858", accent2="#9fa5d5", meter="#7bc6cc", pick="#79c5ca", pickInk="#112a35",
             good="#90d6af", warn="#f3bf79", bad="#ffabb0", goodInk="#a5e3c0", warnInk="#ffdda5", badInk="#ffb2b7",
             btn="#40596b", btnEdge="#587789", ron="#80bac3", ronInk="#152e39", rink="#e6f0f5", rink2="#cadae6",
             rdim="#9db6c8", rhot="#354c60", rhair="#526c80", outInk="#edf5fa", outMuted="#b3c7d7",
             **_night("#192735", "#304658", "#587789", "#eef5fa", "#cbdde8", "#a5bccb", "#405b70", "#7bc6cc")),
        _pal("#a9c0cb", "#263e52", "#d1e0e5", "#b9cdd5", "#bfd3dc", "#ccdde4", "#a6bdc8", "#91acbb", "#a9bec7",
             "#162d3a", "#2c4757", "#405d6d", "#607e8f", "#367f88", "#205d68",
             card2="#b8cdd7", pop="#d8e5ea", accent2="#737cae", meter="#367f88", pick="#34727c", pickInk="#ffffff",
             good="#559a83", warn="#ba7829", bad="#b74a60", goodInk="#1f6a4f", warnInk="#794718", badInk="#8f2840",
             btn="#c2d6df", btnEdge="#a0b8c3", ron="#bed8dc", ronInk="#183344",
             rink="#e7f1f7", rink2="#d2e2ec", rdim="#aac1d1", rhot="#365268", rhair="#527084",
             outInk="#162d3a", outMuted="#345565", ga="#182d42", gb="#bee8ef", gk=.38,
             **_night("#192735", "#304658", "#587789", "#eef5fa", "#cbdde8", "#a5bccb", "#405b70", "#7bc6cc")),
        rk=1.48, font="MLF Inter", head="Manrope", hw=700, label="MLF Inter", lw=600,
        tagf="MLF Inter", tagw=600, nav="float", deco="clay", want="light"),
    "space": _look(
        "Космос", "Такий, як був до бруталізму",
        _pal("#04060b", "#2a2738", "#101828", "#1a2438", "#1a2438", "#0c1322", "#2982a0d7", "#4d96b4eb", "#2982a0d7", "#ffffff", "#cdd4e3", "#8d96ab", "#69728a",
             "#3d63f5", "#93adff", card2="#0d1321", pop="#141d2f", accent2="#3d63f5", ron="#15151d", ronInk="#ffffff", ico="#8f8ba6", meter="#8fe06a", rhot="#0fffffff", **_N_SPACE),
        _pal("#e6ebf4", "#ffffff", "#ffffff", "#eef2f9", "#eef2f9", "#f3f6fb", "#1a14285a", "#3314285a", "#1a14285a", "#0b1222", "#26304a", "#5f6a84", "#8b95ac",
             "#3d63f5", "#2c51e2", card2="#f6f9fe", ron="#e6ecfb", ronInk="#0b1222", ico="#77809a", goodInk="#38821c", warnInk="#a86200", badInk="#c9353b", meter="#3d63f5",
             **_N_SPACE),
        back=1),
    "telegram": _look(
        "Telegram", "Кольори Telegram Desktop",
        _pal("#0e1621", "#17212b", "#182533", "#202b36", "#202b36", "#242f3d", "#12ffffff", "#24ffffff", "#0fffffff", "#f5f5f5", "#d6dde4", "#7f91a4", "#5b6b7b",
             "#5288c1", "#6ab3f3", pop="#17212b", ron="#2b5278", ronInk="#ffffff", good="#5dc452", meter="#6ab3f3", pickInk="#ffffff", on="#ffffff",
             **_night("#0e1621", "#e617212b", "#24ffffff", "#f5f5f5", "#d6dde4", "#7f91a4", "#202b36", "#2b5278")),
        _pal("#dfe5ec", "#ffffff", "#ffffff", "#f1f3f5", "#eef1f4", "#f1f3f5", "#14000000", "#1f000000", "#12000000", "#000000", "#2b2f33", "#646a70", "#9aa0a6",
             "#3390ec", "#1477b5", ron="#3390ec", ronInk="#ffffff", goodInk="#2f7d26", warnInk="#9a5b00", badInk="#c9353b", pickInk="#ffffff", on="#ffffff",
             **_night("#0e1621", "#e617212b", "#24ffffff", "#f5f5f5", "#d6dde4", "#7f91a4", "#202b36", "#2b5278")),
        rk=.9, font="Segoe UI", head="Segoe UI", hw=600, label="Segoe UI", lw=600, tagf="Segoe UI", tagw=600),
    "future": _look(
        "Майбутнє", "Мінімал, ледь помітні рамки",
        _pal("#05060a", "#090a10", "#0c0e14", "#13161e", "#181b24", "#0a0c12", "#14ffffff", "#24ffffff", "#17ffffff", "#e8ebf2", "#c3c8d4", "#8b91a1", "#5d6373",
             "#8b7bff", "#b3a8ff", pop="#10121a", ron="#1fffffff", ronInk="#ffffff", meter="#8b7bff", btnEdge="#14ffffff", ga="#06061a", gb="#e4e0ff", gk=.6,
             **_night("#05060a", "#d90c0e14", "#24ffffff", "#e8ebf2", "#c3c8d4", "#8b91a1", "#181b24", "#3a3370")),
        _pal("#eceef3", "#f8f9fc", "#fbfcfe", "#eef0f6", "#e6e9f1", "#ffffff", "#14101424", "#24101424", "#17101424", "#0c0f1a", "#2b3142", "#5f677b", "#9aa1b2",
             "#5b4be0", "#4a3bc9", ron="#17101424", ronInk="#0c0f1a", goodInk="#3a7d20", warnInk="#96590a", badInk="#c5333a", ga="#06061a", gb="#e4e0ff", gk=.6,
             **_night("#05060a", "#d90c0e14", "#24ffffff", "#e8ebf2", "#c3c8d4", "#8b91a1", "#181b24", "#3a3370")),
        rk=1.1, font="MLF Inter", head="MLF Inter", hw=500, label="MLF Inter", lw=500, tagf="MLF Inter", tagw=600),
    "classic": _look(
        "Класичний", "Найперший: рівні сірі картки й індиго",
        _pal("#0b0b0e", "#111114", "#151519", "#1e1e23", "#26262c", "#101013", "#14ffffff", "#29ffffff", "#1fffffff", "#f4f4f5", "#d4d4d8", "#a1a1aa", "#71717a",
             "#818cf8", "#a5b4fc", ron="#26262c", ronInk="#ffffff", pickInk="#0f1030", ga="#0a0a14", gb="#ffffff", gk=.75,
             **_night("#0b0b0e", "#e6151519", "#29ffffff", "#f4f4f5", "#d4d4d8", "#a1a1aa", "#26262c", "#3730a3")),
        _pal("#f3f3f1", "#ffffff", "#ffffff", "#f0f0ee", "#e9e9e7", "#fafaf9", "#1418181b", "#2918181b", "#1f18181b", "#18181b", "#3f3f46", "#66666f", "#a1a1aa",
             "#4f46e5", "#4338ca", ron="#ecebfd", ronInk="#312e81", goodInk="#2f7a1f", warnInk="#985800", badInk="#c42b32", ga="#0a0a14", gb="#ffffff", gk=.75,
             **_night("#0b0b0e", "#e6151519", "#29ffffff", "#f4f4f5", "#d4d4d8", "#a1a1aa", "#26262c", "#3730a3")),
        rk=.8, hw=700),
}


# The standby stage stays dark in both application modes, but the globe has
# its own restrained, three-stop material palette in each mode. Highlights
# are deliberately colored (not white); a little original relief is retained.
# shadow / midtone / highlight / grade strength — also used by the GPU fallback.
_GLOBES = {
    "brut":     (("#141414", "#77766e", "#ccc9bd", .94), ("#171715", "#858175", "#d3d0c5", .94)),
    "pulse":    (("#160d32", "#6842b5", "#76c9dd", .88), ("#1b1137", "#8056bf", "#81d1e2", .86)),
    "orbit":    (("#101824", "#355d78", "#d3aa76", .68), ("#152132", "#4b7592", "#d4ba91", .72)),
    "neon":     (("#021b29", "#087b8b", "#61c9d3", .93), ("#062638", "#188d9a", "#77d0d9", .91)),
    "ocean":    (("#071f3c", "#246297", "#6bc9c8", .81), ("#0c2946", "#397ba6", "#8fd2d2", .83)),
    "dusk":     (("#1a213f", "#576b9e", "#8fb8cf", .81), ("#202b4a", "#617aa8", "#a3c3d5", .82)),
    "glass":    (("#202448", "#58528c", "#9db7d5", .86), ("#262b50", "#7270a4", "#b1c9db", .86)),
    "clay":     (("#1a2a3c", "#466d83", "#89b8bf", .84), ("#26394b", "#608a99", "#a1c6c9", .86)),
    "space":    (("#090f24", "#324977", "#80aec7", .68), ("#14213b", "#405f89", "#99b8d0", .73)),
    "telegram": (("#10202e", "#386489", "#79b3db", .82), ("#192b3b", "#4c7da2", "#91c1df", .84)),
    "future":   (("#16162d", "#565094", "#a1a3ce", .88), ("#20203c", "#6963a9", "#b3b9d8", .87)),
    "classic":  (("#1b1d2c", "#575e85", "#a2b1ce", .79), ("#24273a", "#6d779b", "#b1bed2", .83)),
}


def _rgb(c):
    h = c.lstrip("#")[-6:]
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lum(c):
    v = [x / 255 for x in _rgb(c)]
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def ink_on(c):
    """Напис поверх кольору: темний чи білий — що краще читається."""
    return "#0a0d14" if (_lum(c) + .05) / .054 > 1.05 / (_lum(c) + .05) else "#ffffff"


def key(s):
    k = s.get("look")
    return k if k in LOOKS else DEFAULT


def tokens(name, dark):
    """Усе, що треба вікну, для стилю й теми."""
    look = LOOKS[name]
    p = look["dark" if dark else "light"]
    t = dict(BASE, **{k: v for k, v in look.items() if k not in ("dark", "light", "name", "sub")}, **p)
    t.update(look=name, mode="dark" if dark else "light")
    ga, gm, gb, gk = _GLOBES[name][0 if dark else 1]
    t.update(ga=ga, gm=gm, gb=gb, gk=gk)
    t.update(nacc=look["dark"]["accent"], nacc2=look["dark"]["accent2"])  # на темному екрані очікування — яскравий акцент у будь-якій темі
    t["on"] = t.get("on") or ink_on(t["accent"])
    for k, src in (("goodInk", "good"), ("warnInk", "warn"), ("badInk", "bad"), ("pickInk", None), ("ronInk", None)):
        t[k] = t[k] or (t[src] if src else ink_on(t["pick" if k == "pickInk" else "ron"]))
    t.setdefault("outInk", t["text"])  # написи просто на фоні
    t.setdefault("outMuted", t["muted"])
    return t


def brief(dark):
    """Для вибору в налаштуваннях: назва, підпис і кольори мініатюри."""
    out = []
    for k, v in LOOKS.items():
        t = tokens(k, dark if not v.get("want") else v["want"] == "dark")
        out.append(dict({n: t[n] for n in ("bg", "side", "card", "edge", "text", "muted", "accent", "accent2", "on", "rk", "nav", "back", "deco", "head", "hw", "hcaps", "rink", "rdim", "ron", "ronInk", "gb", "nbg")},
                        k=k, t=v["name"], s=v["sub"], own=v["dark" if dark else "light"]["accent"]))
    return out
