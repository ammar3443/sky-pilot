"""The island: ground, sea, sky, clouds, airports, city, towns and trees, and what you can bump into."""
import math
import os
import random

import numpy as np
from panda3d.core import (BitMask32, BoundingSphere, CullBinManager, LODNode, Point3, SamplerState, Texture,
                          TransparencyAttrib)

import shaders
from layout import (CELL, CELLS, CITY, CITY_BLOCK, CITY_STREET, GROUND, HALF, HANGARS, PORTS, ROADS, SIZE, TOWN_BLOCK,
                    TOWN_STREET, TOWNS)
from layout import ALL_RUNWAYS as RUNWAYS
import bases
import ports
from ruin import Building, Ruin
from shapes import GLASSY, MATT, METAL, Mesh, from_arrays, hexcol

NO_SHADOW = BitMask32.bit(5)        # things hidden from the shadow camera
# paved areas besides the runways: centre x, centre y, half width, half length
APRONS = [(105, -150, 46, 330), (41, -690, 19, 10), (75, -590, 16, 112), (41, -20, 19, 10), (41, 560, 19, 10), (105, 370, 46, 200),
          bases.STRIP, (-1218, -1400, 42, 230), (-1270, -1560, 11, 10), (-1270, -1240, 11, 10)]
for _, x_, y_ in PORTS:
    APRONS += [(x_ + 85, y_ + 40, 38, 120), (x_ + 33, y_ - 50, 14, 10), (x_ + 33, y_ + 130, 14, 10)]


