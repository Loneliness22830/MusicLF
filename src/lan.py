"""71. Панель з телефону в домашній мережі (Wi-Fi): адреса, QR-код, чи відкрито доступ."""
import json
import socket

from poster import BASE


def lan_ip():
    """IP цього ПК у локальній мережі (напр. 192.168.1.23) або ""."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # нічого не надсилається: лише вибір мережевої карти
            ip = s.getsockname()[0]
    except OSError:
        return ""
    return "" if ip.startswith("127.") else ip


def wanted(base=BASE):
    """Чи ввімкнено доступ з телефону (читається й лаунчером, до старту панелі)."""
    try:
        s = json.loads((base / "settings.json").read_text(encoding="utf-8"))
        return bool(s.get("lan_access")) and bool(s.get("pin_hash"))
    except (OSError, ValueError, AttributeError):
        return False


def server_args(base=BASE):
    """Аргументи Streamlit: без доступу з телефону — панель слухає лише цей ПК."""
    return [] if wanted(base) else ["--server.address=localhost"]


def is_open(address):
    """Чи сервер зараз приймає з'єднання з мережі (за його налаштуванням server.address)."""
    return str(address or "").strip() in ("", "0.0.0.0", "::")


def url(port, ip=None):
    ip = ip if ip is not None else lan_ip()
    return f"http://{ip}:{port}" if ip else ""
