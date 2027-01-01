"""Справжні процеси Music L.F. з тимчасовою папкою, без розкладу та мережі."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def launch():
    sys.path.insert(0, str(Path.cwd()))
    import tgbot_lite
    tgbot_lite.install()
    import entry
    import online
    import bridge
    import desktop
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    child = "--again" in sys.argv
    case = os.environ["TEST_RESTART"]

    def mark(event):
        with open("events", "a", encoding="ascii") as out:
            out.write(("child " if child else "old ") + event + "\n")

    def observe(window, *_):
        if window.property("observed"):
            return
        window.setProperty("observed", True)
        window.visibleChanged.connect(lambda on: mark("show" if on else "hide"))
        def first_frame():
            window.frameSwapped.disconnect(first_frame)
            mark("frame")

        window.frameSwapped.connect(first_frame)

    def watch(found, notice, restart, busy):
        def start():
            app = QApplication.instance()
            engine, br = app._keep[:2]
            window = engine.rootObjects()[0]
            if child:
                assert window.isVisible() == (case != "hidden")
                assert bool(window.property("locked")) == (case == "locked")
                assert not br.restarting
                mark("ready")
                QTimer.singleShot(150, app.quit)
            else:
                online.ST.update(stage="done")

                def error(text, kind):
                    if kind == "error":
                        assert window.isVisible() and not br.restarting and not online.ST["stage"]
                        mark("recovered")
                        app.quit()

                br.notice.connect(error)
                restart()
                restart()  # подвійне натискання

        QTimer.singleShot(200, start)

    if child and case == "failure":
        mark("failed")
        return 1
    entry._dark_title = observe
    entry._start_engine = lambda *_: mark("engine")
    desktop.global_hotkey = lambda *_: None
    online.watch = watch
    info = bridge.info
    bridge.info = lambda: dict(info(), setup=False, news=[], pin=case == "locked" or (case == "bad_ui" and not child), start="today")
    if case == "busy" and not child:
        def working():
            if not Path("events").exists() or "child frame" not in Path("events").read_text():
                return False
            if "old waited" in Path("events").read_text():
                return False
            mark("waited")
            return True
        online.working = working
    return entry.main()


def run(case):
    src = Path(__file__).resolve().parents[1] / "src"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "src"
        shutil.copytree(src, folder, ignore=shutil.ignore_patterns("__pycache__", "*.json", "*.log", "*.pid", "queue", "updates", "done", "music"))
        native = folder / "native"
        (native / "main.py").rename(native / "entry.py")
        shutil.copyfile(__file__, native / "main.py")
        if case == "bad_ui":
            # Лише у дочірньому процесі відсутня початкова сторінка.
            (native / "Today.qml").unlink()
        env = dict(os.environ, APPDATA=tmp, XDG_CONFIG_HOME=tmp, MLF_ACCOUNT_DIR=tmp,
                   MLF_NATIVE="1", MLF_TRAY="1", QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software", TEST_RESTART=case)
        cmd = [sys.executable, "native/main.py"] + (["--hidden"] if case == "hidden" else [])
        r = subprocess.run(cmd, cwd=folder, env=env, capture_output=True, timeout=50)
        assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
        trace = (folder / "events").read_text().splitlines()
        print(case, trace, flush=True)
        if case in ("failure", "bad_ui"):
            assert "old recovered" in trace and "old hide" not in trace and "child engine" not in trace
            return
        assert trace.count("child ready") == trace.count("child engine") == 1, r.stderr.decode(errors="replace")
        if case == "hidden":
            assert all("show" not in line for line in trace)
        else:
            assert trace.index("child frame") < trace.index("old hide") < trace.index("child engine")
            if case == "busy":
                assert trace.index("old waited") < trace.index("old hide")


if __name__ == "__main__":
    if os.environ.get("TEST_RESTART"):
        sys.exit(launch())
    for scenario in ("normal", "locked", "hidden", "busy", "failure", "bad_ui"):
        run(scenario)
