"""Налаштування: значення за замовчуванням, перевірка й збереження.

Це єдине місце, яке знає всі ключі settings.json. Панель, планувальник і
відправник читають налаштування через load(), тому зіпсоване значення у файлі
(ручне редагування, старий формат) нічого не ламає: воно замінюється на
значення за замовчуванням.

state.json: службові дані планувальника (скільки постів вийшло сьогодні,
коли надсилався дайджест). Це не налаштування, їх не треба чіпати.
"""
import copy
import json
import re
from questioncatalog import GENRES as QUESTION_GENRES, STYLES as QUESTION_STYLES, PALETTES as QUESTION_PALETTES, LAYOUTS as QUESTION_LAYOUTS
import threading
from datetime import date, datetime
from datetime import time as dtime

from fsutil import atomic_write_text, read_json_safe
from poster import BASE
import frame

SETTINGS_FILE = BASE / "settings.json"
STATE_FILE = BASE / "state.json"
SPOTIFY_EMOJI = ["🎧", "💚", "🟢", "🎶", "🎵", "▶️", ""]
TIKTOK_EMOJI = ["🎵", "📱", "🎬", "🖤", "⚡", "🔥", "▶️", ""]

# ключі збігаються з тими, що вже зберігались у settings.json користувача
# Значки меню — одного стилю (контурні символи). \ufe0e просить Windows малювати їх
# як текст, а не кольоровими емодзі (☁, ⚙, ▶ інакше виглядали б «з іншої програми»).
PAGES = {
    "today": "◐\ufe0e Сьогодні",
    "new": "✦\ufe0e Новий пост",
    "batch": "❖\ufe0e Пакетно",
    "files": "▤\ufe0e Провідник",
    "queue": "☰\ufe0e Черга",
    "player": "♫\ufe0e Плеєр",
    "ads": "✎\ufe0e Реклама",
    "questions": "?\ufe0e Питання дня",
    "standby": "◉\ufe0e Очікування",
    "moderator": "◈\ufe0e Модерація",
    "notes": "▤\ufe0e Нотатки",
    "history": "↺\ufe0e Історія",
    "settings": "⚙\ufe0e Налаштування",
}
# Групи меню (заголовки в боковій панелі): що робиш — створюєш, плануєш чи дивишся/налаштовуєш.
PAGE_GROUPS = {"today": "", "new": "Створити", "batch": "Створити", "files": "Створити",
               "queue": "Розклад", "player": "Розклад", "ads": "Розклад", "questions": "Канал",
               "moderator": "Канал", "notes": "Канал", "history": "Канал", "standby": "Інше", "settings": "Інше"}


def page_name(key):
    """Назва сторінки без значка: «Новий пост»."""
    return PAGES.get(key, "").split(" ", 1)[-1]
PAGE_KEYS = list(PAGES)

POST_LABELS = {
    "now": "▶ Зараз",
    "up": "↑ Вгору",
    "down": "↓ Вниз",
    "back": "↩ У папки",
    "del": "✕ Видалити",
}
POST_KEYS = list(POST_LABELS)

DENSITIES = ["Зручна", "Компактна"]
COVER_MODES = ["replace", "remove", "keep"]

# Версія дизайну. Коли вона зростає, вигляд (тема, кольори, шрифт, фон)
# скидається до нового стандарту, а решта налаштувань лишається.
UI_VERSION = 3
MODES = ["light", "dark"]  # світла / темна тема
# Фони сторінки (назви й превʼю: theme.BACKGROUNDS). photo = своє зображення.
BG_STYLES = ["plain", "glow", "aurora", "neon", "dots", "grid", "waves", "paper", "stars", "photo"]
# Неонова стрічка: форма і ефект
NEON_SHAPES = ["wave", "loop", "infinity", "zigzag", "double", "ring"]
NEON_EFFECTS = ["sway", "flow", "pulse", "flicker", "still"]
LOOK_KEYS = [
    "preset", "accent", "mode", "radius", "font", "density", "glass",
    "bg_style", "bg_strength", "bg_motion", "bg_dim", "bg_blur",
    "sheet_transp", "side_transp", "glass_blur", "ui_motion", "lite_mode",
    "neon_c1", "neon_c2", "neon_shape", "neon_width", "neon_effect", "neon_speed", "head_font", "ui_scale",
    "ui_style", "tg_own_accent",
]

