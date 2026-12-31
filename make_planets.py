"""Paints the planets (run once; writes assets/p_*.jpg).  Maps are 2 : 1, west to east and north to south."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
WIDE, HIGH = 2048, 1024
lat = (90 - (np.arange(HIGH) + .5) / HIGH * 180)[:, None].repeat(WIDE, 1).astype(np.float32)
lon = ((np.arange(WIDE) + .5) / WIDE * 360 - 180)[None].repeat(HIGH, 0).astype(np.float32)
a, b = np.radians(lat), np.radians(lon)
BALL = np.stack([np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)], -1)


def lattice(p, seed):
    """Soft random bumps in space, about -1 to 1."""
    grid = np.random.default_rng(seed).uniform(-1, 1, (64, 64, 64)).astype(np.float32)
    i = np.floor(p).astype(np.int32)
    f = p - i
    f = f * f * (3 - 2 * f)
    x, y, z = (i[..., k] & 63 for k in range(3))
    X, Y, Z = (x + 1) & 63, (y + 1) & 63, (z + 1) & 63
    u, v, w = f[..., 0], f[..., 1], f[..., 2]

    def side(z):
        p, q = grid[x, y, z], grid[x, Y, z]
        return (p + (grid[X, y, z] - p) * u) * (1 - v) + (q + (grid[X, Y, z] - q) * u) * v
    return side(z) * (1 - w) + side(Z) * w


def cloud(p, seed, first=2.0, many=7, soft=.5):
    out, size, total = 0, 1.0, 0.0
    for k in range(many):
        out = out + lattice(p * first * 2 ** k + 17.3 * k, seed + k) * size
        total += size
        size *= soft
    return out / total * 1.7


def step(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(x, *stops):
    """Colours between stops (place, 'rrggbb')."""
    at = [q[0] for q in stops]
    cols = np.array([[int(q[1][k:k + 2], 16) for k in (0, 2, 4)] for q in stops], float)
    return np.stack([np.interp(x, at, cols[:, k]) for k in range(3)], -1)


def mix(p, q, k):
    return p + (np.array(q, float) - p) * k[..., None]


def craters(many, small, big, seed, power=2.2):
    """Height and brightness of a ground full of craters."""
    rng = np.random.default_rng(seed)
    high, bright = np.zeros((HIGH, WIDE), np.float32), np.zeros((HIGH, WIDE), np.float32)
    sizes = np.sort((rng.pareto(power, many) + 1) * small)[::-1].clip(0, big)
    for r in sizes:
        z, t = rng.uniform(-1, 1), rng.uniform(-np.pi, np.pi)
        c = np.array([np.sqrt(1 - z * z) * np.cos(t), np.sqrt(1 - z * z) * np.sin(t), z])
        reach = r * 3.4
        la = np.degrees(np.arcsin(z))
        r0, r1 = int(max(0, (90 - la - np.degrees(reach)) / 180 * HIGH)), int(min(HIGH, (90 - la + np.degrees(reach)) / 180 * HIGH + 1))
        far = np.degrees(reach) / max(.02, np.cos(np.radians(min(89.9, abs(la) + np.degrees(reach)))))
        mid = (np.degrees(t) + 180) / 360 * WIDE
        cols = np.arange(WIDE) if far > 170 else np.arange(int(mid - far / 360 * WIDE), int(mid + far / 360 * WIDE) + 2) % WIDE
        rows = np.arange(r0, r1)
        d = np.arccos(np.clip(BALL[r0:r1][:, cols] @ c, -1, 1)) / r
        bowl = np.where(d < 1, (d * d - 1) * .9 + .0, 0) + np.exp(-((d - 1.02) / .17) ** 2) * .55
        if r > .05:
            bowl += np.exp(-(d / .16) ** 2) * .5         # a hill in the middle
        ix = np.ix_(rows, cols)
        high[ix] = high[ix] * np.where(d < 1, .35 + .65 * d, 1) + bowl * r * 9
        if r > .02 and rng.random() < .16:               # a young one with bright rays
            ang = np.arctan2(BALL[r0:r1][:, cols] @ np.cross(c, (0, 0, 1)), (BALL[r0:r1][:, cols] @ np.array([0, 0, 1])) - z * (BALL[r0:r1][:, cols] @ c))
            rays = (.5 + .5 * np.sin(ang * rng.integers(7, 13) + 2 * np.sin(ang * 3))) ** 2
            bright[ix] += np.exp(-d * 1.0) * (.35 + rays)
    return high, bright


def save(name, rgb, high=None):
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "p_%s.jpg" % name), quality=88)
    if high is not None:
        high = (high - high.mean()) * step(89.5, 82, np.abs(lat))
        high = np.clip(128 + high / (np.abs(high).max() * .6 + 1e-6) * 127, 0, 255)
        Image.fromarray(high.astype(np.uint8)).save(os.path.join(OUT, "p_%s_h.jpg" % name), quality=90)


LAND = [
    # North America, with Central America
    [(-168, 66), (-162, 70), (-150, 71), (-130, 70), (-115, 68), (-100, 68), (-94, 72), (-85, 69), (-82, 66), (-93, 61), (-94, 58), (-88, 56), (-82, 55), (-80, 51), (-78, 56), (-77, 62), (-70, 61), (-64, 59), (-60, 55),
     (-56, 52), (-65, 49), (-64, 46), (-60, 46), (-66, 44), (-70, 42), (-74, 40), (-76, 36), (-81, 31), (-80, 26), (-82, 28), (-84, 30), (-90, 29), (-97, 27), (-97, 21), (-91, 18), (-87, 21), (-88, 16), (-83, 14),
     (-82, 9), (-78, 9), (-80, 7), (-86, 11), (-95, 16), (-105, 20), (-110, 27), (-114, 31), (-110, 23), (-117, 33), (-122, 37), (-124, 43), (-124, 48), (-131, 54), (-140, 60), (-150, 60), (-158, 57), (-165, 54), (-158, 59), (-165, 62)],
    [(-55, 60), (-45, 60), (-40, 65), (-22, 70), (-18, 77), (-30, 83), (-50, 82), (-68, 78), (-55, 70)],                              # Greenland
    [(-90, 74), (-70, 71), (-62, 66), (-72, 63), (-78, 70), (-90, 71)], [(-90, 77), (-70, 82), (-65, 82), (-85, 76)], [(-115, 73), (-105, 73), (-108, 69), (-117, 70)],
    [(-84, 22), (-75, 20), (-77, 21), (-82, 23)], [(-74, 19), (-68, 19), (-71, 18)],                                                    # Cuba, Hispaniola
    # South America
    [(-78, 8), (-72, 12), (-62, 10), (-52, 5), (-50, 0), (-40, -3), (-35, -7), (-39, -15), (-41, -22), (-48, -26), (-54, -34), (-58, -38), (-65, -42), (-67, -48), (-69, -54), (-74, -52), (-75, -45), (-73, -37), (-71, -28), (-71, -18), (-77, -12), (-81, -5), (-79, 1)],
    # Africa
    [(-6, 35), (10, 37), (12, 33), (20, 31), (32, 31), (36, 23), (39, 15), (44, 11), (51, 12), (46, 3), (40, -4), (40, -14), (35, -20), (33, -27), (27, -34), (19, -34), (15, -27), (12, -17), (13, -8), (9, -1), (9, 4), (4, 6), (-8, 4), (-14, 9), (-17, 15), (-16, 22), (-10, 30)],
    [(44, -16), (50, -15), (47, -25), (44, -24)],                                                                                       # Madagascar
    # Europe and Asia
    [(-9, 43), (-1, 44), (-2, 48), (2, 51), (8, 54), (10, 58), (14, 54), (20, 55), (24, 59), (30, 60), (22, 60), (24, 65), (18, 62), (17, 57), (12, 56), (5, 59), (6, 63), (14, 68), (25, 71), (40, 67), (34, 65), (44, 66),
     (60, 69), (70, 73), (80, 73), (100, 77), (113, 74), (130, 72), (150, 71), (170, 69), (180, 68), (178, 63), (163, 60), (162, 53), (156, 51), (155, 58), (142, 59), (136, 54), (141, 50), (135, 43), (129, 41), (129, 35), (126, 35), (125, 39), (121, 40),
     (118, 38), (122, 37), (120, 33), (122, 29), (117, 23), (109, 21), (106, 19), (109, 13), (105, 9), (101, 13), (103, 2), (98, 9), (97, 16), (91, 22), (87, 21), (80, 14), (78, 8), (73, 17), (70, 21), (66, 25), (57, 26), (50, 30), (51, 25), (56, 25), (59, 22),
     (52, 16), (44, 13), (39, 21), (35, 28), (35, 36), (27, 37), (27, 40), (41, 41), (38, 46), (30, 46), (28, 41), (23, 40), (23, 37), (19, 42), (13, 45), (18, 40), (16, 38), (9, 44), (3, 43), (-1, 38), (-6, 37), (-9, 38)],
    [(-5, 50), (1, 51), (0, 53), (-2, 56), (-5, 58), (-5, 55), (-3, 54), (-5, 52)], [(-10, 52), (-6, 52), (-6, 55), (-9, 54)], [(-24, 65), (-14, 65), (-18, 63), (-22, 64)],
    [(130, 32), (136, 34), (140, 36), (142, 40), (145, 43), (142, 45), (140, 41), (137, 37), (131, 34)], [(95, 5), (104, -2), (106, -6), (101, -3)], [(106, -6), (114, -8), (110, -7)],
    [(109, 1), (117, 7), (119, 1), (115, -4), (110, -2)], [(120, 0), (125, 1), (121, -5)], [(120, 18), (122, 17), (126, 7), (122, 8), (120, 14)], [(80, 9), (82, 7), (80, 6)],
    [(131, -1), (141, -3), (150, -10), (143, -9), (138, -8), (133, -4)],
    [(114, -22), (122, -18), (130, -12), (136, -12), (140, -17), (142, -11), (146, -19), (153, -26), (150, -37), (144, -39), (138, -34), (131, -31), (124, -33), (115, -34)], [(145, -41), (148, -41), (147, -43)],
    [(173, -35), (178, -38), (175, -41), (174, -38)], [(173, -41), (174, -42), (168, -47), (167, -45)],
]
WATER = [[(28, 42), (41, 42), (37, 46), (31, 46)], [(48, 46), (53, 46), (54, 37), (49, 38)], [(-92, 48), (-84, 46), (-80, 43), (-87, 42), (-86, 46)]]


def earth():
    m = Image.new("L", (WIDE * 2, HIGH * 2), 0)
    d = ImageDraw.Draw(m)
    for shapes, col in ((LAND, 255), (WATER, 0)):
        for s in shapes:
            d.polygon([((x + 180) / 360 * WIDE * 2, (90 - y) / 180 * HIGH * 2) for x, y in s], fill=col)
    m = np.asarray(m.resize((WIDE, HIGH), Image.LANCZOS).filter(ImageFilter.GaussianBlur(5)), np.float32) / 255
    rough, big = cloud(BALL, 11, 9, 6, .6), cloud(BALL, 31, 2.5, 6)
    land = step(.47, .53, m + rough * .17)
    south = step(-68, -71, lat + rough * 6 + 3 * np.sin(b * 3))
    land = np.maximum(land, south)
    warm = np.abs(lat + big * 9)
    col = ramp(warm, (0, "2c5a22"), (9, "3c6a28"), (16, "8f8a4c"), (22, "c7a86c"), (30, "bfa268"), (38, "74803f"), (48, "4c6d33"), (60, "3a5a35"), (68, "76806a"), (74, "dfe6ea"))
    green = step(.05, .5, cloud(BALL, 51, 3.5, 5) + (.6 * np.maximum(step(85, 105, lon) * step(135, 115, lon), step(-108, -84, lon) * step(-22, -40, lon)) - .05))
    col = np.where((warm < 36)[..., None], mix(col, (62, 98, 42), green * .8), col)
    ridge = 1 - np.abs(cloud(BALL, 71, 6, 6, .55)) * 2
    chain = np.exp(-((lon + 70 + (lat < -20) * 0) / 5) ** 2) * (lat < 8) * (lat > -52) + np.exp(-((lon + 113 + (lat - 45) * .6) / 9) ** 2) * (lat > 30) * (lat < 62) + np.exp(-((lat - 33) / 6) ** 2) * np.exp(-((lon - 87) / 15) ** 2)
    col = mix(col, (125, 108, 84), np.clip(step(.45, .9, ridge) * .45 + chain * .7, 0, 1))
    col = mix(col, (240, 244, 248), np.clip(step(.55, 1.0, chain * (ridge * .6 + .5)), 0, 1) * .7)
    col = mix(col, (238, 243, 248), np.maximum(step(64, 74, warm) * (lon > -75) * (lon < -10), np.maximum(south, step(76, 82, lat))))
    col = col * (.86 + .28 * (cloud(BALL, 91, 22, 5, .6) * .5 + .5))[..., None]
    shelf = step(.02, .5, m + rough * .1)
    sea = mix(np.full((HIGH, WIDE, 3), (9., 30., 74.)), (24, 92, 128), shelf * .8) * (.92 + .1 * big)[..., None]
    ice = step(77, 81, lat + rough * 5)
    col = mix(sea * (1 - land[..., None]) + col * land[..., None], (232, 240, 247), ice)
    save("earth", col)
    # one picture for three things: land (red), clouds (green), towns at night (blue)
    swirl = BALL + .10 * np.stack([cloud(BALL, s, 3, 4) for s in (101, 111, 121)], -1)
    air = cloud(swirl * np.array((1, 1, 1.7)), 131, 3, 8, .58) + .20 * np.cos(np.radians(lat * 6)) + .12 * step(40, 60, np.abs(lat)) - .9 * step(66, 84, np.abs(lat))
    town = step(.50, .85, cloud(BALL, 151, 26, 4, .7) + .4 * cloud(BALL, 161, 5, 3)) * land * (1 - south) * (warm < 60) * step(-.3, .25, green - (warm > 15) * (warm < 32) * .5)
    save("earth_x", np.stack([land * 255, step(.02, .62, air) * 255, town * 255], -1))


def moon():
    high, bright = craters(5200, .0052, .16, 5)
    sea = step(.05, .40, cloud(BALL, 201, 1.4, 6) + .55 * BALL[..., 0] - .12)
    g = 148 + 26 * cloud(BALL, 221, 6, 6) + bright * 58
    g = g * (1 - .46 * sea) + high * 14
    save("moon", np.stack([g * 1.01, g, g * .96], -1), high * (1 - .55 * sea) + cloud(BALL, 231, 12, 6, .6) * .10)


def mercury():
    high, bright = craters(6500, .0050, .12, 8)
    g = 128 + 24 * cloud(BALL, 241, 3, 7) + bright * 62 + high * 14
    save("mercury", np.stack([g * 1.06, g * .98, g * .88], -1), high + cloud(BALL, 251, 14, 6, .6) * .10)


def mars():
    high, _ = craters(1500, .0055, .07, 12)
    n = cloud(BALL, 301, 1.7, 8, .56)
    col = ramp(n, (-.9, "5a3222"), (-.35, "7c4026"), (0, "b0603a"), (.4, "c87b4b"), (.9, "deA06c".lower()))
    rift = np.exp(-((lat + 9 + 4 * np.sin(b * 4) + 2 * cloud(BALL, 311, 9, 5)) / 2.0) ** 2) * step(-95, -80, lon) * step(-25, -45, lon)     # the great canyon
    col = mix(col, (74, 36, 26), rift * .75)
    hills = high * .7 + n * .35 - rift * 1.6
    for x, y, r in ((-134, 19, 9), (-113, 1, 5), (-121, -9, 5), (-104, 11, 5)):         # volcanoes
        d = np.hypot((lon - x) * np.cos(a), lat - y) / r
        hills += np.where(d < 1, (1 - d) * 1.6, 0) - 1.1 * np.exp(-(d / .13) ** 2)
        col = mix(col, (205, 140, 98), np.exp(-(d / .7) ** 2) * .5)
    edge = np.abs(lat) + 3.5 * cloud(BALL, 321, 5, 6)
    col = mix(col, (238, 236, 232), step(79, 82, np.where(lat > 0, edge, edge - 4)))
    save("mars", col + (high * 7)[..., None], hills + cloud(BALL, 331, 14, 6, .6) * .14)


def venus():
    swirl = BALL + .16 * np.stack([cloud(BALL, s, 2, 5) for s in (401, 411, 421)], -1)
    n = cloud(swirl * np.array((.8, .8, 3.2)), 431, 2, 7) + .25 * np.sin(np.radians(np.abs(lat) * 5 + 12 * np.cos(b)))
    save("venus", ramp(n, (-.8, "a87838"), (-.2, "cf9f57"), (.25, "e6c484"), (.8, "f6e6bd")), cloud(BALL, 441, 3, 7) * .5)


def bands(name, stops, seed, wild, thin, spots=()):
    push = cloud(BALL * np.array((1, 1, 3.0)), seed, 3, 7, .58)
    curl = cloud(BALL * np.array((1, 1, 4.0)) + push[..., None] * .10, seed + 20, 7, 6, .6)
    y = lat + (push * 2.2 + curl * 1.6) * wild
    storm = np.zeros((HIGH, WIDE))
    for x0, y0, w, h, _ in spots:           # the wind goes round the storms
        d = np.hypot(((lon - x0 + 180) % 360 - 180) / w, (lat - y0) / h)
        y = y + np.exp(-(d / 1.5) ** 2) * (lat - y0) * -.55 + np.exp(-((d - 1.25) / .4) ** 2) * curl * 4 * wild
    col = ramp(y, *stops) + (np.sin(np.radians(y * thin)) * 5 + curl * 13 * min(1, wild))[..., None]
    for x0, y0, w, h, c in spots:
        dx = ((lon - x0 + 180) % 360 - 180) / w
        d = np.hypot(dx, (lat - y0) / h) + curl * .07
        col = mix(col, [int(c[k:k + 2], 16) for k in (0, 2, 4)], step(1.05, .72, d) * (.82 + .18 * np.sin(d * 16)))
        col = mix(col, (240, 226, 204), np.exp(-((d - 1.14) / .10) ** 2) * .55)
    save(name, col)
    return storm


def jupiter():
    bands("jupiter", [(-90, "7d7468"), (-62, "92867a"), (-50, "b7a48c"), (-42, "d9c8ad"), (-36, "a98a6c"), (-31, "e2d3b9"), (-24, "e9dcc6"), (-20, "a5714d"), (-10, "8f5838"), (-7, "d8c0a0"), (-2, "efe4cf"), (4, "e9dbc3"), (7, "a4663f"),
                      (15, "8c5033"), (18, "d8bf9e"), (24, "e6d7bd"), (29, "b08f70"), (34, "dccbb0"), (44, "b9a68e"), (55, "988c7f"), (90, "746d66")], 501, 1.0, 26,
          [(-60, -22, 17, 8, "b8492c"), (40, -33, 6, 3, "efe3d0"), (75, -34, 5, 2.6, "efe3d0"), (110, -33, 5, 2.6, "efe3d0"), (150, 17, 8, 2.4, "6d3a26")])


def saturn():
    bands("saturn", [(-90, "a08a62"), (-60, "bfa678"), (-40, "dcc596"), (-25, "cfb384"), (-12, "e9d6aa"), (0, "f3e5bf"), (10, "e6d0a0"), (22, "d2b787"), (38, "dfc99b"), (55, "bfa87c"), (72, "a3946f"), (90, "8a8f86")], 541, .35, 34)


def uranus():
    bands("uranus", [(-90, "8fc6cf"), (-40, "a3d9df"), (0, "b2e4e8"), (50, "bfecec"), (90, "dcf6f4")], 581, .3, 9)


def neptune():
    bands("neptune", [(-90, "20408f"), (-55, "2c57b4"), (-25, "3a6fd0"), (0, "3466c8"), (25, "447fdc"), (55, "2d58b6"), (90, "1f3f8c")], 621, .8, 15,
          [(-20, -21, 12, 5.5, "1c3274"), (70, -42, 4, 2, "dfeaff"), (-60, 28, 7, 1.2, "e6efff")])


def pluto():
    high, _ = craters(2600, .006, .07, 21)
    n = cloud(BALL, 701, 2, 8, .56)
    col = ramp(n, (-.8, "4a2a1e"), (-.2, "8a6248"), (.2, "b89a7c"), (.8, "d9c7ae"))
    x, y = lon / 24, (lat - 4) / 26         # the famous heart
    heart = step(.05, -.05, (x * x + y * y - 1) ** 3 - x * x * y ** 3 + .05 * cloud(BALL, 711, 6, 5))
    col = mix(col + (high * 8)[..., None], (240, 229, 208), heart * .93)
    save("pluto", col, high * (1 - .9 * heart) + cloud(BALL, 721, 14, 6, .6) * .12)


if __name__ == "__main__":
    for job in sys.argv[1:] or ("earth", "moon", "mercury", "mars", "venus", "jupiter", "saturn", "uranus", "neptune", "pluto"):
        globals()[job]()
        print(job, flush=True)
