"""Military bases: the player's own next to the short runway, and three enemy bases. Every building in them can be destroyed."""
import math

import numpy as np

from layout import CELLS, GROUND, HALF
from shapes import GLASSY, MATT, METAL, Mesh, hexcol

HOME = ("Our base", -1440, -1400)
ENEMY = [("North base", 1500, 2050), ("East base", 3000, 0), ("South base", 1000, -2560)]
WIDE = 112              # half the width of the paved square of an enemy base
STRIP = (-1440, -1400, 46, 175)     # the paved part of the home base


def level(h):
    """Makes the land flat where the enemy bases stand. Returns the height of each."""
    c = np.linspace(-HALF, HALF, CELLS + 1)
    X, Y = np.meshgrid(c, c)
    tops = []
    for _, x, y in ENEMY:
        far = np.maximum(abs(X - x), abs(Y - y))
        z = float(h[far < WIDE + 10].mean())
        k = np.clip((far - WIDE - 25) / 110, 0, 1)
        k = k * k * (3 - 2 * k)
        h[:] = h * k + z * (1 - k)
        tops.append(z)
    return tops


def clear(x, y):
    """No trees here."""
    return abs(x - STRIP[0]) < STRIP[2] + 14 and abs(y - STRIP[1]) < STRIP[3] + 14 or any(abs(x - q[1]) < WIDE + 22 and abs(y - q[2]) < WIDE + 22 for q in ENEMY)


