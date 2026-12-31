"""Traffic on the roads and boats on the sea."""
import math
import random

from layout import CITY, CITY_BLOCK, GROUND, HALF, ROADS
from people import person
from shapes import GLASSY, MATT, METAL, Mesh, hexcol

COLOURS = ["c8402f", "2f6fb0", "e8eaec", "22252a", "f2b01e", "8d949b", "3f8f5a", "d9dcdf", "6b2f3a", "31475e"]


def curve(pts, n=10):
    """A smooth line through points, the same way the roads were painted."""
    p, out = [pts[0]] + list(pts) + [pts[-1]], []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t ** 3) for i in (0, 1)))
    return out + [pts[-1]]


def car(rnd):
    """0 car, 1 van, 2 bus."""
    m, kind = Mesh(), rnd.choices((0, 1, 2), (7, 2, 1))[0]
    col, glass, tyre = hexcol(rnd.choice(COLOURS)), hexcol("18242e", GLASSY), hexcol("151515", MATT)
    long, wide, high = ((4.3, 1.8, .75), (5.4, 2.0, 1.0), (10.5, 2.5, 1.1))[kind]
    m.hexa([(-wide / 2, -long / 2, .35), (wide / 2, -long / 2, .35), (wide / 2, long / 2, .35), (-wide / 2, long / 2, .35)],
           [(-wide * .47, -long * .49, .35 + high * .75), (wide * .47, -long * .49, .35 + high * .75), (wide * .46, long * .48, .30 + high * .65), (-wide * .46, long * .48, .30 + high * .65)], col)
    back, front, top = ((-.36, .24, 1.45), (-.49, .34, 2.1), (-.49, .47, 2.9))[kind]
    z = .33 + high * .70
    m.hexa([(-wide * .45, long * back, z), (wide * .45, long * back, z), (wide * .45, long * front, z), (-wide * .45, long * front, z)],
           [(-wide * .38, long * (back + (.08 if kind == 0 else 0)), top), (wide * .38, long * (back + (.08 if kind == 0 else 0)), top),
            (wide * .38, long * (front - .13 / (1 + kind)), top), (-wide * .38, long * (front - .13 / (1 + kind)), top)], glass)
    m.box(0, long * (back + front) / 2 - .03 * long, top + .02, wide * .74, long * (front - back) * .72, .07, col)
    for s in (-1, 1):
        for y in (-.31, .31):
            m.tube([(-.11, .05), (-.11, .33), (.11, .33), (.11, .05)], tyre, axis="x", at=(s * (wide / 2 - .08), y * long, .33), sides=10, smooth=False)
    lamp = Mesh()
    for s in (-1, 1):
        lamp.box(s * wide * .33, long * .485, .70, .32, .08, .16, hexcol("fff2cf"))
        lamp.box(s * wide * .33, -long * .492, .75, .30, .06, .14, hexcol("ff2a1c"))
    return m, lamp


