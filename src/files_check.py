"""Чи всі файли програми з одного архіву. Якщо частина лишилась стара, програма не падає з незрозумілою
помилкою («module … has no attribute …»), а каже, які саме файли замінити, і відкривається сама, щойно вони на місці."""
import hashlib
import os
import re
import sys
from pathlib import Path

# <список>
RELEASE = "2026-12-25i"
FILES = {
    "account": "820f02a205", "ads": "3944b0d50e", "ads_page": "c33157ff7c", "adstudio": "4756ac118a",
    "adstudio_ui": "228676946c", "applog": "fdcbf28162", "appsettings": "c5a1b6b001", "audiofix": "d094cdc433",
    "audiofp": "89cb1054cf", "audiopolish": "9eda5e3852", "audioserve": "3b1afa8687", "autostart": "cb87cfb816",
    "backup": "0f2078e180", "batchstudio": "172b7ea50f", "batchstudio_ui": "f401389b1d", "botconfig": "f98ca8c4eb",
    "captions": "4577dd1751", "chatbot": "8da7468b83", "confirm": "bec43557e6", "coverart": "475d2ad0b4",
    "desktop": "4b66fb0c10", "diagnostics": "2c11ed0f3a", "filesview": "d6a56186a4", "fsutil": "6f6f511161",
    "future_style": "0e875105aa", "globe_data": "0bb87d0a1a", "historystudio": "3b693a0bb4",
    "historystudio_ui": "f74682665c", "holidays": "0a54326435", "hotkeys": "0ccd01cd5f", "housekeeping": "10b1288cd9",
    "humanize": "ebbee65b05", "imagecards": "678bc1c572", "importer": "28b638266c", "insights": "99514887df",
    "jobs": "06a0436ef7", "lan": "c22385b983", "library": "7a79ab2cbb", "library_page": "823e5d8d6e",
    "lockscreen": "edee51e38f", "media": "336ab3be0a", "memo": "3acc2e6dd5", "mood": "1540cb5c5c",
    "moving": "2faeba0607", "names": "ef1475e3db", "new_page": "1ca103dffb", "newstudio": "8f89000731",
    "nlcmd": "1937cba699", "onboarding": "fc506fdaf5", "online": "ed611dc6f4", "palette": "62f22f3e6d",
    "panel": "bf87553066", "passport": "72d9d669df", "player_page": "b8e42e8c29", "playerbar": "45f87ade70",
    "playerstudio": "836fa3ab47", "polls": "621b9719ce", "poster": "2e4108d002", "power": "9997cfd3a3",
    "progress": "d35d308f61", "qrmini": "a4d56f8945", "questions": "d74574dac9", "queue_extras": "bfe2e2df2f",
    "queuestudio": "5a1e55c1b2", "queuestudio_ui": "620ef4e924", "queueutil": "8fc4ffddab", "quickpost": "adddc4ee82",
    "scheduler": "ae05d76e0a", "secretbox": "a724ba7028", "sender": "4372e18957", "settings_page": "36aee4f65b",
    "settingsstudio": "c20d6ad20a", "settingsstudio_ui": "18379041ae", "setup_page": "19352bd559",
    "soundpick": "e6830d08f3", "space_style": "0b30c860f4", "splash": "e36605ac65", "spotify": "4cac2c8d2e",
    "standbystudio": "434363ed70", "standbystudio_ui": "7d11ec3114", "stats": "9e829f8abd",
    "studio_style": "18ab7e8eec", "tagger": "67a8253d61", "target_ui": "e7c27090f5", "tg_schedule": "a217814bff",
    "tg_style": "1c3379ce4a", "tgbot_lite": "489f222eb6", "tglogin": "8a9c7e9f87", "tgrun": "9491ffb386",
    "tgview": "259e37ba73", "theme": "5676a5ad35", "today_page": "1c214664af", "todaystudio": "a8f1c3d74b",
    "tours": "39bfcc4a17", "trash": "b585223a2b", "ui": "798e2bed87", "undo": "ca93f6b6d2", "updater": "e53e05665a",
    "vacation": "9f209d8c77", "videosound": "15869d6ac6", "videotools": "598694e90d", "weekly": "b7cb0092cf",
    "whatsnew": "f11830f117",
}
# </список>

BASE = Path(__file__).resolve().parent
OK_FILE = BASE / ".files_ok"  # людина натиснула «Відкрити як є» для цього самого списку
CORE = {"scheduler", "sender", "poster", "queueutil", "tg_schedule", "stats", "appsettings", "botconfig", "fsutil"}
_CACHE = {}  # назва -> (час зміни, розмір, відбиток)


def _sig(path):
    """Відбиток файлу або None, якщо файлу немає чи він саме копіюється."""
    try:
        st_ = path.stat()
        hit = _CACHE.get(path.name)
        if hit and hit[:2] == (st_.st_mtime_ns, st_.st_size):
            return hit[2]
        sig = hashlib.sha1(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:10]
        _CACHE[path.name] = (st_.st_mtime_ns, st_.st_size, sig)
        return sig
    except OSError:
        return None


