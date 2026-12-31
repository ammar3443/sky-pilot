"""Life at the airports: gates with walkways, floodlights, passengers, crew, baggage trains and other planes that
taxi, take off, fly round and land."""
import math
import random

import numpy as np
from panda3d.core import Point3, TextNode, Vec3

from jets import A320, B737, A380, B787, Cargo
from layout import FLOODS, GROUND
from people import Walker, person
from shapes import GLASSY, MATT, METAL, Mesh, hexcol
from world import NO_SHADOW

Z = GROUND
WHITE, STEEL, DARK = hexcol("dfe3e6"), hexcol("9aa3ad", METAL), hexcol("2c3036")
# gate: middle line, the kind of plane that stands there, where the middle of the plane is
GATES = [(-230, B737, 126), (-140, A380, 118), (-50, B787, 122), (40, A320, 126)]


class Trip:
    """A route: legs of points (x, y, height, speed). The first leg is driven backwards."""
    def __init__(self, legs):
        pts, back = [], []
        for k, leg in enumerate(legs):
            p = np.array([leg[0]] + list(leg) + [leg[-1]], float)
            for i in range(1, len(p) - 2):
                a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
                far = math.dist(b[:2], c[:2])
                n = max(3, int(far / 12))
                m0, m1 = (c - a) / 2, (d - b) / 2
                for m, u in ((m0, math.dist(a[:2], b[:2])), (m1, math.dist(c[:2], d[:2]))):     # no overshoot after a long stretch
                    size = np.linalg.norm(m[:2])
                    if size > far:
                        m *= far / size
                for t in np.arange(n) / n:
                    q = b * (2 * t ** 3 - 3 * t * t + 1) + m0 * (t ** 3 - 2 * t * t + t) + c * (3 * t * t - 2 * t ** 3) + m1 * (t ** 3 - t * t)
                    q[2:] = b[2:] + (c[2:] - b[2:]) * t
                    pts.append(q)
                    back.append(k == 0)
            pts.append(p[-1])
            back.append(k == 0)
        self.p, self.back = np.array(pts), np.array(back)
        self.s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.p[:, :2], axis=0).T))])
        self.long = self.s[-1]
        d = np.zeros(len(self.p))
        for k in range(len(self.p)):
            i, j = max(0, k - 1), min(len(self.p) - 1, k + 1)
            if self.back[i] != self.back[k]:
                i = k
            if self.back[j] != self.back[k]:
                j = k
            v = self.p[j, :2] - self.p[i, :2]
            d[k] = math.degrees(math.atan2(-v[0], v[1])) + (180 if self.back[k] else 0)
        self.h = np.degrees(np.unwrap(np.radians(d)))

    def at(self, s):
        return [float(np.interp(s, self.s, c)) for c in (*self.p.T, self.h)]

    def near(self, x, y, frm=0.0, to=1e9):
        """How far along the route the point closest to x, y is."""
        ok = (self.s >= frm) & (self.s <= to)
        d = np.hypot(self.p[:, 0] - x, self.p[:, 1] - y) + ~ok * 1e6
        return float(self.s[d.argmin()])


