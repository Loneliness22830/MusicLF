"""«Відпустка» одним кліком: пости з папок на N днів уперед і (якщо налаштовано) все заплановане —
у Telegram, щоб виходило навіть із вимкненим комп'ютером."""
from datetime import datetime, timedelta


def preview(settings, days):
    """-> (план постів, скільки вже заплановано в черзі на ці дні, чи готовий Telegram)."""
    import library
    from poster import list_queue
    from scheduler import get_schedule

    plan = library.week_plan(settings, days=days)
    edge = datetime.now() + timedelta(days=days)
    queued = sum(1 for f in list_queue() if (get_schedule(f) or edge + timedelta(1)) <= edge)
    try:
        import tg_schedule

        tg_ok = bool(tg_schedule.status()[0])
    except Exception:
        tg_ok = False
    return plan, queued, tg_ok


def prepare(settings, days, push_tg=True, on_step=None):
    """Створює пости й передає заплановане в Telegram. -> текст-підсумок."""
    import library
    from poster import list_queue
    from queueutil import renumber_queue
    from scheduler import get_schedule

    plan = library.week_plan(settings, days=days)
    created, errors = library.create_posts(plan, on_step=on_step) if plan else ([], [])
    text = [f"створено постів: {len(created)}"]
    if push_tg:
        try:
            import tg_schedule

            if tg_schedule.status()[0]:
                edge = datetime.now() + timedelta(days=days)
                todo = [(f, get_schedule(f)) for f in list_queue() if get_schedule(f) and get_schedule(f) <= edge]
                sent = 0
                for n, (f, dt) in enumerate(todo, 1):
                    if on_step:
                        on_step(f"У Telegram: {n} з {len(todo)}")
                    try:
                        tg_schedule.push_post(f, dt, renumber=False)
                        sent += 1
                    except Exception as e:
                        errors.append(f"пост {f.name}: {e}")
                renumber_queue()
                text.append(f"передано в Telegram: {sent}")
        except Exception as e:
            errors.append(f"Telegram: {e}")
    if errors:
        text.append("не вдалося: " + "; ".join(str(x) for x in errors[:3]))
    return ", ".join(text)
