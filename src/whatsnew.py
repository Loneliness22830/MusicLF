"""«Що нового»: короткий список змін, який один раз показується після оновлення."""
import html

VERSION = "2027-01-01v"

ITEMS = [
    ("🌍", "Велика оптимізація глобуса: адаптивна роздільність під час руху та масштабування, легші шейдери, обмежена кількість позначок міст і відсутність зайвих перерисовок нерухомої детальної карти. У лабораторному рендері збалансований глобус приблизно вдвічі швидший, 2D-мапа — до 3,6 раза."),
    ("🎧", "Плеєр та перегляд відео готують файли у фоні, а не блокують вікно. При швидкому перемиканні застарілі запити пропускаються. Обкладинки підвантажуються для видимих пісень і поточного треку."),
    ("⚡", "Прогрес створення постів, відправлення, реклами й інших задач більше не перечитує повні списки кілька разів на секунду. Фонові декоративні запити та генерація мініатюр призупиняються без фокуса."),
    ("🗂️", "Спільні кеші метаданих та ffprobe, швидше читання налаштувань, обмежене використання пам’яті, об'єднані одночасні сканування. Прибрано непотрібну автоматичну конвертацію до 150 відео для браузера, які нативний інтерфейс не використовує."),
    ("🛡️", "Збережено всі 12 стилів, карту України, 2D/3D, музичну корону, медіаклавіші, налаштування, Telegram-ботів і наявні файли. Зменшено зайві ресурси без зниження якості музики та публікацій."),
]


TITLE = "✨ Що нового в Music L.F."


def html_block(with_title=True):
    rows = "".join(f'<div class="wn-i"><b>{html.escape(i)}</b><span>{html.escape(t)}</span></div>' for i, t in ITEMS)
    head = f'<div class="wn-h">{html.escape(TITLE)}</div>' if with_title else ""
    return f'<div class="wn">{head}{rows}</div>'


def _dialog_maker(st):
    """st.dialog (нові версії Streamlit) або st.experimental_dialog (старіші); None — немає."""
    return getattr(st, "dialog", None) or getattr(st, "experimental_dialog", None)


def render(st, settings, put):
    """При вході — спливаюче вікно поверх панелі (раз за сесію, поки не натиснуто «Зрозуміло»).
    Якщо Streamlit старий і вікон не вміє — блок угорі сторінки."""
    if settings.get("seen_changes") == VERSION:
        return
    ss = st.session_state

    def body(in_dialog):
        st.markdown(html_block(with_title=not in_dialog), unsafe_allow_html=True)
        if st.button("👌 Зрозуміло", key="wn_ok", type="primary", use_container_width=in_dialog):
            put(seen_changes=VERSION)
            ss["wn_shown"] = True
            st.rerun()

    maker = _dialog_maker(st)
    if maker is None:
        with st.container(border=True):
            body(False)
        return
    if ss.get("wn_shown"):
        return  # закрили хрестиком — у цій сесії більше не набридаємо, покажемо при наступному вході
    ss["wn_shown"] = True
    try:
        deco = maker(TITLE, width="large")
    except TypeError:
        deco = maker(TITLE)

    @deco
    def _popup():
        body(True)
        st.caption("Це вікно показується один раз після оновлення.")

    _popup()
