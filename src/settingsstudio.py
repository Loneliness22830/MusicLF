"""Налаштування — вікно в стилі «Пакетно» / «Провідник».

Ідея з нуля: налаштування згруповані за тим, ЩО хочеш зробити, а не як влаштована програма.
Ліворуч — розділи (як у параметрах Windows) і пошук по всіх налаштуваннях, праворуч — картки розділу.
Кожна зміна зберігається одразу; біля зміненого — крапка й «↺» (повернути стандартне).
Перший розділ «Огляд» — що налаштовано, а що ні, з переходом одним кліком.

Що прибрано з нового вигляду (лишилось у старому): щільність окремих сторінок, порядок кнопок у картках
старої Черги, компактні кнопки й хвиля звуку старого перегляду поста, «Прості / Усі» (тепер усе видно,
але згруповано), застарілі «пісень у пості» і «вигляд черги».
Схема — SECTIONS нижче; вікно (settingsstudio_ui.py) малює поля за типом. Розмова з програмою —
audioserve, POST /j/<ключ>/ss.
"""
import base64
import json
import threading
import time
from datetime import datetime
from pathlib import Path

import appsettings as A
from applog import get_logger
import frame

log = get_logger()
JOB = {"job": None, "msg": None}
_LOCK = threading.RLock()
CTX = {"port": 8501, "address": "localhost", "native": False}  # native — нова програма (без браузера)
WD = ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]
PROFILE_KEYS = ["default_times", "weekend_times", "daily_limit", "min_gap", "batch_per", "paused", "paused_until",
                "q_enabled", "q_times", "notify", "quiet_from", "quiet_to", "confirm_on", "digest_enabled", "digest_time"]
# після цих змін перемальовується вся програма (вигляд, меню)
RERUN_KEYS = set(A.LOOK_KEYS) | {"ui_style", "tg_own_accent", "own_accent", "look", "mode_follow", "ui_scale", "start_page", "hidden_pages",
                                 "menu_order", "menu_groups", "btn_emoji", "hotkeys", "tours_on", "lite_mode", "performance_profile", "auto_lite",
                                 "paused", "sig_text", "view_batch", "view_queue", "view_ads", "view_history",
                                 "view_settings", "view_standby"}


# ---------------------------------------------------------------------
#  Схема: розділи -> картки -> поля
# ---------------------------------------------------------------------
def f(key, kind, label, help="", **kw):
    d = {"key": key, "t": kind, "label": label, "help": help}
    d.update(kw)
    return d


def opts(mapping):
    return [[k, v] for k, v in (mapping.items() if isinstance(mapping, dict) else ((x, x) for x in mapping))]


def card(title, hint="", fields=(), custom=None, adv=False):
    return {"title": title, "hint": hint, "fields": list(fields), "custom": custom, "adv": adv}


ANCHOR = {True: "poster.py", False: "panel.py"}  # автозапуск мовчить, якщо цього файлу вже немає (папку видалили)

# чого в новій програмі немає: скло, фони, шрифти й вигляди сторінок — це про сторінку в браузері
NATIVE_SKIP = {"ui_style", "accent_from_cover", "font", "head_font", "density", "radius", "auto_lite", "bg_motion", "glass", "glass_blur",
               "sheet_transp", "side_transp", "menu_groups", "hotkeys", "btn_emoji", "tours_on", "celebrate_on", "standby_viz", "lan_access",
               "drop_auto_time", "tg_own_accent"}
NATIVE_CUSTOM = {"backgrounds", "tours", "phone"}
NATIVE_TEXT = {
    "mode_follow": ("Як у Windows (світла чи темна — разом із системою)", ""),
    "ui_scale": ("Масштаб інтерфейсу", "Застосується після перезапуску програми."),
    "lite_mode": ("Легкий режим для слабкого ПК", "Без анімацій."),
    "ui_memory": ("Відкривати вкладку, на якій зупинився", "Вимкнено — завжди відкривається стартова."),
    "open_browser": ("Показувати вікно після запуску разом із Windows (інакше — лише значок у треї)", ""),
    "win_notify": ("Також сповіщення Windows", ""),
}


def _native(sections):
    """Ті самі розділи, але лише з тим, що діє в новій програмі."""
    out = []
    for s in sections:
        cards = []
        for c in s["cards"]:
            c["fields"] = [x for x in c["fields"] if x["key"] not in NATIVE_SKIP and not x["key"].startswith(("view_", "bg_", "neon_"))]
            c["custom"] = None if c["custom"] in NATIVE_CUSTOM else c["custom"]
            for x in c["fields"]:
                if x["key"] in NATIVE_TEXT:
                    x["label"], x["help"] = NATIVE_TEXT[x["key"]]
            if c["custom"] == "pin":
                c["title"] = "🔒 PIN на вхід"
            if c["custom"] == "update":
                c["hint"] = "Нові версії програма знаходить сама й пропонує поставити. Попередні файли зберігаються, оновлення можна відкотити."
                c["fields"] = [f("upd_check", "sw", "Раз на день перевіряти, чи є нова версія", "Без твоєї згоди нічого не завантажується.")]
            if c["fields"] or c["custom"]:
                cards.append(c)
        out.append(dict(s, cards=cards))
    content = next(s for s in out if s["id"] == "content")
    content["cards"] = [card("Питання дня", "Окремий конструктор у головному меню: живий перегляд, оформлення та розклад.", custom="qstudio")] + [
        c for c in content["cards"] if c.get("custom") not in ("qarm", "qbg", "qnow") and not any(f["key"].startswith("q_") for f in c["fields"])
    ]
    look = next(s for s in out if s["id"] == "look")
    look["desc"] = "Стиль, тема, колір, масштаб і рух."
    for c in look["cards"]:
        c["title"], c["hint"] = {"Шрифт і форма": ("Масштаб", ""), "Скло й рух": ("Рух", "")}.get(c["title"], (c["title"], c["hint"]))
    next(s for s in out if s["id"] == "ui")["desc"] = "Меню й те, що відкривається першим."
    chan = next(s for s in out if s["id"] == "channel")
    chan["cards"].append(card("Дані для входу на цьому ПК", "Токен, канал і вхід у Telegram збережено для твого користувача Windows, зашифровано. Якщо поставиш програму в іншу папку, вводити їх знову не доведеться.", custom="account"))
    store = next(s for s in out if s["id"] == "storage")
    store["cards"].insert(1, card("🗑 Кошик", "Видалені пости, файли й реклама лежать тут 7 днів.", custom="trash"))
    return out


def schema():
    return _native(_schema()) if CTX["native"] else _schema()