class Other:
    """A plane flown by the computer."""
    def __init__(self, airport, kind, paint, trip, start, lane, begin):
        self.a, self.trip, self.lane, self.wait = airport, trip, lane, begin
        self.plane = kind(airport.g.render, airport.g.tex)
        self.plane.set_paint(paint)
        x, y = lane["hold"]
        self.hold = trip.near(x, y, 0, trip.long * .5)
        self.push = float(trip.s[int(np.argmin(trip.back)) - 1])
        self.off = trip.near(lane["x"], lane["off"], 0, trip.long * .5)
        self.final = trip.near(lane["x"], lane["final"], trip.long * .5)
        self.down = trip.near(lane["x"], lane["down"], trip.long * .5)
        self.over = None
        self.lost = 0.0             # shot down: seconds until a new one comes
        self.s, self.v, self.up, self.turn, self.stops = start, 0.0, 0.0, 0.0, [0.0]
        self.steer = self.lift = self.r = self.p = 0.0
        self.engine = self.lights = self.gear_down = True
        self.rpm, self.power, self.flaps, self.spoil, self.speed, self.ground, self.nose = .12, 0, 1, 0, 0, True, False
        self.pos = Vec3(0, 0, 0)
        self.passed = {k for k, v in (("push", self.push), ("hold", self.hold)) if start > v}
        self.place(0)

    def runway_free(self):
        g, x = self.a.g, self.lane["x"]
        low, high = self.lane["ends"]
        if g.state == "fly" or g.state == "pause":
            here = abs(g.pos.x - x) < 45 and low - 60 < g.pos.y < high + 60
            if here and g.ground or abs(g.pos.x - x) < 200 and low - 900 < g.pos.y < high + 200 and g.above < 130 and not g.ground:
                return False
        return not any(o is not self and o.lane is self.lane and (o.over or o.hold + 5 < o.s < o.off + 500 or o.turn <= 0 and o.final < o.s < o.down + 700)      # who circles does not block it
                       for o in self.a.others)

    def blocked(self):
        """Is somebody standing or rolling right in front of us?"""
        a = math.radians(self.h)
        fwd = Vec3(-math.sin(a), math.cos(a), 0) * (-1 if self.trip.back[np.searchsorted(self.trip.s, self.s) - 1] else 1)
        lot = [(o.pos, o.plane) for o in self.a.others if o is not self and o.ground]
        if self.a.g.state != "title" and self.a.g.ground:
            lot.append((self.a.g.pos, self.a.g.plane))
        for pos, plane in lot:
            v = pos - self.pos
            d = v.length()
            if d < (self.plane.length + plane.length) * .5 + 22 and v.dot(fwd) > d * .55:
                return True
        return False

    def update(self, t, dt):
        trip = self.trip
        if self.wait > 0:
            self.wait -= dt
        x, y, up, goal, _ = trip.at(self.s)
        if self.over:
            goal = 60
        stop = None
        if "push" not in self.passed:
            stop = self.push
            if self.push - self.s < .6:
                self.passed.add("push")
                self.wait = 6
        elif "hold" not in self.passed:
            stop = self.hold
            if self.hold - self.s < 2 and self.wait <= 0 and self.runway_free():
                self.passed.add("hold")
        elif self.s > trip.long - 60:
            stop = trip.long
            if trip.long - self.s < .4:         # at the gate again: passengers get off and on
                self.s, self.v, self.wait = 0.0, 0.0, 75 if self.plane.name.startswith("C-130") else 45
                self.passed.clear()
                return
        if self.ground and (self.wait > 0 or up < 1 and self.blocked()):
            goal = 0
        if stop is not None:
            goal = min(goal, math.sqrt(max(0, stop - self.s) * 3.2) + .25) if stop - self.s > .2 else 0
            if goal == 0:
                self.v = 0
        rate = 9 if self.v > 22 else 4
        self.v += max(-rate * dt, min(rate * dt, goal - self.v))
        if self.over:                           # flying straight on after a cancelled landing
            self.over[0] += self.v * dt
            self.over[1] = min(110, self.over[1] + 13 * dt)
            if self.over[0] > self.lane["off"] + 900:
                self.s = trip.near(self.lane["x"], self.over[0], self.off, trip.long * .5)
                self.up, self.over = self.over[1] - trip.at(self.s)[2], None
        elif self.turn > 0:                     # somebody is on the runway: go round once more
            self.turn -= self.v * dt / 480
            if self.turn <= 0:
                self.turn = 0 if self.runway_free() else math.tau
        else:
            was, self.s = self.s, self.s + self.v * dt
            if was < self.final <= self.s and not self.runway_free():
                self.turn = math.tau
            elif self.final < self.s < self.down - 60 and self.s > self.down - 850 and not self.runway_free():
                self.over = [y, up + self.up]   # too late for a circle: climb away over the runway
        self.up *= max(0, 1 - dt * .12)
        self.place(dt)

    def place(self, dt):
        x, y, up, _, h = self.trip.at(self.s)
        if self.turn > 0:
            a = math.tau - self.turn            # a circle to the right, starting towards the north
            x, y, h = x + 480 * (1 - math.cos(a)), y + 480 * math.sin(a), h - math.degrees(a)
            up += (1 - math.cos(a)) * 22 * (self.a.others.index(self) if self in self.a.others else 0)     # each at its own height
        up += self.up
        if self.over:
            (y, up), x, h = self.over, self.lane["x"], self.trip.at(self.final)[4]
        was, old = Vec3(self.pos), getattr(self, "h", h)
        self.h, self.ground = h, up < .3
        ground = self.a.g.world.height(x, y) if self.ground else Z
        self.pos = Vec3(x, y, ground + up + self.plane.wheel)
        if dt:
            climb = math.degrees(math.atan2(self.pos.z - was.z, max(1, self.v * dt))) if self.v > 20 and not self.ground else 0
            if not self.ground and up < 14 and self.s > self.final:
                climb = 3                       # nose up just before touching down
            elif not self.ground and self.s < self.off + 900:
                climb = max(climb, 7)
            swing = (h - old) / dt
            ease = min(1, dt * 1.5)
            self.p += (max(-6, min(14, climb)) - self.p) * ease
            self.r += ((-max(-28, min(28, swing * 2.6)) if not self.ground else 0) - self.r) * ease
            self.steer += (max(-1, min(1, -swing / 12)) - self.steer) * ease
        self.speed = self.v
        self.power = 1 if self.s > self.hold and self.s < self.off + 900 else .45 if not self.ground else .2
        self.rpm = .12 if self.wait > 0 and self.s < 1 else .3 + .7 * self.power
        self.gear_down = not self.over and up < 60 and (self.s < self.off or self.s > self.final - 300) or self.ground
        self.flaps = 2 if self.s > self.final else 1 if self.s < self.off + 600 else 0
        self.spoil = 1 if self.ground and self.s > self.down and self.v > 12 else 0
        root = self.plane.root
        root.setPos(self.pos)
        root.setHpr(self.h, self.p, self.r)


