"""Help comes: fire trucks and an ambulance after a crash, a boat when a plane lies in the water. Passengers float down on parachutes."""
import math
import random

from panda3d.core import Vec3

from people import Body
from raid import Parachute
from shapes import GLASSY, MATT, METAL, Mesh, hexcol

TYRE, STEEL, GLASS = hexcol("17181a", MATT), hexcol("aab0b5", METAL), hexcol("26343f", GLASSY)


def wheels(m, spots, r=.5):
    for x, y in spots:
        for s in (-1, 1):
            m.tube([(-.17, .05), (-.17, r), (.17, r), (.17, .05)], TYRE, axis="x", at=(s * x, y, r), sides=14, smooth=False)
            m.tube([(-.19, .02), (-.19, r * .5), (.19, r * .5), (.19, .02)], STEEL, axis="x", at=(s * x, y, r), sides=10, smooth=False)


def fire_truck(m):
    red, white, yellow = hexcol("c81e18"), hexcol("eceeef"), hexcol("f2c51c")
    wheels(m, ((1.2, 3.1), (1.2, -1.6), (1.2, -2.9)), .58)
    m.box(0, 0, .85, 2.3, 9.0, .3, hexcol("2a2c2f", MATT))
    m.hexa([(-1.25, 1.9, .9), (1.25, 1.9, .9), (1.25, 4.6, .9), (-1.25, 4.6, .9)], [(-1.2, 1.9, 3.0), (1.2, 1.9, 3.0), (1.2, 4.2, 3.0), (-1.2, 4.2, 3.0)], red)
    m.hexa([(-1.1, 4.52, 1.8), (1.1, 4.52, 1.8), (1.1, 4.56, 1.8), (-1.1, 4.56, 1.8)], [(-1.05, 4.27, 2.8), (1.05, 4.27, 2.8), (1.05, 4.31, 2.8), (-1.05, 4.31, 2.8)], GLASS)
    for s in (-1, 1):
        m.box(s * 1.24, 3.4, 2.3, .06, 1.3, .8, GLASS)
        for k in range(3):
            m.box(s * 1.24, -3.6 + k * 1.75, 1.85, .05, 1.5, 1.2, STEEL)
        m.box(s * 1.26, -.8, 1.12, .04, 8.0, .18, yellow)
    m.box(0, -1.4, 1.95, 2.4, 6.2, 2.0, red)
    m.box(0, -1.4, 3.0, 2.44, 6.2, .10, white)
    for s in (-.45, .45):               # the ladder
        m.bar((s, -4.4, 3.3), (s, 3.2, 3.5), .09, .16, STEEL)
    for k in range(13):
        m.bar((-.45, -4.2 + k * .6, 3.31 + k * .016), (.45, -4.2 + k * .6, 3.31 + k * .016), .05, .05, STEEL)
    m.tube([(0, .16), (1.5, .10)], STEEL, at=(0, 2.9, 3.35), sides=10)      # water cannon


def ambulance(m):
    white, red = hexcol("f3f4f4"), hexcol("d0211c")
    wheels(m, ((.95, 1.9), (.95, -1.7)), .42)
    m.box(0, -.8, 1.55, 2.1, 4.0, 2.1, white)
    m.hexa([(-1.0, 1.2, .55), (1.0, 1.2, .55), (1.0, 3.1, .55), (-1.0, 3.1, .55)], [(-.95, 1.2, 2.3), (.95, 1.2, 2.3), (.9, 2.0, 2.3), (-.9, 2.0, 2.3)], white)
    m.hexa([(-.9, 2.92, 1.15), (.9, 2.92, 1.15), (.9, 2.98, 1.15), (-.9, 2.98, 1.15)], [(-.85, 2.1, 2.2), (.85, 2.1, 2.2), (.85, 2.16, 2.2), (-.85, 2.16, 2.2)], GLASS)
    for s in (-1, 1):
        m.box(s * 1.06, -.8, 1.15, .03, 4.0, .28, red)
        m.box(s * 1.07, -.8, 1.95, .03, .28, .84, red)
        m.box(s * 1.07, -.8, 1.95, .03, .84, .28, red)
    m.box(0, -2.82, 1.9, .28, .03, .84, red)
    m.box(0, -2.82, 1.9, .84, .03, .28, red)


