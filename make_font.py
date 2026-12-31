"""Draws the game's own letters and writes them as a font: assets/skypilot.ttf.  Run it again after changing a letter.

Every letter is a few lines through points, drawn with a thick, soft-cornered pen."""
import math
import struct

PEN, SIDE = (68, 62), 42                # half the width and height of the pen; free space beside a letter
T, X, D = 576, 392, -178                # height of capitals and small letters, and how deep a "g" hangs (middle of the pen)
W, N = 316, 272                         # normal width of a capital and a small letter
R = 150                                 # how round a corner is


def oval(w=1.0):
    """The pen: a square with soft corners."""
    out = []
    for k in range(20):
        a = k * math.tau / 20
        c, s = math.cos(a), math.sin(a)
        out.append((math.copysign(abs(c) ** .62, c) * PEN[0] * w, math.copysign(abs(s) ** .62, s) * PEN[1] * w))
    return out


def way(points, closed=False):
    """Rounds the corners. A point is (x, y) or (x, y, radius)."""
    n, out = len(points), []
    for i, p in enumerate(points):
        r = p[2] if len(p) > 2 else R
        if not closed and i in (0, n - 1) or not r:
            out.append(p[:2])
            continue
        a, b = points[i - 1], points[(i + 1) % n]
        ua, ub = (a[0] - p[0], a[1] - p[1]), (b[0] - p[0], b[1] - p[1])
        la, lb = math.hypot(*ua), math.hypot(*ub)
        r = min(r, la * (1 if not closed and i == 1 else .5), lb * (1 if not closed and i == n - 2 else .5))
        s, e = (p[0] + ua[0] / la * r, p[1] + ua[1] / la * r), (p[0] + ub[0] / lb * r, p[1] + ub[1] / lb * r)
        c = .56
        c1, c2 = (s[0] + (p[0] - s[0]) * c, s[1] + (p[1] - s[1]) * c), (e[0] + (p[0] - e[0]) * c, e[1] + (p[1] - e[1]) * c)
        for k in range(9):
            t = k / 8
            f = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
            out.append(tuple(sum(q * v[j] for q, v in zip(f, (s, c1, c2, e))) for j in (0, 1)))
    if closed:
        out.append(out[0])
    return out


def hull(pts):
    """The outline round some points, clockwise."""
    pts = sorted(set(pts))

    def half(ps):
        h = []
        for p in ps:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return (half(pts) + half(pts[::-1]))[::-1]


def o(*p):
    return ("o", *p)                    # a closed line


def dot(x, y, w=1.12):
    return ("dot", x, y, w)


