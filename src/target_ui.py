"""Вибір «куди публікувати»: основний канал чи тестовий (для «Новий пост», «Пакетно», «Реклама», черги)."""
import streamlit as st

import botconfig

LABELS = {"main": "📢 Основний канал", "test": "🧪 Тестовий канал"}


def has_test():
    return botconfig.test_channel() is not None


def label(target):
    return f"{LABELS.get(target, LABELS['main'])} · {botconfig.target_name(target)}"


def picker(key, help_text=None, on_change=None, args=()):
    """Перемикач «Куди публікувати». -> 'main' або 'test'.
    Якщо тестовий канал не вказано, перемикача нема (усе йде в основний)."""
    ss = st.session_state
    if not has_test():
        if ss.get(key) == "test":
            ss[key] = "main"
        st.caption("🧪 Тестовий канал можна вказати в «Налаштування → Бот і канал» — тоді тут з'явиться вибір, "
                   "куди публікувати.")
        return "main"
    if ss.get(key) not in LABELS:
        ss[key] = "main"
    st.radio(
        "Куди публікувати",
        list(LABELS),
        format_func=label,
        key=key,
        horizontal=True,
        on_change=on_change,
        args=args,
        help=help_text or "Тестовий канал — щоб подивитись, як виглядатиме пост, перш ніж публікувати по-справжньому.",
    )
    return ss[key]


def pill(target):
    """Чип для карток постів (або None для основного каналу)."""
    return ("🧪 у тестовий канал", "warn") if target == "test" else None