def boat(m):
    orange, white = hexcol("f0641c"), hexcol("f1f2f2")
    low = [(-1.1, -4.5, -.4), (1.1, -4.5, -.4), (.9, 2.6, -.4), (-.9, 2.6, -.4)]
    m.hexa(low, [(-1.7, -4.7, 1.0), (1.7, -4.7, 1.0), (1.5, 2.8, 1.0), (-1.5, 2.8, 1.0)], orange)
    m.hexa([(-.9, 2.6, -.4), (.9, 2.6, -.4), (.05, 4.6, .1), (-.05, 4.6, .1)], [(-1.5, 2.8, 1.0), (1.5, 2.8, 1.0), (.06, 5.8, 1.35), (-.06, 5.8, 1.35)], orange)
    m.box(0, -.9, 1.03, 2.9, 7.0, .06, hexcol("c9cdd0", MATT))
    m.box(0, .8, 1.95, 1.9, 2.2, 1.8, white)
    m.box(0, 1.92, 2.25, 1.6, .04, .75, GLASS)
    for s in (-1, 1):
        m.box(s * .96, .8, 2.25, .04, 1.6, .7, GLASS)
        m.bar((s * 1.5, -4.4, 1.7), (s * 1.4, 2.4, 1.7), .06, .06, STEEL)
        for k in range(5):
            m.bar((s * 1.47, -4.3 + k * 1.6, 1.0), (s * 1.47, -4.3 + k * 1.6, 1.7), .05, .05, STEEL)
    m.box(0, .8, 2.9, 2.1, 2.4, .1, orange)
    m.bar((0, .4, 2.9), (0, .4, 4.3), .07, .07, STEEL)


def raft(m):
    for k in range(12):
        a, b = k * math.tau / 12 - .06, (k + 1) * math.tau / 12 + .06
        m.bar((math.cos(a) * 1.5, math.sin(a) * 1.5, .1), (math.cos(b) * 1.5, math.sin(b) * 1.5, .1), .5, .5, hexcol("f5a81c" if k % 3 else "f4f4f0"))
        m.tri((0, 0, .02), (math.cos(a) * 1.5, math.sin(a) * 1.5, .02), (math.cos(b) * 1.5, math.sin(b) * 1.5, .02), hexcol("3a3d40", MATT), (0, 0, -1))


def helicopter(m):
    red, white = hexcol("d0211c"), hexcol("f1f2f2")
    m.tube([(-2.4, .5, .4), (-1.4, 1.1, .1), (.6, 1.25), (2.0, 1.05, -.15), (2.9, .45, -.4), (3.1, .05, -.45)], red, sides=18)
    m.tube([(1.0, 1.24, -.02), (2.0, 1.07, -.13), (2.7, .66, -.33)], GLASS, sides=18)
    m.tube([(-8.0, .18, .9), (-2.0, .55, .45)], white, sides=12)
    m.hexa([(-.08, -8.3, .8), (.08, -8.3, .8), (.08, -7.3, .8), (-.08, -7.3, .8)], [(-.06, -8.9, 2.8), (.06, -8.9, 2.8), (.06, -8.1, 2.8), (-.06, -8.1, 2.8)], red)
    m.box(0, -.3, 1.5, .5, 1.2, .7, white)
    for s in (-1, 1):
        m.bar((s * 1.1, -1.8, -1.75), (s * 1.1, 2.2, -1.75), .1, .1, STEEL)
        for y in (-1, 1.2):
            m.bar((s * .7, y, -.9), (s * 1.1, y, -1.75), .08, .08, STEEL)