def question_cards(settings=None):
    """Single schema for standalone native question editor and legacy panel."""
    import questions
    import questiondesign as QD
    S = settings if settings is not None else A.load()
    q_targets = dict(questions.TARGETS)
    if not S.get("test_channel") and S["q_target"] != "test":
        q_targets.pop("test", None)
    return [
             card("💭 Питання дня · розклад", "Приватне надсилання, основний канал, тестовий канал або обидва. Публікацію в канал потрібно окремо підтвердити.", custom="qarm", fields=[
                 f("q_enabled", "sw", "Автоматично надсилати за розкладом"),
                 f("q_target", "seg", "Куди надсилати", options=opts(q_targets)),
                 f("q_times", "times", "Час надсилання (до 8 на день)", "Після сну ПК старі питання пачкою не надсилаються."),
                 f("q_silent", "sw", "Надсилати без звукового сповіщення"),
             ]),
             card("Джерело та генерація питань", "Вибери спосіб добору й жанри. Список можна доповнювати своїми питаннями.", fields=[
                 f("q_source", "seg", "Джерело", options=opts({"cycle":"Бібліотека без повторів","random":"Випадкове","custom":"Лише власні","mixed":"Бібліотека + власні"})),
                 f("q_genres", "multi", "Жанри", show="q_source~cycle,random,mixed", options=opts({g:f"{name} ({questions.GENRE_COUNTS[g]})" for g,name in questions.GENRES.items()})),
                 f("q_custom", "area", "Власні питання", "Кожне з нового рядка, до 300 запитань.", rows=5, show="q_source~custom,mixed"),
             ]),
             card("Формат і розмір", "Фото має вибраний розмір; GIF до 720 пікселів за довшою стороною; стікер — 512×512 із прозорими кутами.", fields=[
                 f("q_format", "seg", "Формат повідомлення", options=opts(QD.FORMATS)),
                 f("q_size", "sel", "Співвідношення сторін", show="q_format~photo,gif", options=opts({"square720":"720 × 720","square1080":"1080 × 1080","portrait":"1080 × 1350","story":"1080 × 1920","landscape":"1280 × 720","wide":"1920 × 1080","custom":"Власний розмір"})),
                 f("q_width","num","Ширина",min=320,max=2048,step=16,unit="px",show="q_format~photo,gif&q_size=custom"),
                 f("q_height","num","Висота",min=320,max=2048,step=16,unit="px",show="q_format~photo,gif&q_size=custom"),
                 f("q_gif_seconds","num","Тривалість GIF",min=2,max=5,step=1,unit="с",show="q_format=gif"),
                 f("q_gif_fps","num","Кадрів за секунду",min=4,max=8,step=1,unit="fps",show="q_format=gif"),
                 f("q_animation","seg","Анімація GIF",show="q_format=gif",options=opts(QD.ANIMATIONS)),
                 f("q_fallback","sw","Якщо медіа не вдалося створити або Telegram явно відхилив — надіслати текст",show="q_format~photo,gif,sticker"),
             ]),
             card("Оформлення картки", "Обери стиль, палітру, власне тло та деталі. Зміни видно в попередньому перегляді.", custom="qbg", fields=[
                 f("q_style","seg","Стиль",show="q_format~photo,gif,sticker",options=opts(QD.STYLES)),
                 f("q_palette","seg","Палітра",show="q_format~photo,gif,sticker",options=opts(QD.PALETTES)),
                 f("q_bg_color","text","Колір тла (#RRGGBB)",show="q_format~photo,gif,sticker&q_palette=custom"),
                 f("q_text_color","text","Колір тексту (#RRGGBB)",show="q_format~photo,gif,sticker&q_palette=custom"),
                 f("q_accent","text","Акцент (#RRGGBB)",show="q_format~photo,gif,sticker&q_palette=custom"),
                 f("q_use_bg","sw","Власне зображення як тло",show="q_format~photo,gif,sticker"),
                 f("q_bg_dim","range","Затемнення / тонування тла",min=0,max=90,step=5,unit="%",show="q_format~photo,gif,sticker&q_use_bg"),
                 f("q_border","sw","Рамка",show="q_format~photo,gif,sticker"),
                 f("q_decor","range","Інтенсивність декоративних елементів",min=0,max=100,step=5,unit="%",show="q_format~photo,gif,sticker"),
             ]),
             card("Текст, заголовок і підпис", "Розмір шрифту підлаштовується під довжину питання; власний текст можна редагувати перед відправленням.", fields=[
                 f("q_layout","seg","Компонування",show="q_format~photo,gif,sticker",options=opts(QD.LAYOUTS)),
                 f("q_align","seg","Вирівнювання",show="q_format~photo,gif,sticker",options=opts({"left":"Ліворуч","center":"По центру"})),
                 f("q_weight","seg","Шрифт",show="q_format~photo,gif,sticker",options=opts({"bold":"Жирний","normal":"Звичайний"})),
                 f("q_font_scale","range","Розмір тексту",min=70,max=140,step=5,unit="%",show="q_format~photo,gif,sticker"),
                 f("q_margin","range","Відступи",min=6,max=16,step=1,unit="%",show="q_format~photo,gif,sticker"),
                 f("q_header","sw","Показувати заголовок",show="q_format~photo,gif,sticker"),
                 f("q_title","text","Заголовок",show="q_format~photo,gif,sticker&q_header"),
                 f("q_genre","sw","Додати назву жанру",show="q_format~photo,gif,sticker"),
                 f("q_footer","sw","Показувати підпис на картці",show="q_format~photo,gif,sticker"),
                 f("q_brand","text","Текст підпису", "Порожньо — підпис каналу.",show="q_format~photo,gif,sticker&q_footer"),
                 f("q_caption","area","Підпис під фото / GIF", "Необов’язково: {question}, {genre}, {brand}. Стікер не підтримує підпис.",show="q_format~photo,gif",rows=2),
             ]),
             card("Попередній перегляд", "Примірка нічого не надсилає й не витрачає чергове питання. Надсилається тільки той варіант, який ти переглянув і підтвердив.",custom="qnow"),
    ]


def question_keys():
    return {field["key"] for c in question_cards() for field in c["fields"]}



