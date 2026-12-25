"""Статистика каналу: перегляди постів (через Telegram-акаунт), найкращі години, «Топ тижня»,
виконавці, тижні; а ще — прибрати опублікований пост з каналу і закріпити найкращий пост тижня."""
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import archive

MSGS_FILE = "msgs.json"
VIEWS_FILE = "views.json"
REMOVED_FILE = "removed.json"


def _read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def msgs(folder):
    """-> {"chat": …, "ids": […], "kinds": {…}} або None (пост вийшов до того, як програма це запам'ятовувала)."""
    data = _read(Path(folder) / MSGS_FILE)
    return data if data and data.get("ids") else None


def views_of(folder):
    data = _read(Path(folder) / VIEWS_FILE)
    return int(data["views"]) if data and "views" in data else None


def removed(folder):
    return (Path(folder) / REMOVED_FILE).exists()


# ---------------------------------------------------------------------
#  Перегляди
# ---------------------------------------------------------------------
def refresh(posts=None, days=21, limit=80):
    """Оновлює перегляди постів за `days` днів (по одному зверненню на канал). -> (оновлено, помилка або "")."""
    import stats
    import tg_schedule

    posts = posts if posts is not None else stats.published_posts()
    edge = datetime.now() - timedelta(days=days)
    todo = defaultdict(list)  # канал -> [(папка, [id])]
    for p in posts[:limit]:
        if p["dt"] < edge or removed(p["folder"]):
            continue
        m = msgs(p["folder"])
        if m:
            todo[m["chat"]].append((p["folder"], m["ids"]))
    done, err = 0, ""
    for chat, items in todo.items():
        try:
            got = tg_schedule.views(chat, [i for _, ids in items for i in ids])
        except Exception as e:
            err = str(e)
            continue
        now = datetime.now().isoformat(timespec="minutes")
        for folder, ids in items:
            vals = [got.get(i, 0) for i in ids]
            if vals:
                (Path(folder) / VIEWS_FILE).write_text(json.dumps({"views": max(vals), "at": now}), encoding="utf-8")
                archive.touched(folder)
                done += 1
    return done, err


def with_views(posts):
    return [(p, v) for p in posts for v in [archive.of(p)["views"]] if v is not None]


# ---------------------------------------------------------------------
#  Підсумки
# ---------------------------------------------------------------------
def best_hours(posts, min_posts=2):
    """52. -> [(година, середні перегляди, скільки постів)] від найкращої. Потрібно хоча б 2 пости на годину."""
    by = defaultdict(list)
    for p, v in with_views(posts):
        by[p["dt"].hour].append(v)
    rows = [(h, sum(vs) / len(vs), len(vs)) for h, vs in by.items() if len(vs) >= min_posts]
    return sorted(rows, key=lambda r: -r[1])


def top(posts, days=7, n=5, now=None):
    """53. Найкращі пости за `days` днів: [(пост, перегляди)]."""
    now = now or datetime.now()
    edge = now - timedelta(days=days)
    rows = [(p, v) for p, v in with_views(posts) if p["dt"] >= edge and not removed(p["folder"])]
    return sorted(rows, key=lambda r: -r[1])[:n]


def artists(posts, channel_artist="", n=10):
    """54. -> [(виконавець, скільки постів, середні перегляди або None)]."""
    import stats

    count, views = Counter(), defaultdict(list)
    for p in posts:
        d = archive.of(p)
        name = stats._artist_of(*d["tags"][0], d["songs"][0][:-4], channel_artist) if d["songs"] else ""
        if not name:
            continue
        count[name] += 1
        v = d["views"]
        if v is not None:
            views[name].append(v)
    return [(a, c, (sum(views[a]) / len(views[a])) if views[a] else None) for a, c in count.most_common(n)]


def weekly(posts, weeks=12, now=None):
    """55. -> [(понеділок тижня, постів, переглядів)] від найстарішого тижня до поточного."""
    now = now or datetime.now()
    start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = []
    for k in range(weeks - 1, -1, -1):
        a = start - timedelta(weeks=k)
        b = a + timedelta(weeks=1)
        mine = [p for p in posts if a <= p["dt"] < b]
        rows.append((a, len(mine), sum(archive.of(p)["views"] or 0 for p in mine)))
    return rows