def old_files():
    """-> [назви .py, що не з цього архіву або яких бракує]."""
    try:
        m = re.search(r'VERSION = "([^"]+)"', (BASE / "whatsnew.py").read_text(encoding="utf-8"))
        if m and m.group(1) > RELEASE:
            return ["files_check.py"]  # решта новіша за цей список
    except OSError:
        pass
    return [f"{n}.py" for n, want in FILES.items() if _sig(BASE / f"{n}.py") != want]


def old_in_memory():
    """Файл на диску вже новий, а в пам'яті програми — ще попередній (її не перезапустили)."""
    seen = sys.__dict__.setdefault("_mlf_loaded", {})
    out = []
    for n in FILES:
        mod = sys.modules.get(n)
        if mod is None:
            seen.pop(n, None)
            continue
        sig = _sig(BASE / f"{n}.py")
        if n in seen and seen[n][0] == id(mod):
            if sig and seen[n][1] != sig:
                out.append(f"{n}.py")
        else:
            seen[n] = (id(mod), sig)
    return out


def _accepted(names):
    try:
        return OK_FILE.read_text(encoding="utf-8") == RELEASE + "|" + "|".join(names)
    except OSError:
        return False


_CSS = """<style>
[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }
.stApp { background: #04060b !important; color: #fff !important; font-family: 'Segoe UI', system-ui, sans-serif; }
[data-testid="stMainBlockContainer"], .main .block-container { max-width: 620px !important; padding-top: 14vh !important; }
.fc h1 { font-size: 1.7rem; font-weight: 600; letter-spacing: -.02em; margin: 0 0 .7rem; color: #fff; padding: 0; }
.fc p { color: #aeb7ca; line-height: 1.6; margin: 0 0 1rem; }
.fc ul { list-style: none; margin: 0 0 1.2rem; padding: .9rem 1.2rem; background: #101828; border: 1px solid rgba(130, 160, 215, .2); border-radius: 13px; }
.fc li { margin: .25rem 0; font-family: Consolas, monospace; font-size: .95rem; color: #fff; }
.stApp button { background: #1a2438 !important; border: 1px solid rgba(130, 160, 215, .3) !important; border-radius: 10px !important; min-height: 42px; }
.stApp button:hover { background: #243150 !important; } .stApp button p { color: #fff !important; font-weight: 500; }
.stApp button[kind="primary"] { background: #3d63f5 !important; border-color: #3d63f5 !important; }
</style>"""
_READY = ("<script>try { const B = parent.document.body; B.classList.add('mlf-ready', 'mlf-gone');"
          " if (parent.parent !== parent) parent.parent.postMessage('mlf-ready', '*'); } catch (e) {}</script>")


def gate(st):
    """Викликається на самому початку panel.py. Усе гаразд — нічого не робить."""
    if os.environ.get("MLF_NO_FILECHECK"):
        return
    names = old_files()
    memory = old_in_memory()  # викликаємо завжди: заразом запам'ятовує, з якої версії файлу завантажено кожен модуль
    if len(names) > len(FILES) * .8:  # не та папка — не заважаємо
        return
    if names:
        memory = []
    if not (names or memory) or st.session_state.get("files_ok") == (names or memory) or (names and _accepted(names)):
        return
    if names and not CORE & {n[:-3] for n in names}:
        try:  # пости мають виходити й тоді, коли біля комп'ютера нікого немає
            import scheduler

            scheduler.start_background()
        except Exception as e:
            print(f"files_check: планувальник не запущено: {e}")
    try:
        if st.query_params.get("warm") == "1":  # невидимий прогрів під заставкою: старі файли в пам'ять не беремо
            st.stop()
    except AttributeError:
        pass
    import html

    import streamlit.components.v1 as components

    shown = "".join(f"<li>{html.escape(n)}</li>" for n in (names or memory)[:14])
    rest = len(names or memory) - 14
    shown += f"<li>…і ще {rest}</li>" if rest > 0 else ""
    if names:
        text = ("<h1>Частина файлів — не з останнього архіву</h1><p>Розпакуй MusicLF.zip у папку "
                f"<b>{html.escape(str(BASE))}</b> і погодься на заміну. Ось що треба замінити:</p><ul>{shown}</ul>"
                "<p>Щойно файли будуть на місці, програма відкриється сама.</p>")
    else:
        text = ("<h1>Файли оновлено, потрібен перезапуск</h1><p>Програма ще працює з попередніми версіями файлів. "
                "Закрий її тут і відкрий знову.</p>")
    st.markdown(_CSS + f'<div class="fc">{text}</div>', unsafe_allow_html=True)
    components.html(_READY, height=0)
    a, b = st.columns(2)
    if memory and a.button("Закрити програму", key="fc_exit", type="primary", use_container_width=True):
        os._exit(0)
    if (b if memory else a).button("Відкрити як є", key="fc_open", use_container_width=True):
        st.session_state["files_ok"] = names or memory
        if names:
            try:
                OK_FILE.write_text(RELEASE + "|" + "|".join(names), encoding="utf-8")
            except OSError:
                pass
        st.rerun()

    def watch():
        mem = old_in_memory()
        if (old_files() or mem) != (names or memory):
            st.rerun()

    if hasattr(st, "fragment"):
        st.fragment(run_every=3)(watch)()
    st.stop()
