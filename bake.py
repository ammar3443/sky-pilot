"""Makes the island's height map and all the pictures the game uses (run once; writes into assets/)."""
import math
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from layout import (CELLS, CITY, CITY_BLOCK, CITY_STREET, GROUND, HALF, RIVER, ROADS, RUNWAYS, SIZE, SUN,
                    TOWN_BLOCK, TOWN_STREET, TOWNS)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FONTS = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")
rng = np.random.default_rng(11)
PERM = np.concatenate([rng.permutation(256)] * 2).astype(np.int32)
ANG = np.linspace(0, 2 * np.pi, 16, endpoint=False)
GX, GY = np.cos(ANG).astype(np.float32), np.sin(ANG).astype(np.float32)


def perlin(x, y, seed=0, wrap=256):
    xi, yi = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
    u, v = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)

    def corner(dx, dy):
        h = PERM[(PERM[((xi + dx) % wrap + seed * 37) & 255] + (yi + dy) % wrap) & 255] & 15
        return GX[h] * (fx - dx) + GY[h] * (fy - dy)
    a, b, c, d = corner(0, 0), corner(1, 0), corner(0, 1), corner(1, 1)
    low, high = a + (b - a) * u, c + (d - c) * u
    return (low + (high - low) * v) * 1.5


def fbm(x, y, octaves, seed=0, wrap=256):
    total, amp, f = 0, .5, 1
    for o in range(octaves):
        total = total + perlin(x * f, y * f, seed + o, min(256, wrap * f)) * amp
        amp, f = amp * .5, f * 2
    return total


def ridged(x, y, octaves, seed):
    total, amp, f, weight = 0, .5, 1, 1
    for o in range(octaves):
        n = 1 - np.abs(perlin(x * f, y * f, seed + o))
        n = n * n * weight
        weight = np.clip(n * 1.6, 0, 1)
        total = total + n * amp
        amp, f = amp * .48, f * 2.03
    return total


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def line_distance(x, y, pts):
    best = np.full(x.shape, 1e9, np.float32)
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        best = np.minimum(best, np.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


def curvy(pts, n=8):
    """Rounds the corners of a road or river."""
    out, p = [], [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * p[i][q] + (p[i + 1][q] - p[i - 1][q]) * t
                                   + (2 * p[i - 1][q] - 5 * p[i][q] + 4 * p[i + 1][q] - p[i + 2][q]) * t * t
                                   + (3 * p[i][q] - p[i - 1][q] - 3 * p[i + 1][q] + p[i + 2][q]) * t ** 3)
                             for q in (0, 1)))
    return out + [pts[-1]]


def heights(x, y):
    r, a = np.hypot(x, y), np.arctan2(y, x)
    shore = 2950 + 260 * np.sin(3 * a + 1) + 150 * np.sin(5 * a + 2) - r + 520 * fbm(x / 900, y / 900, 6, 3)
    land = 2 + 15 * (1 - np.exp(-np.maximum(shore, 0) / 260))
    z = np.where(shore > 0, land, np.maximum(-45, shore * .055) + 2)
    z = z + smooth(150, 1100, shore) * (fbm(x / 800, y / 800, 6, 9) * 75 + 14)
    wx, wy = x + 260 * fbm(x / 700, y / 700, 3, 20), y + 260 * fbm(x / 700, y / 700, 3, 24)
    big = np.exp(-(((x + 1750) / 900) ** 2 + ((y - 1500) / 800) ** 2))
    small = np.exp(-(((x - 2050) / 560) ** 2 + ((y + 1850) / 420) ** 2))
    south = np.exp(-(((x + 250) / 420) ** 2 + ((y + 2250) / 360) ** 2))
    z = z + smooth(0, 700, shore) * (ridged(wx / 1150, wy / 1150, 8, 40) * (1150 * big + 330 * small + 190 * south)
                                     + 160 * big)
    flat = np.zeros_like(z)
    for cx, cy, w, l in RUNWAYS:
        d = np.hypot(np.maximum(np.abs(x - cx) - w - 190, 0), np.maximum(np.abs(y - cy) - l - 90, 0))
        flat = np.maximum(flat, 1 - smooth(0, 420, d))
    for cx, cy, rad in [CITY] + TOWNS:
        flat = np.maximum(flat, 1 - smooth(rad, rad + 330, np.hypot(x - cx, y - cy)))
    z = z + (GROUND - z) * flat
    river = line_distance(x, y, curvy(RIVER)) + 16 * fbm(x / 120, y / 120, 3, 60)
    bank = -5 + 19 * smooth(22, 75, river) + np.maximum(river - 75, 0) * .55
    return np.minimum(z, np.maximum(bank, -45)).astype(np.float32)