def _schema():
    import captions
    import future_style
    import theme
    import videosound
    import videotools as vt
    import weekly

    S = A.load()
    days = {0: "Ніколи", 7: "Через тиждень", 14: "Через 2 тижні", 30: "Через місяць", 90: "Через 3 місяці"}
    keep = {0: "Завжди", 30: "30 днів", 60: "60 днів", 90: "90 днів", 180: "Пів року", 365: "Рік"}
    comp = {0: "Ні", 30: "Старші за 30 днів", 90: "Старші за 90 днів", 180: "Старші за пів року"}
    vid = {0: "Ні, тримати", 30: "Через 30 днів", 90: "Через 90 днів", 180: "Через пів року"}
    for m, k in ((days, "channel_delete_days"), (keep, "archive_keep_days"), (comp, "archive_compress_days"), (vid, "archive_video_days")):
        if S[k] not in m:
            m[S[k]] = f"{S[k]} днів"
    pages = [[k, A.PAGES[k]] for k in A.PAGE_KEYS if k != "settings"]
    return [
        {"id": "home", "icon": "◎", "title": "Огляд", "desc": "Що налаштовано, а що ні — і швидкі перемикачі.",
         "cards": [card("Стан", custom="health"),
                   card("Швидко", fields=[
                       f("paused", "sw", "⏸ Пауза автопублікації", "Пости з черги не виходять. Відкладені в Telegram вийдуть самі."),
                       f("mode", "seg", "Тема", options=opts(theme.MODE_LABELS)),
                       f("ui_scale", "scale", "Масштаб інтерфейсу", min=60, max=200, step=5, unit="%"),
                       f("notify", "sw", "🔔 Сповіщення від бота"),
                   ])]},
        {"id": "channel", "icon": "📡", "title": "Канал і бот", "desc": "Куди публікувати і хто публікує.",
         "cards": [
             card("Бот і канал", "Токен від @BotFather і канал, де бот — адміністратор. Перезапуск не потрібен.", custom="bot"),
             card("🧪 Тестовий канал", "Окремий канал, щоб глянути пост перед справжньою публікацією. Тоді в «Новий пост», "
                  "«Пакетно», «Реклама» й «Черга» з'явиться вибір, куди.", custom="testch"),
             card("☁ Telegram-акаунт", "Для відкладених постів, переглядів, файлів понад 50 МБ і «запасного» надсилання.", custom="tgacc",
                  fields=[f("account_fallback", "sw", "🛟 Якщо бот не може надіслати — надіслати через акаунт",
                            "Кнопки під піснями в такому разі не з'являться — їх уміє лише бот.")]),
         ]},
        {"id": "sign", "icon": "✍", "title": "Підписи", "desc": "Текст під піснями й під відео.",
         "cards": [
             card("Підпис під піснями", "Бот додає його під кожною піснею; натискання відкриває посилання.", custom="sigpreview", fields=[
                 f("sig_text", "text", "Текст підпису", "Порожньо — пісні підуть без підпису.", max=200),
                 f("sig_url", "text", "Посилання з підпису", "https://t.me/… — куди веде натискання. Порожньо — без посилання.", ph="https://t.me/мій_канал"),
                 f("sig_bold", "sw", "Жирний", half=True), f("sig_italic", "sw", "Курсив", half=True),
                 f("spotify_sig_on", "sw", "🎧 Посилання на Spotify у підписі"),
                 f("spotify_sig_url", "text", "Плейлист Spotify", "Spotify → плейлист → «…» → «Поділитися» → «Копіювати посилання».",
                   show="spotify_sig_on", ph="https://open.spotify.com/playlist/…"),
                 f("spotify_sig_emoji", "sel", "Смайлик", show="spotify_sig_on", options=[[e, e or "без смайлика"] for e in A.SPOTIFY_EMOJI], half=True),
                 f("spotify_sig_text", "text", "Текст", show="spotify_sig_on", max=40, half=True),
                 f("tiktok_sig_on", "sw", "🎵 Посилання на TikTok у підписі"),
                 f("tiktok_sig_url", "text", "Профіль TikTok", "TikTok → профіль → «Поділитися профілем» → «Копіювати посилання».",
                   show="tiktok_sig_on", ph="https://www.tiktok.com/@…"),
                 f("tiktok_sig_emoji", "sel", "Смайлик", show="tiktok_sig_on", options=[[e, e or "без смайлика"] for e in A.TIKTOK_EMOJI], half=True),
                 f("tiktok_sig_text", "text", "Текст", show="tiktok_sig_on", max=40, half=True),
                 f("sig_buttons", "sw", "🔘 Spotify і TikTok — кнопками під піснею", "Для файлів понад 50 МБ (через акаунт) кнопок не буває."),
                 f("share_button", "sw", "📢 Кнопка «Поділитися» під піснею", "Працює, якщо посилання з підпису — t.me на канал.", show="sig_buttons"),
             ]),
             card("Підпис під відео", "Для окремого поста свій підпис задається в «Черзі». Змінні на кшталт {виконавець}, "
                  "{назва}, {привітання}, {свято}, {хештеги} підставляються самі.", custom="capvars", fields=[
                 f("default_caption", "area", "Текст під кожним відео", rows=3, ph="{привітання} {виконавець} — {назва} 🎧"),
                 f("day_captions", "days7", "Свій підпис для дня тижня", "Якщо в поста немає свого — береться підпис його дня, а якщо й тут порожньо — загальний."),
                 f("genre_captions", "genres", "Свій підпис під жанр пісні", "Жанр — з тегів пісні. Важливіший за підпис дня.",
                   options=[[k, v[0]] for k, v in captions.GENRE_GROUPS.items()]),
                 f("caption_templates", "templates", "Шаблони підписів", "Вставляються одним вибором у картці поста. Між шаблонами — рядок ---."),
             ]),
             card("🆎 Підпис А чи Б", "Пости по черзі отримують загальний підпис (А) і цей (Б). За переглядами видно, який кращий.",
                  adv=True, custom="ab", fields=[f("caption_b", "area", "Варіант Б", rows=2)]),
         ]},
        {"id": "plan", "icon": "🗓", "title": "Розклад", "desc": "Коли й скільки виходить постів.",
         "cards": [
             card("Час публікації", "Підставляється в «Пакетно», «⚡ Усе на тиждень», пропозиції бота й «Розставити час».", fields=[
                 f("default_times", "times", "Щодня"),
                 f("weekend_times", "times", "У вихідні", "Субота й неділя. Порожньо — як у будні."),
                 f("batch_per", "seg", "Пісень у пості", "«1 + 8D» — пісня з music і її 8D-версія.", options=opts(A.BATCH_PER)),
                 f("stretch", "sw", "Постів менше, ніж годин у розкладі, — розподіляти рівно по днях"),
             ]),
             card("Тиждень сам", fields=[
                 f("sunday_plan", "sw", "Щонеділі ввечері нагадати в боті «/plan», якщо на тиждень заплановано мало"),
                 f("pin_weekly", "sw", "Щонеділі після 20:00 закріплювати найкращий пост тижня", "Потрібен Telegram-акаунт і бот із правом закріплювати."),
                 f("holidays_on", "sw", "🎉 Нагадувати про свята й пропонувати готовий пост"),
                 f("holiday_days", "range", "За скільки днів", show="holidays_on", min=2, max=30, unit=" дн."),
                 f("vacation_days", "range", "«Відпустка» за замовчуванням", min=3, max=30, unit=" дн."),
             ]),
             card("📚 Рубрики за днями", "Певного дня — пісні з окремої підпапки music (напр. «Ретро-п'ятниця»).", fields=[
                 f("rubrics", "rubrics", "Рубрики")]),
             card("Правила", "Щоб пости не стояли надто тісно й не повторювались.", fields=[
                 f("min_gap", "num", "Попереджати, якщо пости ближче ніж", min=0, max=720, step=5, unit="хв"),
                 f("repeat_days", "num", "Пісня вже була за стільки днів — попередити", "0 — не перевіряти.", min=0, max=365, unit="дн."),
                 f("artist_gap_days", "num", "Той самий виконавець — не частіше, ніж раз на", "0 — не перевіряти.", min=0, max=30, unit="дн."),
                 f("daily_limit", "num", "Ліміт постів на добу", "0 — без обмежень. Відкладені в Telegram не рахуються.", min=0, max=500, unit="пост."),
                 f("drop_auto_time", "sw", "Пост із файлів, перетягнутих у «Черзі», — одразу в найближчий вільний час"),
             ]),
             card("🗂 Профілі", "Збережи розклад, ліміти й сповіщення під назвою — і перемикайся одним кліком: «Звичайний тиждень», «Відпустка»…",
                  custom="profiles", adv=True),
         ]},
        {"id": "publish", "icon": "🚀", "title": "Публікація", "desc": "Як саме виходять пости й що з ними потім.",
         "cards": [
             card("Надійність", fields=[
                 f("hour_check", "sw", "🔎 За годину до виходу — повна перевірка поста", "Файли, бот, канал; наперед виправляє пісні, додає звук і логотип."),
                 f("retry_minutes", "num", "Повтор після помилки через", min=1, max=1440, unit="хв"),
                 f("pause_between", "num", "Пауза між постами, коли наздоганяє кілька", min=0, max=3600, step=5, unit="с"),
                 f("keep_awake", "sw", "Не давати комп'ютеру засинати, поки працює програма", "Екран може згаснути, але публікація працюватиме."),
             ]),
             card("Після публікації", fields=[
                 f("channel_delete_days", "sel", "🧽 Прибирати пости з каналу", "Закріплений найкращий і позначені в Історії «Не прибирати» лишаються.",
                   options=opts(days)),
                 f("spotify_enabled", "sw", "🎧 Копіювати пісні, що вийшли, у папку spotify", "Назви «Виконавець - Назва.mp3» — зручно для свого плейлиста."),
                 f("spotify_8d", "sw", "Разом із 8D-версіями", show="spotify_enabled"),
             ], custom="spotify"),
         ]},
        {"id": "songs", "icon": "🎵", "title": "Пісні", "desc": "Що програма робить із піснями при додаванні.",
         "cards": [
             card("Теги", "Назва пісні не змінюється.", fields=[
                 f("tag_auto", "sw", "Обробляти пісні автоматично"),
                 f("tag_artist_on", "sw", "Міняти виконавця (рядок під назвою в Telegram)", show="tag_auto"),
                 f("tag_artist", "text", "Виконавець", show="tag_auto&tag_artist_on", max=100),
                 f("tag_clear_comment", "sw", "Прибирати коментарі з тегів", "Там часто посилання на сайти, звідки скачано.", show="tag_auto"),
             ]),
             card("Обкладинка пісні", "Картинка біля пісні в Telegram.", custom="cover", fields=[
                 f("tag_cover_mode", "seg", "Що робити з обкладинкою", show="tag_auto",
                   options=[["replace", "Ставити мою"], ["remove", "Прибирати"], ["keep", "Не чіпати"]]),
             ]),
             card("🎨 Оформлення обкладинки", "Біля пісні в Telegram обкладинка кругла — і рамка кругла; у підсумку тижня — "
                  "та сама рамка, але квадратна. Натисни на варіант, щоб обрати. «Сезонне» саме міняє колір: зима, весна, літо, осінь, а на свята — святкове кільце з вогниками.",
                  custom="covergal"),
             card("Звук", fields=[
                 f("audio_loudnorm", "sw", "Вирівнювати гучність (як у стрімінгах)", "Пісня перекодовується в 320 кбіт/с, один раз."),
                 f("audio_trim", "sw", "Обрізати тишу на початку й у кінці"),
             ], custom="songtools"),
         ]},
        {"id": "video", "icon": "🎬", "title": "Відео", "desc": "Звук, розмір і логотип на відео.",
         "cards": [
             card("🔊 Звук для німих відео", "Фрагмент пісні з цього ж поста — з плавною появою й затуханням.", fields=[
                 f("video_sound", "sw", "Додавати звук, якщо відео німе"),
                 f("video_sound_from", "seg", "Звідки фрагмент", show="video_sound", options=opts(videosound.STARTS)),
             ]),
             card("Великі відео", "Бот не приймає файли понад ~50 МБ.", custom="ffmpeg", fields=[
                 f("auto_compress", "sw", "Стискати відео понад 49 МБ перед відправкою"),
                 f("compress_crf", "seg", "Якість (менше — краще й більше)", show="auto_compress",
                   options=[[x, str(x)] for x in sorted({23, 26, 28, 30, 32, S["compress_crf"]})]),
                 f("gpu_encode", "sw", "Стискати відеокартою, якщо вміє", "У рази швидше. Не вийде — програма стисне процесором."),
             ]),
             card("🏷 Логотип каналу", "Одна картинка — і в куті програми, і (за бажанням) на відео постів.", custom="logo", fields=[
                 f("logo_on", "sw", "Ставити логотип на відео постів", "Наперед, у фоні, за добу-дві до виходу."),
                 f("logo_pos", "sel", "Де", show="logo_on", options=opts(vt.POSITIONS), half=True),
                 f("logo_size", "range", "Розмір", show="logo_on", min=4, max=40, unit="%", half=True),
                 f("logo_opacity", "range", "Непрозорість", show="logo_on", min=10, max=100, step=5, unit="%"),
             ]),
             card("📥 Папка inbox", "Сюди можна кидати будь-які відео й пісні (mov, mkv, m4a, wav…).", fields=[
                 f("inbox_auto", "sw", "Розкладати inbox самостійно, без питання",
                   "Вимкнено — лише коли натиснеш «Розкласти inbox» у «Пакетно»."),
             ]),
         ]},
        {"id": "notify", "icon": "🔔", "title": "Сповіщення", "desc": "Що бот пише тобі в особисті.",
         "cards": [
             card("Основне", "Бот пише в особисті. Відкладені в Telegram пости виходять без сповіщень.", custom="notifytest", fields=[
                 f("notify", "sw", "Увімкнути сповіщення"),
                 f("notify_chat_id", "text", "Твій Chat ID", "Дізнатись: напиши @getidsbot. І натисни /start у своєму боті.", ph="123456789"),
                 f("notify_on_success", "sw", "Пост опубліковано ✅", half=True), f("notify_on_error", "sw", "Помилка ❌", half=True),
                 f("low_stock_hours", "num", "Запас постів менше ніж на", "0 — не писати.", min=0, max=720, unit="год"),
                 f("disk_warn_gb", "num", "Мало місця на диску", "0 — не писати.", min=0, max=1000, unit="ГБ"),
                 f("win_notify", "sw", "Також сповіщення Windows (коли відкрите вікно програми)"),
             ]),
             card("🌙 Тихі години", "Сповіщення без звуку, щоб не будити.", fields=[
                 f("quiet_enabled", "sw", "Тихі години"),
                 f("quiet_from", "time", "З", show="quiet_enabled", half=True), f("quiet_to", "time", "До", show="quiet_enabled", half=True),
                 f("night_digest", "sw", "Уночі не надсилати, а зібрати в одне повідомлення зранку", show="quiet_enabled"),
             ]),
             card("☀️ Ранковий дайджест", "План публікацій на день і запас постів.", custom="digest", fields=[
                 f("digest_enabled", "sw", "Надсилати дайджест"),
                 f("digest_time", "time", "О котрій", show="digest_enabled"),
             ]),
             card("✅ Підтвердження з телефону", "Перед постом бот питає «Публікувати?» з кнопками «Так», «+1 година», «Пропустити». "
                  "Не відповів — вийде як заплановано.", fields=[
                 f("confirm_on", "sw", "Питати перед кожним постом"),
                 f("confirm_minutes", "num", "За скільки хвилин", show="confirm_on", min=5, max=240, step=5, unit="хв"),
             ]),
         ]},
        {"id": "bot", "icon": "💬", "title": "Чат з ботом", "desc": "Керування з телефону через свого бота.",
         "cards": [
             card("Чат", custom="chat", fields=[
                 f("chat_enabled", "sw", "Бот відповідає на повідомлення"),
                 f("chat_allow_send", "sw", "Дозволити «Опублікувати зараз» із чату", "Бот завжди питає підтвердження."),
             ]),
             card("Доступ", "Бот слухається лише власників. Код прив'язки одноразовий.", custom="pair", fields=[
                 f("chat_admins", "text", "ID власників (через кому)", "Додаються самі після «/start КОД»."),
                 f("chat_viewers", "text", "Лише перегляд: ID через кому", "Бачать стан, чергу, статистику, але нічого не змінюють. Свій ID — командою /id."),
             ]),
         ]},
        {"id": "content", "icon": "💭", "title": "Для каналу", "desc": "Що програма сама публікує, крім пісень.",
         "cards": [
             *question_cards(S),
             card("📊 Підсумок тижня", "Топ-5 пісень тижня картинкою, а під нею — пости, перегляди й підписники.", custom="weekly", fields=[
                 f("week_sum_on", "sw", "Надсилати підсумок тижня"),
                 f("week_sum_detail", "sw", "Показувати цифри (перегляди, підписники)", show="week_sum_on"),
                 f("week_sum_day", "sel", "День", show="week_sum_on", options=[[i, d] for i, d in enumerate(WD)], half=True),
                 f("week_sum_time", "time", "О котрій", show="week_sum_on", half=True),
                 f("week_sum_target", "seg", "Куди", show="week_sum_on", options=opts(weekly.TARGETS)),
             ]),
         ]},
        {"id": "look", "icon": "🎨", "title": "Вигляд", "desc": "Стиль, колір, фон і шрифт.",
         "cards": [
             card("Стиль", fields=[
                 f("ui_style", "seg", "Стиль програми", options=opts(future_style.STYLES)),
                 f("tg_own_accent", "sw", "Свій колір акценту замість кольору стилю", show="ui_style~telegram,space"),
             ]),
             card("Стиль програми", "Міняє все одразу: кольори, шрифти, картки, меню, фон, планету на «Очікуванні» й значок.", custom="looks"),
             card("Тема і колір", custom="palette", fields=[
                 f("mode", "seg", "Тема", options=opts(theme.MODE_LABELS)),
                 f("mode_follow", "sw", "Як у Windows (світла чи темна — разом із системою)"),
                 f("auto_mode", "sw", "🌗 Темна ввечері й уночі сама"),
                 f("dark_from", "time", "Темна з", show="auto_mode", half=True), f("dark_to", "time", "Світла з", show="auto_mode", half=True),
                 f("accent_from_cover", "sw", "Колір із обкладинки наступного поста", "Лише на показ: палітра не змінюється."),
             ]),
             card("Фон", custom="backgrounds", fields=[
                 f("bg_strength", "range", "Інтенсивність фону", show="bg_style~" + ",".join(sorted(theme.STRENGTH)), min=0, max=100, unit="%"),
                 f("bg_dim", "range", "Приглушити фото", show="bg_style=photo", min=0, max=90, unit="%", half=True),
                 f("bg_blur", "range", "Розмити фото", show="bg_style=photo", min=0, max=40, unit=" px", half=True),
                 f("neon_c1", "color", "Неон: колір на початку", show="bg_style=neon", half=True),
                 f("neon_c2", "color", "і в кінці", show="bg_style=neon", half=True),
                 f("neon_shape", "seg", "Форма", show="bg_style=neon", options=opts(theme.NEON_SHAPES)),
                 f("neon_effect", "seg", "Ефект", show="bg_style=neon", options=opts(theme.NEON_EFFECTS)),
                 f("neon_width", "range", "Товщина", show="bg_style=neon", min=1, max=12, unit=" px", half=True),
                 f("neon_speed", "range", "Швидкість", show="bg_style=neon", min=1, max=5, half=True),
             ]),
             card("Шрифт і форма", fields=[
                 f("font", "sel", "Шрифт", options=opts(list(theme.FONTS)), half=True),
                 f("head_font", "sel", "Шрифт заголовків", options=[["", "Той самий"]] + opts(list(theme.FONTS)), half=True),
                 f("density", "seg", "Щільність", options=opts(A.DENSITIES)),
                 f("radius", "range", "Заокруглення кутів", min=0, max=28, unit=" px"),
                 f("ui_scale", "scale", "Масштаб інтерфейсу", min=60, max=200, step=5, unit="%"),
             ]),
             card("Скло й рух", "Режими змінюють лише графіку, не музику, публікації чи ботів.", fields=[
                 f("performance_profile", "seg", "Профіль продуктивності", "Економний — менше кадрів та декоративних ефектів; збалансований — плавність і менше навантаження; висока якість — повні ефекти.", options=[["eco", "Економний"], ["balanced", "Збалансований"], ["high", "Висока якість"]]),
                 f("lite_mode", "sw", "⚡ Легкий режим для слабкого ПК", "Без скла, прозорості й анімацій."),
                 f("auto_lite", "sw", "Вмикати легкий режим самому, якщо панель малюється повільно"),
                 f("ui_motion", "sw", "Анімації інтерфейсу", show="!lite_mode"),
                 f("bg_motion", "sw", "Рух фону", show="!lite_mode"),
                 f("glass", "sw", "Скло: розмивати фон під панелями", show="!lite_mode"),
                 f("glass_blur", "range", "Сила розмиття", show="!lite_mode&glass", min=0, max=40, unit=" px"),
                 f("sheet_transp", "range", "Прозорість головної панелі", show="!lite_mode", min=0, max=70, unit="%", half=True),
                 f("side_transp", "range", "Прозорість бічної панелі", show="!lite_mode", min=0, max=70, unit="%", half=True),
             ]),
         ]},
        {"id": "ui", "icon": "🧭", "title": "Зручність", "desc": "Меню, клавіші, підказки.",
         "cards": [
             card("Меню", fields=[
                 f("start_page", "sel", "Що відкривається першим", options=pages),
                 f("ui_memory", "sw", "Пам'ятати, де я зупинився", "Після перезапуску — остання сторінка, а не стартова."),
                 f("hidden_pages", "multi", "Приховати з меню", options=pages),
                 f("menu_groups", "sw", "Заголовки груп у меню («Створити», «Розклад», «Інше»)", show="ui_style~telegram,future,classic"),
                 f("menu_order", "order", "Порядок пунктів меню", options=[[k, A.PAGES[k]] for k in A.PAGE_KEYS]),
             ]),
             card("🗂 Вигляд сторінок", "Новий — вікно в стилі «Провідника». Старий — як було раніше, з усіма старими інструментами.",
                  fields=[f(k, "seg", lbl, options=[["studio", "Новий"], ["classic", "Старий"]], half=True)
                          for k, lbl in (("view_batch", "Пакетно"), ("view_queue", "Черга"), ("view_ads", "Реклама"),
                                         ("view_history", "Історія"), ("view_settings", "Налаштування"), ("view_standby", "Очікування"))]),
             card("Дрібниці", fields=[
                 f("hotkeys", "sw", "Клавіші сторінок і Ctrl+K — рядок команд", "Літера — сторінка (працює й з українською розкладкою)."),
                 f("btn_emoji", "seg", "Значки в кнопках", options=[["main", "Лише в головних"], ["all", "У всіх"]]),
                 f("tours_on", "sw", "Підказки на сторінках"),
                 f("celebrate_on", "sw", "Святкування після великої пачки постів"),
                 f("standby_viz", "sw", "«Еквалайзер» на екрані очікування"),
             ], custom="tours"),
         ]},
        {"id": "storage", "icon": "🗄", "title": "Архів і місце", "desc": "Що зберігати й скільки місця займає.",
         "cards": [
             card("Архів опублікованих", fields=[
                 f("archive_keep_days", "sel", "Скільки зберігати пости в архіві", "Старші видаляються з папки done. Пісні в папці spotify лишаються.", options=opts(keep)),
                 f("archive_compress_days", "sel", "🗜 Стискати відео в архіві", "Сильніше стискання — архів у 2–4 рази менший. У фоні, коли ПК вільний.", options=opts(comp)),
                 f("archive_video_days", "sel", "🗑 Видаляти відео з архіву", "Пісні, підпис і статистика лишаються, але «Повторити» вже не вийде.", options=opts(vid)),
                 f("log_keep_days", "num", "Журнал: зберігати старі копії", min=1, max=365, unit="дн."),
                 f("polite_busy", "sw", "Важке — лише коли ПК вільний (не під час гри чи на весь екран)", "Публікацій це не стосується."),
             ]),
             card("💽 Місце на диску", custom="disk"),
             card("☁ Копія в хмару", "Щодня — налаштування, реклама й оформлення (без токена) в папку OneDrive / Google Диск / Dropbox.",
                  custom="cloud", fields=[f("cloud_on", "sw", "Щодня класти копію в хмару"),
                                          f("cloud_dir", "text", "Папка хмари", "Копії — у підпапці MusicLF, останні 7.", show="cloud_on")]),
         ]},
        {"id": "system", "icon": "🖥", "title": "Система", "desc": "Запуск, безпека, перевірка, оновлення й копії.",
         "cards": [
             card("Запуск", custom="autostart", fields=[f("open_browser", "sw", "Показувати вікно після запуску (інакше — лише значок у треї)")]),
             card("🔒 PIN на панель", "Якщо комп'ютером користуються інші. Публікація працює як завжди.", custom="pin"),
             card("📱 Панель з телефону", "Телефон і ПК в одній мережі Wi-Fi.", custom="phone",
                  fields=[f("lan_access", "sw", "Дозволити відкривати панель з телефону", show="@pin")]),
             card("🩺 Перевірка", "Файли, бот і канал, ffmpeg, шрифти, черга, годинник, копії, місце.", custom="selfcheck"),
             card("⬆️ Оновлення програми", "Архів із файлами, які треба замінити (MusicLF.zip). Старі версії зберігаються — можна відкотити.", custom="update"),
             card("💾 Копії налаштувань", custom="backup"),
             card("🚚 Переїзд на інший ПК", custom="move", adv=True),
         ]},
    ]


