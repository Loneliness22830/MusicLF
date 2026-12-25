"""Ланцюжок кроків для довгих дій: «що зараз робиться» замість німої паузи.

    with progress.chain("Публікую пост") as step:
        step("Готую файли")
        ...
        step.done("Опубліковано")

У нових версіях Streamlit — це st.status (розгортається, показує кроки й галочки),
у старих — звичайний спінер і смужка прогресу. Помилка всередині блоку позначає
ланцюжок червоним і пробрасується далі.
"""
from contextlib import contextmanager

import streamlit as st


class _Steps:
    def __init__(self, box, title, total):
        self.box, self.title, self.total, self.n = box, title, total, 0
        self.bar = None
        self.finished = False
        if total and total > 1:
            try:
                self.bar = st.progress(0.0)
            except Exception:
                self.bar = None

    def __call__(self, text):
        """Новий крок (попередній вважається виконаним)."""
        self.n += 1
        try:
            if self.box is not None and hasattr(self.box, "update"):
                self.box.update(label=f"{self.title} · {text}")
                self.box.write(f"• {text}")
            if self.bar is not None:
                self.bar.progress(min(1.0, self.n / self.total), text=text)
        except Exception:
            pass

    def done(self, text=None, ok=True):
        self.finished = True
        try:
            if self.bar is not None:
                self.bar.progress(1.0, text=text or "Готово")
            if self.box is not None and hasattr(self.box, "update"):
                self.box.update(label=text or f"{self.title} · готово", state="complete" if ok else "error",
                                expanded=False)
        except Exception:
            pass


@contextmanager
def chain(title, total=None):
    status = getattr(st, "status", None)
    box = None
    if status is not None:
        try:
            box = status(title + "…", expanded=True)
        except TypeError:
            box = None
    if box is None:
        with st.spinner(title + "…"):
            steps = _Steps(None, title, total)
            yield steps
        return
    with box:
        steps = _Steps(box, title, total)
        try:
            yield steps
        except Exception:
            try:
                box.update(label=f"{title} · не вдалося", state="error", expanded=True)
            except Exception:
                pass
            raise
        else:
            if not steps.finished:
                steps.done()