def grid(n):
    c = -HALF + (np.arange(n) + .5) * SIZE / n
    return np.meshgrid(c.astype(np.float32), c.astype(np.float32))     # rows are y, going north


def resize(a, n):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((n, n), Image.BICUBIC))


def terrain():
    c = np.linspace(-HALF, HALF, CELLS + 1, dtype=np.float32)
    np.save(os.path.join(OUT, "height.npy"), heights(*np.meshgrid(c, c)))
    n = 2048
    x, y = grid(n)
    z = heights(x, y)
    dy, dx = np.gradient(z, SIZE / n)
    slope = np.hypot(dx, dy)
    # sunlight blocked by mountains
    m = 1024
    zs, lit = resize(z, m), np.ones((m, m), np.float32)
    k = math.hypot(SUN[0], SUN[1])
    ux, uy, rise = SUN[0] / k, SUN[1] / k, SUN[2] / k
    for q in range(1, 130):
        d = q * 10.0
        sx, sy = int(round(ux * d / SIZE * m)), int(round(uy * d / SIZE * m))
        over = np.roll(zs, (-sy, -sx), (0, 1)) - (zs + d * rise)
        lit = np.minimum(lit, 1 - np.clip(over / (4 + d * .05), 0, 1))
    lit = np.clip(resize(lit, n), 0, 1)
    blur = np.asarray(Image.fromarray(z).resize((128, 128), Image.BOX).resize((n, n), Image.BICUBIC))
    hollow = np.clip(1 - np.maximum(blur - z, 0) / 90, .55, 1)
    nz = 1 / np.sqrt(1 + slope ** 2)
    relief = np.dstack([-dx * nz * .5 + .5, -dy * nz * .5 + .5, lit, hollow])[::-1] * 255
    Image.fromarray(np.clip(relief, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "relief.png"), compress_level=3)

    # ---- colours of the land ----
    N = 4096
    X, Y = grid(N)
    Z, S = resize(z, N), resize(slope, N)
    broad = resize(fbm(x / 420, y / 420, 4, 70), N)
    mid = fbm(X / 60, Y / 60, 4, 74)
    speck = rng.normal(0, 1, (N, N)).astype(np.float32)

    def paint(col, colour, mask):
        mask = np.clip(mask, 0, 1)[..., None]
        col += (np.array(colour, np.float32) - col) * mask
        return col
    col = np.zeros((N, N, 3), np.float32) + np.array((98, 113, 58), np.float32)
    paint(col, (122, 128, 72), broad * 1.7 + .3)
    paint(col, (74, 96, 46), mid * 1.6 + .1)

    town = np.zeros((N, N), np.float32)
    for cx, cy, rad in [CITY] + TOWNS:
        town = np.maximum(town, 1 - smooth(rad - 10, rad + 60, np.hypot(X - cx, Y - cy) + 40 * mid))
    port = np.zeros((N, N), np.float32)
    for cx, cy, w, l in RUNWAYS:
        port = np.maximum(port, 1 - smooth(0, 30, np.maximum(np.abs(X - cx) - w - 180, np.abs(Y - cy) - l - 100)))

    # farm fields: a warped, tilted patchwork
    a = .35
    fx = (X * math.cos(a) + Y * math.sin(a) + 60 * resize(fbm(x / 600, y / 600, 2, 80), N)) / 210
    fy = (-X * math.sin(a) + Y * math.cos(a) + 60 * resize(fbm(x / 600, y / 600, 2, 84), N)) / 150
    fx = fx + .37 * (np.floor(fy) % 3)
    ix, iy = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    pick = PERM[(PERM[ix & 255] + iy) & 255]
    shades = np.array([(168, 152, 88), (104, 128, 58), (128, 104, 72), (134, 146, 76), (84, 112, 50), (186, 170, 104),
                       (112, 134, 66), (146, 128, 82)], np.float32)[pick & 7]
    rows = .95 + .07 * np.sin(np.where(pick & 8, fx * 210, fy * 150) * 1.1)
    farm = smooth(-.12, .02, resize(fbm(x / 1000, y / 1000, 3, 90), N)) * (1 - smooth(.10, .2, S)) \
        * smooth(8, 11, Z) * (1 - smooth(70, 110, Z)) * (1 - town) * (1 - port)
    ex, ey = np.minimum(fx % 1, 1 - fx % 1) * 210, np.minimum(fy % 1, 1 - fy % 1) * 150
    hedge = (1 - smooth(2.5, 5.5, np.minimum(ex, ey))) * farm
    col += (shades * rows[..., None] - col) * farm[..., None] * .88
    paint(col, (50, 68, 34), hedge * .85)

    woods = smooth(.02, .12, resize(fbm(x / 520, y / 520, 5, 100), N) + .10 * smooth(60, 260, Z)) \
        * smooth(7, 12, Z) * (1 - smooth(430, 560, Z + 90 * mid)) * (1 - smooth(.85, 1.15, S)) \
        * (1 - town) * (1 - port) * (1 - farm)
    paint(col, (44, 60, 32), woods * .9)
    rock = np.maximum(smooth(.62, .95, S + mid * .35), smooth(480, 620, Z + 130 * mid) * .9)
    stone = np.array((122, 113, 103), np.float32) * ((1 + .13 * np.sin(Z / 7 + mid * 6)) * (1 + .35 * mid))[..., None]
    col += (stone - col) * rock[..., None]
    paint(col, (238, 243, 250), smooth(600, 700, Z + 170 * mid + 60 * broad) * (1 - smooth(1.15, 1.7, S)))
    paint(col, (212, 194, 148), (1 - smooth(4.2, 7, Z + 3 * mid)) * (1 - port))
    paint(col, (120, 124, 96), 1 - smooth(-14, 0, Z))

    # mown grass at the airports
    paint(col, (104, 124, 62), port * .8)
    col += ((np.floor(X / 18) % 2) * 9 * port)[..., None]

    # city and town streets
    def streets(cx, cy, rad, block, street, ground, road, kerb):
        inside = 1 - smooth(rad - 6, rad + 6, np.hypot(X - cx, Y - cy))
        gx, gy = np.abs((X - cx) % block - block / 2), np.abs((Y - cy) % block - block / 2)
        edge = np.maximum(gx, gy) - (block / 2 - street / 2)
        paint(col, ground, inside * .85)
        paint(col, kerb, inside * smooth(-4, -2.5, edge))
        paint(col, road, inside * smooth(-1, 1, edge))
    streets(*CITY, CITY_BLOCK, CITY_STREET, (138, 136, 130), (70, 71, 75), (168, 165, 158))
    for t in TOWNS:
        streets(*t, TOWN_BLOCK, TOWN_STREET, (100, 122, 62), (84, 84, 86), (150, 148, 138))
    col *= (1 + .05 * speck + .10 * mid)[..., None]

    img = Image.fromarray(np.clip(col[::-1], 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for road in ROADS:
        pts = [((px + HALF) / SIZE * N, (HALF - py) / SIZE * N) for px, py in curvy(road)]
        d.line(pts, fill=(128, 122, 108), width=9, joint="curve")
        d.line(pts, fill=(76, 76, 79), width=6, joint="curve")
        d.line(pts, fill=(170, 165, 140), width=1)
    img.filter(ImageFilter.GaussianBlur(.6)).save(os.path.join(OUT, "ground.jpg"), quality=88)

    # ---- trees ----
    gx, gy = grid(1024)
    near = np.full((1024, 1024), 1e9, np.float32)
    for road in ROADS + [RIVER]:
        near = np.minimum(near, line_distance(gx, gy, curvy(road, 4)))

    def q(v):
        return v[2::4, 2::4]
    chance = np.maximum(q(woods), q(hedge) * .22) * (near > 16)
    chance = np.maximum(chance, .006 * (q(Z) > 9) * (q(S) < .5) * (1 - q(port)) * (1 - q(town)) * (near > 20) * (q(Z) < 350))
    p = (chance / chance.sum()).ravel().astype(np.float64)
    n = 21000
    at = rng.choice(p.size, n, replace=False, p=p / p.sum())
    high = q(Z).ravel()[at]
    pine = rng.random(n) < np.clip((high - 40) / 160, .12, 1)
    np.save(os.path.join(OUT, "trees.npy"), np.column_stack(
        [gx.ravel()[at] + rng.uniform(-3.5, 3.5, n), gy.ravel()[at] + rng.uniform(-3.5, 3.5, n), pine,
         rng.uniform(.75, 1.35, n), rng.random(n)]).astype(np.float32))


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def liveries():
    """Airline names, logos and tail pictures. They are drawn here by hand to look like the real ones."""
    n = 512

    def tail(name, back):
        img = Image.new("RGB", (n * 2, n * 2), back)
        return img, ImageDraw.Draw(img), lambda: img.resize((n, n), Image.LANCZOS).save(
            os.path.join(OUT, "tail_%s.png" % name))
    # In every picture the front of the plane is on the right and the top of the tail is at the top.
    img, d, done = tail("qantas", (214, 22, 32))
    d.polygon([(0, 0), (150, 0), (40, 1024), (0, 1024)], fill=(170, 12, 24))
    body = [(880, 330), (905, 380), (860, 420), (800, 430), (770, 500), (700, 560), (650, 640), (700, 700), (660, 720),
            (590, 660), (560, 700), (600, 790), (680, 840), (560, 850), (500, 760), (480, 690), (380, 700), (250, 780),
            (90, 900), (210, 740), (350, 620), (470, 520), (610, 440), (720, 390), (790, 340), (800, 260), (840, 310)]
    d.polygon(body, fill=(255, 255, 255))
    done()
    img, d, done = tail("canada", (24, 24, 27))
    d.ellipse((230, 220, 830, 820), outline=(216, 30, 44), width=44)
    leaf = [(0, -1), (.17, -.68), (.38, -.79), (.30, -.36), (.52, -.58), (.58, -.44), (.86, -.49), (.76, -.22), (.90, -.12),
            (.47, .23), (.52, .41), (.06, .35), (.06, .80)]
    pts = leaf + [(-x, y) for x, y in leaf[::-1]]
    d.polygon([(530 + x * 215, 540 + y * 215) for x, y in pts], fill=(216, 30, 44))
    done()
    img, d, done = tail("emirates", (255, 255, 255))
    for k, colour in enumerate(((200, 16, 46), (0, 122, 61), (255, 255, 255), (16, 16, 18))):
        top, bottom = [], []
        for i in range(41):
            x = i / 40 * 1024
            wave = 90 * math.sin(i / 40 * 5.2 + .4)
            top.append((x, (k - .35) * 262 + wave - (1024 - x) * .16 + 60))
            bottom.append((x, (k + .65) * 262 + wave - (1024 - x) * .16 + 60))
        if k == 0:
            top = [(0, 0), (1024, 0)]
        if k == 3:
            bottom = [(0, 1024), (1024, 1024)]
        d.polygon(top + bottom[::-1], fill=colour)
    done()
    img, d, done = tail("american", (226, 230, 236))
    for k in range(12):
        colour = (196, 30, 58) if k < 5 else (20, 78, 140)
        y = k * 92 - 40
        d.polygon([(0, y + 150), (1024, y - 40), (1024, y + 16), (0, y + 206)], fill=colour)
    done()
    img, d, done = tail("skypilot", (28, 92, 190))
    d.ellipse((330, 180, 1100, 950), fill=(255, 201, 40))
    d.polygon([(0, 1024), (0, 640), (1024, 860), (1024, 1024)], fill=(255, 255, 255))
    done()
    def crane(d, cx, cy, r, col, back):
        """A flying bird in a ring."""
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=int(r * .09))
        bird = [(-.86, .30), (-.30, .02), (-.52, -.30), (-.40, -.36), (-.10, -.10), (-.20, -.52), (-.08, -.56), (.12, -.16), (.14, -.60), (.26, -.60),
                (.36, -.18), (.62, -.40), (.92, -.52), (.66, -.22), (.40, .10), (.10, .22), (-.24, .34), (-.50, .62), (-.44, .34)]
        d.polygon([(cx + x * r, cy + y * r) for x, y in bird], fill=col)

    def star(d, cx, cy, r, col, points=8, inner=.4):
        d.polygon([(cx + math.cos(math.pi * k / points - math.pi / 2) * r * (inner if k % 2 else 1),
                    cy + math.sin(math.pi * k / points - math.pi / 2) * r * (inner if k % 2 else 1)) for k in range(points * 2)], fill=col)
    img, d, done = tail("united", (0, 40, 120))
    for k in range(7):
        r = 640 - k * 100
        d.ellipse((560 - r * .62, 520 - r, 560 + r * .62, 520 + r), outline=(110, 160, 220), width=13)
    for k in range(7):
        y = 40 + k * 160
        d.arc((-300, y - 220, 1400, y + 220), 20, 160, (110, 160, 220), 13)
    done()
    img, d, done = tail("delta", (0, 30, 80))
    d.polygon([(560, 150), (900, 760), (560, 610)], fill=(200, 16, 46))
    d.polygon([(560, 150), (220, 760), (560, 610)], fill=(228, 40, 62))
    d.polygon([(200, 820), (560, 660), (920, 820)], fill=(150, 10, 34))
    done()
    img, d, done = tail("southwest", (48, 76, 178))
    for y, colour in ((-60, (48, 76, 178)), (260, (213, 21, 46)), (480, (255, 191, 39)), (640, (210, 214, 220)), (690, (48, 76, 178))):
        d.polygon([(0, y + 330), (400, y + 210), (1024, y - 200), (1024, 1100), (0, 1100)], fill=colour)
    done()
    img, d, done = tail("british", (24, 44, 104))
    for k in range(3):
        d.line([(x, 250 + k * 250 + 90 * math.sin(x / 210 + k * .5) - x * .12) for x in range(-20, 1060, 20)], fill=(255, 255, 255), width=132, joint="curve")
        d.line([(x, 250 + k * 250 + 90 * math.sin(x / 210 + k * .5) - x * .12) for x in range(-20, 1060, 20)], fill=(207, 20, 43), width=70, joint="curve")
    d.polygon([(420, 0), (600, 0), (500, 1024), (300, 1024)], fill=(255, 255, 255))
    d.polygon([(465, 0), (560, 0), (455, 1024), (345, 1024)], fill=(207, 20, 43))
    done()
    img, d, done = tail("lufthansa", (5, 22, 77))
    crane(d, 540, 520, 300, (255, 255, 255), (5, 22, 77))
    done()
    img, d, done = tail("singapore", (16, 34, 92))
    gold = (240, 178, 50)
    d.polygon([(880, 300), (760, 330), (560, 420), (360, 380), (180, 300), (330, 500), (520, 560), (300, 620), (160, 760), (420, 700), (640, 580), (760, 440)], fill=gold)
    d.ellipse((740, 270, 850, 380), fill=gold)
    done()
    img, d, done = tail("klm", (245, 247, 250))
    blue = (0, 161, 222)
    d.text((540, 640), "KLM", blue, font("ariblk.ttf", 330), anchor="mm")
    d.rectangle((400, 400, 680, 430), fill=blue)
    for x in (430, 540, 650):
        d.ellipse((x - 38, 290, x + 38, 366), fill=blue)
    d.rectangle((525, 210, 555, 300), fill=blue)
    d.rectangle((495, 235, 585, 262), fill=blue)
    done()
    img, d, done = tail("qatar", (150, 152, 158))
    wine = (92, 6, 50)
    d.ellipse((250, 260, 830, 840), fill=wine)
    d.polygon([(420, 830), (380, 600), (440, 430), (600, 380), (720, 470), (640, 500), (660, 600), (610, 830)], fill=(225, 226, 230))
    for q in ((560, 390, 830, 170), (500, 400, 720, 120)):
        d.line(q, fill=(225, 226, 230), width=22)
    done()

    def badge(name, box):
        """A round logo cut out of the tail picture."""
        t = Image.open(os.path.join(OUT, "tail_%s.png" % name)).convert("RGBA").crop(box).resize((420, 420), Image.LANCZOS)
        mask = Image.new("L", (840, 840), 0)
        ImageDraw.Draw(mask).ellipse((4, 4, 836, 836), fill=255)
        t.putalpha(mask.resize((420, 420), Image.LANCZOS))
        return t.resize((210, 210), Image.LANCZOS)

    def title(name, text, face, colour, box, size=200):
        f = font(face, size)
        b = f.getbbox(text)
        w = b[2] - b[0] + 24
        high = max(214, b[3] - b[1] + 24)
        img = Image.new("RGBA", (w + 250, high), colour + (0,))
        ImageDraw.Draw(img).text((12 - b[0], (high - b[3] + b[1]) // 2 - b[1]), text, colour + (255,), f)
        img.paste(badge(name, box), (w + 26, (high - 210) // 2))
        img.resize((2048, 256), Image.LANCZOS).save(os.path.join(OUT, "title_%s.png" % name))
        return img.width / img.height
    whole = (60, 60, 480, 480)
    shapes = {
        "qantas": title("qantas", "QANTAS", "ariali.ttf", (30, 30, 34), (40, 90, 470, 520)),
        "canada": title("canada", "AIR CANADA", "arialbd.ttf", (24, 24, 26), (105, 100, 425, 420)),
        "emirates": title("emirates", "Emirates", "georgiab.ttf", (176, 136, 60), whole),
        "american": title("american", "American", "arialbd.ttf", (54, 73, 92), whole),
        "united": title("united", "UNITED", "arialbd.ttf", (0, 40, 120), whole),
        "delta": title("delta", "DELTA", "arialbd.ttf", (0, 30, 80), (80, 50, 480, 450)),
        "southwest": title("southwest", "Southwest", "arialbd.ttf", (255, 255, 255), whole),
        "british": title("british", "BRITISH AIRWAYS", "times.ttf", (24, 44, 104), whole),
        "lufthansa": title("lufthansa", "Lufthansa", "arialbd.ttf", (5, 22, 77), (105, 95, 435, 425)),
        "singapore": title("singapore", "SINGAPORE AIRLINES", "times.ttf", (16, 34, 92), (60, 80, 460, 480)),
        "klm": title("klm", "KLM", "ariblk.ttf", (255, 255, 255), (85, 80, 455, 450)),
        "qatar": title("qatar", "QATAR", "georgia.ttf", (92, 6, 50), (120, 125, 420, 425)),
        "skypilot": title("skypilot", "SKY PILOT", "arialbd.ttf", (25, 70, 140), whole),
    }
    with open(os.path.join(OUT, "titles.txt"), "w") as f:
        f.write("\n".join("%s %.4f" % kv for kv in shapes.items()))


def pictures():
    n = 512
    c = np.arange(n, dtype=np.float32) / n
    x, y = np.meshgrid(c, c)
    layers = [fbm(x * 4, y * 4, 6, 1, 4), fbm(x * 16, y * 16, 5, 11, 16), fbm(x * 8, y * 8, 6, 21, 8),
              1 - 2 * np.abs(fbm(x * 6, y * 6, 5, 31, 6))]
    Image.fromarray(np.dstack([np.clip((v - v.mean()) / v.std() * 42 + 128, 0, 255) for v in layers])
                    .astype(np.uint8)).save(os.path.join(OUT, "noise.png"))
    n = 256
    c = (np.arange(n, dtype=np.float32) + .5) / n * 2 - 1
    x, y = np.meshgrid(c, c)
    tiles = []
    for k in range(4):      # four different cloud puffs side by side
        edge = 1 - np.hypot(x, y) + .75 * fbm(x * 2.2 + 9 * k + 4, y * 2.2 + 5, 6, 50 + k)
        a = smooth(.12, .85, edge) * smooth(1.0, .75, np.hypot(x, y))
        lump = np.clip(.5 + .9 * fbm(x * 3 + 7 * k + 4, y * 3 + 4, 5, 60 + k), 0, 1)
        tiles.append(np.dstack([lump * 255] * 3 + [a * 255]))
    Image.fromarray(np.concatenate(tiles, 1).astype(np.uint8)).save(os.path.join(OUT, "puffs.png"))

    def runway(name, number_a, number_b, width, length):
        w, h = 512, 4096
        X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        mx, my = (X / w - .5) * width, (Y / h - .5) * length
        base = 74 + 9 * fbm(mx / 9, my / 9, 5, 5) + rng.normal(0, 3, (h, w))
        base = base - 5 * (np.abs(my % 60) < .5)
        ends = np.exp(-((np.abs(my) - length * .5 + 200) / 95) ** 2)
        base = base - 30 * ends * np.exp(-((np.abs(mx) - 3.6) / 2.2) ** 2) * (.8 + .4 * fbm(mx / .7, my / 60, 3, 6))
        img = Image.fromarray(np.dstack([base, base + 1, base + 4]).clip(0, 255).astype(np.uint8))
        paint = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(paint)

        def box(x0, y0, x1, y1):
            x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            d.rectangle([(x0 / width + .5) * w, (y0 / length + .5) * h, (x1 / width + .5) * w, (y1 / length + .5) * h],
                        fill=225)
        e, half = width / 2, length / 2
        for s in (-1, 1):
            box(s * (e - 1.6), -half, s * (e - .8), half)
            for t in (-1, 1):
                for k in range(6):
                    box(s * (2.6 + k * 2.9), t * (half - 10), s * (4.4 + k * 2.9), t * (half - 42))
                box(s * 5, t * (half - 250), s * 10, t * (half - 300))
        for k in np.arange(-half + 110, half - 110, 50):
            box(-.5, k, .5, k + 28)
        # numbers: drawn tall because the picture is squashed along the runway
        for text, end in ((number_a, 1), (number_b, -1)):
            tile = Image.new("L", (300, 200), 0)
            ImageDraw.Draw(tile).text((150, 100), text, 255, font("arialbd.ttf", 170), anchor="mm")
            tile = tile.resize((int(13 / width * w), int(26 / length * h)), Image.LANCZOS)
            if end < 0:
                tile = tile.rotate(180)
            paint.paste(tile, (w // 2 - tile.width // 2, int((end * (half - 66) / length + .5) * h) - tile.height // 2))
        wear = np.clip(1.05 + .9 * fbm(mx / 2, my / 2, 4, 8) - .75 * ends * (np.abs(mx) < 7), .15, 1)
        img.paste((226, 226, 220), (0, 0), Image.fromarray((np.asarray(paint) * wear).astype(np.uint8)))
        img.save(os.path.join(OUT, name), quality=90)
    runway("runway1.jpg", "36", "18", 46, 1500)
    runway("runway2.jpg", "01", "19", 40, 1200)

    def dial(name, title, marks, arcs=()):
        q = 512
        img = Image.new("RGB", (q, q), (18, 19, 22))
        d = ImageDraw.Draw(img)
        big, tiny = font("arialbd.ttf", 52), font("arialbd.ttf", 34)
        for a0, a1, colour in arcs:
            d.arc((22, 22, q - 22, q - 22), a0 - 90, a1 - 90, colour, 16)
        for ang, label in marks:
            a = math.radians(ang)
            sx, sy = math.sin(a), -math.cos(a)
            r0 = 196 if label is not None else 214
            d.line((256 + sx * r0, 256 + sy * r0, 256 + sx * 240, 256 + sy * 240), (240, 240, 235),
                   8 if label is not None else 4)
            if label:
                d.text((256 + sx * 155, 256 + sy * 155), label, (240, 240, 235), big, anchor="mm")
        d.text((256, 345), title, (190, 192, 196), tiny, anchor="mm")
        img.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, "dial_%s.png" % name))
    dial("speed", "SPEED", [(-140 + 14 * k, str(k * 15) if k % 4 == 0 else ("" if k % 2 == 0 else None)) for k in range(21)],
         [(-90, 80, (60, 170, 80)), (80, 120, (235, 190, 50)), (120, 142, (220, 60, 50))])
    dial("alt", "HEIGHT", [(k * 7.2, str(k // 5) if k % 5 == 0 else None) for k in range(50)])
    dial("climb", "CLIMB", [(-90 + k * 30, {0: "0", 2: "2", 4: "4", -2: "2", -4: "4"}.get(k)) for k in range(-5, 6)])
    dial("turn", "TURN", [(a, "") for a in (-90, -60, 60, 90, 0)])
    dial("power", "POWER", [(-120 + 24 * k, str(k * 10) if k % 2 == 0 else "") for k in range(11)],
         [(-120, 72, (60, 170, 80)), (72, 120, (235, 190, 50))])
    dial("compass", "", [(k * 10, {0: "N", 9: "E", 18: "S", 27: "W"}.get(k, "" if k % 3 == 0 else None)) for k in range(36)])


if __name__ == "__main__":
    jobs = {"pictures": pictures, "liveries": liveries, "terrain": terrain}
    for job in sys.argv[1:] or jobs:
        t = time.time()
        jobs[job]()
        print("%s %.1fs" % (job, time.time() - t))