DEFAULTS = {
    "ui_version": UI_VERSION,
    # --- вигляд (стиль «Мінімал», theme.py) ---
    "mode": "light",
    "preset": "Індиго",  # палітра; «Власна» = свій колір акценту
    "accent": "#4f46e5",
    "radius": 14,
    "font": "Onest",
    "density": "Зручна",
    "glass": True,  # напівпрозорі панелі: фон ледь просвічує крізь них
    "bg_style": "aurora",
    "bg_strength": 60,  # інтенсивність візерунка або кольору фону, %
    "bg_motion": False,  # повільний рух фону (аврора, зорі, хвилі); за замовчуванням спокійно
    "bg_dim": 35,  # своє фото: наскільки приглушити, %
    "bg_blur": 0,  # своє фото: розмиття, px
    "sheet_transp": 18,  # прозорість головної панелі (аркуша), %: 0 = суцільна
    "side_transp": 26,  # прозорість бічної панелі, %
    "glass_blur": 22,  # розмиття скла під панелями, px
    "ui_style": "space",
    "look": "brut",  # стиль програми на ПК (looks.py)
    "own_accent": False,  # свій колір акценту замість кольору стилю (вікно на ПК)
    "tg_own_accent": False,  # у стилі Telegram — свій колір замість фірмового синього  # стиль: telegram — як Telegram Desktop, future — «Майбутнє», classic — як раніше
    "ui_motion": True,  # анімації інтерфейсу: поява, наведення, пульсація статусів
    "performance_profile": "balanced",  # high / balanced / eco (visual effects only)
    "lite_mode": False,  # легкий режим для слабких ПК: без скла й анімацій
    "neon_c1": "#ff2bd6",  # неонова стрічка: колір на початку
    "neon_c2": "#22d3ee",  # і в кінці
    "neon_shape": "wave",
    "neon_width": 4,  # товщина трубки, px
    "neon_effect": "sway",
    "neon_speed": 3,  # 1 = дуже повільно, 5 = швидко
    # --- інтерфейс ---
    "start_page": "today",
    "menu_order": list(PAGE_KEYS),
    "hidden_pages": [],
    "post_order": list(POST_KEYS),
    # --- публікація ---
    "paused": False,
    "paused_until": "",  # "РРРР-ММ-ДД": пауза лише до кінця цього дня
    "keep_awake": False,
    "open_browser": True,
    "default_times": ["09:00", "18:00"],
    "weekend_times": [],  # субота й неділя (порожньо — як у будні)
    "default_per_post": 2,  # (старе) лише для завантаження файлів; див. batch_per
    "batch_per": "8d",  # пакетно, пропозиції з папок: "1", "2" або "8d" (пісня + її 8D) — головний формат каналу
    "pause_between": 30,  # секунд між постами, коли треба наздогнати кілька
    "retry_minutes": 15,  # через скільки повторити після помилки
    "daily_limit": 0,  # постів на добу від панелі; 0 = без обмеження
    "auto_compress": False,  # стискати відео більші за 49 МБ перед відправкою
    "compress_crf": 28,
    "default_caption": "",
    # --- підпис під піснями (токен і канал: botconfig.py) ---
    "sig_text": "Music L.F.",
    "sig_url": "",  # куди веде натискання на підпис; порожньо = без посилання
    "sig_bold": True,
    # «🎧 Spotify» у підписі під піснею — посилання на плейлист (за замовчуванням)
    "spotify_sig_on": True,
    "spotify_sig_url": "",
    "spotify_sig_text": "Spotify",
    "spotify_sig_emoji": "🎧",
    # «🎵 TikTok» у підписі — так само
    "tiktok_sig_on": True,
    "tiktok_sig_url": "",
    "tiktok_sig_text": "TikTok",
    "tiktok_sig_emoji": "🎵",
    "sig_italic": True,
    # --- обробка пісень при додаванні (tagger.py) ---
    "tag_auto": True,
    "audio_loudnorm": False,  # вирівнювати гучність пісень (перекодування в 320 кбіт/с)
    "audio_trim": False,  # обрізати тишу на початку й у кінці пісні
    "rubrics": {},  # день тижня (0 — пн … 6 — нд) -> підпапка в music, напр. {"4": "retro"} — «Ретро-п'ятниця»
    "stretch": True,
    "sunday_plan": True,
    "pin_weekly": False,  # щонеділі ввечері закріплювати найкращий за переглядами пост тижня  # щонеділі ввечері нагадати в боті /plan, якщо на тиждень заплановано мало  # постів менше, ніж годин у розкладі, — розподіляти рівно по днях
    "vacation_days": 14,
    "repeat_days": 30,  # пісня вже була в каналі за стільки днів — попередити (0 — не перевіряти)
    "artist_gap_days": 2,  # той самий виконавець частіше, ніж раз на стільки днів, — попередити (0 — ні)
    "tag_artist_on": True,
    "tag_artist": "Music L.F.",  # виконавець: рядок під назвою в Telegram
    "tag_cover_mode": "replace",  # replace = ставити свою, remove = прибирати, keep = не чіпати
    "tag_clear_comment": False,
    # --- сповіщення ---
    "notify": False,
    "notify_chat_id": "",
    "test_channel": "",
    # «Питання дня»: бот кілька разів на день надсилає питання, над якими хочеться подумати
    # 8D-версії пісень (Пакетно -> з папок -> «1 + 8D»); за замовчуванням м'яке
    "d8_preset": "soft",
    "d8_speed": 12,  # секунд на одне коло навколо голови
    "d8_depth": 45,  # % наскільки далеко звук відходить в одне вухо
    "d8_space": 1,  # луна 0–3
    "d8_bass": True,  # бас лишається по центру
    # папка spotify: пісні, що вийшли, копіюються туди (для свого плейлиста)
    "queue_covers": True,
    "q_view": "tg",  # вигляд черги: cards — картки, list — список із переглядом, week — тиждень  # обкладинки пісень у картках черги
    "min_gap": 30,  # хв: попереджати, якщо два пости стоять ближче (0 — не попереджати)
    "auto_mode": False,  # тема сама: темна ввечері й уночі, світла вдень
    "dark_from": "20:00",
    "dark_to": "07:00",
    "caption_templates": [],  # готові підписи, які вставляються одним кліком
    "seen_changes": "",
    "upd_check": True,  # раз на день дивитись, чи є нова версія (лише дивитись — ставиться після «Оновити»)
    "drop_auto_time": True,
    "standby_viz": True,
    "cover_style": "none",  # оформлення обкладинок: none / frame / label / season
    "q_image": True,  # legacy, replaced by q_format
    "q_format": "photo",
    "q_channel_auto": False,  # public scheduling requires a separate affirmative action
    "q_source": "cycle",
    "q_custom": "",
    "q_size": "square1080",
    "q_width": 1080, "q_height": 1080,
    "q_style": "classic", "q_palette": "theme", "q_layout":"balanced",
    "q_bg_color": "#10111c", "q_text_color": "#faf9ff", "q_accent": "#7c5cff",
    "q_use_bg": False, "q_bg_dim": 55,
    "q_font_scale": 100, "q_margin": 9, "q_weight": "bold", "q_align": "left",
    "q_title": "ПИТАННЯ ДНЯ", "q_header": True, "q_genre": False,
    "q_footer": True, "q_brand": "", "q_border": True, "q_decor": 75,
    "q_gif_seconds": 3, "q_gif_fps": 6, "q_animation": "pulse",
    "q_caption": "", "q_fallback": True, "q_silent": False,
    "week_sum_on": False,  # підсумок тижня картинкою
    "week_sum_detail": True,  # у підсумку — перегляди й підписники
    "week_sum_target": "main",
    "week_sum_day": 6,  # 0 — понеділок … 6 — неділя
    "week_sum_time": "20:00",
    "accent_from_cover": False,  # колір теми — з обкладинки наступного поста
    "icon_tools": False,
    "video_sound": True,  # німе відео — звук із пісні цього ж поста
    "video_sound_from": "chorus",  # chorus / start
    "inbox_auto": False,  # inbox розкладається сам (інакше — лише після «Розкласти» в «Пакетно»)
    "page_density": {"queue": "Компактна"},  # сторінка -> "Зручна"/"Компактна" (якщо відрізняється від загальної)
    "show_waveform": True,  # хвиля звуку над програвачем у «Перегляді» поста
    "mini_player": True,  # плеєр пісень черги в боковій панелі  # у картці поста — лише іконки (підпис при наведенні)
    "log_keep_days": 30,
    "archive_compress_days": 0,  # стискати відео в архіві, старші за N днів (0 — ні)  # смужки «еквалайзера» на екрані очікування  # пост із перетягнутих у «Черзі» файлів одразу стає в найближчий вільний час
    "tours_seen": [],
    "tours_on": True,  # сторінки, де вже закрили підказку першого запуску
    "ui_memory": True,
    "menu_groups": True,
    "pin_hash": "",  # PIN на відкриття панелі (лише хеш); порожньо — без PIN
    "mode_follow": False,
    "lan_access": False,
    "polite_busy": True,
    "gpu_encode": True,
    "hour_check": True,
    "mood_match": True,
    "genre_captions": {},  # 49: {"rock": "підпис", …}
    "caption_b": "",
    "channel_delete_days": 0,  # 44: прибирати пости з каналу через N днів (0 — ні)  # 56: другий варіант загального підпису (А/Б)  # 36: «Пакетно» добирає пісню під настрій відео  # 14: повна перевірка поста за годину до виходу
    "account_fallback": True,  # 19: якщо бот не може — надіслати через Telegram-акаунт  # 7: стискати відео відеокартою, якщо вона вміє
    "logo_on": False,  # 35: логотип у кутку відео (logo.png у папці програми)
    "logo_pos": "br",
    "logo_size": 12,  # % ширини відео
    "logo_opacity": 85,
    "cloud_on": False,  # 85: щоденна копія в OneDrive / Google Диск / Dropbox
    "cloud_dir": "",  # 100: важке у фоні — не тоді, коли граєш чи процесор зайнятий
    "holidays_on": True,  # 50/93: нагадувати про свята й пропонувати пост
    "holiday_days": 10,  # за скільки днів  # панель з телефону по Wi-Fi (лише з PIN; діє після перезапуску)  # світла/темна тема — як у Windows
    "ui_scale": 100,  # масштаб інтерфейсу, % (60–200, будь-яке число)
    "win_notify": True,  # сповіщення Windows: пост вийшов / помилка (з вікна програми)
    "hotkeys": True,  # клавіші сторінок (N, Q, B…) і Ctrl+K — рядок команд
    "celebrate_on": True,  # кульки й вітання після великої пачки постів / кожного сотого поста
    "auto_lite": True,  # сам вмикає легкий режим, якщо панель малюється повільно
    "set_all": False,  # Налаштування: False — «Прості» (додаткові картки згорнуті), True — усі розгорнуті  # заголовки груп у меню («Створити», «Розклад», «Інше»)
    "view_batch": "studio", "view_queue": "studio", "view_ads": "studio",  # вигляд сторінок: новий або старий
    "view_history": "studio", "view_settings": "studio", "view_standby": "studio",
    "btn_emoji": "main",  # значки в кнопках: "main" — лише в головних, "all" — у всіх  # пам'ятати відкриту сторінку, пошук і фільтр черги між запусками
    "sig_buttons": False,  # Spotify/TikTok кнопками під піснею, а не посиланнями в тексті
    "share_button": False,  # кнопка «📢 Поділитися» (посилання на канал із підпису)
    "confirm_on": False,  # перед кожним постом бот питає «Публікувати?»
    "confirm_minutes": 30,
    "night_digest": False,  # у тихі години сповіщення збираються й приходять одним зранку
    "day_captions": ["", "", "", "", "", "", ""],  # підпис за днем тижня (Пн…Нд), якщо в поста немає свого
    "head_font": "",  # шрифт заголовків ("" — той самий, що й основний)  # яке «Що нового» вже показано
    "archive_keep_days": 0,  # скільки днів тримати опубліковані пости в архіві (0 — завжди)
    "archive_video_days": 0,  # 10: відео опублікованих постів видаляти через N днів (0 — ні)
    "spotify_enabled": True,
    "spotify_8d": True,  # копіювати й 8D-версії
    "q_enabled": True,
    "q_target": "chat",  # chat — тобі в чат з ботом; main / test — у канал
    "q_times": ["10:00", "15:00", "21:00"],
    "q_catalog_version": 2,  # one-time genre-selection migration
    "q_genres": list(QUESTION_GENRES),  # тестовий канал (бот у ньому адмін): глянути, як виглядатиме пост
    "notify_on_success": True,
    "notify_on_error": True,
    "low_stock_hours": 24,
    "disk_warn_gb": 5,  # 0 = не попереджати
    "quiet_enabled": False,  # у «тихі години» сповіщення приходять без звуку
    "quiet_from": "23:00",
    "quiet_to": "08:00",
    "digest_enabled": False,  # щоранку: план публікацій на день
    "digest_time": "08:00",
    # --- чат з ботом (chatbot.py) ---
    "chat_enabled": True,  # бот відповідає на команди власника в особистих повідомленнях
    "chat_allow_send": True,  # дозволити кнопку «опублікувати зараз» у чаті
    "chat_admins": "",  # ID власників через кому (додаються кодом прив'язки)
    "chat_viewers": "",  # Telegram ID людей із доступом «лише перегляд», через кому
}

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_URL = re.compile(r"^(?:https?://|tg://)\S+$")
_TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_COLORS = {"accent", "neon_c1", "neon_c2", "q_bg_color", "q_text_color", "q_accent"}
_TIMES = {"quiet_from", "quiet_to", "digest_time", "dark_from", "dark_to", "week_sum_time"}
_INT_LIMITS = {
    "q_width": (320,2048), "q_height": (320,2048), "q_bg_dim": (0,90),
    "q_font_scale": (70,140), "q_margin": (6,16), "q_decor": (0,100),
    "q_gif_seconds": (2,5), "q_gif_fps": (4,8),
    "radius": (0, 28),
    "bg_strength": (0, 100),
    "bg_dim": (0, 90),
    "bg_blur": (0, 40),
    "sheet_transp": (0, 70),
    "ui_scale": (60, 200),
    "repeat_days": (0, 365),
    "vacation_days": (3, 30),
    "holiday_days": (2, 30),
    "logo_size": (4, 40),
    "logo_opacity": (10, 100),
    "artist_gap_days": (0, 30),
    "side_transp": (0, 70),
    "glass_blur": (0, 40),
    "neon_width": (1, 12),
    "neon_speed": (1, 5),
    "pause_between": (0, 3600),
    "retry_minutes": (1, 1440),
    "daily_limit": (0, 500),
    "compress_crf": (18, 35),
    "default_per_post": (1, 2),
    "low_stock_hours": (0, 720),
    "disk_warn_gb": (0, 1000),
    "min_gap": (0, 720),
    "confirm_minutes": (5, 240),
    "week_sum_day": (0, 6),
    "log_keep_days": (1, 365),
    "archive_compress_days": (0, 3650),
    "archive_video_days": (0, 3650),
    "channel_delete_days": (0, 3650),
}

