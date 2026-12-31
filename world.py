"""The island: ground, runway, trees, houses, clouds, sea and sky."""
import math
import random

from panda3d.core import Fog, TransparencyAttrib

from shapes import Mesh, hexcol

GROUND = 8.0            # height of the flat land around the runway
RUNWAY_W, RUNWAY_L = 34, 620
CELL, CELLS = 25, 144
HALF = CELL * CELLS / 2
PEAKS = [(-560, 820, 330, 230), (-250, 1000, 210, 180), (-880, 520, 220, 190),
         (760, 620, 130, 220), (820, -620, 90, 260), (-800, -520, 70, 240)]
HORIZON = (0.80, 0.93, 0.99)

LAND_SPOTS = {"castle": (640, -120), "village": (-330, -330), "lighthouse": (240, -1190)}


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def raw_height(x, y):
    r, a = math.hypot(x, y), math.atan2(y, x)
    edge = 1370 + 110 * math.sin(3 * a + 1) + 60 * math.sin(5 * a + 2)
    land = smooth((edge - r) / 230 + .3)
    hills = 7 * math.sin(x / 130 + 1) * math.cos(y / 160) + 4 * math.sin(x / 61 + y / 83)
    tops = sum(h * math.exp(-((x - px) ** 2 + (y - py) ** 2) / (2 * (w * .55) ** 2)) for px, py, h, w in PEAKS)
    rough = tops * .13 * math.sin(x / 37 + y / 51) * math.cos(y / 33)
    z = -14 + 22 * land + land * (max(-4, hills) + tops + rough)
    flat = 1 - smooth((max(abs(x) - 70, abs(y) - 390) / 110))
    for sx, sy in LAND_SPOTS.values():
        flat = max(flat, (1 - smooth((math.hypot(x - sx, y - sy) - 90) / 90)) * (r < 1250))
    return z + (GROUND - z) * flat