class Gate:
    def __init__(self, root, number, y, kind, px, font):
        n, R, L = number, kind.R, kind.length / 2
        low = kind.R * .42 if kind.tall == 1 else kind.R * .5
        self.door = Vec3(px + L - 2.95 * R, y + R + .2, Z + kind.wheel - low)
        a, b = Vec3(177, y + 13, Z + 5.4), Vec3(self.door.x + 1.2, self.door.y + 2.6, self.door.z)
        d = b - a
        self.np = root.attachNewNode("walkway")
        m = Mesh()
        across = Vec3(-d.y, d.x, 0)
        across.normalize()
        u = lambda k, side, up: tuple(a + d * k + across * side + Vec3(0, 0, up))   # noqa: E731
        for lo, hi, col in ((-.25, 0, DARK), (2.45, 2.75, WHITE)):      # floor and roof; the sides are glass, so you see people inside
            m.hexa([u(0, -1.5, lo), u(0, 1.5, lo), u(1, 1.5, lo), u(1, -1.5, lo)], [u(0, -1.5, hi), u(0, 1.5, hi), u(1, 1.5, hi), u(1, -1.5, hi)], col)
        for s in (-1.42, 1.42):
            m.bar(u(0, s, .45), u(1, s, .45), .10, .9, WHITE)
            for k in range(10):
                m.bar(u(k / 9, s, 0), u(k / 9, s, 2.5), .10, .10, STEEL)
        for k, w in ((.62, 1.0), (.66, 1.0)):
            q = a + d * k
            for s in (-1.6, 1.6):
                e = q + across * s
                m.bar((e.x, e.y, Z + .4), tuple(e), .35, .35, STEEL)
        q = a + d * .64
        m.box(q.x, q.y, Z + .5, 1.6, 4.2, .5, hexcol("e0a526"))
        for s in (-1.9, 1.9):
            m.tube([(-.3, .1), (-.3, .5), (.3, .5), (.3, .1)], hexcol("191a1c", MATT), axis="x", at=(q.x, q.y + s, Z + .5), sides=14, smooth=False)
        m.node(self.np)
        self.cab = root.attachNewNode("cab")        # the end that slides up to the door
        c, x0, y0, z0 = Mesh(), b.x, self.door.y, b.z
        c.box(x0, y0 + 2.2, z0 - .12, 3.4, 4.4, .25, DARK)
        c.box(x0, y0 + 2.2, z0 + 2.75, 3.6, 4.6, .3, WHITE)
        c.box(x0 - 1.65, y0 + 2.4, z0 + 1.3, .12, 4.0, 2.8, WHITE)
        c.box(x0 + 1.65, y0 + 1.1, z0 + 1.3, .12, 1.4, 2.8, WHITE)
        for k in range(3):                          # black folding hood
            c.box(x0, y0 + .28 - k * .12, z0 + 2.7, 3.2, .09, .5, DARK)
            for s in (-1, 1):
                c.box(x0 + s * 1.5, y0 + .28 - k * .12, z0 + 1.3, .3, .09, 2.8, DARK)
        c.node(self.cab)
        sign = Mesh()
        sign.box(175.7, y + 13, Z + 11.2, .5, 9, 3.0, hexcol("11151b"))
        self.signs = [sign.node(root)]
        t = TextNode("gate")
        if font:
            t.setFont(font)
        t.setText("GATE %d" % n)
        t.setAlign(TextNode.ACenter)
        t.setTextColor(1, .82, .22, 1)
        np_ = root.attachNewNode(t)
        np_.setPosHprScale(175.4, y + 13, Z + 10.5, -90, 0, 0, 2.0, 2.0, 2.0)
        self.signs.append(np_)
        np_.setShaderOff(5)
        self.path = [tuple(a), tuple(a + d * .5), tuple(b), (b.x, self.door.y + 1.2, b.z), tuple(b)]
        self.shift = 0.0

    def update(self, dt, docked):
        """The cab pulls back when the plane is about to leave."""
        self.shift += max(-dt * .35, min(dt * .35, (0 if docked else 1) - self.shift))
        self.cab.setPos(self.shift * 1.2, self.shift * 2.4, 0)