# ---------------------------------------------------------------------
#  Дані для «живих» карток
# ---------------------------------------------------------------------
def _reg(path):
    import audioserve

    return f"/f/{audioserve.register(path)}/{Path(path).suffix.lstrip('.').lower() or 'bin'}?v={int(Path(path).stat().st_mtime)}"


def extra():
    import autostart
    import botconfig
    import housekeeping
    import media
    import theme
    import videotools as vt

    S = A.load()
    cred = botconfig.load()
    ch, _ = botconfig.normalize_channel(cred["channel"])
    out = {"bot": {"has_token": botconfig.valid_token(cred["token"]), "mask": botconfig.mask(cred["token"]) if botconfig.valid_token(cred["token"]) else "",
                   "channel": str(ch) if ch is not None else "", "ok": botconfig.is_configured(),
                   "problem": "" if botconfig.is_configured() else botconfig.problem(), "suggest": botconfig.suggest_link(cred["channel"]) or ""},
           "test": str(botconfig.test_channel() or "")}
    try:
        import tg_schedule

        ok, msg = tg_schedule.status()
    except Exception as e:
        ok, msg = False, str(e)
    out["tg"] = {"ok": ok, "msg": msg}
    try:
        out["sig"] = botconfig.build_signature(S)
        out["sig_btns"] = [t for t, _ in botconfig.link_buttons(S)] if S.get("sig_buttons") else []
    except Exception:
        out["sig"], out["sig_btns"] = "", []
    import tagger

    cp = tagger.cover_path()
    out["cover"] = _reg(cp) if cp else ""
    lf = vt.logo_file()
    out["logo"] = _reg(lf) if lf else ""
    out["photo"] = bool(theme.has_photo())
    if CTX["native"]:
        import looks
        import palette

        dark = palette.shown_mode(S, datetime.now()) == "dark"
        out["looks"], out["look"] = looks.brief(dark), looks.key(S)
        out["style_accent"] = looks.tokens(looks.key(S), dark)["accent"]
    out["presets"] = [[n, c["light"], c["dark"]] for n, c in theme.PRESETS.items()]
    out["preset"] = S["preset"] if S["preset"] in theme.PRESETS else theme.CUSTOM
    out["accent"] = theme.effective_accent(S)
    out["bgs"] = [[k, v[0], v[1]] for k, v in theme.BACKGROUNDS.items()]
    out["neon_presets"] = [[n, a, b] for n, (a, b) in theme.NEON_PRESETS.items()]
    out["ffmpeg"] = bool(media.ffmpeg_path())
    out["auto"] = {"supported": autostart.supported(), "on": autostart.supported() and autostart.is_enabled() and (not CTX["native"] or autostart.is_mine()),
                   "stray": [p.name for p in autostart.stray_files()] if autostart.supported() else []}
    out["pin"] = bool(S.get("pin_hash"))
    out["today"] = A.today_count()
    st_ = A.load_state()
    out["profiles"] = {"names": sorted((st_.get("profiles") or {}).keys()), "active": st_.get("profile_active") or ""}
    try:
        import library

        out["rubric_folders"] = library.rubric_folders()
    except Exception:
        out["rubric_folders"] = []
    try:
        out["daily"] = [[d, str(p)] for d, p in housekeeping.auto_backups()]
    except Exception:
        out["daily"] = []
    try:
        out["cloud"] = {"found": [[n, str(p)] for n, p in housekeeping.cloud_dirs()], "last": st_.get("cloud_last") or ""}
    except Exception:
        out["cloud"] = {"found": [], "last": ""}
    try:
        import updater

        b = updater.backups()
        out["upd_last"] = {"slot": b[0]["slot"], "n": len(b[0]["files"])} if b else None
    except Exception:
        out["upd_last"] = None
    try:
        import chatbot

        out["chat"] = {"state": chatbot.STATUS["state"], "detail": chatbot.STATUS["detail"], "user": chatbot.STATUS["username"],
                       "code": chatbot.pair_code(), "ids": sorted(map(str, chatbot.admin_ids(S))),
                       "cmds": [[c, d] for c, d in chatbot.COMMAND_MENU]}
    except Exception:
        out["chat"] = {"state": "off", "detail": "", "user": "", "code": "", "ids": [], "cmds": []}
    out["lan"] = {"open": False, "url": "", "qr": ""} if CTX["native"] else _lan(S)
    try:
        import spotify

        d = spotify.folder(create=False)
        out["spotify"] = {"dir": str(d), "n": len(list(d.glob("*.mp3"))) if d.exists() else 0}
    except Exception:
        out["spotify"] = {"dir": "", "n": 0}
    try:
        import captions

        out["capvars"] = [[a, b] for a, b in captions.HELP]
    except Exception:
        out["capvars"] = []
    try:
        import insights
        import stats

        out["ab"] = insights.ab_verdict(insights.ab_result(stats.published_posts())) if S.get("caption_b", "").strip() else ""
    except Exception:
        out["ab"] = ""
    out["health"] = _health(S, out)
    out["trash"] = _trash() if CTX["native"] else []
    if CTX["native"]:
        import account

        out["account"] = account.saved()
    out["tours_seen"] = bool(S.get("tours_seen"))
    return out