def good_pairs(posts, n=6, factor=1.25, channel_artist=""):
    """97. Пари «відео + пісня», що зайшли краще за звичайне: [(назва відео, виконавці, перегляди)].
    Потрібно хоча б 4 пости з переглядами; «краще» — у factor разів вище медіани."""
    import passport
    import stats

    rows = [(p, v) for p, v in with_views(posts) if not removed(p["folder"])]
    if len(rows) < 4:
        return []
    vals = sorted(v for _, v in rows)
    median = vals[len(vals) // 2]
    out = []
    for p, v in sorted(rows, key=lambda r: -r[1]):
        if v < median * factor:
            break
        video = passport.video_name(p["folder"])
        if not video:
            continue
        arts = [a for a in (stats.real_artist(s, channel_artist) for s in sorted(Path(p["folder"]).glob("*.mp3"))) if a]
        if arts:
            out.append((video, sorted(set(arts)), v))
        if len(out) >= n:
            break
    return out


MONTHS = ["", "Січень", "Лютий", "Березень", "Квітень", "Травень", "Червень", "Липень", "Серпень", "Вересень",
          "Жовтень", "Листопад", "Грудень"]


def month(posts, state, year, mon, channel_artist=""):
    """96. Підсумки місяця: {"title", "posts", "views", "subs", "best_hour", "top": [(назва, перегляди)], "artists"}."""
    import stats

    mine = [p for p in posts if p["dt"].year == year and p["dt"].month == mon and not removed(p["folder"])]
    viewed = [(p, v) for p, v in with_views(mine)]
    hours = best_hours(mine, min_posts=2)
    subs = [(d, v) for d, v in subs_series(state) if d.startswith(f"{year:04d}-{mon:02d}")]
    arts = artists(mine, channel_artist, n=3)
    return {
        "title": f"{MONTHS[mon]} {year}",
        "posts": len(mine),
        "views": sum(v for _, v in viewed) if viewed else None,
        "subs": (subs[-1][1] - subs[0][1]) if len(subs) >= 2 else None,
        "subs_now": subs[-1][1] if subs else None,
        "best_hour": hours[0][0] if hours else None,
        "top": [(stats.summary(p["folder"]), v) for p, v in sorted(viewed, key=lambda r: -r[1])[:5]],
        "artists": [a for a, _, _ in arts],
    }


def ab_result(posts):
    """56. Підпис А чи Б: {"A": (постів з переглядами, середні перегляди), "B": (…)} або None, якщо даних немає."""
    out = {"A": [], "B": []}
    for p, v in with_views(posts):
        try:
            mark = (Path(p["folder"]) / ".caption_ab").read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if mark in out:
            out[mark].append(v)
    if not out["A"] and not out["B"]:
        return None
    return {k: (len(vs), round(sum(vs) / len(vs)) if vs else 0) for k, vs in out.items()}


def ab_verdict(res, min_posts=4):
    """Людською мовою: хто кращий або скільки ще чекати."""
    if not res:
        return "Ще немає опублікованих постів із підписами А/Б (і переглядами)."
    (na, va), (nb, vb) = res["A"], res["B"]
    head = f"А: {na} пост., у середньому {va} переглядів · Б: {nb} пост., у середньому {vb}."
    if min(na, nb) < min_posts:
        return head + f" Для висновку треба хоча б по {min_posts} пости кожного."
    if max(va, vb) == 0 or abs(va - vb) / max(va, vb) < 0.1:
        return head + " Різниця менша за 10% — підписи працюють однаково."
    win = "А" if va > vb else "Б"
    return head + f" Краще працює {win} (на {abs(va - vb) * 100 // max(1, min(va, vb))}%)."


def learn_pairs(posts=None, channel_artist=""):
    """97. Запам'ятати вдалі пари — «Пакетно» охочіше пропонуватиме такі поєднання. -> скільки."""
    import library
    import stats

    pairs = good_pairs(posts if posts is not None else stats.published_posts(), n=30,
                       channel_artist=channel_artist)
    for video, arts, _ in pairs:
        library.remember_pair(video, arts, good=True)
    return len(pairs)


def subs_series(state):
    """57. -> [(день, підписники)] за порядком днів."""
    subs = state.get("subs") or {}
    return [(d, int(v)) for d, v in sorted(subs.items())]


# ---------------------------------------------------------------------
#  Дії з опублікованим
# ---------------------------------------------------------------------
def remove_from_channel(folder):
    """18. Прибирає повідомлення поста з каналу (бот має бути адміністратором із правом видаляти)."""
    import tgrun

    m = msgs(folder)
    if not m:
        raise RuntimeError("для цього поста програма не знає повідомлень (він вийшов до оновлення)")

    async def go():
        bot = tgrun.bot()
        try:
            try:
                await bot.delete_messages(m["chat"], m["ids"])
            except AttributeError:  # старий aiogram — по одному
                for i in m["ids"]:
                    await bot.delete_message(m["chat"], i)
        finally:
            await bot.session.close()

    try:
        tgrun.run(go)
    except Exception as e:  # бот видаляє лише молодші за 48 год — старші прибирає акаунт
        try:
            import tg_schedule

            if not tg_schedule.status()[0]:
                raise e
            tg_schedule.delete_sent(m["chat"], m["ids"])
        except Exception as e2:
            if e2 is e:
                raise
            raise RuntimeError(f"бот: {e}; акаунт: {e2}")
    (Path(folder) / REMOVED_FILE).write_text(json.dumps({"at": datetime.now().isoformat(timespec="minutes")}),
                                             encoding="utf-8")
    archive.touched(folder)
    try:
        from applog import get_logger

        get_logger().info("Пост %s прибрано з каналу", Path(folder).name)
    except Exception:
        pass


KEEP_FILE = ".keep_in_channel"
AUTO_DEL_PER_RUN = 5


def auto_delete(settings, posts=None, now=None):
    """44. Пости, старші за N днів, — геть із каналу (крім позначених «не видаляти» й закріплених найкращих).
    За раз — до 5. -> скільки прибрано."""
    import stats

    days = int(settings.get("channel_delete_days", 0) or 0)
    if not days:
        return 0
    now = now or datetime.now()
    n = 0
    for p in sorted(posts if posts is not None else stats.published_posts(), key=lambda x: x["dt"]):
        if n >= AUTO_DEL_PER_RUN or now - p["dt"] < timedelta(days=days):
            break
        f = Path(p["folder"])
        if removed(f) or (f / KEEP_FILE).exists() or (f / ".pinned_best").exists() or not msgs(f):
            continue
        try:
            remove_from_channel(f)
            n += 1
            try:
                import passport

                passport.add(f, f"прибрано з каналу через {days} дн. (автоматично)")
            except Exception:
                pass
        except Exception as e:
            (f / KEEP_FILE).write_text(f"не вдалося: {e}"[:300], encoding="utf-8")  # не пробуємо щогодини
            archive.touched(f)
            from applog import get_logger

            get_logger().warning("Автовидалення поста %s: %s", f.name, e)
    return n


def pin_best_of_week(posts=None, now=None):
    """46. Закріплює найкращий пост тижня (перше повідомлення поста). -> текст або ""."""
    import stats
    import tgrun

    best = top(posts if posts is not None else stats.published_posts(), days=7, n=1, now=now)
    if not best:
        return ""
    p, v = best[0]
    m = msgs(p["folder"])
    if not m:
        return ""

    async def go():
        bot = tgrun.bot()
        try:
            await bot.pin_chat_message(m["chat"], m["ids"][0], disable_notification=True)
        finally:
            await bot.session.close()

    tgrun.run(go)
    try:  # закріплений найкращий — автовидалення його не чіпає
        (Path(p["folder"]) / ".pinned_best").write_text(datetime.now().strftime("%Y-%m-%d"), encoding="utf-8")
        archive.touched(p["folder"])
    except OSError:
        pass
    return f"📌 Закріплено найкращий пост тижня ({p['dt']:%d.%m}, {v} переглядів)"