_LOCK = threading.RLock()


def norm_time(value, default=""):
    """'9:5' і 9:05 -> '09:05'; щось дивне -> default."""
    m = _TIME.match(str(value).strip()) if value is not None else None
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else default


def norm_ids(value):
    """ID користувачів Telegram: '12, 34;12 abc' -> '12,34' (лише додатні числа)."""
    out = []
    for part in re.split(r"[,\s;]+", str(value or "")):
        if part.isdigit() and int(part) > 0 and part.lstrip("0") not in out:
            out.append(part.lstrip("0"))
    return ",".join(out)


def valid_url(value):
    """Посилання для підпису: http(s):// або tg://."""
    return isinstance(value, str) and bool(_URL.match(value.strip()))


def parse_time(value):
    h, m = norm_time(value, "00:00").split(":")
    return dtime(int(h), int(m))


def _order(value, valid):
    """Порядок зі збережених налаштувань. Нові пункти (яких там ще не було)
    стають на своє стандартне місце: одразу після свого сусіда зі списку valid."""
    out = []
    if isinstance(value, list):
        for k in value:
            if k in valid and k not in out:
                out.append(k)
    for i, k in enumerate(valid):
        if k in out:
            continue
        prev = next((p for p in reversed(valid[:i]) if p in out), None)
        out.insert(out.index(prev) + 1 if prev else 0, k)
    return out