class Unit:
    """One truck, boat or helicopter that comes from far away and stops near the crash."""
    def __init__(self, r, kind, begin, end, wait):
        self.r, self.g, self.kind, self.begin, self.end, self.wait, self.t = r, r.g, kind, Vec3(begin), Vec3(end), wait, 0.0
        self.np = r.model(kind).copyTo(r.root)
        self.long = max(1, (self.end - self.begin).length())
        self.fast = {"boat": 20, "helicopter": 34}.get(kind, 24)
        self.at, self.crew, self.spray, self.there, self.away = 0.0, [], 0.0, False, False
        self.blink = [r.lamp.copyTo(self.np) for _ in range(2)]
        up = {"fire": (3.15, 3.3), "medic": (2.75, .9), "boat": (3.05, .8), "helicopter": (-1.5, 0)}[kind]
        for s, q in zip((-1, 1), self.blink):
            q.setPos(s * .6, up[1], up[0])
            q.setColorScale(*((.25, .45, 1, 1) if s < 0 or kind != "fire" else (1, .15, .1, 1)))
        if kind == "helicopter":
            self.rotor = r.model("rotor").copyTo(self.np)
            self.rotor.setZ(2.0)
        self.np.hide()
        self.place(0)

    def place(self, dt):
        d = self.end - self.begin
        p = self.begin + d * (self.at / self.long)
        w = self.g.world
        if self.kind == "boat":
            p.z = .05 + .12 * math.sin(self.g.t * 1.7)
            tip = min(7, (self.long - self.at) * .3)
        elif self.kind == "helicopter":
            p.z = self.end.z + min(50, (self.at if self.away else self.long - self.at) * .4) + .5 * math.sin(self.g.t * 1.2)
            tip = -min(14, (self.long - self.at) * .2)
        else:
            f = d.normalized()
            p.z = w.height(p.x, p.y) + .1
            tip = math.degrees(math.atan2(w.height(p.x + f.x * 3, p.y + f.y * 3) - w.height(p.x - f.x * 3, p.y - f.y * 3), 6))
        self.np.setPos(p)
        self.np.setHpr(-math.degrees(math.atan2(d.x, d.y)), tip, 0)

    def update(self, dt):
        self.wait -= dt
        if self.wait > 0:
            return
        g = self.g
        self.t += dt
        self.np.show()
        left = self.long - self.at
        speed = min(self.fast, math.sqrt(max(0, left) * 13) + .3)
        self.at = min(self.long, self.at + speed * dt)
        self.place(dt)
        for k, q in enumerate(self.blink):
            q.setScale(.34 if (g.t * 3.2 + k * .5) % 1 < .5 else .06)
        if self.kind == "helicopter":
            self.rotor.setH(g.t * 1900)
        if self.kind == "boat" and speed > 3 and random.random() < dt * 25:
            g.puff(Vec3(random.gauss(0, 1), random.gauss(0, 1), 3), 1.1, (.95, .98, 1, .7), 1.1, 7, at=self.np.getPos() - (self.end - self.begin).normalized() * 4.5)
        if left < .4 and not self.there:
            self.there = True
            self.arrive()
        aim = self.r.where
        for one in self.crew:
            d = aim - one.root.getPos()
            d.z = 0
            far = d.length()
            go = far > one.near
            if go:
                p = one.root.getPos() + d.normalized() * 4.2 * dt
                one.root.setPos(p.x, p.y, g.world.height(p.x, p.y) + .05)
                one.phase += dt * 10
            one.root.setH(-math.degrees(math.atan2(d.x, d.y)))
            one.step(one.phase, 1.5 if go else 0)
            if not go and one.hose:
                for arm in one.arms:
                    arm.setP(62)
        if self.there and self.kind == "fire" and self.t < 60:
            self.water(dt, aim)
        elif self.there and self.kind == "helicopter" and not self.away and self.r.fire_left() > .02:      # it drops water
            self.r.quench(dt)
            for _ in range(2):
                d = aim - self.np.getPos()
                g.puff(Vec3(d.x, d.y, 0) * .8 + Vec3(random.gauss(0, 2), random.gauss(0, 2), -3), random.uniform(.9, 1.6), (.86, .93, 1, .6), 1.3, 10, at=self.np.getPos() - Vec3(0, 0, 2))

    def arrive(self):
        if self.kind in ("fire", "medic"):
            side = self.np.getQuat().getRight()
            for k in range(2):
                one = Body(self.r.root, k, "fireman" if self.kind == "fire" else "medic")
                p = self.np.getPos() + side * (2.2 if k else -2.2)
                one.root.setPos(p)
                one.phase, one.near, one.hose = k * 2.0, self.r.size * (.8 + .25 * k), self.kind == "fire"
                self.crew.append(one)

    def water(self, dt, aim):
        g = self.g
        self.spray -= dt
        if self.spray <= 0 and self.r.fire_left() > .02:
            self.spray = .045
            a = self.np.getPos() + Vec3(0, 0, 3.7)
            d = aim + Vec3(random.gauss(0, 1.6), random.gauss(0, 1.6), 1) - a
            v = Vec3(d.x, d.y, 0) / .95
            v.z = (d.z + .5 * 13 * .95 ** 2) / .95
            g.puff(v, random.uniform(.55, .9), (.86, .93, 1, .55), 1.0, 13, at=a)
            if random.random() < .3:
                g.puff(Vec3(random.gauss(0, 1), random.gauss(0, 1), 5), random.uniform(2, 3.4), (.88, .90, .92, .4), 2.6, -.5, at=Vec3(aim) + Vec3(random.gauss(0, 3), random.gauss(0, 3), 1))      # steam
        self.r.quench(dt)