M, U = 292, 0                           # height of the middle bar
LETTERS = {
    "A": (W, [(0, 0), (0, T, 190), (W, T, 190), (W, 0)], [(0, 196), (W, 196)]),
    "B": (W, o((0, 0, 0), (0, T, 0), (W - 26, T), (W - 26, M), (0, M, 0)), o((0, 0, 0), (0, M, 0), (W, M), (W, 0))),
    "C": (W - 10, [(W - 10, T - 110), (W - 10, T), (0, T), (0, 0), (W - 10, 0), (W - 10, 110)]),
    "D": (W, o((0, 0, 0), (0, T, 0), (W, T, 210), (W, 0, 210))),
    "E": (W - 50, [(W - 50, T), (0, T, 60), (0, 0, 60), (W - 50, 0)], [(0, M), (W - 80, M)]),
    "F": (W - 50, [(W - 50, T), (0, T, 60), (0, 0)], [(0, M - 10), (W - 80, M - 10)]),
    "G": (W, [(W, T - 100), (W, T), (0, T), (0, 0), (W, 0), (W, 270, 0), (W - 130, 270)]),
    "H": (W, [(0, 0), (0, T)], [(W, 0), (W, T)], [(0, M), (W, M)]),
    "I": (0, [(0, 0), (0, T)]),
    "J": (W - 50, [(W - 50, T), (W - 50, 0), (0, 0), (0, 130)]),
    "K": (W, [(0, 0), (0, T)], [(W - 6, T), (60, M), (W, 0)]),
    "L": (W - 66, [(0, T), (0, 0, 60), (W - 66, 0)]),
    "M": (W + 110, [(0, 0), (0, T, 60), (213, 210, 30), (426, T, 60), (426, 0)]),
    "N": (W + 14, [(0, 0), (0, T, 50), (W + 14, 0, 50), (W + 14, T)]),
    "O": (W + 14, o((0, 0, 170), (0, T, 170), (W + 14, T, 170), (W + 14, 0, 170))),
    "P": (W, [(0, 0), (0, T, 0), (W, T), (W, 214), (0, 214)]),
    "Q": (W + 14, o((0, 0, 170), (0, T, 170), (W + 14, T, 170), (W + 14, 0, 170)), [(W - 120, 130), (W + 34, -26)]),
    "R": (W, [(0, 0), (0, T, 0), (W, T), (W, 236), (0, 236)], [(150, 236), (W, 0)]),
    "S": (W - 14, [(W - 14, T - 96), (W - 14, T), (0, T), (0, M), (W - 14, M), (W - 14, 0), (0, 0), (0, 96)]),
    "T": (W + 10, [(0, T), (W + 10, T)], [(W / 2 + 5, T), (W / 2 + 5, 0)]),
    "U": (W, [(0, T), (0, 0, 170), (W, 0, 170), (W, T)]),
    "V": (W + 30, [(0, T), (W / 2 + 15, 0, 40), (W + 30, T)]),
    "W": (W + 190, [(0, T), (126, 0, 40), (253, 400, 40), (380, 0, 40), (506, T)]),
    "X": (W + 14, [(0, 0), (W + 14, T)], [(0, T), (W + 14, 0)]),
    "Y": (W + 20, [(0, T), (W / 2 + 10, 250, 30), (W + 20, T)], [(W / 2 + 10, 250), (W / 2 + 10, 0)]),
    "Z": (W - 6, [(0, T), (W - 6, T, 40), (0, 0, 40), (W - 6, 0)]),
    "a": (N, [(20, X), (N, X), (N, 0)], o((N, 0, 0), (N, 214, 0), (0, 214, 110), (0, 0, 110))),
    "b": (N, [(0, T + 30), (0, 0)], o((0, 0, 60), (0, X, 60), (N, X), (N, 0))),
    "c": (N - 26, [(N - 26, X - 84), (N - 26, X, 130), (0, X), (0, 0), (N - 26, 0, 130), (N - 26, 84)]),
    "d": (N, [(N, T + 30), (N, 0)], o((0, 0), (0, X), (N, X, 60), (N, 0, 60))),
    "e": (N, [(0, 186), (N, 186, 0), (N, X), (0, X), (0, 0), (N - 14, 0)]),
    "f": (180, [(180, T + 30), (56, T + 30, 130), (56, 0)], [(0, X - 14), (166, X - 14)]),
    "g": (N, o((0, 0), (0, X), (N, X, 60), (N, 0, 60)), [(N, X), (N, D, 130), (16, D)]),
    "h": (N, [(0, T + 30), (0, 0)], [(0, X, 0), (N, X), (N, 0)]),
    "i": (0, [(0, 0), (0, X)], dot(0, T + 24)),
    "j": (70, [(70, X), (70, D, 100), (0, D)], dot(70, T + 24)),
    "k": (N - 10, [(0, T + 30), (0, 0)], [(N - 20, X), (50, 190), (N - 10, 0)]),
    "l": (56, [(0, T + 30), (0, 0, 80), (56, 0)]),
    "m": (N + 176, [(0, 0), (0, X, 0), (224, X, 110), (224, 0)], [(150, X), (448, X, 110), (448, 0)]),
    "n": (N, [(0, 0), (0, X, 0), (N, X), (N, 0)]),
    "o": (N, o((0, 0), (0, X), (N, X), (N, 0))),
    "p": (N, [(0, D - 10), (0, X)], o((0, 0, 60), (0, X, 60), (N, X), (N, 0))),
    "q": (N, [(N, D - 10), (N, X)], o((0, 0), (0, X), (N, X, 60), (N, 0, 60))),
    "r": (170, [(0, 0), (0, X, 0)], [(0, 230), (0, X, 150), (170, X)]),
    "s": (N - 36, [(N - 44, X), (0, X, 98), (0, 196, 98), (N - 36, 196, 98), (N - 36, 0, 98), (0, 0)]),
    "t": (180, [(50, T - 20), (50, 0, 120), (180, 0)], [(0, X - 6), (170, X - 6)]),
    "u": (N, [(0, X), (0, 0), (N, 0, 60)], [(N, X), (N, 0)]),
    "v": (N + 6, [(0, X), (N / 2 + 3, 0, 30), (N + 6, X)]),
    "w": (N + 146, [(0, X), (105, 0, 30), (209, 280, 30), (313, 0, 30), (418, X)]),
    "x": (N, [(0, 0), (N, X)], [(0, X), (N, 0)]),
    "y": (N, [(0, X), (0, 0), (N, 0, 60)], [(N, X), (N, D, 130), (16, D)]),
    "z": (N - 20, [(0, X), (N - 20, X, 30), (0, 0, 30), (N - 20, 0)]),
    "0": (W, o((0, 0, 158), (0, T, 158), (W, T, 158), (W, 0, 158))),
    "1": (W, [(50, T - 100), (180, T, 0), (180, 0)], [(60, 0), (300, 0)]),
    "2": (W, [(0, T - 90), (0, T), (W, T), (W, 300), (0, 0, 40), (W, 0)]),
    "3": (W, [(0, T), (W, T), (W, M), (110, M)], [(110, M), (W, M), (W, 0), (0, 0)]),
    "4": (W, [(230, 0), (230, T, 30), (0, 150, 30), (W, 150)]),
    "5": (W, [(W - 20, T), (14, T, 0), (0, 330, 0), (W, 330), (W, 0), (0, 0)]),
    "6": (W, [(W - 30, T), (0, T, 200), (0, 0), (W, 0), (W, 330), (0, 330)]),
    "7": (W, [(0, T), (W, T, 40), (110, 0)]),
    "8": (W, o((16, M), (16, T), (W - 16, T), (W - 16, M)), o((0, 0), (0, M), (W, M), (W, 0))),
    "9": (W, [(30, 0), (W, 0, 200), (W, T), (0, T), (0, 246), (W, 246)]),
    " ": (110,),
    ".": (0, dot(0, 6)), ",": (10, dot(10, 6), [(10, 0), (-14, -96)]), ":": (0, dot(0, 40), dot(0, 330)), ";": (10, dot(10, 330), dot(10, 20), [(10, 10), (-14, -86)]),
    "!": (0, [(0, T + 14), (0, 214)], dot(0, 6)), "?": (W - 50, [(0, T - 80), (0, T), (W - 50, T), (W - 50, 300), (130, 300), (130, 186)], dot(130, 6)),
    "'": (0, [(0, T + 30), (0, T - 90)]), '"': (150, [(0, T + 30), (0, T - 90)], [(150, T + 30), (150, T - 90)]), "`": (60, [(0, T + 30), (60, T - 60)]),
    "-": (170, [(0, 250), (170, 250)]), "_": (W, [(0, -90), (W, -90)]), "+": (270, [(0, 250), (270, 250)], [(135, 115), (135, 385)]),
    "=": (250, [(0, 160), (250, 160)], [(0, 350), (250, 350)]), "/": (230, [(0, -40), (230, T + 40)]), "\\": (230, [(0, T + 40), (230, -40)]),
    "|": (0, [(0, -100), (0, T + 60)]), "(": (100, [(100, T + 50), (0, T + 20, 190), (0, -50, 190), (100, -80)]), ")": (100, [(0, T + 50), (100, T + 20, 190), (100, -50, 190), (0, -80)]),
    "[": (110, [(110, T + 40), (0, T + 40, 0), (0, -70, 0), (110, -70)]), "]": (110, [(0, T + 40), (110, T + 40, 0), (110, -70, 0), (0, -70)]),
    "{": (150, [(150, T + 40), (60, T + 40), (60, 270), (0, 270)], [(0, 270), (60, 270), (60, -70), (150, -70)]), "}": (150, [(0, T + 40), (90, T + 40), (90, 270), (150, 270)], [(150, 270), (90, 270), (90, -70), (0, -70)]),
    "<": (220, [(220, 460), (0, 260, 20), (220, 60)]), ">": (220, [(0, 460), (220, 260, 20), (0, 60)]),
    "*": (220, [(110, T + 20), (110, 330)], [(0, T - 40), (220, 390)], [(0, 390), (220, T - 40)]), "^": (240, [(0, 400), (120, T, 20), (240, 400)]), "~": (290, [(0, 210), (0, 310), (145, 310), (145, 210), (290, 210), (290, 310)]),
    "#": (380, [(120, 0), (150, T)], [(250, 0), (280, T)], [(0, 180), (370, 180)], [(20, 390), (390, 390)]),
    "$": (W - 14, [(W - 14, T - 96), (W - 14, T), (0, T), (0, M), (W - 14, M), (W - 14, 0), (0, 0), (0, 96)], [((W - 14) / 2, -80), ((W - 14) / 2, T + 80)]),
    "%": (460, o((0, 380, 70), (0, T, 70), (140, T, 70), (140, 380, 70)), o((320, 0, 70), (320, 196, 70), (460, 196, 70), (460, 0, 70)), [(90, 0), (370, T)]),
    "&": (W + 60, [(W + 60, 0), (30, 430), (30, T), (240, T), (240, 400), (0, 260), (0, 0), (260, 0), (W + 50, 240)]),
    "@": (520, [(360, 180), (360, 400), (160, 400), (160, 150), (520, 150), (520, T), (0, T), (0, -60), (440, -60)]),
}