BATCH_PER = {"8d": "1 + 8D (оригінал і 8D-версія)", "1": "1 пісня", "2": "2 різні пісні"}


def batch_per(settings):
    """Пісень у пості для пакетного планування: 1, 2 або "8d" (пісня + її 8D)."""
    v = str(settings.get("batch_per", "8d"))
    return "8d" if v not in ("1", "2") else int(v)


def _copy_record(value):
    """JSON scalars are immutable; only copy lists and dictionaries."""
    out = value.copy()
    for k, v in value.items():
        if isinstance(v, (list, dict)):
            out[k] = copy.deepcopy(v)
    return out


def _defaults():
    return _copy_record(DEFAULTS)


def sanitize(raw):
    """Повертає повний набір налаштувань: невідомі ключі відкидаються,
    некоректні значення замінюються на значення за замовчуванням."""
    s = _defaults()
    if not isinstance(raw, dict):
        return s
    for key, default in DEFAULTS.items():
        if key not in raw or key == "ui_version":
            continue
        v = raw[key]
        if key in _COLORS:
            if isinstance(v, str) and _HEX.match(v):
                s[key] = v.lower()
        elif key in _TIMES:
            s[key] = norm_time(v, default)
        elif key in _INT_LIMITS:
            lo, hi = _INT_LIMITS[key]
            try:
                s[key] = max(lo, min(hi, int(float(v))))
            except (TypeError, ValueError):
                pass
        elif key == "performance_profile":
            if v in ("balanced", "eco", "high"):
                s[key] = v
        elif key == "q_view":
            if v in ("tg", "cards", "list", "week"):
                s[key] = v
        elif key == "btn_emoji":
            if v in ("main", "all"):
                s[key] = v
        elif key.startswith("view_"):
            if v in ("studio", "classic"):
                s[key] = v
        elif key == "batch_per":
            if str(v) in ("1", "2", "8d"):
                s[key] = str(v)
        elif key == "menu_order":
            s[key] = _order(v, PAGE_KEYS)
        elif key == "post_order":
            s[key] = _order(v, POST_KEYS)
        elif key == "hidden_pages":
            s[key] = [
                k for k in PAGE_KEYS
                if isinstance(v, list) and k in v and k != "settings"
            ]
        elif key == "weekend_times":
            if isinstance(v, list):
                s[key] = sorted({norm_time(t) for t in v if norm_time(t)})
        elif key == "paused_until":
            s[key] = v if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else ""
        elif key == "default_times":
            if isinstance(v, list):
                times = sorted({norm_time(t) for t in v if norm_time(t)})
                if times:
                    s[key] = times
        elif key == "sig_url":
            if isinstance(v, str) and (not v.strip() or valid_url(v)):
                s[key] = v.strip()
        elif key in ("spotify_sig_url", "tiktok_sig_url"):
            if isinstance(v, str) and (not v.strip() or valid_url(v)):
                s[key] = v.strip()
        elif key in ("spotify_sig_text", "tiktok_sig_text"):
            if isinstance(v, str):
                s[key] = v.strip()[:40]
        elif key == "spotify_sig_emoji":
            if v in SPOTIFY_EMOJI:
                s[key] = v
        elif key == "tiktok_sig_emoji":
            if v in TIKTOK_EMOJI:
                s[key] = v
        elif key == "sig_text":
            if isinstance(v, str):
                s[key] = v[:200]
        elif key == "tag_artist":
            if isinstance(v, str):
                s[key] = v.strip()[:100]
        elif key == "tag_cover_mode":
            if v in COVER_MODES:
                s[key] = v
        elif key == "density":
            if v in DENSITIES:
                s[key] = v
        elif key == "mode":
            if v in MODES:
                s[key] = v
        elif key == "bg_style":
            if v in BG_STYLES:
                s[key] = v
        elif key == "neon_shape":
            if v in NEON_SHAPES:
                s[key] = v
        elif key == "neon_effect":
            if v in NEON_EFFECTS:
                s[key] = v
        elif key == "head_font":
            s[key] = v.strip()[:60] if isinstance(v, str) else ""
        elif key in ("preset", "font"):
            if isinstance(v, str) and v.strip():
                s[key] = v.strip()[:60]
        elif key == "start_page":
            if v in PAGE_KEYS:
                s[key] = v
        elif key == "chat_admins":
            s[key] = norm_ids(v)
        elif key == "d8_preset":
            if v in ("soft", "classic", "space", "bright", "custom"):
                s[key] = v
        elif key == "archive_keep_days":
            if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 3650:
                s[key] = v
        elif key in ("d8_speed", "d8_depth", "d8_space"):
            lo, hi = {"d8_speed": (3, 30), "d8_depth": (10, 100), "d8_space": (0, 3)}[key]
            if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi:
                s[key] = v
        elif key == "d8_bass":
            if isinstance(v, bool):
                s[key] = v
        elif key == "genre_captions":
            if isinstance(v, dict):
                s[key] = {str(k)[:20]: str(t).strip()[:1000] for k, t in v.items() if isinstance(t, str) and t.strip()}
        elif key == "day_captions":
            if isinstance(v, list):
                s[key] = ([str(t).strip()[:1000] if isinstance(t, str) else "" for t in v] + [""] * 7)[:7]
        elif key == "ui_style":
            s[key] = v if v in ("space", "telegram", "future", "classic") else "space"
        elif key == "look":
            import looks

            s[key] = v if v in looks.LOOKS else looks.DEFAULT
        elif key == "logo_pos":
            s[key] = v if v in ("br", "bl", "tr", "tl") else "br"
        elif key == "cover_style":
            s[key] = v if v in ("none", "frame", "label", "season") else "none"
        elif key == "week_sum_target":
            s[key] = v if v in ("main", "test", "chat") else "main"
        elif key == "video_sound_from":
            s[key] = v if v in ("chorus", "start") else "chorus"
        elif key == "rubrics":
            if isinstance(v, dict):
                s[key] = {str(int(k)): str(f).strip()[:60] for k, f in v.items()
                          if str(k).isdigit() and 0 <= int(k) <= 6 and isinstance(f, str) and f.strip()}
        elif key == "page_density":
            if isinstance(v, dict):
                s[key] = {k: d for k, d in v.items() if k in PAGES and d in DENSITIES}
        elif key == "tours_seen":
            if isinstance(v, list):
                s[key] = [x for x in v if isinstance(x, str)][:30]
        elif key == "caption_templates":
            if isinstance(v, list):
                s[key] = [t.strip()[:1000] for t in v if isinstance(t, str) and t.strip()][:20]
        elif key == "q_target":
            if v in ("chat", "main", "test", "both"):
                s[key] = v
        elif key in ("q_format","q_source","q_size","q_style","q_palette","q_layout","q_weight","q_align","q_animation"):
            allowed = {"q_format": ("text","photo","gif","sticker"), "q_source": ("cycle","random","custom","mixed"),
                       "q_size": ("square720","square1080","portrait","story","landscape","wide","custom"),
                       "q_style": tuple(QUESTION_STYLES),
                       "q_palette": tuple(QUESTION_PALETTES), "q_layout":tuple(QUESTION_LAYOUTS), "q_weight": ("bold","normal"),
                       "q_align": ("left","center"), "q_animation": ("pulse","orbit","glow","drift","spark")}
            if v in allowed[key]:
                s[key] = v
        elif key in ("q_title","q_brand","q_caption","q_custom"):
            if isinstance(v,str):
                s[key] = v[:{"q_title":70,"q_brand":100,"q_caption":1000,"q_custom":20000}[key]]
        elif key == "q_times":
            if isinstance(v, list):
                s[key] = sorted({norm_time(t) for t in v if norm_time(t)})[:8]
        elif key == "q_genres":
            if isinstance(v, list):
                genres = [g for g in QUESTION_GENRES if g in v]
                if genres:
                    # Expand the old all-genres selection once; keep narrower
                    # selections and deliberate edits after the upgrade.
                    if raw.get("q_catalog_version") != 2 and set(genres)=={"love","deep","music","dream"}:
                        genres=list(QUESTION_GENRES)
                    s[key] = genres
        elif key == "test_channel":
            if isinstance(v, str):
                s[key] = v.strip()[:100]
        elif key == "notify_chat_id":
            s[key] = str(v).strip() if v is not None else ""
        elif isinstance(default, bool):
            if isinstance(v, bool):
                s[key] = v
        elif isinstance(default, str):
            if isinstance(v, str):
                s[key] = v
    if "q_format" not in raw:
        s["q_format"] = "photo" if s["q_image"] else "text"
    s["q_image"] = s["q_format"] != "text"
    ver = raw.get("ui_version")
    if not isinstance(ver, int) or isinstance(ver, bool) or ver < UI_VERSION:
        for k in LOOK_KEYS:  # старий дизайн -> новий
            s[k] = DEFAULTS[k]
    visible = [k for k in s["menu_order"] if k not in s["hidden_pages"]]
    if s["start_page"] not in visible:
        s["start_page"] = visible[0]
    return s