class World:
    def __init__(self, parent, texture):
        self.root = parent.attachNewNode("world")
        self.rnd = random.Random(7)
        self.texture = texture
        self.h = np.load(texture.path("height.npy"))
        tops = bases.level(self.h)
        ports.level(self.h)
        self.pads = [(x, y, bases.WIDE, bases.WIDE, z) for (_, x, y), z in zip(bases.ENEMY, tops)]
        self.mended = 0
        self.floors = [(*q, GROUND + .06) for q in APRONS] + [(*q, GROUND + .10) for q in RUNWAYS] + [(*q[:4], q[4] + .06) for q in self.pads]
        self.rows = self.h.tolist()         # plain lists are quicker for single look-ups
        self.solids, self.boxes = {}, 0
        self.blocks, self.attached, self.ruins, self.last = [], [], [], None      # meshes with buildings in them, signs, broken buildings, last thing hit
        self._land()
        self._airports()
        self._buildings()
        self.bases = bases.build(self, tops)
        self._trees()
        self._sea()
        self._clouds()
        self._sky(parent)

    # ---------- questions the game asks ----------

    def ground(self, x, y):
        if self.nowhere:                    # out in space
            return -1e6
        fx, fy = (x + HALF) / CELL, (y + HALF) / CELL
        i, j = int(math.floor(fx)), int(math.floor(fy))
        if not (0 <= i < CELLS and 0 <= j < CELLS):
            return -45.0
        u, v, low, high = fx - i, fy - j, self.rows[j], self.rows[j + 1]
        a, b, c, d = low[i], low[i + 1], high[i + 1], high[i]
        return a + (b - a) * u + (c - b) * v if u >= v else a + (c - d) * u + (d - a) * v

    def height(self, x, y):
        """Height of the ground, or of the sea (0)."""
        return max(0.0, self.ground(x, y)) if not self.nowhere else -1e6

    def slope(self, x, y):
        return max(abs(self.height(x + 10, y) - self.height(x - 10, y)),
                   abs(self.height(x, y + 10) - self.height(x, y - 10))) / 20

    @staticmethod
    def on_runway(x, y):
        return any(abs(x - cx) < w + 4 and abs(y - cy) < l + 15 for cx, cy, w, l in RUNWAYS)

    def solid(self, x, y, z0, z1, w, l=None, name="a building", owner=None):
        """Something you can crash into: a box, or a round thing if l is left out. owner: the Building it is part of."""
        return self.put_solid((x, y, z0, z1, w, l, name, owner))

    def building(self, x, y, z0, z1, w, l, name="a building", reach=None):
        """A solid that can break. reach: the outline of everything that belongs to it (half width, half length)."""
        b = Building(self, name, x, y, *(reach or (w, l)), z0)
        b.add(self.solid(x, y, z0, z1, w, l, name, b))
        return b

    def unsolid(self, things):
        for t in things:
            for i in range(int((t[0] - t[4]) // 50), int((t[0] + t[4]) // 50) + 1):
                r = t[5] if t[5] is not None else t[4]
                for j in range(int((t[1] - r) // 50), int((t[1] + r) // 50) + 1):
                    lot = self.solids.get((i, j), [])
                    lot[:] = [q for q in lot if q is not t]

    def smash(self, game, b, spot, go, energy):
        """Something flew into a building."""
        if not b.ruin:
            b.ruin = Ruin(game, b)
            self.ruins.append(b.ruin)
        b.ruin.hit(spot, go, energy)
        loose = [r for r in self.ruins if not getattr(r.b, "keep", False)]
        while len(loose) > 10:          # only so many broken buildings at once; those of a base stay broken
            self.ruins.remove(loose[0])
            loose.pop(0).put_back()

    def mend(self):
        for r in self.ruins:
            r.put_back()
        self.ruins = []
        self.mended += 1
        for np_, _, _ in self.attached:
            np_.show()

    def put_solid(self, thing):
        x, y, z0, z1, w, l = thing[:6]
        reach = l if l is not None else w
        for i in range(int((x - w) // 50), int((x + w) // 50) + 1):
            for j in range(int((y - reach) // 50), int((y + reach) // 50) + 1):
                self.solids.setdefault((i, j), []).append(thing)
        self.boxes += 1
        return thing

    nowhere = False

    def hit(self, x, y, z):
        """What is at this point? None if nothing."""
        for thing in self.solids.get((int(x // 50), int(y // 50)), ()):
            sx, sy, z0, z1, w, l, name, _ = thing
            if z0 <= z <= z1:
                if (x - sx) ** 2 + (y - sy) ** 2 < w * w if l is None else abs(x - sx) < w and abs(y - sy) < l:
                    self.last = thing
                    return name
        return None

    # ---------- building it ----------

    def _land(self):
        h = self.h.copy()
        c = np.linspace(-HALF, HALF, CELLS + 1, dtype=np.float32)
        X, Y = np.meshgrid(c, c)
        for cx, cy, w, l in RUNWAYS + APRONS + [q[:4] for q in self.pads]:       # sink the grass a little under the paving
            h[(np.abs(X - cx) < w - 1) & (np.abs(Y - cy) < l - 1)] -= .5
        n = 32
        i, j = np.meshgrid(np.arange(n), np.arange(n))
        a = (j * (n + 1) + i).ravel()
        index = np.column_stack([a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]).ravel()
        land = self.root.attachNewNode("land")
        for q in range(0, CELLS, n):
            for p in range(0, CELLS, n):
                z = h[q:q + n + 1, p:p + n + 1]
                if z.max() < -40:
                    continue
                pos = np.column_stack([X[q:q + n + 1, p:p + n + 1].ravel(), Y[q:q + n + 1, p:p + n + 1].ravel(), z.ravel()])
                from_arrays(pos, (0, 0, 1), 255, land, "land", index)
        land.setShader(shaders.make(shaders.LAND_V, shaders.LAND_F))
        land.hide(NO_SHADOW)

    def _airports(self):
        pave = shaders.make(shaders.LAND_V, shaders.PAVE_F)

        def slab(cx, cy, w, l, up, name):
            m = Mesh()
            for k in range(int(math.ceil(l / 50))):
                y0 = cy - l + 2 * l * k / math.ceil(l / 50)
                y1 = cy - l + 2 * l * (k + 1) / math.ceil(l / 50)
                m.quad((cx - w, y0, up), (cx + w, y0, up), (cx + w, y1, up), (cx - w, y1, up), hexcol("888888"))
            np_ = m.node(self.root, name)
            np_.setShader(pave)
            np_.hide(NO_SHADOW)
            return np_
        for a in APRONS:
            slab(*a, GROUND + .06, "apron").setShaderInput("look", (0, 0, 0, 0))
        for cx, cy, w, l, z in self.pads:
            slab(cx, cy, w, l, z + .06, "apron").setShaderInput("look", (0, 0, 0, 0))
        for k, (cx, cy, w, l) in enumerate(RUNWAYS):
            np_ = slab(cx, cy, w, l, GROUND + .10, "runway")
            np_.setDepthOffset(1)
            np_.setShaderInput("look", (1, 0, 0, 0))
            np_.setShaderInput("box", (cx - w, cy - l, cx + w, cy + l))
            np_.setShaderInput("decalTex", self.texture("runway%d.jpg" % min(2, k + 1), aniso=16))

        lamp = Mesh()
        for cx, cy, w, l in RUNWAYS:
            for k in range(int(l * 2 / 50) + 1):
                for s in (-1, 1):
                    lamp.ball(cx + s * (w + 1.5), cy - l + k * 50, GROUND + .35, .28, hexcol("fff3c8"), 4, 6)
            for s, colour in ((-1, "46ff7a"), (1, "ff4a3c")):
                for k in range(9):
                    lamp.ball(cx + (k - 4) * w / 4, cy + s * (l + 2), GROUND + .35, .3, hexcol(colour), 4, 6)
        lamp.node(self.root, "lamps").setShaderInput("look", (3, 0, 0, 0))

        m, plain, z = Mesh(), Mesh(), GROUND
        white, steel = hexcol("d9dcdf"), hexcol("9aa3ad", METAL)
        # terminal: long glass front, curved roof and bridges to the planes
        m.box(196, -120, z + 6, 40, 330, 12, hexcol("c3c8cc", 254))
        self.building(196, -120, z, z + 19, 24, 166, "the terminal", (25, 172))
        for k in range(22):
            y0, y1 = -290 + k * 15.45, -290 + (k + 1) * 15.45
            for i in range(8):
                a, b = math.pi * i / 8, math.pi * (i + 1) / 8
                plain.quad((196 - math.cos(a) * 25, y0, z + 11.5 + math.sin(a) * 7), (196 - math.cos(b) * 25, y0, z + 11.5 + math.sin(b) * 7),
                           (196 - math.cos(b) * 25, y1, z + 11.5 + math.sin(b) * 7), (196 - math.cos(a) * 25, y1, z + 11.5 + math.sin(a) * 7),
                           hexcol("e6e9ec"), (196, (y0 + y1) / 2, z))
        # control tower
        plain.tube([(0, 5), (30, 3.6), (42, 4.2)], hexcol("d5d2c8"), axis="z", at=(170, 140, z), sides=14)
        plain.tube([(42, 5.5), (43, 7), (47.5, 8.2)], [white, hexcol("2d4a5e", GLASSY)], axis="z", at=(170, 140, z), sides=10, smooth=False)
        plain.tube([(47.5, 8.6), (49, 8.6), (50, 2), (58, .15)], [white, white, hexcol("c0392b")], axis="z", at=(170, 140, z), sides=10, smooth=False)
        self.building(170, 140, z, z + 50, 5, 5, "the control tower", (8.7, 8.7))

        def hangar(x, y, w, l, high, colour, door=-1):
            for i in range(12):
                a, b = math.pi * i / 12, math.pi * (i + 1) / 12
                p = (math.cos(a), math.sin(a)), (math.cos(b), math.sin(b))
                plain.quad((x - l, y + p[0][0] * w, z + p[0][1] * high), (x - l, y + p[1][0] * w, z + p[1][1] * high),
                           (x + l, y + p[1][0] * w, z + p[1][1] * high), (x + l, y + p[0][0] * w, z + p[0][1] * high), colour, (x, y, z))
                for s in (-1, 1):
                    plain.tri((x + s * l, y, z), (x + s * l, y + p[0][0] * w, z + p[0][1] * high),
                              (x + s * l, y + p[1][0] * w, z + p[1][1] * high), hexcol("b9bfc4"), (x, y, z))
            for k in range(6):
                plain.box(x + door * (l + .15), y + (k - 2.5) * w * .24, z + high * .36, .3, w * .235, high * .72,
                          hexcol("6f7a84" if k % 2 else "7b8690"))
            self.building(x, y, z, z + high, l, w, "a hangar", (l + .4, w))
        for y in (240, 320, 400, 480):
            if (176, y) in HANGARS:
                continue
            hangar(176, y, 30, 24, 21, hexcol("8fa3b3" if y % 160 else "a9b4bc"))
        for y in (-1590, -1520, -1450, -1380, -1310, -1240):
            hangar(-1148, y, 21, 20, 13, hexcol("6d7355"))
        # windsocks, fuel tanks and parked trucks
        for x, y in ((-42, -560), (-42, 420), (-1330, -1700)):
            plain.box(x, y, z + 3.5, .25, .25, 7, white)
            plain.tube([(0, .9), (1.4, .8), (2.8, .68), (4.2, .55)], [hexcol("ff6a13", MATT), white, hexcol("ff6a13", MATT)],
                       at=(x, y, z + 7), sides=10, smooth=False)
        for k in range(3):
            plain.tube([(0, 7), (9, 7), (10.5, .1)], hexcol("e4e6e6"), axis="z", at=(222 + k * 18, 200, z), sides=16, smooth=False)
            self.building(222 + k * 18, 200, z, z + 10, 6.5, 6.5, "a fuel tank", (7.1, 7.1))
        for k in range(12):
            x, y = 148 + self.rnd.uniform(-3, 3), -285 + k * 38
            colour = hexcol(self.rnd.choice(["f2b01e", "e8eaec", "2f6fb0", "c8402f"]))
            plain.box(x, y, z + 1.3, 2.2, 4.2, 1.7, colour)
            plain.box(x, y + 2.7, z + 1.1, 2.1, 1.3, 1.5, hexcol("20303c", GLASSY))
            for sx in (-1, 1):
                for sy in (-1.4, 2.2):
                    plain.box(x + sx, y + sy, z + .4, .3, .8, .8, hexcol("151515", MATT))
            self.solid(x, y + .5, z, z + 2.4, 1.2, 3, "a truck")
        ports.build(self, plain, m)
        self.blocks += [m.node(self.root, "terminal"), plain.node(self.root, "airport")]
        self.blocks[0].setShaderInput("look", (2, 0, 0, 0))

    def _buildings(self):
        rnd = self.rnd
        cx, cy, rad = CITY
        meshes = {}

        def mesh(x, y):
            return meshes.setdefault((int(x // 300), int(y // 300)), Mesh())
        walls = [hexcol(c) for c in ("b9b4a8", "8f98a0", "a39382", "c9c5bb", "6f7c88", "9c8a7a", "d2d0c8", "55636f")]
        z = GROUND
        n = int(rad // CITY_BLOCK) + 1
        for i in range(-n, n):
            for j in range(-n, n):
                bx, by = cx + (i + .5) * CITY_BLOCK, cy + (j + .5) * CITY_BLOCK
                r = math.hypot(bx - cx, by - cy)
                if r > rad - 40 or (i, j) in ((-2, 1), (1, -2)):      # two blocks stay as parks
                    continue
                centre, room = math.exp(-(r / 300) ** 2), (CITY_BLOCK - CITY_STREET) / 2 - 7
                split = 2 if r > 130 or rnd.random() < .4 else 1
                for a in range(split):
                    for b in range(split):
                        if rnd.random() < .06:
                            continue
                        w = room / split - (3 if split == 2 else 14)
                        x = bx + (a - (split - 1) / 2) * room
                        y = by + (b - (split - 1) / 2) * room
                        w1, w2 = w * rnd.uniform(.7, .98), w * rnd.uniform(.7, .98)
                        tall = 14 + rnd.random() ** 1.6 * 45 + centre * rnd.uniform(25, 150)
                        m, colour = mesh(x, y), rnd.choice(walls)[:3] + (254,)
                        m.box(x, y, z + tall / 2 - 1, w1 * 2, w2 * 2, tall + 2, colour)
                        b = self.building(x, y, z, z + tall, w1, w2)
                        top = z + tall
                        if tall > 60 and rnd.random() < .7:
                            up = tall * rnd.uniform(.15, .35)
                            m.box(x, y, top + up / 2, w1 * 1.35, w2 * 1.35, up, colour)
                            b.add(self.solid(x, y, top, top + up, w1 * .68, w2 * .68, "a building", b))
                            top += up
                            if rnd.random() < .5:
                                m.tube([(0, .7), (rnd.uniform(14, 32), .12)], hexcol("9aa3ad", METAL), axis="z", at=(x, y, top), sides=6)
                        roof = hexcol("77756f", MATT)
                        m.box(x, y, z + tall + .3, w1 * 2 + .8, w2 * 2 + .8, .9, hexcol("a5a29a", MATT))
                        for _ in range(3):
                            m.box(x + rnd.uniform(-.55, .55) * w1, y + rnd.uniform(-.55, .55) * w2, top + 1.4,
                                  rnd.uniform(2, 5), rnd.uniform(2, 5), 2.4, roof)
        tiles = [hexcol(c, MATT) for c in ("a4452f", "8c3b2a", "6b4a3a", "4e5560", "95603a", "5d3b33")]
        plaster = [hexcol(c) for c in ("efe6d3", "e2d2b4", "d8dcdf", "f3efe6", "d9b89a", "c9d3c4")]
        for tx, ty, rad in TOWNS:
            n = int(rad // TOWN_BLOCK) + 1
            for i in range(-n, n):
                for j in range(-n, n):
                    bx, by = tx + (i + .5) * TOWN_BLOCK, ty + (j + .5) * TOWN_BLOCK
                    if math.hypot(bx - tx, by - ty) > rad - 25:
                        continue
                    if (i, j) == (0, 0):        # church in the middle
                        self._church(mesh(bx, by), bx, by, z)
                        continue
                    for k in range(6):
                        if rnd.random() < .12:
                            continue
                        x = bx + (k % 3 - 1) * 23 + rnd.uniform(-2, 2)
                        y = by + (-19 if k < 3 else 19) + rnd.uniform(-2, 2)
                        self._house(mesh(x, y), x, y, z, rnd.uniform(4.6, 6.5), rnd.uniform(4, 5.4),
                                    rnd.choice((3.4, 6.2)), rnd.choice(plaster), rnd.choice(tiles))
        city = self.root.attachNewNode("city")
        for m in meshes.values():
            if m.count:
                self.blocks.append(m.node(city, "blocks"))
        city.setShaderInput("look", (2, 0, 0, 0))

    def _house(self, m, x, y, z, w, l, high, wall, tile, alone=True):
        m.box(x, y, z + high / 2 - .5, w * 2, l * 2, high + 1, wall)
        e, up, top = .7, z + high, z + high + l * .72       # pitched roof with eaves
        a = [(x - w - e, y - l - e, up - .3), (x + w + e, y - l - e, up - .3), (x + w + e, y + l + e, up - .3), (x - w - e, y + l + e, up - .3)]
        ridge = [(x - w - e, y, top), (x + w + e, y, top)]
        inside = (x, y, up)
        m.quad(a[0], a[1], ridge[1], ridge[0], tile, inside)
        m.quad(a[3], a[2], ridge[1], ridge[0], tile, inside)
        m.tri((x - w, y - l, up), (x - w, y + l, up), (x - w, y, top - .25), wall, inside)
        m.tri((x + w, y - l, up), (x + w, y + l, up), (x + w, y, top - .25), wall, inside)
        m.quad(*a, hexcol("6d675c", MATT), (x, y, up + 2))
        m.box(x + w * .5, y + l * .35, top - .2, .9, .9, 2.4, hexcol("8d5a48", MATT))
        if alone:
            self.building(x, y, z, z + high + l * .4, w, l, "a house")

    def _church(self, m, x, y, z):
        stone, slate = hexcol("c8bfa9"), hexcol("4a525c", MATT)
        self._house(m, x + 8, y, z, 14, 7, 10, stone, slate, False)
        m.box(x - 12, y, z + 11, 8, 8, 22, stone)
        m.tube([(22, 5.8), (40, .05)], slate, axis="z", at=(x - 12, y, z), sides=4, smooth=False)
        b = self.building(x + 8, y, z, z + 13, 14, 7, "the church")
        b.x, b.w, b.l = x + 3, 20, 7.8
        b.add(self.solid(x - 12, y, z, z + 34, 4, 4, "the church", b))

    def _trees(self):
        trees = np.load(self.texture.path("trees.npy"))
        trees = trees[[not bases.clear(x, y) and not ports.clear(x, y) for x, y in trees[:, :2]]]
        rnd = random.Random(3)

        def shape(build):
            m = Mesh()
            build(m)
            p, n, c = m.arrays(.2)          # points that are the same are stored once: far less memory
            rows = np.concatenate([np.round(p, 4), np.round(n, 3), c], 1)
            _, first, ids = np.unique(rows, axis=0, return_index=True, return_inverse=True)
            return p[first], n[first], c[first], ids.reshape(-1)
        bark = hexcol("5a4634", MATT)

        def pine(m, sides, layers):
            m.tube([(-2, .45), (3, .3)], bark, axis="z", sides=5, smooth=False)
            for k in range(layers):
                a, b = 1.6 + 9.5 * k / layers, 2.4 + 9.5 * (k + 1.55) / layers
                r = 3.0 * (1 - k / (layers + .7))
                m.tube([(a, .3), (a - .35, r), (b, .04)], hexcol("38502e", MATT), axis="z", sides=sides, smooth=False)

        def leafy(m, lumps, rings, sides):
            m.tube([(-2, .55), (4.5, .35)], bark, axis="z", sides=5, smooth=False)
            for k in range(lumps):
                a = k * 2.2
                off = 0 if lumps == 1 else 1.7
                m.ball(math.cos(a) * off, math.sin(a) * off, 6 + (k % 3) * 1.3, (4.0 if lumps == 1 else 2.9) + rnd.uniform(-.3, .3),
                       hexcol("4f6b30", MATT), rings, sides, .88)
        near = [shape(lambda m: leafy(m, 4, 5, 7)), shape(lambda m: pine(m, 8, 5))]
        far = [shape(lambda m: leafy(m, 1, 3, 5)), shape(lambda m: pine(m, 5, 2))]
        forest = self.root.attachNewNode("trees")
        forest.setShaderInput("look", (7, 0, 0, 0))
        side = 480
        keys = (np.floor(trees[:, 0] / side) * 1000 + np.floor(trees[:, 1] / side)).astype(int)
        for key in np.unique(keys):
            some = trees[keys == key]
            ground = np.array([self.ground(x, y) for x, y in some[:, :2]], np.float32)
            some, ground = some[ground > 3], ground[ground > 3]
            if not len(some):
                continue
            centre = some[:, :2].mean(0)
            lod = LODNode("wood")
            wood = forest.attachNewNode(lod)
            wood.setPos(centre[0], centre[1], ground.mean())
            for shapes, lo, hi in ((near, 0, 1050), (far, 1050, 9000)):
                parts, order, base = [], [], 0
                for kind in (0, 1):
                    pick = some[:, 2] == kind
                    if not pick.any():
                        continue
                    t, g = some[pick], ground[pick]
                    p, n, c, ids = shapes[kind]
                    order.append((ids[None] + (base + np.arange(len(t)) * len(p))[:, None]).ravel())
                    base += len(t) * len(p)
                    a = t[:, 4] * 6.283
                    ca, sa = np.cos(a)[:, None], np.sin(a)[:, None]
                    s = t[:, 3][:, None] * (1.05 if kind else 1.0)
                    x = (p[None, :, 0] * ca - p[None, :, 1] * sa) * s + (t[:, 0] - centre[0])[:, None]
                    y = (p[None, :, 0] * sa + p[None, :, 1] * ca) * s + (t[:, 1] - centre[1])[:, None]
                    z = p[None, :, 2] * s + (g - ground.mean())[:, None]
                    nx = n[None, :, 0] * ca - n[None, :, 1] * sa
                    ny = n[None, :, 0] * sa + n[None, :, 1] * ca
                    nz = np.broadcast_to(n[None, :, 2], nx.shape)
                    tint = (.78 + .5 * ((t[:, 4] * 97) % 1))[:, None, None] * np.array((1, 1, 1))
                    tint[..., 0] *= (.9 + .35 * ((t[:, 4] * 31) % 1))[:, None]
                    col = np.broadcast_to(c[None], (len(t),) + c.shape).astype(np.float32).copy()
                    col[..., :3] = np.clip(col[..., :3] * tint, 0, 255)
                    parts.append((np.stack([x, y, z], -1).reshape(-1, 3), np.stack([nx, ny, nz], -1).reshape(-1, 3),
                                  col.reshape(-1, 4).astype(np.uint8)))
                from_arrays(*(np.concatenate(q) for q in zip(*parts)), wood, "trees", np.concatenate(order))
                lod.addSwitch(hi, lo)
            for (x, y, kind, s, _), g in zip(some.tolist(), ground.tolist()):
                self.solid(x, y, g - 2, g + (11.5 if kind else 9) * s, (1.6 if kind else 2.8) * s, None, "a tree")
        self.forest = forest

    def _sea(self):
        CullBinManager.getGlobalPtr().addBin("sea", CullBinManager.BTFixed, 25)
        tex = Texture("heights")
        n = CELLS + 1
        tex.setup2dTexture(n, n, Texture.TFloat, Texture.FR32)
        tex.setRamImage(self.h.astype("<f4").tobytes())
        tex.setWrapU(SamplerState.WMClamp)
        tex.setWrapV(SamplerState.WMClamp)
        tex.setMinfilter(SamplerState.FTLinear)
        tex.setMagfilter(SamplerState.FTLinear)
        step, many = 1500, 10
        c = np.arange(-many, many + 1) * float(step)
        X, Y = np.meshgrid(c, c)
        n = 2 * many
        i, j = np.meshgrid(np.arange(n), np.arange(n))
        a = (j * (n + 1) + i).ravel()
        index = np.column_stack([a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]).ravel()
        sea = from_arrays(np.column_stack([X.ravel(), Y.ravel(), np.zeros(X.size)]), (0, 0, 1), 255, self.root, "sea", index)
        sea.setShader(shaders.make(shaders.LAND_V, shaders.SEA_F))
        sea.setShaderInput("heightTex", tex)
        sea.setTransparency(TransparencyAttrib.MAlpha)
        sea.setBin("sea", 0)
        sea.setDepthWrite(True)
        sea.hide(NO_SHADOW)

    def _clouds(self):
        rnd = random.Random(12)
        sky = self.root.attachNewNode("clouds")
        shader = shaders.make(shaders.CLOUD_V, shaders.CLOUD_F)
        for _ in range(58):
            a, r = rnd.uniform(0, 6.283), 6800 * math.sqrt(rnd.random())
            x, y, z = math.cos(a) * r, math.sin(a) * r, rnd.uniform(620, 860)
            size = rnd.uniform(.6, 1.5)
            p, n, c = [], [], []
            for _ in range(int(18 + 20 * size)):
                u, v = rnd.gauss(0, 150) * size, rnd.gauss(0, 95) * size
                reach = max(0, 1 - (u / (330 * size)) ** 2 - (v / (230 * size)) ** 2)
                w = rnd.random() ** 1.4 * 150 * size * reach
                s = (55 + 65 * reach) * size * rnd.uniform(.75, 1.15)
                colour = (int(255 * min(1, w / (110 * size))), 0, rnd.randrange(256), rnd.randrange(256))
                for qx, qy in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)):
                    p.append((u, v, w))
                    n.append((qx, qy, s))
                    c.append(colour)
            np_ = from_arrays(np.array(p), np.array(n), np.array(c), sky, "cloud")
            np_.setPos(x, y, z)
            np_.node().setBounds(BoundingSphere(Point3(0, 0, 60), 620 * size))
            np_.node().setFinal(True)
        sky.setShader(shader)
        sky.setShaderInput("puffTex", self.texture("puffs.png", repeat=False))
        sky.setTransparency(TransparencyAttrib.MAlpha)
        sky.setDepthWrite(False)
        sky.hide(NO_SHADOW)
        self.clouds = sky

    def _sky(self, parent):
        m = Mesh()
        m.ball(0, 0, 0, 100, hexcol("ffffff"), 16, 24)
        self.sky = m.node(parent, "sky")
        self.sky.setShader(shaders.make(shaders.SKY_V, shaders.SKY_F))
        self.sky.setTwoSided(True)
        self.sky.setDepthWrite(False)
        self.sky.setDepthTest(False)
        self.sky.setBin("background", 0)
        self.sky.hide(NO_SHADOW)