def _remember():
    try:
        import account

        account.remember()
    except Exception:
        log.exception("Дані для входу не запам'яталися")


def _trash():
    try:
        import trash

        return [{"slot": it["slot"].name, "kind": it.get("kind") or "post", "t": it.get("label") or it.get("from") or it["slot"].name,
                 "left": it["days_left"], "ago": f"{datetime.fromtimestamp(float(it.get('time') or 0)):%d.%m %H:%M}"} for it in trash.items()]
    except Exception:
        return []


def _lan(S):
    try:
        import lan
        import qrmini

        is_open = lan.is_open(CTX["address"])
        u = lan.url(CTX["port"]) if is_open else ""
        return {"open": is_open, "url": u or "", "qr": qrmini.svg(u, px=4) if u else ""}
    except Exception:
        return {"open": False, "url": "", "qr": ""}


def _health(S, x):
    """«Огляд»: що налаштовано. [(рівень ok/warn/bad, назва, пояснення, розділ)]"""
    rows = []
    b = x["bot"]
    rows.append(("ok" if b["ok"] else "bad", "Бот і канал", b["channel"] if b["ok"] else (b["problem"] or "не налаштовано"), "channel"))
    rows.append(("ok" if x["tg"]["ok"] else "warn", "Telegram-акаунт", "підключено" if x["tg"]["ok"] else "не підключено — без відкладених постів і переглядів", "channel"))
    rows.append(("ok" if x["ffmpeg"] else "warn", "ffmpeg", "є" if x["ffmpeg"] else "не знайдено: звук для відео, 8D і стиснення не працюватимуть", "video"))
    rows.append(("ok" if S["notify"] and S["notify_chat_id"] else "warn", "Сповіщення",
                 "увімкнено" if S["notify"] and S["notify_chat_id"] else ("вимкнено" if not S["notify"] else "немає Chat ID"), "notify"))
    if x["auto"]["supported"]:
        rows.append(("ok" if x["auto"]["on"] and not x["auto"]["stray"] else "warn", "Автозапуск",
                     "з Windows" if x["auto"]["on"] else "вимкнено — після перезавантаження ПК пости не вийдуть, поки не відкриєш програму", "system"))
    rows.append(("ok" if not S["paused"] else "bad", "Публікація", "працює" if not S["paused"] else "на паузі", "home"))
    rows.append(("ok" if S["sig_text"].strip() else "warn", "Підпис під піснями", S["sig_text"].strip() or "порожній", "sign"))
    rows.append(("ok" if x["pin"] else "warn", "PIN", "поставлено" if x["pin"] else "немає — програма відкривається без пароля", "system"))
    return rows


