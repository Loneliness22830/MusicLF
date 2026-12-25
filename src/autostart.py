"""Автозапуск панелі разом з Windows (скрипт у папці «Автозавантаження»).

У папку «Автозавантаження» кладеться лише маленький скрипт MusicLF_panel.vbs,
який запускає MusicLF.exe з папки панелі. Самого exe там бути не повинно:
MusicLF.exe працює лише поруч зі своєю папкою _internal, тож його копія в
«Автозавантаженні» при кожному вході в Windows показує помилку
«Failed to load Python DLL ... _internal\\python3xx.dll».
"""
import os
import sys
from pathlib import Path

NAME = "MusicLF_panel.vbs"


def supported():
    return os.name == "nt" and bool(os.environ.get("APPDATA"))


def startup_dir():
    return (
        Path(os.environ["APPDATA"])
        / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
    )


def script_path():
    return startup_dir() / NAME


def is_enabled():
    return supported() and script_path().exists()


def is_mine():
    """Чи запускає автозапуск саме цю програму (стара і нова мають один скрипт — двох одночасно не буде)."""
    try:
        text = script_path().read_text(encoding="utf-16")
    except (OSError, UnicodeError):
        return False
    return Path(sys.executable).name.lower() in text.lower()


def _inside(path, folder):
    try:
        Path(path).resolve().relative_to(Path(folder).resolve())
        return True
    except (ValueError, OSError):
        return False


def stray_files():
    """Зайві копії програми в «Автозавантаженні» (вони й дають помилку з python3xx.dll)."""
    if not supported():
        return []
    try:
        return sorted(
            p for p in startup_dir().iterdir()
            if p.is_file() and p.suffix.lower() == ".exe" and "musiclf" in p.name.lower()
        )
    except OSError:
        return []


def remove_stray():
    """Прибирає копії MusicLF*.exe з «Автозавантаження». Повертає список прибраних назв.
    Чіпає лише exe з «MusicLF» у назві: ярлики (.lnk) і чужі програми лишаються."""
    removed = []
    for p in stray_files():
        try:
            p.unlink()
            removed.append(p.name)
        except OSError:
            pass
    return removed


def _check_exe(exe):
    """MusicLF.exe можна ставити в автозапуск, лише якщо він лежить у папці панелі."""
    exe = Path(exe)
    if supported() and _inside(exe, startup_dir()):
        raise RuntimeError(
            "Цю копію MusicLF.exe запущено з папки «Автозавантаження». Запусти MusicLF.exe "
            "з папки панелі (поруч із panel.py і папкою _internal) і ввімкни автозапуск там."
        )
    if not any((exe.parent / d).is_dir() for d in ("_internal", "pc_files")):
        raise RuntimeError(
            f"Поруч із {exe.name} немає папки _internal, тож при вході в Windows він не запуститься. "
            "Запусти MusicLF.exe з тієї папки, куди його поклав build_exe.bat."
        )


def _q(s):
    return str(s).replace('"', '""')  # екранування лапок у VBScript


def build_script(panel_path, open_browser=True, port=8501):
    """open_browser=True: після запуску показати панель (вікно програми або браузер)."""
    panel_path = Path(panel_path)
    frozen = getattr(sys, "frozen", False)
    if frozen:  # запущено з MusicLF.exe: Python окремо немає, вікно відкриває сама програма
        target = Path(sys.executable)
        cmd = f'"{target}" --port {port}' + ("" if open_browser else " --hidden")
    else:
        target = Path(sys.executable)
        cmd = (
            f'"{target}" -m streamlit run "{panel_path}" '
            f"--server.headless true --server.port {port}"
        )
    # 0 = без вікна; для програми з вікном потрібен звичайний режим (1)
    style = 1 if frozen and open_browser else 0
    # Якщо панель перенесли або видалили, скрипт тихо нічого не робить
    # (без вікон з помилками при кожному вході в Windows).
    lines = [
        'Set sh = CreateObject("WScript.Shell")',
        'Set fso = CreateObject("Scripting.FileSystemObject")',
        f'If fso.FileExists("{_q(target)}") And fso.FileExists("{_q(panel_path)}") Then',
        f'  sh.CurrentDirectory = "{_q(panel_path.parent)}"',
        f'  sh.Run "{_q(cmd)}", {style}, False',
    ]
    if open_browser and not frozen:
        lines += ["  WScript.Sleep 7000", f'  sh.Run "http://localhost:{port}"']
    lines.append("End If")
    return "\r\n".join(lines) + "\r\n"


def enable(panel_path, open_browser=True, port=8501):
    if not supported():
        raise RuntimeError("Автозапуск підтримується лише у Windows.")
    if getattr(sys, "frozen", False):
        _check_exe(sys.executable)
    startup_dir().mkdir(parents=True, exist_ok=True)
    # UTF-16 щоб шляхи з кирилицею читалися правильно
    script_path().write_text(build_script(panel_path, open_browser, port), encoding="utf-16")


def disable():
    if supported():
        script_path().unlink(missing_ok=True)


def desktop_shortcut(page, label):
    """Ярлик на робочому столі, що відкриває програму одразу на сторінці page. -> назва ярлика."""
    import subprocess
    import tempfile

    if not supported():
        raise RuntimeError("Ярлики підтримуються лише у Windows.")
    if not getattr(sys, "frozen", False):
        raise RuntimeError("ярлик створюється для MusicLF.exe — запусти панель через програму, а не start_panel.bat")
    exe = Path(sys.executable)
    name = f"Music L.F. — {label}.lnk"
    vbs = "\r\n".join([
        'Set sh = CreateObject("WScript.Shell")',
        f'p = sh.SpecialFolders("Desktop") & "\\{_q(name)}"',
        "Set l = sh.CreateShortcut(p)",
        f'l.TargetPath = "{_q(exe)}"',
        f'l.Arguments = "--page {_q(page)}"',
        f'l.WorkingDirectory = "{_q(exe.parent)}"',
        f'l.IconLocation = "{_q(exe)},0"',
        f'l.Description = "Music L.F.: {_q(label)}"',
        "l.Save",
    ]) + "\r\n"
    tmp = Path(tempfile.gettempdir()) / "musiclf_shortcut.vbs"
    tmp.write_text(vbs, encoding="utf-16")
    try:
        r = subprocess.run(["cscript", "//nologo", str(tmp)], capture_output=True, text=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        tmp.unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "не вдалося створити ярлик").strip()[-300:])
    return name
