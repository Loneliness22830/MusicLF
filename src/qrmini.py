"""71. Маленький QR-код без сторонніх бібліотек: байтовий режим, рівень L, версії 1–5 (до 106 символів).

Цього досить для адреси панелі в домашній мережі. make(text) -> матриця (список рядків з 0/1), svg(text) -> SVG.
"""

_CAP = {1: (19, 7), 2: (34, 10), 3: (55, 15), 4: (80, 20), 5: (108, 26)}  # (даних, корекції) байтів, рівень L
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30]}


def _mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z & 0xFF


def _rs_divisor(degree):
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _mul(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _mul(root, 0x02)
    return result


def _rs_remainder(data, divisor):
    result = [0] * len(divisor)
    for b in data:
        factor = b ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _mul(coef, factor)
    return result


def _codewords(data):
    for ver in range(1, 6):
        cap, ecc = _CAP[ver]
        if len(data) + 2 <= cap:
            break
    else:
        raise ValueError("задовгий текст для QR (до 106 символів)")
    bits = [0, 1, 0, 0] + [(len(data) >> i) & 1 for i in range(7, -1, -1)]
    for b in data:
        bits += [(b >> i) & 1 for i in range(7, -1, -1)]
    bits += [0] * min(4, cap * 8 - len(bits))
    bits += [0] * (-len(bits) % 8)
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(words) < cap:
        words.append(pad)
        pad ^= 0xEC ^ 0x11
    return ver, words + _rs_remainder(words, _rs_divisor(ecc))


def _format_bits(mask):
    data = (1 << 3) | mask  # рівень L = 01
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return ((data << 10) | rem) ^ 0x5412


_MASKS = [
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
]


def _base(ver):
    size = 17 + 4 * ver
    m = [[0] * size for _ in range(size)]
    fn = [[False] * size for _ in range(size)]

    def put(x, y, dark):
        m[y][x] = 1 if dark else 0
        fn[y][x] = True

    for i in range(size):  # лінії синхронізації
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # шукачі з білою рамкою
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    d = max(abs(dx), abs(dy))
                    put(x, y, d not in (2, 4))
    pos = _ALIGN[ver]
    for i, ay in enumerate(pos):
        for j, ax in enumerate(pos):
            if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    put(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)
    _draw_format(m, fn, size, 0, put)
    return size, m, fn


def _draw_format(m, fn, size, mask, put):
    bits = _format_bits(mask)
    bit = lambda i: (bits >> i) & 1  # noqa: E731
    for i in range(6):
        put(8, i, bit(i))
    put(8, 7, bit(6))
    put(8, 8, bit(7))
    put(7, 8, bit(8))
    for i in range(9, 15):
        put(14 - i, 8, bit(i))
    for i in range(8):
        put(size - 1 - i, 8, bit(i))
    for i in range(8, 15):
        put(8, size - 15 + i, bit(i))
    put(8, size - 8, 1)  # завжди темний модуль


def _penalty(m):
    size = len(m)
    score = 0
    lines = [row for row in m] + [[m[y][x] for y in range(size)] for x in range(size)]
    for line in lines:
        run, prev = 0, -1
        for v in line:
            if v == prev:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run, prev = 1, v
        if run >= 5:
            score += run - 2
        s = "0000" + "".join(map(str, line)) + "0000"  # тиха зона навколо коду — світла
        for i in range(len(s) - 10):
            if s[i:i + 11] in ("10111010000", "00001011101"):
                score += 40
    for y in range(size - 1):
        for x in range(size - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, m))
    score += 10 * (abs(dark * 20 - size * size * 10) // (size * size))
    return score


def make(text):
    """Матриця QR: список рядків з 0/1 (1 — темний)."""
    ver, words = _codewords(str(text).encode("utf-8"))
    size, base, fn = _base(ver)
    bits = [(w >> (7 - k)) & 1 for w in words for k in range(8)]
    raw = [row[:] for row in base]
    i, right = 0, size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = size - 1 - vert if upward else vert
                if not fn[y][x] and i < len(bits):
                    raw[y][x] = bits[i]
                    i += 1
        right -= 2
    best = None
    for mask in range(8):
        m = [row[:] for row in raw]
        for y in range(size):
            for x in range(size):
                if not fn[y][x] and _MASKS[mask](x, y):
                    m[y][x] ^= 1

        def put(x, y, dark, m=m):
            m[y][x] = 1 if dark else 0

        _draw_format(m, fn, size, mask, put)
        p = _penalty(m)
        if best is None or p < best[0]:
            best = (p, m)
    return best[1]


def svg(text, px=6, quiet=4, dark="#111", light="#fff"):
    """QR як SVG (рядок, починається з «<»)."""
    m = make(text)
    n = len(m) + 2 * quiet
    path = "".join(f"M{x + quiet},{y + quiet}h1v1h-1z" for y, row in enumerate(m) for x, v in enumerate(row) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n * px}" height="{n * px}" '
            f'shape-rendering="crispEdges"><rect width="{n}" height="{n}" fill="{light}"/>'
            f'<path d="{path}" fill="{dark}"/></svg>')


def png(text, px=8, quiet=4):
    """QR як PNG-байти (потрібен Pillow)."""
    import io

    from PIL import Image

    m = make(text)
    n = len(m) + 2 * quiet
    img = Image.new("L", (n, n), 255)
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                img.putpixel((x + quiet, y + quiet), 0)
    img = img.resize((n * px, n * px), Image.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