# ---------------------------------------------------------------------
#  Дії
# ---------------------------------------------------------------------
_COVERS = {"key": None, "items": []}


def _allowed():
    keys = set()
    for sec in schema():
        for c in sec["cards"]:
            for fl in c["fields"]:
                keys.add(fl["key"])
    return keys | question_keys() | {"look", "preset", "accent", "bg_style", "tours_seen", "cover_style", "tg_own_accent", "own_accent"}


def _bg(label, fn):
    with _LOCK:
        if JOB["job"]:
            return "Уже щось роблю — зачекай."
        JOB["job"] = {"label": label, "t0": time.time()}
        JOB["msg"] = None

    def run():
        try:
            kind, text = fn()
        except Exception as e:
            log.exception("Налаштування: %s", label)
            kind, text = "error", f"{label}: не вдалося — {e}"
        with _LOCK:
            JOB["job"] = None
            JOB["msg"] = {"kind": kind, "text": text, "t": time.time()}

    threading.Thread(target=run, name="mlf-ss-job", daemon=True).start()
    return ""


def _values():
    S = A.load()
    S.pop("pin_hash", None)
    return S


@frame.whole
def state(with_schema=True):
    out = {"ok": True, "values": _values(), "defaults": {k: v for k, v in A.DEFAULTS.items() if k != "pin_hash"},
           "extra": extra(), "job": JOB["job"], "msg": JOB["msg"]}
    if with_schema:
        out["schema"] = schema()
    return out


def _sync(new):
    try:
        import theme

        theme.sync_streamlit_theme(new)
    except Exception:
        pass


def _results(rows):
    return [[lvl, name, str(detail)] for lvl, name, detail in rows]