_LOAD_CACHE = {}  # {"key": (inode, mtime, розмір), "value": перевірені налаштування}


def load():
    """Налаштування (перевірені). Поки файл не змінився — без повторного читання й перевірки:
    панель викликає load() десятки разів за одне перемальовування."""
    try:
        st_ = frame.stat(SETTINGS_FILE)
        key = (str(SETTINGS_FILE), st_.st_ino, st_.st_mtime_ns, st_.st_size)
    except OSError:
        key = None
    with _LOCK:
        if key is not None and _LOAD_CACHE.get("key") == key:
            return _copy_record(_LOAD_CACHE["value"])
    value = sanitize(read_json_safe(SETTINGS_FILE))
    with _LOCK:
        if key is not None:
            _LOAD_CACHE.update(key=key, value=_copy_record(value))
    return value


def _write(s):
    atomic_write_text(SETTINGS_FILE, json.dumps(s, ensure_ascii=False, indent=2))
    _LOAD_CACHE.clear()


def put(**kw):
    """Змінює окремі налаштування, решту не чіпає. Повертає новий набір."""
    with _LOCK:
        s = load()
        s.update(kw)
        s = sanitize(s)
        _write(s)
        return s


def replace_all(data):
    """Відновлення з резервної копії: усе, що не розпізнано, відкидається."""
    with _LOCK:
        s = sanitize(data)
        _write(s)
        return s


