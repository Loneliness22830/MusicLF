"""Маленький локальний сервер файлів для плеєра: віддає пісні й обкладинки за випадковими токенами
(лише ті файли, які плеєр сам зареєстрував), з підтримкою перемотування (HTTP Range).

Streamlit не вміє віддавати довгий список файлів плеєру без завантаження їх у пам'ять — тому окремий
сервер. Слухає лише цей ПК, а якщо ввімкнено «Панель з телефону» — і домашню мережу.
"""
import mimetypes
import os
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_FILES = {}  # токен -> шлях
_BY_PATH = {}  # шлях -> токен (щоб адреси були сталі між перемальовуваннями)
_SRV = {"srv": None, "port": 0, "host": ""}
_LOCK = threading.Lock()
CHUNK = 256 * 1024
KEY = secrets.token_urlsafe(18)  # дії з файлами (⋯ у плеєрі) — лише зі сторінок, які знають цей ключ
_ACTIONS = {}  # назва -> функція(шлях) -> (ok, повідомлення)


_JSON = {}  # назва -> fn(dict) -> dict  (POST /j/<ключ>/<назва>, тіло — JSON)


def on_json(name, fn):
    """Реєструє JSON-обробник для сторінок програми (напр. «Пакетно»)."""
    _JSON[name] = fn


PICKS = {}  # вибір звуку у вікні «Обрати звук»: контекст -> {"path", "mode"}


def on_action(name, fn, query=False):
    """Реєструє дію для меню «⋯» у плеєрі: fn(шлях) -> (ok, повідомлення);
    query=True — fn(шлях, параметри з адреси ?c=…&m=…)."""
    _ACTIONS[name] = (fn, query)


def _pick(path, q):
    ctx = (q.get("c") or [""])[0]
    if not ctx:
        return False, "немає контексту"
    PICKS[ctx] = {"path": path, "mode": (q.get("m") or ["chorus"])[0]}
    return True, "обрано"


def take_pick(ctx):
    """-> {"path", "mode"} або None (і забуває вибір)."""
    return PICKS.pop(ctx, None)


def register(path):
    """-> токен для файлу (той самий для того самого шляху)."""
    key = str(Path(path).resolve())
    with _LOCK:
        tok = _BY_PATH.get(key)
        if tok is None:
            tok = secrets.token_urlsafe(12)
            _BY_PATH[key] = tok
            _FILES[tok] = key
        return tok


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # тиша в консолі
        pass

    def _send(self, head_only):
        m = re.fullmatch(r"/f/([\w-]{8,40})(?:/[^/]*)?", self.path.split("?", 1)[0])
        path = _FILES.get(m.group(1)) if m else None
        if not path or not os.path.isfile(path):
            self.send_error(404)
            return
        size = os.path.getsize(path)
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        status = 200
        if rng:
            mm = re.match(r"bytes=(\d*)-(\d*)", rng)
            if mm:
                if mm.group(1):
                    start = int(mm.group(1))
                    end = int(mm.group(2)) if mm.group(2) else size - 1
                elif mm.group(2):  # останні N байт
                    start = max(0, size - int(mm.group(2)))
                end = min(end, size - 1)
                if start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                status = 206
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "private, max-age=3600")
        self.end_headers()
        if head_only:
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(CHUNK, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # плеєр перемотав чи закрили сторінку

    def do_GET(self):  # noqa: N802
        self._send(False)

    def _json(self, code, data):
        import json

        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _do_json(self, key, name):
        import json

        if not secrets.compare_digest(key, KEY):
            return self._json(403, {"ok": False, "msg": "немає доступу"})
        fn = _JSON.get(name)
        if fn is None:
            return self._json(404, {"ok": False, "msg": "невідома дія"})
        data = {}
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 30_000_000)  # картинка реклами — у base64
            data = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
            return self._json(200, fn(data))
        except Exception as e:  # помилку бачить людина на сторінці; у журнал — попередженням (без сповіщення Windows)
            page = {"qs": "Черга", "bs": "Пакетно", "fv": "Провідник", "as": "Реклама", "hs": "Історія",
                    "ss": "Налаштування", "sb": "Очікування"}.get(name, name)
            op = data.get("op") if isinstance(data, dict) else ""
            try:
                from applog import get_logger

                get_logger().warning("%s: дія «%s» не вдалася — %s", page, op or "?", e, exc_info=True)
            except Exception:
                pass
            return self._json(200, {"ok": False, "msg": f"Не вдалося: {e}"})

    def do_POST(self):  # noqa: N802  — /a/<ключ>/<дія>/<токен> або /j/<ключ>/<назва>
        import json
        from urllib.parse import parse_qs

        url, _, qs = self.path.partition("?")
        mj = re.fullmatch(r"/j/([\w-]{10,40})/(\w{1,20})", url)
        if mj:
            return self._do_json(mj.group(1), mj.group(2))
        m = re.fullmatch(r"/a/([\w-]{10,40})/(\w{1,20})/([\w-]{8,40})", url)
        ok, msg, code = False, "невідома дія", 404
        if m and secrets.compare_digest(m.group(1), KEY):
            (fn, wants_q), path = _ACTIONS.get(m.group(2), (None, False)), _FILES.get(m.group(3))
            if fn and path:
                try:
                    ok, msg = fn(path, parse_qs(qs)) if wants_q else fn(path)
                    code = 200
                except Exception as e:  # повідомлення — людині в плеєрі
                    ok, msg, code = False, str(e), 200
        elif m:
            msg, code = "немає доступу", 403
        body = json.dumps({"ok": bool(ok), "msg": msg}, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):  # noqa: N802
        self._send(True)


_ACTIONS["pick"] = (_pick, True)


def ensure(lan=False):
    """Запускає сервер (раз). -> порт. lan=True — доступний і з домашньої мережі (для телефона)."""
    host = "0.0.0.0" if lan else "127.0.0.1"
    with _LOCK:
        if _SRV["srv"] is not None and _SRV["host"] == host:
            return _SRV["port"]
        if _SRV["srv"] is not None:
            try:
                _SRV["srv"].shutdown()
            except Exception:
                pass
        srv = ThreadingHTTPServer((host, 0), _Handler)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, name="mlf-audio", daemon=True).start()
        _SRV.update(srv=srv, port=srv.server_address[1], host=host)
        return _SRV["port"]
