"""Секрети: токен бота на диску — зашифрований засобами Windows (DPAPI: розшифрувати може лише цей
користувач на цьому комп'ютері), повна резервна копія — під паролем; токен ніколи не потрапляє в журнали."""
import base64
import hashlib
import hmac
import os
import re
import sys

PREFIX = "dpapi:"
TOKEN_RE = re.compile(r"(?<!\d)\d{6,}:[A-Za-z0-9_-]{30,}")  # і всередині «…/bot123:…/»


# ---------------------------------------------------------------------
#  74. Токен на диску
# ---------------------------------------------------------------------
def _blob(data):
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    return BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf, BLOB


def _dpapi(data, encrypt):
    import ctypes

    blob_in, _keep, BLOB = _blob(data)
    blob_out = BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if encrypt else ctypes.windll.crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(blob_in), None, None, None, None, 0x01, ctypes.byref(blob_out))  # 0x01: без вікон
    if not ok:
        raise OSError("DPAPI")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


def can_protect():
    return sys.platform == "win32"


def protect(text):
    """Текст -> «dpapi:…» (лише Windows). Деінде — повертає як є."""
    if not text or not can_protect():
        return text
    return PREFIX + base64.b64encode(_dpapi(text.encode("utf-8"), True)).decode("ascii")


def unprotect(value):
    """«dpapi:…» -> текст; звичайний текст -> як є; не вдалося (інший комп'ютер/користувач) -> ""."""
    if not value or not str(value).startswith(PREFIX):
        return value or ""
    if not can_protect():
        return ""
    try:
        return _dpapi(base64.b64decode(value[len(PREFIX):]), False).decode("utf-8")
    except Exception:
        return ""


# ---------------------------------------------------------------------
#  76. Токен ніколи в журналах
# ---------------------------------------------------------------------
def mask(text):
    return TOKEN_RE.sub(lambda m: m.group(0).split(":")[0][:3] + "…:***", str(text))


# ---------------------------------------------------------------------
#  77. Пароль на повну копію (шифр: SHA-256 у режимі лічильника + HMAC; ключ — PBKDF2 від пароля)
# ---------------------------------------------------------------------
MAGIC = b"MLFENC1"


def _keys(password, salt):
    k = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000, dklen=64)
    return k[:32], k[32:]


def _stream(key, nonce, n):
    out, counter = bytearray(), 0
    while len(out) < n:
        out += hashlib.sha256(key + nonce + counter.to_bytes(8, "big")).digest()
        counter += 1
    return bytes(out[:n])


def _xor(a, b):
    if not a:
        return b""
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")


def encrypt(data, password):
    salt, nonce = os.urandom(16), os.urandom(16)
    k_enc, k_mac = _keys(password, salt)
    ks = _stream(k_enc, nonce, len(data))
    body = _xor(data, ks)
    tag = hmac.new(k_mac, MAGIC + salt + nonce + body, hashlib.sha256).digest()
    return MAGIC + salt + nonce + tag + body


def is_encrypted(data):
    return data[:len(MAGIC)] == MAGIC


def decrypt(blob, password):
    """-> байти; ValueError, якщо пароль не той або файл пошкоджено."""
    if not is_encrypted(blob):
        return blob
    m = len(MAGIC)
    salt, nonce, tag, body = blob[m:m + 16], blob[m + 16:m + 32], blob[m + 32:m + 64], blob[m + 64:]
    k_enc, k_mac = _keys(password or "", salt)
    if not hmac.compare_digest(tag, hmac.new(k_mac, MAGIC + salt + nonce + body, hashlib.sha256).digest()):
        raise ValueError("пароль не той (або файл пошкоджено)")
    ks = _stream(k_enc, nonce, len(body))
    return _xor(body, ks)


# ---------------------------------------------------------------------
#  75. PIN на панель
# ---------------------------------------------------------------------
def pin_hash(pin, salt=None):
    salt = salt or os.urandom(8).hex()
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', str(pin).encode(), salt.encode(), 100_000).hex()}"


def pin_ok(pin, stored):
    try:
        salt, _ = stored.split("$", 1)
    except (AttributeError, ValueError):
        return False
    return hmac.compare_digest(pin_hash(pin, salt), stored)
