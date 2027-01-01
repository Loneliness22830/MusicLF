"""«Що нового»: короткий список змін, який один раз показується після оновлення."""
import html

VERSION = "2027-01-01r"

ITEMS = [
    ("💭", "Бібліотека «Питання дня» розширена з 1 558 до 8 347 унікальних питань і формулювань у 14 жанрах. Додані дружба, спогади, самопізнання, повсякденність, подорожі, творчість, нічні думки, вибір, гумор і майбутнє."),
    ("📊", "Постійна статистика в конструкторі: загальна база, відомі використані, вибрана добірка, прогрес поточного кола, залишок і кількість фактичних надсилань після оновлення. Збережено відомі попередні використання; прев’ю не враховуються."),
    ("🎨", "18 стилів, 12 палітр (включно з темою та власними кольорами), 5 компонувань і 5 GIF-анімацій. Усі працюють із живим переглядом; заокруглена рамка стікера зберігається."),
    ("🔁", "Стабільні ідентифікатори питань зберігають лічильник при розширенні бібліотеки; близькі варіанти однієї теми не з’являються підряд, якщо є інші невикористані питання."),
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