def reset_all():
    with _LOCK:
        s = _defaults()
        _write(s)
        return s


# ---------- «тихі години» ----------
def in_quiet_hours(s=None, now=None):
    s = s or load()
    if not s["quiet_enabled"]:
        return False
    t = (now or datetime.now()).time().replace(second=0, microsecond=0)
    a, b = parse_time(s["quiet_from"]), parse_time(s["quiet_to"])
    if a == b:
        return False
    return (a <= t < b) if a < b else (t >= a or t < b)


# ---------- службовий стан (state.json) ----------
_STATE_CACHE = {}


def load_state():
    """Avoid repeatedly reading the same large question/history state from disk.
    Parse cached JSON into an independent value for every caller; never expose
    shared mutable state or cache a failed/partial read."""
    try:
        st = frame.stat(STATE_FILE)
        key = (str(STATE_FILE), st.st_ino, st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    with _LOCK:
        raw = _STATE_CACHE.get("raw") if key is not None and _STATE_CACHE.get("key") == key else None
    if raw is not None:
        return json.loads(raw)
    try:
        raw = STATE_FILE.read_bytes()
        value = json.loads(raw)
        if not isinstance(value, dict):
            from fsutil import _LAST_GOOD
            old = _LAST_GOOD.get(str(STATE_FILE))
            return copy.deepcopy(old) if isinstance(old, dict) else {}
        # Keep read_json_safe's last good value for transient Windows errors.
        from fsutil import _LAST_GOOD
        _LAST_GOOD[str(STATE_FILE)] = value
    except (OSError, ValueError, UnicodeDecodeError):
        value = read_json_safe(STATE_FILE)
        return copy.deepcopy(value) if isinstance(value, dict) else {}
    if key is not None:
        with _LOCK:
            _STATE_CACHE.update(key=key, raw=raw)
    # The last-good record must not share mutable nested values with callers.
    return json.loads(raw)


def put_state(**kw):
    with _LOCK:
        st = load_state()
        if STATE_FILE.is_file() and all(k in st and st[k] == v for k, v in kw.items()):
            return st
        st.update(kw)
        atomic_write_text(STATE_FILE, json.dumps(st, ensure_ascii=False))
        _STATE_CACHE.clear()
        return st


def today_count():
    """Скільки постів панель уже опублікувала сьогодні."""
    st = load_state()
    if st.get("day") != date.today().isoformat():
        return 0
    try:
        return int(st.get("count", 0))
    except (TypeError, ValueError):
        return 0


def bump_today():
    with _LOCK:
        today = date.today().isoformat()
        st = load_state()
        n = int(st.get("count", 0)) if st.get("day") == today else 0
        put_state(day=today, count=n + 1)
