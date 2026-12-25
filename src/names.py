"""Прибирає «сміття» з назв пісень і відео: (Official Video), [HD], (Lyrics), 01. на початку тощо.
«8D» не чіпається — за ним програма впізнає 8D-версії."""
import re

_JUNK = re.compile(
    r"\s*[\(\[\{]\s*(?!8\s*d)(?:official\s*)?(?:music\s*)?(?:hd|hq|4k|1080p|720p|lyrics?|lyric\s*video|"
    r"video\s*clip|official\s*(?:music\s*)?video|official\s*audio|audio|visuali[sz]er|clip|"
    r"премʼєра|прем'єра|кліп|official|mv|m/v|full\s*version|explicit|clean|remastered(?:\s*\d{4})?)\s*[\)\]\}]",
    re.I,
)
_TAIL = re.compile(r"\s*[|｜]\s*(?:official.*|lyrics.*|кліп.*)$", re.I)
_LEAD = re.compile(r"^\s*(?:\d{1,3}\s*[.\-_)]\s+|\d{1,3}\s+-\s+)")
_COPY = re.compile(r"\s*\((?:\d|copy|копія)\)\s*$", re.I)


def clean(stem):
    """«01. Imagine Dragons - Believer (Official Music Video) [HD]» -> «Imagine Dragons - Believer»."""
    s = str(stem).replace("_", " ")
    for _ in range(3):
        before = s
        s = _JUNK.sub("", s)
        s = _TAIL.sub("", s)
        s = _COPY.sub("", s)
        if s == before:
            break
    s = _LEAD.sub("", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" -–—.")
    return s or str(stem).strip()


_CYR = re.compile(r"[а-яіїєґё]", re.I)
_MOJI = re.compile(r"[\u00c0-\u00ff\u0080-\u009f]")


def fix_text(text):
    """Текст тегу, прочитаний не в тому кодуванні («Ïåñíÿ», «ÐŸÑ–ÑÐ½Ñ»), -> нормальний («Пісня»).
    Старі mp3 часто мають теги в cp1251 без позначки кодування. Нормальний текст не чіпається."""
    if not text or not isinstance(text, str) or _CYR.search(text) or not _MOJI.search(text):
        return text
    try:
        raw = text.encode("latin-1")
    except UnicodeEncodeError:
        try:
            raw = text.encode("cp1252")
        except UnicodeEncodeError:
            return text
    try:  # UTF-8, прочитаний як latin-1: такі послідовності випадково не трапляються
        out = raw.decode("utf-8")
        if _CYR.search(out):
            return out
    except UnicodeDecodeError:
        pass
    letters = [c for c in text if c.isalpha()]
    odd = sum(1 for c in letters if "\u00c0" <= c <= "\u00ff")
    if odd < 2 or odd < len(letters) * 0.6:  # «Café», «Beyoncé» — справжня латиниця, не чіпаємо
        return text
    try:
        out = raw.decode("cp1251")
    except UnicodeDecodeError:
        return text
    return out if _CYR.search(out) else text