def outline(letter):
    """(advance, contours) in thousandths of the letter size."""
    wide, *lines = LETTERS[letter]
    shift, out = SIDE + PEN[0], []
    for line in lines:
        w = 1.0
        if line[0] == "dot":
            pts, w = [line[1:3]], line[3]
        elif line[0] == "o":
            pts = way(line[1:], True)
        else:
            pts = way(line)
        if letter in "%#@&*":
            w = .74
        pen = oval(w)
        for a, b in zip(pts, pts[1:] or pts):
            if a == b and len(pts) > 1:
                continue
            out.append([(round(x + shift), round(y + PEN[1])) for x, y in hull([(q[0] + u, q[1] + v) for q in (a, b) for u, v in pen])])
    return (wide + 2 * shift if lines else 250), out


def write(path):
    chars = sorted(LETTERS)
    glyphs, wides = [], []
    for c in [None] + chars:
        if c is None:
            wide, lines = 500, [[(60, 0), (60, 700), (440, 700), (440, 0)]]
        else:
            wide, lines = outline(c)
        wides.append((round(wide), min((x for q in lines for x, _ in q), default=0)))
        if not lines:
            glyphs.append(b"")
            continue
        pts = [p for q in lines for p in q]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        data = struct.pack(">hhhhh", len(lines), min(xs), min(ys), max(xs), max(ys))
        end = -1
        for q in lines:
            end += len(q)
            data += struct.pack(">H", end)
        data += struct.pack(">H", 0) + bytes([1 | (64 if not i else 0) for i in range(len(pts))])
        for v in (xs, ys):
            data += b"".join(struct.pack(">h", b - a) for a, b in zip([0] + v, v))
        glyphs.append(data + b"\0" * (-len(data) % 4))
    loca, at = [], 0
    for q in glyphs:
        loca.append(at)
        at += len(q)
    loca.append(at)
    lots = [(ord(c), ord(c), i + 1 - ord(c)) for i, c in enumerate(chars)] + [(0xFFFF, 0xFFFF, 1)]
    n = len(lots)
    k = 2 ** int(math.log2(n)) * 2
    sub = struct.pack(">HHHH", n * 2, k, int(math.log2(k // 2)), n * 2 - k)
    sub += b"".join(struct.pack(">H", q[1]) for q in lots) + b"\0\0" + b"".join(struct.pack(">H", q[0]) for q in lots)
    sub += b"".join(struct.pack(">H", q[2] & 0xFFFF) for q in lots) + b"\0\0" * n
    sub = struct.pack(">HHH", 4, len(sub) + 6, 0) + sub
    words, names = b"", b""
    for i, w in ((1, "Sky Pilot"), (2, "Regular"), (4, "Sky Pilot"), (6, "SkyPilot")):
        w = w.encode("utf-16-be")
        names += struct.pack(">HHHHHH", 3, 1, 0x409, i, len(w), len(words))
        words += w
    most = max((sum(len(q) for q in outline(c)[1]) for c in chars))
    tables = {
        b"cmap": struct.pack(">HHHHL", 0, 1, 3, 1, 12) + sub,
        b"glyf": b"".join(glyphs),
        b"head": struct.pack(">LLLLHHQQhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 0, 1000, 0, 0, -100, -300, 900, 900, 0, 8, 2, 1, 0),
        b"hhea": struct.pack(">LhhhHhhhhhhhhhhhH", 0x10000, 1000, -300, 0, max(w for w, _ in wides), 0, 0, 900, 1, 0, 0, 0, 0, 0, 0, 0, len(wides)),
        b"hmtx": b"".join(struct.pack(">Hh", *w) for w in wides),
        b"loca": b"".join(struct.pack(">L", q) for q in loca),
        b"maxp": struct.pack(">LHHHHHHHHHHHHHH", 0x10000, len(glyphs), most, max(len(outline(c)[1]) for c in chars), 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0),
        b"name": struct.pack(">HHH", 0, 4, 6 + len(names)) + names + words,
        b"post": struct.pack(">LLhhLLLLL", 0x30000, 0, -100, 50, 0, 0, 0, 0, 0),
    }
    n = len(tables)
    k = 2 ** int(math.log2(n)) * 16
    top, body, at = struct.pack(">LHHHH", 0x10000, n, k, int(math.log2(k // 16)), n * 16 - k), b"", 12 + 16 * n
    for name, data in tables.items():
        full = data + b"\0" * (-len(data) % 4)
        top += struct.pack(">4sLLL", name, sum(struct.unpack(">%dL" % (len(full) // 4), full)) & 0xFFFFFFFF, at + len(body), len(data))
        body += full
    with open(path, "wb") as f:
        f.write(top + body)


if __name__ == "__main__":
    write("assets/skypilot.ttf")
    print(len(LETTERS), "letters")