class Parking:
    """Gate 1 is kept free for the player. Roll up to it and the plane is guided in; then the walkway comes to the door."""
    STOP = 140.0            # here the nose has to be

    def __init__(self, airport):
        self.a, self.g, self.y = airport, airport.g, GATES[0][0]
        self.parked, self.leaving = False, False
        self.words = None
        m = Mesh()
        gold = hexcol("ffd21e", MATT)
        m.box(self.STOP, self.y, Z + .09, .9, 9, .03, gold)
        for k in range(9):                  # an arrow of paint that leads in
            x = 78 + k * 6.6
            for s in (-1, 1):
                m.hexa([(x, self.y + s * .1, Z + .08), (x + .8, self.y + s * .1, Z + .08), (x - 1.0, self.y + s * 2.4, Z + .08), (x - 1.8, self.y + s * 2.4, Z + .08)],
                       [(x, self.y + s * .1, Z + .10), (x + .8, self.y + s * .1, Z + .10), (x - 1.0, self.y + s * 2.4, Z + .10), (x - 1.8, self.y + s * 2.4, Z + .10)], gold)
        m.node(airport.root, "stand")
        t = TextNode("stand")
        if self.g.font:
            t.setFont(self.g.font)
        t.setText("PARK HERE")
        t.setAlign(TextNode.ACenter)
        t.setTextColor(1, .82, .12, 1)
        np_ = airport.root.attachNewNode(t)
        np_.setPosHprScale(100, self.y + 7.5, Z + .12, -90, -90, 0, 3.2, 3.2, 3.2)
        np_.setShaderOff(5)

    def update(self, dt):
        g = self.g
        if self.words is None:
            self.words = g.text(g.aspect2d, 0, .60, .055, TextNode.ACenter, (1, .82, .12, 1))
        if g.state != "fly" or g.crashed or not g.ground or g.foot.mode:
            self.words.setText("")
            if g.crashed or not g.ground:
                self.parked = False
            return
        a = math.radians(g.h)
        nose = g.pos + Vec3(-math.sin(a), math.cos(a), 0) * g.plane.length * .5
        left, off = self.STOP - nose.x, nose.y - self.y
        turn = (g.h + 90 + 180) % 360 - 180     # 0: looking straight at the terminal
        if self.parked:
            self.words.setText("")
            if g.throttle < .1 and g.speed < 1.5:       # stand still, with the last bit of power gone
                g.throttle = g.power = g.speed = 0.0
            if abs(left) > 2.5 or abs(off) > 6:
                self.parked, self.leaving = False, True
                g.radio("push", True)
            return
        if self.leaving:            # let the plane go: guide it again only after it has been away
            self.words.setText("")
            self.leaving = math.hypot(g.pos.x - 110, g.pos.y - self.y) < 95
            return
        if -2 < left < 110 and g.pos.x > 28 and abs(off) < 32 and abs(turn) < 80 and g.speed < 22:
            aim = max(-24, min(24, off * 3.2))          # guided in: turn to the line and slow down in time
            g.h += max(-42 * dt, min(42 * dt, -aim - turn)) * min(1, g.speed / 2)
            if abs(turn) > 20 or abs(off) > left * .5:
                g.speed = min(g.speed, max(4, g.speed - 14 * dt))
            g.speed = min(g.speed, math.sqrt(max(0, left) * 2.4) + .25)
            self.words.setText("Gate 1:  %d m" % max(0, round(left)))
            if left < .5 and abs(off) < 5:
                self.park()
        elif g.speed > .5 and abs(g.pos.x - 60) < 130 and abs(g.pos.y) < 800 and g.speed < 32:
            to = Vec3(72, self.y, 0) - g.pos
            side = (math.degrees(math.atan2(-to.x, to.y)) - g.h + 180) % 360 - 180
            self.words.setText("Gate 1  %d m  %s" % (to.xy.length(), "<" if side > 25 else ">" if side < -25 else "^") if to.xy.length() > 40 else "Turn to the terminal, to the yellow arrows")
        else:
            self.words.setText("")

    def park(self):
        g, a = self.g, self.a
        self.parked = True
        g.speed = g.throttle = g.power = 0
        self.words.setText("")
        g.play("chime", .8)
        g.radio("gate", True)
        if hasattr(g.plane, "show_cabin"):
            old = a.gates[0]
            for np_ in [old.np, old.cab] + old.signs:
                np_.removeNode()
            a.gates[0] = gate = Gate(a.root, 1, self.y, type(g.plane), self.STOP - g.plane.length / 2, g.font)
            gate.shift = 1.0
            for w in a.riders:
                w.set_path(gate.path)
                w.at = random.uniform(0, sum(w.long))
            g.say("Parked at Gate 1!  The passengers are getting off", 4)
        else:
            g.say("Parked at Gate 1!  Press U to get out", 4)