class Base:
    def __init__(self, world, name, x, y, z, ours):
        self.world, self.name, self.x, self.y, self.z, self.ours = world, name, x, y, z, ours
        self.m, self.parts, self.guns, self.dishes = Mesh(), [], [], []
        self.wall = hexcol("8d8a72" if ours else "5d6166")
        self.dark = hexcol("5f6b4c" if ours else "3d4146")
        self.sign = hexcol("2f7fe0" if ours else "d8281c")
        if ours:
            self._hangar(-14, 140, 15, 13, 10)
            self._hangar(-14, 100, 15, 13, 10)
            self._tower(8, 62)
            self._bunker(-16, 50, 13, 9, 7)
            self._radar(-18, 14)
            self._tank(-30, -20)
            self._tank(-14, -20)
            self._bunker(-16, -62, 12, 14, 9)
            self._bunker(-16, -104, 12, 14, 9)
            self._gun(22, 160)
            self._gun(22, -160)
            self._gun(-34, -150)
            self._flag(26, 30)
            self._trucks([(20, -40), (20, -52), (20, -64)])
        else:
            self._hangar(-62, 66, 22, 18, 13)
            self._hangar(-62, 12, 22, 18, 13)
            self._tower(-20, -40)
            self._bunker(52, 60, 20, 13, 9)
            self._bunker(56, 8, 14, 17, 12)
            self._radar(26, -26)
            self._tank(66, -48)
            self._tank(84, -48)
            self._tank(75, -66)
            self._gun(-96, -96)
            self._gun(96, 96)
            self._gun(-96, 98)
            self._gun(12, 98)
            self._flag(0, 20)
            self._trucks([(-40, -80), (-28, -80), (-16, -80), (30, -84), (42, -84)])
            self._walls()
        self.np = self.m.node(world.root, "base")
        world.blocks.append(self.np)
        for b in self.parts:
            b.keep, b.base = True, self

    # ---------- the parts ----------

    def _build(self, dx, dy, w, l, high, name, reach=None):
        x, y = self.x + dx, self.y + dy
        b = self.world.building(x, y, self.z, self.z + high, w, l, name, reach)
        self.parts.append(b)
        return b

    def _hangar(self, dx, dy, w, l, high):
        x, y, z, m = self.x + dx, self.y + dy, self.z, self.m
        n = 12
        for i in range(n):
            (ca, sa), (cb, sb) = ((math.cos(math.pi * k / n), math.sin(math.pi * k / n)) for k in (i, i + 1))
            m.quad((x - w, y + ca * l, z + sa * high), (x - w, y + cb * l, z + sb * high), (x + w, y + cb * l, z + sb * high), (x + w, y + ca * l, z + sa * high),
                   self.dark if i % 4 else self.wall, (x, y, z))
            for s in (-1, 1):
                m.tri((x + s * w, y, z), (x + s * w, y + ca * l, z + sa * high), (x + s * w, y + cb * l, z + sb * high), self.wall, (x, y, z))
        for k in range(4):
            m.box(x + w + .15, y + (k - 1.5) * l * .36, z + high * .36, .3, l * .35, high * .72, hexcol("4b5054" if k % 2 else "565c60"))
        m.box(x + w + .2, y, z + high * .84, .3, l * .5, .7, self.sign)
        self._build(dx, dy, w, l, high, "a hangar", (w + .5, l))

    def _bunker(self, dx, dy, w, l, high):
        x, y, z, m = self.x + dx, self.y + dy, self.z, self.m
        m.hexa([(x - w, y - l, z - .5), (x + w, y - l, z - .5), (x + w, y + l, z - .5), (x - w, y + l, z - .5)],
               [(x - w * .88, y - l * .88, z + high), (x + w * .88, y - l * .88, z + high), (x + w * .88, y + l * .88, z + high), (x - w * .88, y + l * .88, z + high)], self.wall)
        m.box(x, y, z + high + .4, w * 1.5, l * 1.5, .9, self.dark)
        for s in (-1, 1):
            m.box(x, y + s * l * .94, z + high * .62, w * 1.2, .8, 1.1, hexcol("14191d", GLASSY))
            m.box(x + s * w * .94, y, z + high * .62, .8, l * 1.2, 1.1, hexcol("14191d", GLASSY))
        m.box(x + w * .97, y, z + 1.6, .6, 3.4, 3.4, self.sign)
        self._build(dx, dy, w, l, high, "a bunker", (w + .4, l + .4))

    def _tower(self, dx, dy):
        x, y, z, m = self.x + dx, self.y + dy, self.z, self.m
        m.box(x, y, z + 9, 6, 6, 19, self.wall)
        m.tube([(18.5, 4.4), (19.5, 6), (23, 6.8)], [self.dark, hexcol("2d4a5e", GLASSY)], axis="z", at=(x, y, z), sides=8, smooth=False)
        m.tube([(23, 7.2), (24, 7.2), (24.6, 1), (32, .12)], [self.dark, self.dark, self.sign], axis="z", at=(x, y, z), sides=8, smooth=False)
        self._build(dx, dy, 3.6, 3.6, 25, "the command tower", (7.4, 7.4))

    def _radar(self, dx, dy):
        x, y, z, m = self.x + dx, self.y + dy, self.z, self.m
        m.box(x, y, z + 3, 10, 10, 7, self.wall)
        m.tube([(6, 1.4), (11, .9)], hexcol("9aa3ad", METAL), axis="z", at=(x, y, z), sides=10)
        d = Mesh()
        for k in range(18):             # the dish that turns round
            a, b = k * math.tau / 18, (k + 1) * math.tau / 18
            for r0, r1 in ((0, 3), (3, 6)):
                q = lambda r, t: (math.cos(t) * r, -1.5 + r * r * .06, math.sin(t) * r * .7 + 2)     # noqa: E731
                d.quad(q(r0, a), q(r1, a), q(r1, b), q(r0, b), hexcol("d7dadd" if (k // 3) % 2 else "b4b9bd"), (0, -40, 0))
        d.bar((0, -1.5, 2), (0, 3.6, 2.2), .25, .25, self.sign)
        np_ = d.node(self.world.root)
        np_.setTwoSided(True)
        np_.setPos(x, y, z + 11)
        self.dishes.append((np_, self._build(dx, dy, 5, 5, 12, "the radar", (5.4, 5.4))))

    def _tank(self, dx, dy):
        self.m.tube([(-.5, 6), (8, 6), (9.6, .1)], [hexcol("d9d6c8"), hexcol("b9b6a8")], axis="z", at=(self.x + dx, self.y + dy, self.z), sides=18, smooth=False)
        self.m.tube([(4, 6.06), (5.4, 6.06)], self.sign, axis="z", at=(self.x + dx, self.y + dy, self.z), sides=18, smooth=False)
        self._build(dx, dy, 5.6, 5.6, 9, "a fuel tank", (6.2, 6.2))

    def _gun(self, dx, dy):
        x, y, z, m = self.x + dx, self.y + dy, self.z, self.m
        for k in range(12):             # sandbags in a ring
            a = k * math.tau / 12
            m.ball(x + math.cos(a) * 4.4, y + math.sin(a) * 4.4, z + .6, 1.3, hexcol("a3946f", MATT), 5, 7, .7)
        m.tube([(-.3, 2.2), (1.6, 1.8), (2.6, .9)], self.dark, axis="z", at=(x, y, z), sides=12, smooth=False)
        for s in (-1, 1):
            m.bar((x + s * .8, y, z + 2.2), (x + s * .8, y + 3.4, z + 6.4), .34, .34, hexcol("23262a", METAL))
        m.box(x, y + .4, z + 2.8, 2.6, .5, 1.8, self.sign)
        self.guns.append((self._build(dx, dy, 4.6, 4.6, 5, "an anti-aircraft gun", (5.8, 5.8)), [x, y, z + 6, 0.0, 0, 0.0]))

    def _flag(self, dx, dy):
        x, y, z = self.x + dx, self.y + dy, self.z
        self.m.tube([(-.5, .22), (17, .12)], hexcol("d9dcdf"), axis="z", at=(x, y, z), sides=8)
        for k in range(6):
            a, b = math.sin(k * 1.1) * .5, math.sin((k + 1) * 1.1) * .5
            for s in (-1, 1):
                self.m.quad((x + a, y + k * 1.1, z + 12.4), (x + b, y + (k + 1) * 1.1, z + 12.4), (x + b, y + (k + 1) * 1.1, z + 16.6), (x + a, y + k * 1.1, z + 16.6), self.sign, (x + s * 9, y, z + 14))

    def _trucks(self, spots):
        for k, (dx, dy) in enumerate(spots):
            x, y, z, m = self.x + dx, self.y + dy, self.z, self.m
            if k % 2:                   # a tank
                m.box(x, y, z + 1.1, 3.4, 6.4, 1.3, self.dark)
                for s in (-1, 1):
                    m.box(x + s * 1.6, y, z + .75, .8, 6.8, 1.4, hexcol("1d1f20", MATT))
                m.box(x, y - .4, z + 2.2, 2.3, 3, 1.1, self.dark)
                m.bar((x, y + 1, z + 2.3), (x, y + 5.4, z + 2.6), .26, .26, hexcol("2a2d2f"))
            else:
                m.box(x, y - .8, z + 2.0, 2.5, 4.4, 2.3, self.dark)
                m.box(x, y + 2.6, z + 1.5, 2.4, 1.8, 1.7, self.wall)
                for s in (-1, 1):
                    for w in (-2.2, 0, 2.6):
                        m.box(x + s * 1.15, y + w, z + .5, .4, 1, 1, hexcol("151515", MATT))
            self.world.solid(x, y, z, z + 2.8, 1.8, 3.4, "a truck")

    def _walls(self):
        x, y, z, w = self.x, self.y, self.z, WIDE + 4
        for s in (-1, 1):
            self.m.box(x + s * w, y, z + 1.4, .8, w * 2, 3.4, self.wall)
            for k in (-1, 1):
                self.m.box(x + k * (w * .5 + 6), y + s * w, z + 1.4, w - 12, .8, 3.4, self.wall)

    # ---------- what is left of it ----------

    @staticmethod
    def dead(b):
        return bool(b.ruin and b.ruin.hurt > .42)

    def left(self):
        return [b for b in self.parts if not self.dead(b)]

    def update(self, t):
        for np_, b in self.dishes:
            if b.ruin:
                np_.hide()
            else:
                np_.show()
                np_.setH(t * 40)


def build(world, tops):
    home = Base(world, *HOME, GROUND, True)
    return [home] + [Base(world, *q, z, False) for q, z in zip(ENEMY, tops)]
