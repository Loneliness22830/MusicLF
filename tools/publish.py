"""Випуск нової версії: python tools/publish.py <папка з файлами програми> <закритий ключ .pem> [--needs модуль ...]

Збирає updates/<версія>.zip з усіма файлами програми, оновлює latest.json (підписаний опис, який читає програма)
і кладе ті самі файли в src/. Версія й список змін беруться з whatsnew.py. Закритий ключ у репозиторій не потрапляє.
"""
import argparse
import base64
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ZIPS = 6  # скільки останніх архівів лишати
SECRET = re.compile(rb"\b\d{8,10}:[A-Za-z0-9_-]{35}\b|PRIVATE KEY-----|api_hash\s*=\s*['\"][0-9a-f]{32}")
SOURCE_ONLY = {"installer.iss", "make_installer.bat"}  # потрібні лише для збірки інсталятора


def files(app, name_ok):
    out = {}
    for f in sorted([*app.glob("*"), *(app / "native").rglob("*")]):
        rel = f.relative_to(app).as_posix()
        if f.is_file() and (name_ok(rel) or rel in SOURCE_ONLY) and rel != "tg_config.py":
            raw = f.read_bytes()
            if SECRET.search(raw):
                sys.exit(f"СТОП: у файлі {rel} є щось схоже на токен чи ключ")
            out[rel] = raw
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("app", type=Path)
    a.add_argument("key", type=Path)
    a.add_argument("--needs", nargs="*", default=[], help="модулі, без яких версія не працює (їх додає лише новий інсталятор)")
    a.add_argument("--instead", nargs="*", default=[], help="версії, зміни яких замінила ця (їхні пункти більше не показуються)")
    a = a.parse_args()
    updater = (a.app / "updater.py").read_text(encoding="utf-8")
    pattern = "".join(re.findall(r'r"([^"]*)"', updater[updater.index("NAME_RE"):updater.index("PROTECTED")]))
    got = files(a.app, re.compile(pattern).match)
    news = got["whatsnew.py"].decode("utf-8")
    space = {}
    exec(compile(news[news.index("VERSION ="):news.index("TITLE =")], "whatsnew", "exec"), space)
    version, items = space["VERSION"], [t for _, t in space["ITEMS"]]
    feed = REPO / "latest.json"
    old = json.loads(json.loads(feed.read_text(encoding="utf-8"))["data"]) if feed.exists() else {"version": "", "news": []}
    if version < old["version"]:
        sys.exit(f"СТОП: {version} старіша за опубліковану {old['version']}")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel, raw in got.items():
            if rel not in SOURCE_ONLY:
                z.writestr(zipfile.ZipInfo(rel, (2026, 1, 1, 0, 0, 0)), raw, zipfile.ZIP_DEFLATED)
    blob = buf.getvalue()
    (REPO / "updates").mkdir(exist_ok=True)
    name = f"updates/{version}.zip"
    if (REPO / name).exists() and (REPO / name).read_bytes() != blob:
        sys.exit(f"СТОП: {name} уже опубліковано з іншим вмістом, підніми VERSION")
    (REPO / name).write_bytes(blob)
    for f in sorted((REPO / "updates").glob("*.zip"), reverse=True)[ZIPS:]:
        f.unlink()

    data = json.dumps({"version": version, "file": name, "size": len(blob), "sha256": hashlib.sha256(blob).hexdigest(), "needs": a.needs,
                       "news": ([{"v": version, "items": items}] + [n for n in old["news"] if n["v"] not in {version, *a.instead}])[:40]}, ensure_ascii=False)
    sig = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(a.key)], input=data.encode("utf-8"), capture_output=True, check=True).stdout
    feed.write_text(json.dumps({"data": data, "sig": base64.b64encode(sig).decode()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    src = REPO / "src"
    shutil.rmtree(src, ignore_errors=True)
    for rel, raw in got.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_bytes(raw)
    print(f"{version}: файлів {len(got)}, архів {len(blob) / 1024:.0f} КБ")


if __name__ == "__main__":
    main()
