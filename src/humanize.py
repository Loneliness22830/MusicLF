"""Помилки людською мовою: що сталося, що зробити — а технічний текст лише в «Деталях»."""
import re

# (шаблон у тексті помилки, що сталося, що зробити)
RULES = [
    (r"chat not found|CHAT_ID_INVALID|chat_id is empty",
     "Бот не бачить канал.", "Перевір назву каналу й що бот доданий у канал адміністратором."),
    (r"not enough rights|need administrator|CHAT_WRITE_FORBIDDEN|bot is not a member|have no rights",
     "У бота немає права публікувати в каналі.", "Зроби бота адміністратором із правом «Публікація повідомлень»."),
    (r"Unauthorized|401|invalid token|token is invalid",
     "Telegram не прийняв токен бота.", "Встав свіжий токен від @BotFather: Налаштування → Канал і бот."),
    (r"Request Entity Too Large|413|file is too big|too large",
     "Файл завеликий для бота (понад 50 МБ).", "Стисни відео в картці поста або увімкни автостиснення."),
    (r"Too Many Requests|retry after|FloodWait|flood",
     "Telegram попросив зачекати (забагато повідомлень підряд).", "Нічого робити не треба — програма спробує ще раз сама."),
    (r"timed? ?out|Timeout|ConnectError|Cannot connect|Network is unreachable|getaddrinfo|ClientConnector|"
     r"Connection reset|Server disconnected|ServerDisconnected",
     "Немає зв'язку з Telegram.", "Перевір інтернет — пост вийде, щойно зв'язок повернеться."),
    (r"IMAGE_PROCESS_FAILED|PHOTO_INVALID|wrong file identifier|can't parse",
     "Telegram не прийняв файл.", "Спробуй інший файл або перезбережи його (для пісні — «Обробити пісні»)."),
    (r"message caption is too long|caption.*too long|MEDIA_CAPTION_TOO_LONG",
     "Підпис задовгий для Telegram (понад 1024 символи).", "Скороти підпис у картці поста («✎ Підпис і теги»)."),
    (r"No such file|FileNotFoundError|не знайдено файл",
     "Файл поста зник із диска.", "Перевір папку поста або видали пост і створи знову."),
    (r"PermissionError|Access is denied|being used by another process|WinError 32",
     "Файл зайнятий іншою програмою.", "Закрий програвач чи редактор, що тримає файл, — програма спробує ще раз."),
    (r"ffmpeg",
     "Не спрацював ffmpeg (8D, стиснення чи звук).", "Перевір, що ffmpeg встановлено: winget install ffmpeg."),
]


def explain(err):
    """-> (що сталося, що зробити). Невідома помилка — (сам текст, порада подивитись деталі)."""
    text = str(err or "").strip()
    for pattern, what, todo in RULES:
        if re.search(pattern, text, re.I):
            return what, todo
    short = text.split("\n")[0][:160] or "Невідома помилка."
    return short, "Якщо повторюється — відкрий «Деталі» й надішли цей текст."


def show(st, err, prefix=""):
    """Помилка на сторінці: зрозуміло зверху, технічний текст — згорнутий під «Деталі»."""
    what, todo = explain(err)
    st.error(f"{prefix}{what} {todo}".strip())
    raw = str(err or "").strip()
    if raw and raw != what:
        with st.expander("Деталі"):
            st.code(raw[:2000], language=None)