class Airport:
    def __init__(self, game):
        self.g = game
        self.root = game.render.attachNewNode("airport life")
        rnd = random.Random(3)
        w = game.world
        m, glow, people = Mesh(), Mesh(), Mesh()
        for x, y in FLOODS:         # tall lamp posts
            m.tube([(0, .35), (23, .2)], STEEL, axis="z", at=(x, y, Z), sides=8)
            m.box(x, y, Z + 23.5, .8, 5.2, 1.6, DARK)
            for s in range(5):
                for k in (-1, 1):
                    glow.box(x + k * .45, y + (s - 2) * 1.0, Z + 23.5, .1, .8, 1.2, hexcol("fff4d6"))
            w.solid(x, y, Z, Z + 24.5, .6, None, "a lamp post")
        self.gates = [Gate(self.root, k + 1, *q, game.font) for k, q in enumerate(GATES)]
        for gate, (y, kind, px) in zip(self.gates, GATES):
            a, b = gate.path[0], gate.path[2]
            for k in range(4):
                u = (k + .5) / 4
                w.solid(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, Z + 2.5, Z + 8.5, 6, 2.4, "a walkway")
            # yellow line on the ground that leads to the gate
            glow_line = [(72, y), (px + kind.length * .3, y)]
            m.box((glow_line[0][0] + glow_line[1][0]) / 2, y, Z + .075, glow_line[1][0] - 72, .22, .02, hexcol("e8b21c", MATT))
        m.box(72, -190, Z + .075, .22, 780, .02, hexcol("e8b21c", MATT))
        # people waiting behind the windows of the terminal
        for k in range(26):
            person(people, 172.5 + rnd.uniform(-1, 1), -270 + k * 12 + rnd.uniform(-3, 3), Z, rnd, vest=rnd.random() < .35)
        m.node(self.root, "posts")
        people.node(self.root, "waiting")
        w.attached += [(self.root.find("waiting"), 196, -270 + k * 20) for k in range(16)]
        glow.node(self.root, "lamps").setShaderInput("look", (3, 0, 0, 0))
        t = TextNode("name")
        if game.font:
            t.setFont(game.font)
        t.setText("SKY ISLAND AIRPORT")
        t.setAlign(TextNode.ACenter)
        t.setTextColor(1, 1, 1, 1)
        np_ = self.root.attachNewNode(t)
        np_.setPosHprScale(172, -120, Z + 19.4, -90, 0, 0, 8, 8, 8)
        w.attached += [(np_, 196, -160 + k * 16) for k in range(6)] + [(q, 196, gate.path[0][1]) for gate in self.gates for q in gate.signs]
        np_.setShaderOff(5)

        self.walkers = []
        for k, gate in enumerate(self.gates):
            for i in range(5):
                self.walkers.append(Walker(self.root, gate.path, k * 10 + i, bag=i % 2 == 0))
        self.riders = self.walkers[:5]
        for w in self.riders:
            w.root.hide()
        self.parking = Parking(self)
        for k, (y, kind, px) in enumerate(GATES):       # crew in orange round the planes
            r, n = kind.R + 5, px + kind.length * .5
            self.walkers.append(Walker(self.root, [(n + 6, y - 8, Z), (n + 3, y - 14, Z), (px + 4, y - r - 6, Z), (n - 2, y - r - 8, Z)], 90 + k, True))
            self.walkers.append(Walker(self.root, [(n + 7, y - 2, Z), (n + 7, y - 5, Z)], 95 + k, True, .5))
        for k in range(8):                              # a group on a walk to the small plane
            self.walkers.append(Walker(self.root, [(170, 180, Z), (135, 190, Z), (112, 235, Z), (135, 215, Z)], 200 + k, bag=k % 2 == 1))
        self.trains = [self._train([(161, -430), (161, 95), (167, 100), (167, -435)], c, k * 480) for k, c in enumerate(("2f6fb0", "e0a526"))]

        fly = lambda top: [(0, 550, 55, 62), (0, 1150, 130, 66), (180, 1650, 190, 68), (560, 1780, 215, 68), (820, 1400, 225, 68),    # noqa: E731
                           (840, 600, top, 68), (840, -900, 230, 68), (760, -2100, 215, 64), (420, -2560, 205, 60), (60, -2420, 195, 56),
                           (0, -2000, 160, 52), (0, -1300, 78, 48), (0, -820, 15, 44), (0, -640, 2.2, 42), (0, -560, 0, 40)]

        def main_trip(y, px):
            return Trip([[(px, y, 0, 2.2), (px - 20, y, 0, 2.2), (84, y + 2, 0, 2), (75, y + 11, 0, 2), (72, y + 28, 0, 1.6)],
                         [(72, y + 28, 0, 7), (72, y - 60, 0, 10), (72, -400, 0, 12), (72, -600, 0, 8), (69, -664, 0, 6), (52, -690, 0, 6),
                          (24, -690, 0, 6), (5, -678, 0, 6), (0, -650, 0, 9), (0, -560, 0, 26), (0, -300, 0, 46), (0, -120, 0, 58), (0, 60, 6, 60)]
                         + fly(245) + [(0, -250, 0, 26), (0, 150, 0, 14), (0, 500, 0, 10), (5, 545, 0, 7), (24, 560, 0, 7), (52, 560, 0, 7),
                                       (69, 546, 0, 7), (72, 510, 0, 10), (72, y + 60, 0, 9), (73, y + 16, 0, 5), (82, y + 3, 0, 4), (96, y, 0, 4), (px, y, 0, 3)]])
        lane = {"x": 0, "hold": (72, -600), "off": 60, "final": -2000, "down": -560, "ends": (-750, 750)}
        self.others = []
        for (y, kind, px), paint, begin in zip(GATES[1:], ("Emirates", "Air Canada", "Delta"), (14, 80, 150)):
            names = kind.paint_names()
            trip = main_trip(y, px)
            self.others.append(Other(self, kind, names.index(paint), trip, 0.0, lane, begin))
        x = -1300
        base = Trip([[(-1222, -1400, 0, 2), (-1232, -1400, 0, 2), (-1238, -1392, 0, 2), (-1240, -1380, 0, 1.5)],
                     [(-1240, -1380, 0, 6), (-1240, -1500, 0, 9), (-1246, -1545, 0, 6), (-1262, -1560, 0, 6), (-1284, -1560, 0, 6), (-1297, -1550, 0, 6),
                      (x, -1520, 0, 12), (x, -1400, 0, 34), (x, -1200, 0, 54), (x, -1000, 8, 58), (x, -600, 95, 60), (-1420, -200, 190, 62), (-1900, -100, 235, 62),
                      (-2500, -500, 240, 62), (-2650, -1500, 235, 62), (-2500, -2700, 215, 60), (-2000, -3350, 200, 56), (-1500, -3300, 190, 54), (x, -2900, 160, 50),
                      (x, -2400, 78, 46), (x, -2040, 18, 42), (x, -1900, 2.2, 40), (x, -1840, 0, 38), (x, -1600, 0, 24), (x, -1330, 0, 11), (-1296, -1256, 0, 7),
                      (-1284, -1240, 0, 6), (-1262, -1240, 0, 6), (-1246, -1254, 0, 6), (-1240, -1290, 0, 8), (-1240, -1370, 0, 5), (-1234, -1394, 0, 3), (-1222, -1400, 0, 2)]])
        air = {"x": x, "hold": (-1240, -1500), "off": -1000, "final": -2900, "down": -1840, "ends": (-2000, -800)}
        self.others.append(Other(self, Cargo, 8, base, 0.0, air, 60))
        self.showing = True

    def _train(self, path, colour, start):
        """A tug that pulls three baggage carts."""
        parts = []
        for k in range(4):
            np_, m = self.root.attachNewNode("cart"), Mesh()
            if k == 0:
                m.box(0, 0, .75, 1.5, 2.6, .7, hexcol(colour))
                m.box(0, -.5, 1.9, 1.5, 1.3, .1, hexcol(colour))
                for sx in (-.7, .7):
                    m.bar((sx, 0, 1), (sx, 0, 1.9), .07, .07, DARK)
                person(m, 0, -.5, .95, random.Random(5), sitting=True, vest=True)
            else:
                m.box(0, 0, .6, 1.5, 2.6, .15, STEEL)
                m.box(0, 0, 2.2, 1.6, 2.7, .08, hexcol("c9ced3"))
                for sx in (-.7, .7):
                    for sy in (-1.2, 1.2):
                        m.bar((sx, sy, .6), (sx, sy, 2.2), .06, .06, STEEL)
                rnd = random.Random(k)
                for i in range(7):
                    m.box(rnd.uniform(-.4, .4), -1 + i * .32, .95 + (i % 2) * .4, .6, .32, .5, hexcol(rnd.choice(["8a2f22", "2b3448", "3f8f5a", "6d5a43", "1d1f24", "7d4aa0"])))
            for sx in (-.7, .7):
                for sy in (-.9, .9):
                    m.tube([(-.1, .05), (-.1, .32), (.1, .32), (.1, .05)], hexcol("191a1c", MATT), axis="x", at=(sx, sy, .32), sides=12, smooth=False)
            m.node(np_)
            parts.append(np_)
        return [path, parts, float(start), [math.dist(a, b) for a, b in zip(path, path[1:] + path[:1])]]

    def update(self, t, dt):
        g = self.g
        if g.others != self.showing:
            self.showing = g.others
            for o in self.others:
                o.plane.root.show() if g.others and o.lost <= 0 else o.plane.root.hide()
        if g.others:
            for o in self.others:
                o.update(t, dt)
                near = (o.pos - g.pos).length() < 1500
                if near and o.lost <= 0:
                    o.plane.animate(t, dt, o)
        self.parking.update(dt)
        eye = g.camera.getPos(g.render)
        if abs(eye.x - 130) > 900 or abs(eye.y) > 1300:
            return
        for k, gate in enumerate(self.gates):
            o = self.others[k - 1] if k >= 1 else None
            gate.update(dt, self.parking.parked and hasattr(g.plane, "show_cabin") if k == 0 else not o or (g.others and o.s < .5 and o.wait > 8))
        out = self.parking.parked and self.gates[0].shift < .05 and hasattr(g.plane, "show_cabin")
        for w in self.riders:
            w.root.show() if out else w.root.hide()
        for w in self.walkers:
            w.update(t, dt)
        for train in self.trains:
            path, parts, _, long = train
            train[2] += 6 * dt
            for i, np_ in enumerate(parts):
                d = (train[2] - i * 3.3) % sum(long)
                for k, n in enumerate(long):
                    if d <= n or k == len(long) - 1:
                        break
                    d -= n
                (ax, ay), (bx, by) = path[k], path[(k + 1) % len(path)]
                u = min(1, d / n)
                np_.setPos(ax + (bx - ax) * u, ay + (by - ay) * u, Z)
                np_.setH(-math.degrees(math.atan2(bx - ax, by - ay)))
