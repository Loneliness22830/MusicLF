# Рецепт збірки MusicLF-PC.exe (його запускає build_pc.bat). Беремо з Qt лише потрібне: без браузера, 3D, діаграм тощо.
import ast
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(SPECPATH).resolve()
ROOT = HERE.parent
OLD_ONLY = {"streamlit", "webview", "pystray", "clr", "aiogram", "aiohttp"}  # це потрібно лише старій програмі
own = {p.stem for p in ROOT.glob("*.py")} | {p.stem for p in HERE.glob("*.py")}


def imports(path):
    """Усі імпорти файлу (файли програми лежать поруч з exe, тож сам PyInstaller їх не бачить)."""
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            yield from (a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            yield n.module
            yield from (f"{n.module}.{a.name}" for a in n.names if a.name[:1].islower())


def exists(name):
    """Чи це справді модуль (а не функція з модуля, як urllib.parse.quote)."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


need = set()
for f in [*ROOT.glob("*.py"), *HERE.glob("*.py")]:
    need |= {m for m in imports(f) if m.split(".")[0] not in own | OLD_ONLY}
# стандартна бібліотека Python — уся, крім зайвого: майбутнім оновленням може знадобитись будь-що
skip = {"test", "tkinter", "idlelib", "turtle", "turtledemo", "lib2to3", "ensurepip", "venv", "antigravity", "this", "pydoc_data", "distutils"}
need |= {m for m in sys.stdlib_module_names if m not in skip and not m.startswith("_")}
need |= {"logging.handlers", "email.mime.text", "xml.etree.ElementTree", "mutagen.mp3", "mutagen.id3", "mutagen.easyid3", "mutagen.mp4", "concurrent.futures",
         "importlib.metadata", "certifi", "numpy", "telethon", "telethon.sync", "cryptg", "PIL.Image", "PIL.ImageDraw", "PIL.ImageFont", "PIL.ImageFilter", "PIL.WebPImagePlugin", "PIL.PngImagePlugin", "PIL.JpegImagePlugin", "hachoir",
         "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtMultimedia", "PySide6.QtSvg", "PySide6.QtOpenGL"}
need = {m for m in need if exists(m)}

a = Analysis([str(HERE / "start.py")], pathex=[], hiddenimports=sorted(need),
             excludes=sorted(OLD_ONLY | own - {"start"} | {"tkinter", "cv2", "matplotlib", "pandas", "scipy", "IPython", "pytest", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtPdf", "PySide6.Qt3DCore"}))

QML = ("QtQml/", "QtCore/", "QtMultimedia/", "QtQuick/Shapes/", "QtQuick/Effects/", "QtQuick/Window/")
LIBS = {"Core", "Gui", "Widgets", "Network", "Qml", "QmlModels", "QmlWorkerScript", "QmlMeta", "QmlCore", "QmlLocalStorage", "Quick", "QuickShapes", "QuickShapesDesignHelpers", "QuickEffects", "Svg", "Multimedia", "MultimediaQuick",
        "OpenGL", "Concurrent", "DBus", "XcbQpa", "EglFSDeviceIntegration", "FFmpegStub-crypto", "FFmpegStub-ssl", "FFmpegStub-va", "FFmpegStub-va-drm", "FFmpegStub-va-x11"}
PLUG = ("platforms/", "imageformats/", "iconengines/", "multimedia/", "styles/", "xcbglintegrations/", "platforminputcontexts/")


def keep(entry):
    dest = str(entry[0]).replace("\\", "/")
    low = dest.lower()
    if re.search(r"(^|/)(api-ms-win-.*|ucrtbase|icuuc|icuin|icudt\w*|icuuc\d+)\.dll$", low):
        return False  # це частини самої Windows 10/11
    if "pyside6" not in low:
        return not re.search(r"(^|/)(libQt6|Qt6)", dest) or _lib(dest)
    if "/translations/" in low or "opengl32sw" in low or "/webengine" in low or low.endswith((".pyi", ".qmltypes")):
        return False
    m = re.search(r"/qml/(.*)$", dest)
    if m:
        rest = m.group(1)
        if "/designer/" in rest or "Quick3D" in rest:
            return False
        return rest.startswith(QML) or re.fullmatch(r"QtQuick/[^/]+", rest) is not None
    m = re.search(r"/plugins/(.*)$", dest)
    if m:
        return m.group(1).startswith(PLUG) and "pdf" not in m.group(1).lower() and "virtualkeyboard" not in m.group(1).lower()
    return _lib(dest)


def _lib(dest):
    name = dest.rsplit("/", 1)[-1]
    m = re.match(r"(?:lib)?Qt6([\w-]+?)(?:\.dll|\.so.*|\.abi3.*)?$", name)
    return m.group(1) in LIBS if m else True


a.binaries = [e for e in a.binaries if keep(e)]
a.datas = [e for e in a.datas if keep(e)]
pyz = PYZ(a.pure)
icon = HERE / "icon.ico"
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="MusicLF-PC", console=False, upx=False,
          icon=str(icon) if icon.exists() else None, contents_directory="pc_files")
coll = COLLECT(exe, a.binaries, a.datas, name="MusicLF-PC", upx=False)