def action(name, data):  # noqa: C901 — одна точка входу для всіх кнопок
    import botconfig

    if name == "bot_save":
        cur = botconfig.load()
        token = str(data.get("token") or "").strip() or cur["token"]
        channel, err = botconfig.normalize_channel(str(data.get("channel") or "").strip() or cur["channel"])
        if not botconfig.valid_token(token):
            return {"ok": False, "msg": "Токен має вигляд 123456789:AAH... (його видає @BotFather)."}
        if err:
            return {"ok": False, "msg": f"Канал: {err}."}
        try:
            import asyncio

            results, token_ok = asyncio.run(botconfig.check_online(token, channel))
        except Exception as e:
            results, token_ok = [("warn", "Перевірка Telegram", f"не вдалася: {e}")], None
        if token_ok is False:
            return {"ok": False, "msg": "Токен не збережено: Telegram його не прийняв.", "results": _results(results)}
        botconfig.save(token, channel)
        _remember()
        if token_ok is None:
            results = [("warn", "Збережено, але не перевірено", "Telegram зараз не відповідає. Бот підхопить токен сам, щойно зв'язок з'явиться.")]
        else:
            results.append(("ok", "Збережено", "перезапуск не потрібен"))
        return {"ok": True, "note": "Бота й канал збережено.", "results": _results(results)}
    if name == "bot_check":
        cred = botconfig.load()
        target = data.get("which") == "test" and botconfig.test_channel() or botconfig.normalize_channel(cred["channel"])[0]
        try:
            import asyncio

            results, _ = asyncio.run(botconfig.check_online(cred["token"], target))
        except Exception as e:
            results = [("bad", "Перевірка Telegram", f"не вдалася: {e}")]
        return {"ok": True, "results": _results(results)}
    if name == "test_save":
        raw = str(data.get("channel") or "").strip()
        if not raw:
            A.put(test_channel="")
            return {"ok": True, "note": "Тестовий канал прибрано: усе йде в основний."}
        value, err = botconfig.normalize_channel(raw)
        if err:
            return {"ok": False, "msg": f"Тестовий канал не збережено: {err}"}
        if str(value) == str(botconfig.channel()):
            return {"ok": False, "msg": "Це твій основний канал. Для тестів потрібен окремий."}
        A.put(test_channel=str(value))
        return {"ok": True, "note": f"Тестовий канал: {value}."}
    if name == "use_link":
        A.put(sig_url=str(data.get("url") or ""))
        return {"ok": True}
    if name in ("cover", "logo", "bgphoto"):
        raw = base64.b64decode(str(data.get("data") or "").split(",", 1)[-1]) if data.get("data") else b""
        if name == "cover":
            import tagger

            if raw:
                tagger.save_cover(raw)
            else:
                tagger.remove_cover()
        elif name == "logo":
            import videotools as vt

            if raw:
                vt.save_logo(raw)
            else:
                from poster import BASE

                for n in vt.LOGO_FILES:
                    (BASE / n).unlink(missing_ok=True)
                A.put(logo_on=False)
        else:
            import theme

            if raw:
                ok, msg = theme.save_photo(raw)
                if not ok:
                    return {"ok": False, "msg": msg}
                _sync(A.put(bg_style="photo"))
            else:
                theme.remove_photo()
                _sync(A.put(bg_style=A.DEFAULTS["bg_style"]))
            return {"ok": True, "rerun": True}
        return {"ok": True, "note": "Збережено." if raw else "Прибрано.", "rerun": name == "logo"}
    if name == "cover_previews":
        import imagecards
        import tagger

        S = A.load()
        cp = tagger.cover_path()
        raw = cp.read_bytes() if cp else None
        key = (hash(raw), S.get("accent"), S.get("sig_text"))
        if _COVERS["key"] != key:  # малюються кілька секунд — другий раз показуємо готові
            _COVERS.update(key=key, items=imagecards.cover_previews(raw, S.get("accent", "#7c5cff"), S.get("sig_text") or "Music L.F.", size=220))
        items = _COVERS["items"]
        return {"ok": True, "own": bool(cp), "items": [[k, n, sub, "data:image/jpeg;base64," + base64.b64encode(j).decode()]
                                                       for k, n, sub, j in items]}
    if name == "look":
        import looks

        k = str(data.get("name"))
        if k not in looks.LOOKS:
            return {"ok": False, "msg": "немає такого стилю"}
        S, new, note = A.load(), {"look": k, "own_accent": False}, None
        want = looks.LOOKS[k].get("want")
        if want and S["look"] != k:  # відкриваємо таким, як на картинці
            import palette

            if palette.shown_mode(S, datetime.now()) != want or S["mode_follow"] or S["auto_mode"]:
                note = f"Стиль «{looks.LOOKS[k]['name']}» відкрито в {'темній' if want == 'dark' else 'світлій'} темі, як на картинці. Інша — нижче, у «Тема»."
            new.update(mode=want, mode_follow=False, auto_mode=False)
        A.put(**new)
        return {"ok": True, "rerun": True, "note": note}
    if name == "preset":
        import theme

        S = A.load()
        p = str(data.get("name"))
        if p not in theme.PRESETS:
            return {"ok": False, "msg": "немає такої палітри"}
        _sync(A.put(preset=p, accent=theme.PRESETS[p][S["mode"]], **({"tg_own_accent": True, "own_accent": True} if CTX["native"] else {})))
        return {"ok": True, "rerun": True}
    if name == "accent":
        _sync(A.put(accent=str(data.get("color")), preset="Власна", **({"tg_own_accent": True, "own_accent": True} if CTX["native"] else {})))
        return {"ok": True, "rerun": True}
    if name == "bg":
        _sync(A.put(bg_style=str(data.get("key"))))
        return {"ok": True, "rerun": True}
    if name == "neon":
        _sync(A.put(neon_c1=data.get("c1"), neon_c2=data.get("c2"), bg_style="neon"))
        return {"ok": True, "rerun": True}
    if name == "notify_test":
        from scheduler import notify_test

        ok, msg = notify_test()
        return {"ok": ok, "note": "Сповіщення надіслано — перевір Telegram." if ok else None, "msg": None if ok else f"Не вдалося: {msg}"}
    if name == "digest_now":
        from scheduler import send_digest_now

        ok, msg = send_digest_now()
        return {"ok": ok, "note": "Дайджест надіслано." if ok else None, "msg": None if ok else f"Не вдалося: {msg}"}
    if name in ("q_now", "q_sample", "q_arm", "q_bg_load", "q_bg_clear"):
        import questions
        import secretbox
        try:
            if name == "q_sample":
                return questions.preview(A.load(), data.get("text"), data.get("genre"))
            if name == "q_now":
                return questions.send_preview(str(data.get("id") or ""), data.get("confirmed"))
            if name == "q_arm":
                return questions.arm_channel(data.get("enabled") is True, data.get("confirmed"))
            import questiondesign
            if name == "q_bg_load":
                import io
                from PIL import Image, ImageOps
                from fsutil import atomic_write_bytes
                raw = base64.b64decode(data.get("data") or "", validate=True)
                if len(raw)>25*1024**2:
                    raise ValueError("Тло має бути не більше 25 МБ.")
                with Image.open(io.BytesIO(raw)) as im:
                    if im.width*im.height > 32_000_000:
                        raise ValueError("Зображення завелике: максимум 32 мегапікселі.")
                    im=ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((2560,2560),Image.Resampling.LANCZOS)
                    buf=io.BytesIO();im.save(buf,"JPEG",quality=90)
                atomic_write_bytes(questiondesign.BG_FILE,buf.getvalue())
                A.put(q_use_bg=True)
                return {"ok":True,"note":"Власне тло збережено."}
            if data.get("confirmed") is not True:
                raise ValueError("Підтвердь видалення власного тла.")
            questiondesign.BG_FILE.unlink(missing_ok=True)
            A.put(q_use_bg=False)
            return {"ok":True,"note":"Власне тло прибрано."}
        except Exception as ex:
            return {"ok":False,"msg":secretbox.mask(ex)[:400]}
    if name == "weekly_try":
        import weekly

        def go():
            ok, where = weekly.send(A.load(), target="test" if botconfig.test_channel() else "chat")
            return ("ok", f"Підсумок надіслано: {where}.") if ok else ("error", f"Не надіслано: {where}")

        return {"ok": True, "note": _bg("Надсилаю пробний підсумок", go) or None}
    if name == "pair_new":
        import chatbot

        chatbot.pair_code(new=True)
        return {"ok": True}
    if name == "tours_reset":
        A.put(tours_seen=[], tours_on=True)
        return {"ok": True, "note": "Підказки покажуться знову."}
    if name == "profile_save":
        nm = str(data.get("name") or "").strip()[:40]
        if not nm:
            return {"ok": False, "msg": "Напиши назву профілю."}
        cur = A.load()
        profs = dict(A.load_state().get("profiles") or {})
        profs[nm] = {k: cur[k] for k in PROFILE_KEYS if k in cur}
        A.put_state(profiles=profs, profile_active=nm)
        return {"ok": True, "note": f"Збережено профіль «{nm}»."}
    if name == "profile_apply":
        nm = str(data.get("name"))
        prof = (A.load_state().get("profiles") or {}).get(nm) or {}
        A.put(**{k: v for k, v in prof.items() if k in A.DEFAULTS})
        A.put_state(profile_active=nm)
        return {"ok": True, "note": f"Профіль «{nm}» застосовано.", "rerun": True}
    if name == "profile_del":
        profs = dict(A.load_state().get("profiles") or {})
        profs.pop(str(data.get("name")), None)
        A.put_state(profiles=profs)
        return {"ok": True}
    if name in ("open_spotify", "open_folder"):
        import library

        if name == "open_spotify":
            import spotify

            d = spotify.folder()
        else:
            from poster import BASE as d
        return {"ok": bool(library.open_folder(d))}
    if name == "spotify_fill":
        import spotify

        return {"ok": True, "note": _bg("Копіюю пісні в папку spotify", lambda: ("ok", f"Додано пісень: {spotify.export_history()}.")) or None}
    if name == "tag_queue":
        import tagger

        def go():
            changed, errors = tagger.process_queue()
            return ("error", f"Оброблено: {changed}. Помилки: " + "; ".join(errors[:3])) if errors else ("ok", f"Оброблено пісень: {changed}.")

        return {"ok": True, "note": _bg("Обробляю пісні в черзі", go) or None}
    if name == "fix_songs":
        import audiofix
        from poster import list_queue

        def go():
            songs = [p for fo in list_queue() for p in sorted(fo.glob("*.mp3"))]
            fixed, bad = 0, []
            for s in songs:
                done, err = audiofix.ensure(s)
                fixed += bool(done)
                if err:
                    bad.append(err)
            return ("error" if bad else "ok"), f"Перевірено пісень: {len(songs)}, виправлено: {fixed}." + (" Не вдалося: " + "; ".join(bad[:3]) if bad else "")

        return {"ok": True, "note": _bg("Перевіряю пісні в черзі", go) or None}
    if name == "autostart":
        import autostart
        from poster import BASE

        try:
            if data.get("on"):
                autostart.enable(str(BASE / ANCHOR[CTX["native"]]), A.load()["open_browser"], CTX["port"])
            else:
                autostart.disable()
        except Exception as e:
            return {"ok": False, "msg": f"Не вдалося: {e}"}
        return {"ok": True, "note": "Автозапуск увімкнено." if data.get("on") else "Автозапуск вимкнено."}
    if name == "stray":
        import autostart

        removed = autostart.remove_stray()
        return {"ok": bool(removed), "note": "Прибрано: " + ", ".join(removed) if removed else None,
                "msg": None if removed else "Не вдалося — видали вручну: Win+R → shell:startup."}
    if name == "shortcut":
        import autostart

        page = str(data.get("page") or "queue")
        try:
            nm = autostart.desktop_shortcut(page, A.PAGES.get(page, page).split(" ", 1)[-1])
        except Exception as e:
            return {"ok": False, "msg": f"Ярлик не створено: {e}"}
        return {"ok": True, "note": f"На робочому столі з'явився ярлик «{nm[:-4]}»."}
    if name == "pin_set":
        import secretbox

        p1, p2 = str(data.get("p1") or ""), str(data.get("p2") or "")
        if not (p1.isdigit() and 4 <= len(p1) <= 12):
            return {"ok": False, "msg": "PIN — від 4 до 12 цифр."}
        if p1 != p2:
            return {"ok": False, "msg": "PIN-и не збігаються."}
        A.put(pin_hash=secretbox.pin_hash(p1))
        return {"ok": True, "note": "PIN поставлено. Наступного разу програма його попросить.", "pin_ok": True}
    if name == "pin_off":
        import secretbox

        if not secretbox.pin_ok(str(data.get("cur") or ""), A.load()["pin_hash"]):
            return {"ok": False, "msg": "PIN не той."}
        A.put(pin_hash="", lan_access=False)
        return {"ok": True, "note": "PIN знято."}
    if name == "selfcheck":
        import diagnostics

        res = diagnostics.run_checks() + diagnostics.deep_checks()
        return {"ok": True, "results": _results(res), "report": diagnostics.report_text(res)}
    if name == "fix_all":
        import diagnostics

        return {"ok": True, "fixed": [[bool(a), b] for a, b in diagnostics.fix_all()]}
    if name == "resources":
        import diagnostics

        return {"ok": True, "rows": [[n, str(v), str(h or "")] for n, v, h in diagnostics.resources()]}
    if name == "disk":
        import historystudio
        import stats

        try:
            from poster import BASE, DONE, QUEUE

            rows = [("Черга", QUEUE), ("Відкладені в Telegram", BASE / "scheduled"), ("Архів опублікованих", DONE)]
            import library

            for d in (library.video_dir(create=False), library.music_dir(create=False)):
                if d is not None:
                    rows.append((f"Папка {d.name}", d))
            return {"ok": True, "rows": [[n, historystudio._human(stats.dir_size(p, use_cache=False)) if p.exists() else "—"] for n, p in rows]}
        except Exception as e:
            return {"ok": False, "msg": str(e)}
    if name == "account_forget":
        import account

        account.forget()
        return {"ok": True, "note": "Забуто. У цій папці програма працює далі."}
    if name in ("trash_restore", "trash_del", "trash_empty"):
        import trash

        rows = trash.items()
        if name != "trash_empty":
            rows = [it for it in rows if it["slot"].name == str(data.get("slot"))]
            if not rows:
                return {"ok": False, "msg": "Цього в кошику вже немає."}
        if name == "trash_restore":
            try:
                dest = trash.restore(rows[0]["slot"])
            except (OSError, ValueError) as e:
                return {"ok": False, "msg": f"Не вдалося відновити: {e}"}
            return {"ok": True, "note": {"post": "Пост повернуто в кінець черги.", "ad": "Рекламу повернуто."}.get(
                rows[0].get("kind") or "post", f"Повернуто: {dest.name}")}
        for it in rows:
            trash.remove_forever(it["slot"])
        return {"ok": True, "note": "Кошик порожній." if name == "trash_empty" else "Видалено назавжди."}
    if name == "clean_now":
        import housekeeping

        rep = housekeeping.run(A.load(), force=True) or {}
        return {"ok": True, "note": "Готово: " + (", ".join(f"{k} — {v}" for k, v in rep.items() if v) or "прибирати нічого")}
    if name == "cloud_now":
        import housekeeping

        n = housekeeping.cloud_backup(A.load(), datetime.now())
        return {"ok": True, "note": "Копію покладено в хмару." if n else "Сьогоднішня копія вже є."}
    if name == "upd_preview" or name == "upd_apply":
        import updater

        raw = base64.b64decode(str(data.get("data") or "").split(",", 1)[-1])
        try:
            if name == "upd_preview":
                rep, add, skipped = updater.preview(raw)
                if not rep and not add:
                    raise updater.Same
                return {"ok": True, "replace": rep, "add": add, "skipped": len(skipped)}
            _, n = updater.apply(raw)
        except updater.Same:
            import online

            return {"ok": True, "same": True, "note": f"Цей архів уже встановлено, оновлювати нічого. У тебе версія {online.nice(online.installed())}."}
        except Exception as e:
            return {"ok": False, "msg": f"Це оновлення не підходить: {e}"}
        return {"ok": True, "again": True, "note": f"Оновлено файлів: {n}. " + ("" if CTX["native"] else "Перезапусти програму (трей → «Вийти» і знову), щоб зміни запрацювали.")}
    if name == "upd_back":
        import updater

        b = updater.backups()
        if not b:
            return {"ok": False, "msg": "Відкочувати нічого."}
        n = updater.rollback(b[0]["slot"])
        try:
            import online

            online.later()  # щойно відмовився від нової версії — не пропонуємо її тієї ж миті
        except Exception:
            pass
        return {"ok": True, "again": True, "note": f"Повернуто попередні версії ({n} файлів)." + ("" if CTX["native"] else " Перезапусти програму.")}
    if name == "export":
        from poster import BASE

        import library

        out = BASE / f"musiclf-settings-{datetime.now():%Y-%m-%d}.json"
        out.write_text(json.dumps(A.load(), ensure_ascii=False, indent=2), encoding="utf-8")
        library.open_folder(BASE)
        return {"ok": True, "note": f"Збережено {out.name} у папці програми (без токена й каналу)."}
    if name == "import":
        try:
            d = json.loads(base64.b64decode(str(data.get("data") or "").split(",", 1)[-1]).decode("utf-8"))
            if not isinstance(d, dict):
                raise ValueError("у файлі має бути об'єкт JSON")
            d.pop("pin_hash", None)
            d["pin_hash"] = A.load().get("pin_hash", "")
            _sync(A.replace_all(d))
        except Exception as e:
            return {"ok": False, "msg": f"Не вдалося відновити: {e}"}
        return {"ok": True, "note": "Налаштування відновлено з файлу.", "rerun": True}
    if name == "daily_restore":
        import housekeeping

        try:
            _sync(housekeeping.restore_backup(str(data.get("path"))))
        except Exception as e:
            return {"ok": False, "msg": f"Не вдалося відновити: {e}"}
        return {"ok": True, "note": "Налаштування відновлено з копії того дня.", "rerun": True}
    if name == "full_backup":
        import backup
        import library
        import secretbox
        from poster import BASE

        blob, n = backup.build(bool(data.get("secrets")))
        pw = str(data.get("pw") or "")
        if pw:
            blob = secretbox.encrypt(blob, pw)
        out = BASE / f"musiclf-backup-{datetime.now():%Y-%m-%d}.{'mlfbak' if pw else 'zip'}"
        out.write_bytes(blob)
        library.open_folder(BASE)
        return {"ok": True, "note": f"Повну копію ({n} файлів) збережено: {out.name} у папці програми."}
    if name == "full_restore":
        import backup
        import secretbox

        try:
            raw = base64.b64decode(str(data.get("data") or "").split(",", 1)[-1])
            n, skipped = backup.restore(secretbox.decrypt(raw, str(data.get("pw") or "")))
            _sync(A.load())
        except Exception as e:
            return {"ok": False, "msg": f"Не вдалося відновити: {e}"}
        return {"ok": True, "note": f"Відновлено файлів: {n}." + (f" Пропущено сторонніх: {skipped}." if skipped else ""), "rerun": True}
    if name == "reset_all":
        pin = A.load().get("pin_hash", "")
        new = A.reset_all()
        if pin:
            new = A.put(pin_hash=pin)
        _sync(new)
        return {"ok": True, "note": "Усі налаштування скинуто до стандартних (PIN лишився).", "rerun": True}
    if name == "openurl":
        import re
        import webbrowser

        u = str(data.get("url") or "")
        if re.match(r"(?i)^(https?://|tg://)", u):
            webbrowser.open(u)
        return {"ok": True}
    return {"ok": False, "msg": "невідома дія"}