class Rescue:
    def __init__(self, game):
        self.rafts, self.riding = [], 0.0
        self.g, self.units, self.where, self.size, self.wreck = game, [], Vec3(0), 10, None
        self.root = game.render.attachNewNode("rescue")
        self.made = {}
        m = Mesh()
        m.ball(0, 0, 0, 1, hexcol("ffffff"), 6, 8)
        self.lamp = m.node(self.root, "lamp")
        self.lamp.setShaderInput("look", (3, 0, 0, 0))
        self.lamp.detachNode()

    def model(self, kind):
        if kind not in self.made:
            m = Mesh()
            if kind == "rotor":
                for k in range(4):
                    a = k * math.pi / 2
                    m.bar((0, 0, 0), (math.cos(a) * 6.2, math.sin(a) * 6.2, 0), .32, .05, hexcol("2a2c2f", MATT))
            else:
                {"fire": fire_truck, "medic": ambulance, "boat": boat, "helicopter": helicopter, "raft": raft}[kind](m)
            np = m.node(self.root, kind)
            np.detachNode()
            self.made[kind] = np
        return self.made[kind]

    def clear(self):
        for u in self.units:
            u.np.removeNode()
            for q in u.crew:
                q.root.removeNode()
        self.units, self.wreck, self.riding = [], None, 0.0
        for q in self.rafts:
            q.removeNode()
        self.rafts = []

    def fire_left(self):
        return 1 - self.wreck.quenched if self.wreck and self.wreck.fires else 0

    def quench(self, dt):
        if self.wreck:
            self.wreck.quenched = min(1, self.wreck.quenched + dt / 14)

    def road(self, at, a, near, far):
        """Can a truck drive in a straight line from there to the crash? Gives start and end."""
        w = self.g.world
        way = Vec3(math.cos(a), math.sin(a), 0)
        side = Vec3(-way.y, way.x, 0) * 1.6
        begin, last = None, None
        for k in range(int(near), int(far), 6):
            p = at + way * k
            z = w.ground(p.x, p.y)
            if z < .8 or w.slope(p.x, p.y) > .42 or any(w.hit(p.x + side.x * s, p.y + side.y * s, z + 1.4) for s in (-1, 0, 1)):
                break
            last = k
        if last is not None and last > near + 25:
            return at + way * last, at + way * near
        return begin

    def call(self, at, size, wreck=None, wait=1.2):
        """Something happened here."""
        self.clear()
        g, w = self.g, self.g.world
        self.where, self.size, self.wreck = Vec3(at), max(7, size * .42), wreck
        ground = w.ground(at.x, at.y)
        self.where.z = max(0, ground)
        if ground < .5:
            for k in range(24):
                a = k * 2.4
                way = Vec3(math.cos(a), math.sin(a), 0)
                far = 0
                while far < 190 and w.ground(at.x + way.x * (far + 12), at.y + way.y * (far + 12)) < -.8:
                    far += 12
                if far > 60:
                    self.units.append(Unit(self, "boat", Vec3(at.x, at.y, 0) + way * far, Vec3(at.x, at.y, 0) + way * (size * .5 + 11), wait))
                    break
        else:
            ways, off = [], random.uniform(0, math.tau)
            for k in range(28):
                a = off + k * math.tau / 28
                q = self.road(Vec3(self.where), a, self.size + 7, 190)
                if q:
                    ways.append((-(q[0] - q[1]).length(), a, q))
            ways.sort(key=lambda q: q[:2])
            used = []
            for _, a, q in ways:
                if len(used) < 3 and all(abs((a - b + math.pi) % math.tau - math.pi) > .5 for b in used):
                    self.units.append(Unit(self, ("fire", "medic", "fire")[len(used)], q[0], q[1], wait + len(used) * .7))
                    used.append(a)
        if not self.units:                  # no road there: a helicopter
            a = random.uniform(0, math.tau)
            end = Vec3(self.where) + Vec3(math.cos(a), math.sin(a), 0) * (self.size + 5)
            end.z = max(w.height(end.x, end.y), self.where.z) + 11
            self.units.append(Unit(self, "helicopter", end + Vec3(math.cos(a), math.sin(a), 0) * 260, end, wait))
        g.play("truck", .4)
        g.radio("boat" if self.units[0].kind == "boat" else "help", True)

    def float_rafts(self, plane):
        """People from an airliner sit in life rafts next to it; the first raft is for the pilot."""
        g = self.g
        for k in range(1 + (3 if plane.airline else 0)):
            side, along = (-1 if k % 2 == 0 else 1), (.30, .30, 0, 0)[k]
            q = self.model("raft").copyTo(self.root)
            p = g.render.getRelativePoint(plane.root, Vec3(side * (getattr(plane, "R", 1.0) + 3.4 + (k > 1) * 3), plane.length * along, 0))
            q.setPos(p.x, p.y, .25)
            for i in range(3 if k else 0):
                one = Body(q, k * 3 + i)
                one.root.setPosHpr(math.cos(i * 2.1) * .8, math.sin(i * 2.1) * .8, -.12, i * 120 - 90, 0, 0)
                one.arms[1].setP(160)
            self.rafts.append(q)

    def ready(self):
        return bool(self.units) and self.units[0].there

    def ride(self):
        """The pilot goes home with the boat or the helicopter."""
        u = self.units[0]
        self.riding = 9.0
        way = u.begin - u.end
        u.begin, u.end = Vec3(u.end), u.end + way * max(1, 260 / max(1, way.length()))
        u.long, u.at, u.away = (u.end - u.begin).length(), 0.0, True

    def seat(self):
        """Where the pilot stands now."""
        u = self.units[0]
        return u.np.getPos() + (Vec3(0, 0, -3.6) if u.kind == "helicopter" else u.np.getQuat().getForward() * -2.6 + Vec3(0, 0, 1.06))

    def update(self, dt):
        g = self.g
        for u in self.units:
            u.update(dt)
        for k, q in enumerate(self.rafts):
            q.setZ(.25 + .08 * math.sin(g.t * 1.3 + k))
            for i, one in enumerate(q.findAllMatches("person")):
                one.setR(3 * math.sin(g.t * 1.9 + i))
        if self.riding > 0:
            self.riding -= dt
            if self.riding <= 0:
                g.reset()
                g.say("You are back at the airport, and your plane is dry again!", 4)


