"""Те, що стає MusicLF-PC.exe: маленький запускач. Сама програма — у файлах поруч (native/ і *.py),
тож для оновлень exe перезбирати не треба."""
import os
import runpy
import sys
import traceback
from pathlib import Path

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent


def _say(text):
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, "Music L.F.", 0x10)
    except Exception:
        print(text)


def run():
    main = ROOT / "native" / "main.py"
    if not main.exists():
        _say(f"Не знайдено {main}.\n\nПоклади MusicLF-PC.exe у папку програми — ту, де лежать panel.py і папка native.")
        return 1
    sys.path.insert(0, str(ROOT))
    try:
        runpy.run_path(str(main), run_name="__main__")
    except SystemExit as e:
        return e.code or 0
    except BaseException:
        text = traceback.format_exc()
        try:
            with open(ROOT / "native.log", "a", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass
        _say("Програма не запустилась:\n\n" + text[-900:] + "\n\nПовний текст — у файлі native.log.")
        return 1
    return 0


if __name__ == "__main__":
    os.environ["MLF_NATIVE"] = "1"
    sys.exit(run())