class World:
    def __init__(self, parent):
        self.root = parent.attachNewNode("world")
        self.rnd = random.Random(7)
        self.heights = [[raw_height(-HALF + i * CELL, -HALF + j * CELL)
                         for j in range(CELLS + 1)] for i in range(CELLS + 1)]
        self._ground()
        self._runway()
        self._scenery()
        self._clouds()
        self._sea_and_sky(parent)

    def height(self, x, y):
        """Height of the ground (or the sea, 0) under a point."""
        fx, fy = (x + HALF) / CELL, (y + HALF) / CELL
        i, j = int(math.floor(fx)), int(math.floor(fy))
        if not (0 <= i < CELLS and 0 <= j < CELLS):
            return 0.0
        u, v, h = fx - i, fy - j, self.heights
        a, b, c, d = h[i][j], h[i + 1][j], h[i + 1][j + 1], h[i][j + 1]
        z = a + (b - a) * u + (c - b) * v if u >= v else a + (c - d) * u + (d - a) * v
        return max(0.0, z)

    def slope(self, x, y):
        return max(abs(self.height(x + 8, y) - self.height(x - 8, y)),
                   abs(self.height(x, y + 8) - self.height(x, y - 8))) / 16

    @staticmethod
    def on_runway(x, y):
        return abs(x) < RUNWAY_W / 2 + 6 and abs(y) < RUNWAY_L / 2 + 20

    def _ground(self):
        m, h = Mesh(), self.heights
        sand, rock, snow = (246, 220, 150), (142, 128, 120), (252, 254, 255)
        greens = [(112, 196, 84), (98, 183, 76), (126, 206, 92)]

        def colour(z, steep, x, y):
            if z < 3.2:
                base = sand
            elif z > 195 + 14 * math.sin(x / 40 + y / 30):
                base = snow
            elif z > 105 + 16 * math.sin(x / 50) or steep > .95:
                base = rock
            else:
                base = greens[int(1.5 + 1.49 * math.sin(x / 90 + math.sin(y / 70) * 2))]
            k = self.rnd.uniform(.95, 1.03)
            return tuple(min(255, int(c * k)) for c in base) + (255,)

        for i in range(CELLS):
            for j in range(CELLS):
                x, y = -HALF + i * CELL, -HALF + j * CELL
                a, b, c, d = h[i][j], h[i + 1][j], h[i + 1][j + 1], h[i][j + 1]
                if max(a, b, c, d) < -10:
                    continue
                A, B = (x, y, a), (x + CELL, y, b)
                C, D = (x + CELL, y + CELL, c), (x, y + CELL, d)
                for tri, zs in (((A, B, C), (a, b, c)), ((A, C, D), (a, c, d))):
                    m.tri(*tri, colour(sum(zs) / 3, (max(zs) - min(zs)) / CELL, x, y))
        m.node(self.root, "ground")

    def _runway(self):
        m, z = Mesh(), GROUND + .1

        def patch(x, y, w, d, col, up=0.0):
            m.quad((x - w / 2, y - d / 2, z + up), (x + w / 2, y - d / 2, z + up),
                   (x + w / 2, y + d / 2, z + up), (x - w / 2, y + d / 2, z + up), col)
        white = hexcol("ffffff")
        patch(0, 0, RUNWAY_W, RUNWAY_L, hexcol("565d6b"))
        patch(52, -170, 70, 90, hexcol("6d7482"))
        for s in (-1, 1):
            patch(s * (RUNWAY_W / 2 - 1.5), 0, 1, RUNWAY_L - 10, white, .06)
            for k in range(6):
                patch(-12.5 + k * 5, s * (RUNWAY_L / 2 - 22), 2.6, 26, white, .06)
        for y in range(-240, 241, 40):
            patch(0, y, 1.6, 20, white, .06)
        np = m.node(self.root, "runway")
        np.setDepthOffset(2)

        b, z = Mesh(), GROUND       # hangar, tower and windsock
        b.box(78, -170, z + 7, 34, 46, 14, hexcol("e8eef5"))
        b.tube([(-24, 17), (24, 17)], hexcol("e5483b"), at=(78, -170, z + 13), sides=20)
        b.tube([(-24, .1), (-24, 17), (-23.9, 17)], hexcol("e8eef5"), at=(78, -170, z + 13), sides=20)
        b.box(60.7, -170, z + 5, 1, 30, 10, hexcol("4a5262"))
        b.box(70, -80, z + 13, 9, 9, 26, hexcol("fff3d6"))
        b.tube([(26, 6), (31, 9)], hexcol("e5483b"), axis="z", at=(70, -80, z), sides=8, smooth=False)
        b.tube([(31, 9), (37, 10)], hexcol("7fd3f5"), axis="z", at=(70, -80, z), sides=8, smooth=False)
        b.tube([(37, 11), (40, .1)], hexcol("e5483b"), axis="z", at=(70, -80, z), sides=8, smooth=False)
        b.box(-32, -120, z + 4, .4, .4, 8, white)
        b.tube([(0, 1.1), (2, .95), (4, .8), (6, .6)],
               [hexcol("ff7a1a"), white, hexcol("ff7a1a")], at=(-32, -120, z + 8), sides=10)
        for y in range(-300, 301, 50):
            for s in (-1, 1):
                b.ball(s * (RUNWAY_W / 2 + 3), y, z + .5, .6, hexcol("ffd84d"), 4, 6)
        b.node(self.root, "airport")

    def _scenery(self):
        m, rnd, n = Mesh(), self.rnd, 0
        trunk = hexcol("7d5233")
        greens = [hexcol(c) for c in ("2f8f4a", "3aa655", "24793f")]
        while n < 620:
            x, y = rnd.uniform(-1300, 1300), rnd.uniform(-1300, 1300)
            z = self.height(x, y)
            near = min(math.hypot(x - a, y - b) for a, b in LAND_SPOTS.values())
            if not 5 < z < 110 or self.slope(x, y) > .7 or (abs(x) < 120 and abs(y) < 460) or near < 120:
                continue
            n += 1
            s, col = rnd.uniform(.9, 1.7), rnd.choice(greens)
            m.tube([(-1, .7 * s), (4 * s, .5 * s)], trunk, axis="z", at=(x, y, z), sides=5, smooth=False)
            if rnd.random() < .6:
                for k in range(2):
                    m.tube([((3 + 4 * k) * s, (4 - 1.2 * k) * s), ((10 + 4 * k) * s, .1)], col,
                           axis="z", at=(x, y, z), sides=7, smooth=False)
            else:
                m.ball(x, y, z + 7 * s, 4 * s, col, 5, 7)
        # village
        vx, vy = LAND_SPOTS["village"]
        roofs = [hexcol(c) for c in ("e5483b", "f08a24", "3f7fd1", "8a4fbf")]
        for k in range(14):
            a, r = k * 2.4, 22 + 17 * math.sqrt(k)
            x, y, w = vx + math.cos(a) * r, vy + math.sin(a) * r, rnd.uniform(9, 13)
            z = self.height(x, y)
            m.box(x, y, z + 4, w, w, 9, hexcol("fff6e3"))
            rise, q = z + 8.5, w * .62
            m.hexa([(x - q, y - q, rise), (x + q, y - q, rise), (x + q, y + q, rise), (x - q, y + q, rise)],
                   [(x - .1, y - q, rise + 6), (x + .1, y - q, rise + 6), (x + .1, y + q, rise + 6),
                    (x - .1, y + q, rise + 6)], roofs[k % 4])
            for s in (-1, 1):
                m.box(x + s * w / 4, y, z + 5, 1.8, w + .3, 2.4, hexcol("58b8e8"))
        # castle
        cx, cy = LAND_SPOTS["castle"]
        z, stone, roof = GROUND, hexcol("cfd3e2"), hexcol("6b4fd0")
        m.box(cx, cy, z + 14, 34, 34, 28, stone)
        for sx in (-1, 1):
            m.box(cx + sx * 34, cy, z + 8, 4, 68, 16, stone)
            m.box(cx, cy + sx * 34, z + 8, 68, 4, 16, stone)
            for sy in (-1, 1):
                at = (cx + sx * 34, cy + sy * 34, z)
                m.tube([(-1, 8), (30, 8)], stone, axis="z", at=at, sides=12)
                m.tube([(30, 10), (48, .1)], roof, axis="z", at=at, sides=12)
        m.tube([(28, 9), (52, 9)], stone, axis="z", at=(cx, cy, z), sides=12)
        m.tube([(52, 12), (76, .1)], roof, axis="z", at=(cx, cy, z), sides=12)
        m.box(cx - 36.2, cy, z + 5, 1, 11, 11, hexcol("7d5233"))
        # lighthouse
        lx, ly = LAND_SPOTS["lighthouse"]
        red, white = hexcol("e5483b"), hexcol("ffffff")
        m.tube([(-2, 8), (9, 7.2), (18, 6.4), (27, 5.6), (36, 5)], [red, white, red, white],
               axis="z", at=(lx, ly, GROUND), sides=14)
        m.tube([(36, 6.5), (37, 6.5), (37, 3.6), (42, 3.6), (42, 5), (47, .1)],
               [red, red, hexcol("ffe680"), red, red], axis="z", at=(lx, ly, GROUND), sides=14)
        # sailing boats
        for k in range(9):
            a = k * .7 + .3
            x, y = math.cos(a) * 1640, math.sin(a) * 1640
            m.hexa([(x - 2, y - 7, -.5), (x + 2, y - 7, -.5), (x + 1, y + 8, -.5), (x - 1, y + 8, -.5)],
                   [(x - 4, y - 9, 3), (x + 4, y - 9, 3), (x + 1, y + 12, 3), (x - 1, y + 12, 3)], hexcol("a8623a"))
            m.hexa([(x - .2, y - 7, 5), (x + .2, y - 7, 5), (x + .2, y + 7, 5), (x - .2, y + 7, 5)],
                   [(x - .1, y, 24), (x + .1, y, 24), (x + .1, y + .5, 24), (x - .1, y + .5, 24)],
                   [white, hexcol("ffc928"), hexcol("ff7a9c")][k % 3])
        m.node(self.root, "scenery")

    def _clouds(self):
        m, rnd = Mesh(), self.rnd
        for _ in range(46):
            x, y, z = rnd.uniform(-2300, 2300), rnd.uniform(-2300, 2300), rnd.uniform(290, 470)
            for k in range(rnd.randint(3, 6)):
                m.ball(x + (k - 2) * 24 + rnd.uniform(-8, 8), y + rnd.uniform(-16, 16), z + rnd.uniform(-4, 8),
                       rnd.uniform(18, 34), (255, 255, 255, 255), 6, 10, .55)
        np = m.node(self.root, "clouds")
        np.setTransparency(TransparencyAttrib.MAlpha)
        np.setAlphaScale(.93)
        self.clouds = np

    def _sea_and_sky(self, parent):
        fog = Fog("haze")
        fog.setColor(*HORIZON)
        fog.setLinearRange(900, 4600)
        self.root.setFog(fog)
        m, far = Mesh(), 6000
        blue = (42, 157, 214, 255)
        step = far // 12
        for i in range(-12, 12):
            for j in range(-12, 12):
                m.quad((i * step, j * step, 0), ((i + 1) * step, j * step, 0),
                       ((i + 1) * step, (j + 1) * step, 0), (i * step, (j + 1) * step, 0), blue)
        m.node(self.root, "sea")
        # shallow water ring round the beach
        ring = Mesh()
        for k in range(120):
            pts = []
            for q in (k, k + 1):
                a = 2 * math.pi * q / 120
                edge = 1370 + 110 * math.sin(3 * a + 1) + 60 * math.sin(5 * a + 2)
                pts += [(math.cos(a) * (edge - 120), math.sin(a) * (edge - 120), .25),
                        (math.cos(a) * (edge + 75), math.sin(a) * (edge + 75), .25)]
            ring.quad(pts[0], pts[1], pts[3], pts[2], (98, 212, 226, 255))
        ring.node(self.root, "shallows").setDepthOffset(1)

        s, r = Mesh(), 100
        stops = [(-90, HORIZON), (0, HORIZON), (7, (.66, .87, .99)), (25, (.36, .70, .96)), (90, (.13, .45, .87))]
        for (e1, c1), (e2, c2) in zip(stops, stops[1:]):
            for part in range(3):
                def mix(t):
                    e = math.radians(e1 + (e2 - e1) * t)
                    return e, tuple(int(255 * (a + (b - a) * t)) for a, b in zip(c1, c2)) + (255,)
                (ea, ca), (eb, cb) = mix(part / 3), mix((part + 1) / 3)
                mid = tuple((p + q) // 2 for p, q in zip(ca, cb))
                for k in range(32):
                    a, b = 2 * math.pi * k / 32, 2 * math.pi * (k + 1) / 32

                    def at(e, t):
                        return (math.cos(e) * math.cos(t) * r, math.cos(e) * math.sin(t) * r, math.sin(e) * r)
                    s.quad(at(ea, a), at(ea, b), at(eb, b), at(eb, a), mid)
        self.sky = s.node(parent, "sky")
        self.sky.setLightOff()
        self.sky.setFogOff()
        self.sky.setTwoSided(True)
        self.sky.setDepthWrite(False)
        self.sky.setDepthTest(False)
        self.sky.setBin("background", 0)