class Passenger(Parachute):       # nobody aims at these
    """Somebody from a broken plane: thrown out, a parachute opens, and after the landing they stand there and wave."""
    tough = 1

    def __init__(self, raid, pos, v, seed):
        super().__init__(raid, pos)
        self.np.removeNode()
        self.np = raid.g.render.attachNewNode("passenger")
        self.top = raid.canopy.copyTo(self.np)
        self.top.hide()
        self.body = Body(self.np, seed)
        self.body.root.setZ(-1.55)
        self.v, self.age, self.down, self.wait = Vec3(v), 0.0, 0.0, random.uniform(.5, 1.0)

    def update(self, dt):
        g, w = self.g, self.g.world
        self.age += dt
        ground = w.height(self.pos.x, self.pos.y)
        if self.down:
            self.down += dt
            self.body.step(0, 0)
            self.body.arms[1].setP(160)
            self.body.arms[1].setR(math.sin(g.t * 8 + self.t) * 22)
            return self.down < 40
        if self.age < self.wait:
            self.v.z -= 9.8 * dt
            self.np.setHpr(self.age * 200, self.age * 170, 0)
        else:
            if self.top.isHidden() and not self.popped:
                self.top.show()
            goal = Vec3(math.sin(self.t * .3) * 2, 1.2, -9.5 if self.popped else -5.5)
            self.v += (goal - self.v) * min(1, dt * 2.2)
            self.np.setHpr(self.t * 14 + self.age * 14, math.sin(self.age * 1.3) * 8, math.cos(self.age * 1.1) * 8)
            for k, s in enumerate((-1, 1)):
                self.body.arms[k].setP(170)
                self.body.legs[k].setP(8 * math.sin(self.age * 2 + s))
        self.reopen(dt)
        self.pos += self.v * dt
        if self.pos.z < ground + 1.6:
            self.pos.z = ground + 1.6
            self.down = .01
            self.gone = 1e9
            self.top.removeNode()
            self.np.setHpr(random.uniform(0, 360), 0, 0)
            if w.ground(self.pos.x, self.pos.y) < .3:       # in the water: a little raft
                g.rescue.model("raft").copyTo(self.np).setZ(-1.5)
        self.np.setPos(self.pos)
        return True


def bail_out(g, pos, many, push=None, up=9.0):
    """Passengers fly out of a broken plane."""
    for k in range(many):
        v = Vec3(random.gauss(0, 7), random.gauss(0, 7), random.uniform(.8, 1.4) * up) + (push or Vec3(0))
        q = Passenger(g.raid, Vec3(pos) + Vec3(random.gauss(0, 3), random.gauss(0, 3), 1), v, random.randrange(14))
        g.raid.chutes.append(q)
