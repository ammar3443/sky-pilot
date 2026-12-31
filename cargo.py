"""Soldiers and a forklift load a cargo plane: pallets go up the ramp, people carry crates, one gives the signs."""
import math
import random

from panda3d.core import Vec3

from people import Body
from shapes import MATT, METAL, Mesh, hexcol

WOOD, GREEN, STRAP, IRON, TYRE = (hexcol(c, MATT) for c in ("9a7748", "56603a", "c9b27a", "3b3f42", "17181a"))


def crate(m, x, y, z, w, d, h, col):
    m.box(x, y, z + h / 2, w, d, h, col)
    for s in (-1, 1):
        m.box(x + s * w * .28, y, z + h / 2, .07, d + .03, h + .03, STRAP)
    m.box(x, y, z + h * .5, w + .03, d + .03, .06, IRON)


def pallet(m, x, y, z, col=GREEN):
    for k in (-.5, 0, .5):
        m.box(x + k, y, z + .06, .12, 1.3, .12, WOOD)
    m.box(x, y, z + .15, 1.3, 1.3, .06, WOOD)
    crate(m, x - .02, y, z + .18, 1.15, 1.15, .75, col)
    crate(m, x + .1, y, z + .93, .8, .9, .45, WOOD)


class Loading:
    """Works in front of the door of one plane. The node looks away from the door: +y is where the crew comes from."""
    def __init__(self, game, x, y, z, h, high, half, open_):
        self.g, self.open, self.high, self.t = game, open_, high, 0.0
        self.root = game.render.attachNewNode("cargo crew")
        self.root.setPosHpr(x, y, z, h, 0, 0)
        self.long = long = high * 2.6
        m = Mesh()
        top = [(-half, -.4, high), (half, -.4, high), (half, long, .06), (-half, long, .06)]
        m.hexa([(a, b, c - .14) for a, b, c in top], top, hexcol("6d7276", METAL))      # the ramp
        for k in range(1, 9):
            b = long * k / 9
            m.bar((-half, b, high * (1 - k / 9) + .06), (half, b, high * (1 - k / 9) + .06), .10, .05, IRON)
        for s in (-1, 1):
            m.bar((s * half, 0, high + 1.0), (s * half * .98, long * .55, high * .45 + .1), .06, .06, IRON)
        m.node(self.root, "ramp")
        self.stock = self.root.attachNewNode("stock")
        m = Mesh()
        for k, (a, b) in enumerate(((6.4, 9), (8.2, 9), (10, 9), (6.4, 11), (8.2, 11), (10, 11), (8.2, 13))):
            pallet(m, a, long + b - 5, 0, (GREEN, hexcol("6b5a3a", MATT), hexcol("4b5560", MATT))[k % 3])
        for k in range(9):
            crate(m, -6.6 - (k % 3) * 1.0, long + 4.5 + (k // 3 % 2), (k // 6) * .55, .8, .7, .5, (WOOD, GREEN)[k % 2])
        self._truck(m, -11.5, long + 3)
        m.node(self.stock)
        self._lift()
        # the way of the people: crates, up the ramp, into the plane, and back empty
        a, b = half * .92, half * .62
        self.way = [(-6.2, long + 3.6, 0), (-a, long + .6, 0), (-a, 0, high), (-a * .8, -4.5, high), (-b, -4.0, high), (-b, 0, high), (-b, long + .6, 0), (-5.2, long + 3.0, 0)]
        self.legs = [math.dist(p, q) for p, q in zip(self.way, self.way[1:] + self.way[:1])]
        self.men = []
        for k in range(5):
            one = Body(self.root, k, "army")
            q = Mesh()
            crate(q, 0, .40, .02, .52, .40, .36, (WOOD, GREEN)[k % 2])
            one.box = q.node(one.body)
            one.at = sum(self.legs) * k / 5
            self.men.append(one)
        self.boss = Body(self.root, 7, "vest")
        self.boss.root.setPosHpr(half + 1.6, long + 1.5, 0, 150, 0, 0)

    def _truck(self, m, x, y):
        for a in (-1, 1):
            for b in (-2.2, -1.0, 1.9):
                m.tube([(-.16, .05), (-.16, .48), (.16, .48), (.16, .05)], TYRE, axis="x", at=(x + a * .95, y + b, .48), sides=14, smooth=False)
        m.box(x, y, .85, 1.9, 6.0, .22, IRON)
        m.hexa([(x - 1, y + 1.3, .95), (x + 1, y + 1.3, .95), (x + 1, y + 3.1, .95), (x - 1, y + 3.1, .95)],
               [(x - .95, y + 1.3, 2.35), (x + .95, y + 1.3, 2.35), (x + .9, y + 2.4, 2.35), (x - .9, y + 2.4, 2.35)], GREEN)
        m.box(x, y - .95, 1.05, 2.1, 4.2, .12, GREEN)
        for s in (-1, 1):
            m.box(x + s * 1.0, y - .95, 1.4, .08, 4.2, .6, GREEN)
        crate(m, x - .4, y - .2, 1.1, 1.0, 1.1, .8, WOOD)
        crate(m, x + .3, y - 1.9, 1.1, 1.1, 1.2, .9, GREEN)

    def _lift(self):
        """The forklift, with the driver and a pallet on the forks."""
        self.lift = self.root.attachNewNode("forklift")
        m, y = Mesh(), hexcol("e3a51c")
        m.box(0, -.35, .62, 1.15, 1.7, .55, y)
        m.box(0, -1.15, .85, 1.1, .5, .75, IRON)
        for a in (-1, 1):
            for b, r in ((.35, .36), (-.95, .28)):
                m.tube([(-.13, .05), (-.13, r), (.13, r), (.13, .05)], TYRE, axis="x", at=(a * .56, b, r), sides=14, smooth=False)
            for b in (.35, -.85):
                m.bar((a * .5, b, .9), (a * .47, b * .8, 2.15), .06, .06, IRON)
            m.bar((a * .3, .72, .1), (a * .3, .72, 2.3), .09, .12, IRON)
        m.box(0, -.22, 2.18, 1.1, 1.3, .06, IRON)
        m.node(self.lift)
        driver = Mesh()
        from people import person
        person(driver, 0, -.35, .88, random.Random(4), sitting=True, kind="army")
        driver.node(self.lift).setScale(.92)
        self.fork = self.lift.attachNewNode("fork")
        m = Mesh()
        for a in (-.3, .3):
            m.box(a, 1.35, .05, .12, 1.2, .05, IRON)
        m.node(self.fork)
        m = Mesh()
        pallet(m, 0, 1.45, .08)
        self.load = m.node(self.fork)
        n, hi = self.long, self.high
        # x, y, z, heading, seconds to get there, what happens there
        self.plan = [(3.2, n + 7.0, 0, -90, 1.5, "take"), (2.4, n + 7.2, 0, -90, 1.4, ""), (0, n + 6.0, 0, -180, 2.6, ""), (0, n + 1.0, 0, -180, 2.2, ""),
                     (0, -.6, hi, -180, 3.6, ""), (0, -4.6, hi, -180, 1.8, "drop"), (0, -.6, hi, -180, 1.8, ""), (0, n + 1.0, 0, -180, 3.4, ""),
                     (0, n + 6.0, 0, -180, 2.2, ""), (2.4, n + 7.2, 0, -90, 2.6, "")]
        self.turn = sum(q[4] for q in self.plan)
        self.lift_at = 0.0

    def update(self, dt):
        g = self.g
        eye = g.camera.getPos(g.render)
        p = self.root.getPos()
        if not self.open() or abs(eye.x - p.x) > 520 or abs(eye.y - p.y) > 520:
            self.root.hide()
            return
        self.root.show()
        self.t += dt
        n, total = self.long, sum(self.legs)
        # the forklift
        self.lift_at = d = (self.lift_at + dt) % self.turn
        for k, q in enumerate(self.plan):
            if d < q[4]:
                break
            d -= q[4]
        was, u = self.plan[k - 1], d / q[4]
        u = u * u * (3 - 2 * u)
        a = Vec3(*was[:3]) + (Vec3(*q[:3]) - Vec3(*was[:3])) * u
        a.z = self.floor(a.y)
        self.lift.setPos(a)
        slope = -math.degrees(math.atan2(self.high, n)) if .2 < a.y < n - .2 else 0
        self.lift.setHpr(was[3] + (q[3] - was[3]) * u, -slope, 0)
        full = 1 <= k <= 5
        self.load.show() if full else self.load.hide()
        self.fork.setZ(.12 + .25 * math.sin(math.pi * u) if k in (1, 5) else .15)
        # the people
        for m in self.men:
            m.at = (m.at + 1.25 * dt) % total
            d = m.at
            for k, far in enumerate(self.legs):
                if d <= far:
                    break
                d -= far
            a, b = Vec3(*self.way[k]), Vec3(*self.way[(k + 1) % len(self.way)])
            p = a + (b - a) * (d / far)
            p.z = self.floor(p.y)
            m.root.setPos(p)
            want = -math.degrees(math.atan2(b.x - a.x, b.y - a.y))
            h = m.root.getH()
            m.root.setH(h + ((want - h + 180) % 360 - 180) * min(1, dt * 7))
            m.step(m.at * 4.3, .9)
            if k < 4:
                m.box.show()
                for arm in m.arms:
                    arm.setP(38)
            else:
                m.box.hide()
        self.boss.step(0, 0)
        for s, arm in enumerate(self.boss.arms):        # "come here, come here"
            arm.setP(118 + 34 * math.sin(self.t * 3.2 + s * .3))

    def floor(self, y):
        return max(0, min(self.high, self.high * (1 - y / self.long)))