def _set(key, value):
    if key not in _allowed():
        return {"ok": False, "msg": "це налаштування тут не змінюється"}
    if key == "sig_url" and str(value).strip() and not A.valid_url(value):
        return {"ok": False, "msg": "Посилання має починатися з https:// (або tg://) — не збережено."}
    if key == "notify_chat_id":
        value = "".join(ch for ch in str(value) if ch.isdigit() or ch == "-")
    if key in ("chat_admins", "chat_viewers"):
        value = A.norm_ids(value)
    if key == "menu_order" and isinstance(value, list):
        value = [k for k in value if k in A.PAGES]
    if key in ("q_bg_color","q_text_color","q_accent") and not A._HEX.fullmatch(str(value)):
        return {"ok":False,"msg":"Колір має бути у форматі #RRGGBB."}
    if key=="q_target" and value!=A.load()["q_target"]:
        new=A.put(q_target=value,q_channel_auto=False)
    else:
        new = A.put(**{key: value})
    if key == "mode" and CTX["native"]:  # обрав тему сам — автоматична більше не втручається
        new = A.put(mode_follow=False, auto_mode=False)
    if key in A.LOOK_KEYS:
        _sync(new)
    if key == "open_browser":
        try:
            import autostart
            from poster import BASE

            if autostart.supported() and autostart.is_enabled():
                autostart.enable(str(BASE / ANCHOR[CTX["native"]]), bool(value), CTX["port"])
        except Exception:
            pass
    return {"ok": True, "rerun": key in RERUN_KEYS}


def handle(data):
    op = data.get("op")
    if op == "progress":
        with _LOCK:
            return {"ok": True, "job": dict(JOB["job"]) if JOB["job"] else None,
                    "msg": dict(JOB["msg"]) if JOB["msg"] else None}
    if op == "state":
        return state()
    if op == "seen":
        JOB["msg"] = None
        return {"ok": True}
    if op == "set":
        r = _set(str(data.get("key")), data.get("value"))
        if not r.get("ok"):
            return r
        out = state(with_schema=bool(data.get("schema")))
        out.update(rerun=r["rerun"])
        return out
    if op == "reset":
        keys = [k for k in (data.get("keys") or []) if k in A.DEFAULTS and k not in ("pin_hash", "ui_version", "paused", "test_channel")]
        new = A.put(**{k: A._defaults()[k] for k in keys})
        if any(k in A.LOOK_KEYS for k in keys):
            _sync(new)
        out = state()
        out.update(rerun=any(k in RERUN_KEYS for k in keys), note=f"Повернуто стандартне: {len(keys)}.")
        return out
    if op == "act":
        r = action(str(data.get("a")), data)
        if data.get("fresh", True):
            out = state(with_schema=bool(data.get("schema")))
            out.update(r)  # «ok» і пояснення дії важливіші за стан
            return out
        return r
    return {"ok": False, "msg": "невідома дія"}


def register():
    import audioserve

    audioserve.on_json("ss", handle)