class Town:
    def __init__(self, game):
        self.g = game
        self.root = game.render.attachNewNode("traffic")
        rnd, w = random.Random(8), game.world
        self.cars = []
        lines = [curve(r) for r in ROADS]
        cx, cy, rad = CITY
        for k in range(-4, 5):                  # the streets of the city
            half = math.sqrt(max(0, (rad - 60) ** 2 - (k * CITY_BLOCK) ** 2))
            if half > 200:
                lines += [[(cx + k * CITY_BLOCK, cy - half), (cx + k * CITY_BLOCK, cy + half)], [(cx - half, cy + k * CITY_BLOCK), (cx + half, cy + k * CITY_BLOCK)]]
        for line in lines:
            at = [0.0]
            for a, b in zip(line, line[1:]):
                at.append(at[-1] + math.dist(a, b))
            for k in range(max(2, int(at[-1] / 260))):
                body, lamp = car(rnd)
                np_ = self.root.attachNewNode("car")
                body.node(np_)
                glow = lamp.node(np_)
                glow.setShaderInput("look", (3, 0, 0, 0))
                self.cars.append([np_, line, at, rnd.uniform(0, at[-1] * 2), rnd.uniform(9, 16) * (.7 if len(line) == 2 else 1), 0])
        self.boats = []
        while len(self.boats) < 14:
            a, r = rnd.uniform(0, math.tau), rnd.uniform(2600, 3900)
            x, y = math.cos(a) * r, math.sin(a) * r
            if abs(x) > HALF - 150 or abs(y) > HALF - 150 or max(w.ground(x + i * 130, y + j * 130) for i in (-1, 0, 1) for j in (-1, 0, 1)) > -7:
                continue
            m, big = Mesh(), len(self.boats) % 5 == 0
            hull, white = hexcol(rnd.choice(("c0392b", "23415f", "f2f2ee"))), hexcol("eef0f0")
            n, b, h = (26, 5.0, 4.5) if big else (5, 1.5, 1.1)
            m.hexa([(-b * .7, -n, -1), (b * .7, -n, -1), (b * .55, n * .55, -1), (-b * .55, n * .55, -1)], [(-b, -n, h), (b, -n, h), (b, n * .55, h), (-b, n * .55, h)], hull)
            m.hexa([(-b * .55, n * .55, -1), (b * .55, n * .55, -1), (.05, n * .8, -1), (-.05, n * .8, -1)], [(-b, n * .55, h), (b, n * .55, h), (.08, n * 1.08, h * 1.15), (-.08, n * 1.08, h * 1.15)], hull)
            if big:
                for q in range(3):
                    m.box(0, -n * .25, h + 1.4 + q * 2.7, b * 1.75 - q, n * (1.2 - q * .16), 1.4, white)
                    m.box(0, -n * .25, h + 2.7 + q * 2.7, b * 1.68 - q, n * (1.18 - q * .16), 1.3, hexcol("20303c", GLASSY))
                m.tube([(0, 1.7), (5, 1.4)], hexcol("d8902a"), axis="z", at=(0, -n * .5, h + 8), sides=12)
            else:
                m.tube([(0, .10), (12, .06)], hexcol("d9dcdf", METAL), axis="z", at=(0, .6, h), sides=6)
                m.tri((0, .5, h + 1.0), (0, .55, h + 11.6), (0, -4.6, h + 1.1), white)
                m.tri((0, .8, h + 10.5), (0, 4.9, h + .5), (0, .9, h + 1.0), white)
                person(m, .3, -3.4, h - .3, rnd)
            np_ = self.root.attachNewNode("boat")
            m.node(np_).setTwoSided(True)
            np_.setPos(x, y, 0)
            self.boats.append([np_, x, y, rnd.uniform(60, 110), rnd.uniform(0, 6), 4.5 if big else 2.4])

    def update(self, t, dt):
        eye = self.g.camera.getPos(self.g.render)
        world = self.g.world
        for c in self.cars:
            np_, line, at, s, v, k = c
            long = at[-1]
            c[3] = s = (s + v * dt) % (long * 2)
            d, way = (s, 1) if s < long else (2 * long - s, -1)
            while at[k + 1] < d:
                k += 1
            while at[k] > d:
                k -= 1
            c[5] = k
            (ax, ay), (bx, by) = line[k], line[k + 1]
            n = max(.01, at[k + 1] - at[k])
            u, dx, dy = (d - at[k]) / n, (bx - ax) / n * way, (by - ay) / n * way
            x, y = ax + (bx - ax) * u + dy * 2.1, ay + (by - ay) * u - dx * 2.1
            if abs(x - eye.x) + abs(y - eye.y) > 2300:
                np_.hide()
                continue
            np_.show()
            z = world.height(x, y)
            np_.setPosHpr(x, y, z + .12, -math.degrees(math.atan2(dx, dy)), math.degrees(math.atan((world.height(x + dx * 3, y + dy * 3) - z) / 3)), 0)
        for np_, x, y, r, a, v in self.boats:
            q = a + t * v / r
            np_.setPosHpr(x + math.cos(q) * r, y + math.sin(q) * r, math.sin(t * .8 + a) * .22, math.degrees(q), math.sin(t * .7 + a) * 1.6, math.sin(t * .9 + a * 2) * 3)
