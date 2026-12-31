"""Guns, missiles and bombs for the warplanes, and orange practice targets to aim at."""
import math
import random

from panda3d.core import ColorBlendAttrib, LineSegs, Point2, Point3, TextNode, Vec3, Vec4

from crash import Wreck
from layout import GROUND
from plane import glow_texture
from shapes import MATT, METAL, Mesh, hexcol
from world import NO_SHADOW

GUN_SPEED, GUN_LIFE = 430.0, 2.2


class Boom(Wreck):
    """An explosion."""
    def __init__(self, game, spot, size, wet=False):
        self._start(game, wet)
        self.where = self.middle = Vec3(spot)
        self.size = size
        if wet:
            for _ in range(26):
                v = Vec3(random.gauss(0, 1), random.gauss(0, 1), abs(random.gauss(1.2, 1)))
                game.puff(v * size * 1.9 + Vec3(0, 0, size * 2.5), size * random.uniform(.5, 1.1), (.95, .98, 1, .8), random.uniform(1, 2.2), 11, at=spot)
            return
        for k in range(9):
            self._ball(Vec3(random.gauss(0, 1), random.gauss(0, 1), abs(random.gauss(.5, .8))) * size * .5, size * random.uniform(.9, 1.6), random.uniform(.8, 1.7), k * .04)
        for k in range(12):
            s = random.uniform(.05, .16)
            game.puff(Vec3(random.gauss(0, 1), random.gauss(0, 1), random.uniform(.5, 2.4)) * size * .6, size * random.uniform(.8, 1.5), (s, s, s, .6), random.uniform(3, 6), -.7, at=spot)
        for _ in range(12):
            game.chip(Vec3(spot), random.choice([hexcol("4a4036"), hexcol("2b2724"), hexcol("ffb347")]), size * random.uniform(.05, .13), size * 5, 2.6)

    def glow(self):
        return Vec4(*(self.where + Vec3(0, 0, 3)), max(0, 1.1 - self.t) * 4.5)


def bomb_mesh(missile):
    m = Mesh()
    if missile:
        m.tube([(-1.5, .09), (.9, .09), (1.25, .07), (1.5, .01)], [hexcol("f2f2ee"), hexcol("c9a227"), hexcol("d8d8d4")], sides=12)
        fins = ((-1.3, .32), (.6, .24))
    else:
        m.tube([(-1.3, .06), (-.8, .20), (0, .25), (.8, .20), (1.3, .02)], [hexcol("59613f", MATT)] * 2 + [hexcol("d9b52c", MATT), hexcol("59613f", MATT)], sides=14)
        fins = ((-1.15, .34),)
    for y, r in fins:
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            m.bar((math.cos(a) * .05, y, math.sin(a) * .05), (math.cos(a) * r, y - .12, math.sin(a) * r), .02, .26, hexcol("8d949b", METAL))
    return m


class Target:
    """An orange robot plane that flies in circles, or a raft with a bull's-eye."""
    def __init__(self, game, x, y, z, r, raft=False):
        self.g, self.x, self.y, self.z, self.r, self.raft = game, x, y, z, r, raft
        self.a, self.gone, self.pos, self.v = random.uniform(0, 6), 0.0, Vec3(x, y, z), Vec3(0)
        self.np = game.render.attachNewNode("target")
        m, red, white = Mesh(), hexcol("ff5a14"), hexcol("f4f4f0")
        if raft:
            m.box(0, 0, .6, 34, 34, 1.6, hexcol("6b5a45", MATT))
            for k, (q, col) in enumerate(((15, red), (11, white), (7, red), (3, white))):
                for i in range(32):
                    a, b = i * math.tau / 32, (i + 1) * math.tau / 32
                    h = 1.45 + k * .04
                    m.tri((0, 0, h), (math.cos(a) * q, math.sin(a) * q, h), (math.cos(b) * q, math.sin(b) * q, h), col, (0, 0, 0))
            for sx in (-1, 1):
                for sy in (-1, 1):
                    m.box(sx * 15, sy * 15, 3.4, .5, .5, 5, red)
        else:
            m.tube([(-3.4, .2), (-2.4, .55), (1.2, .62), (2.8, .42), (3.7, .03)], [red, white, red, red], sides=20)
            for s in (-1, 1):
                m.foil([(s * .3, 1.0, 0, 2.2, .2), (s * 3.6, -.6, .1, 1.2, .1)], red)
                m.foil([(s * .1, -2.2, .1, 1.2, .1), (s * 1.6, -2.9, .1, .7, .06)], white)
            m.foil([(0, -2.0, .3, 1.5, .12), (0, -2.9, 1.9, .8, .07)], white, (1, 0, 0), .5)
        m.node(self.np)
        self.size = 17 if raft else 4.6
        self.update(0, 0)

    def update(self, t, dt):
        if self.gone > 0:
            self.gone -= dt
            if self.gone > 0:
                return
            self.np.show()
        if self.raft:
            self.pos = Vec3(self.x, self.y, 1)
            self.np.setPosHpr(self.x, self.y, math.sin(t * .8 + self.a) * .2 - .3, 0, math.sin(t * .7) * .7, math.sin(t * .9) * .9)
            return
        a, speed = self.a + t * 34 / self.r, 34
        self.pos = Vec3(self.x + math.cos(a) * self.r, self.y + math.sin(a) * self.r, self.z + math.sin(t * .3 + self.a) * 12)
        self.v = Vec3(-math.sin(a), math.cos(a), 0) * speed
        self.np.setPos(self.pos)
        self.np.setHpr(math.degrees(a), 0, -22)

    def blow(self):
        self.gone = 15.0
        self.np.hide()


class Arms:
    def __init__(self, game):
        self.g = game
        self.shots, self.flying, self.booms, self.holes, self.marks = [], [], [], {}, []
        self.wait = {"gun": 0.0, "missile": 0.0, "bomb": 0.0}
        self.side, self.score, self.lock = 0, 0, None
        self.missile, self.bomb = bomb_mesh(True), bomb_mesh(False)
        self.targets = [Target(game, 500, 1050, 330, 330), Target(game, -900, -700, 280, 300), Target(game, 400, -1900, 300, 280)]
        for a in range(0, 360, 5):          # rafts on open water near the coast
            x, y = math.cos(math.radians(a + 250)) * 2950, math.sin(math.radians(a + 250)) * 2950
            if len(self.targets) < 6 and max(game.world.ground(x + i * 60, y + j * 60) for i in (-1, 0, 1) for j in (-1, 0, 1)) < -4 and all(math.hypot(x - q.x, y - q.y) > 1200 for q in self.targets if q.raft):
                self.targets.append(Target(game, x, y, 0, 0, True))
        t = Mesh()
        t.box(0, 0, 0, .10, 7, .10, (255, 225, 130, 255))
        self.tracer = t.node(game.render)
        self.tracer.detachNode()
        self.tracer.setShaderOff(5)
        self.tracer.setLightOff()
        self.tracer.hide(NO_SHADOW)
        self.tracer.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOne))
        self.tracer.setDepthWrite(False)
        self.tracer.setBin("fixed", 18)
        self.sight, self.ring, self.box = (self._sight(k) for k in range(3))
        self.words = game.text(game.a2dBottomRight, -.06, .125, .045, TextNode.ARight, (1, .86, .30, 1))

    def _sight(self, kind):
        s = LineSegs("sight")
        s.setThickness(2)
        s.setColor(*((.3, 1, .45, .95) if kind != 1 else (1, .55, .2, .95)))
        if kind == 2:
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                s.moveTo(a * .045, 0, b * .02)
                s.drawTo(a * .045, 0, b * .045)
                s.drawTo(a * .02, 0, b * .045)
        else:
            for k in range(33):
                p = (math.cos(k * math.tau / 32) * .034, 0, math.sin(k * math.tau / 32) * .034)
                s.drawTo(*p) if k else s.moveTo(*p)
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                s.moveTo(a * .034, 0, b * .034)
                s.drawTo(a * (.055 if kind == 0 else .012), 0, b * (.055 if kind == 0 else .012))
        np = self.g.aspect2d.attachNewNode(s.create())
        np.hide()
        return np

    # ---------- shooting ----------

    def ways(self):
        g = self.g
        a, b = math.radians(g.h), math.radians(g.p)
        return Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b))

    def place(self, spot):
        return self.g.render.getRelativePoint(self.g.plane.root, Point3(*spot))

    def seek(self, fwd, wide, far, rafts=True):
        """The practice target closest to straight ahead."""
        best, found = math.cos(math.radians(wide)), None
        enemies = [q for q in self.targets if getattr(q, "enemy", False) and q.gone <= 0]
        for q in enemies or self.targets:       # enemies come before practice targets
            if getattr(q, "still", False):
                continue
            v = q.pos - self.g.pos
            d = v.length()
            if q.gone <= 0 and 5 < d < far and (rafts or not q.raft) and v.dot(fwd) / d > best:
                best, found = v.dot(fwd) / d, q
        return found

    def fire(self, dt):
        g, p = self.g, self.g.plane
        for k in self.wait:
            self.wait[k] -= dt
        fwd = self.ways()
        was, self.lock = self.lock, (self.seek(fwd, 24, 1700) or g.war.aim(fwd)) if p.missile_at else None
        if self.lock and self.lock is not was and getattr(self.lock, "enemy", False):
            g.radio("lock")
        if g.held("a") and p.guns and self.wait["gun"] <= 0:
            self.wait["gun"] = .045
            self.side += 1
            spot = self.place(p.guns[self.side % len(p.guns)])
            aim, near = Vec3(fwd), self.seek(fwd, 5, 900)
            if near:                        # a little help with aiming
                d = near.pos - g.pos
                aim = (d + near.v * (d.length() / (GUN_SPEED + g.speed))).normalized()
            aim += Vec3(random.gauss(0, .003), random.gauss(0, .003), random.gauss(0, .003))
            np = g.render.attachNewNode("shot")
            self.tracer.instanceTo(np)
            np.setPos(spot)
            np.lookAt(spot + aim)
            self.shots.append([np, aim * (GUN_SPEED + g.speed), GUN_LIFE])
            g.puff(fwd * g.speed, .5, (1, .8, .35, .9), .06, 0, True, at=spot)
            if g.snd["gun"].status() != g.snd["gun"].PLAYING:
                g.play("gun", .55)
                g.radio("guns")
            g.shake = max(g.shake, .06)
        elif not g.held("a") and g.snd["gun"].status() == g.snd["gun"].PLAYING:
            g.snd["gun"].stop()
        if g.held("d") and p.missile_at and self.wait["missile"] <= 0:
            self.wait["missile"] = .7
            self.launch(p.missile_at, self.missile, fwd * g.speed + Vec3(0, 0, -3), self.lock, True)
            g.play("missile", .8)
            g.radio("fox")
        if g.held("v") and p.bomb_at and self.wait["bomb"] <= 0:
            if g.above < 12:
                self.wait["bomb"] = 1.0
                g.say("Fly higher to drop bombs!", 1.5)
            else:
                self.wait["bomb"] = p.bomb_gap
                self.launch(p.bomb_at, self.bomb, fwd * g.speed + Vec3(0, 0, -2), None, False)
                g.play("click", 1)
                g.radio("bombs")

    def launch(self, spots, mesh, v, target, rocket):
        self.side += 1
        np = self.g.render.attachNewNode("weapon")
        mesh.node(np)
        np.setScale(1.4)
        np.setPos(self.place(spots[self.side % len(spots)]))
        np.setHpr(self.g.h, self.g.p, 0)
        self.flying.append([np, Vec3(v), 0.0, target, rocket, 0.0])

    def touch(self, a, b):
        """The first thing between two places: (where, what, building), or None."""
        g, w = self.g, self.g.world
        n = max(1, int((b - a).length() / 5))
        for k in range(1, n + 1):
            p = a + (b - a) * (k / n)
            for q in self.targets:
                if q.gone <= 0 and (q.pos - p).length() < q.size and (not q.raft or p.z < 3):
                    return p, "target", q
            name = w.hit(p.x, p.y, p.z)
            if name:
                return p, name, w.last[7]
            h = w.ground(p.x, p.y)
            if p.z < max(h, 0):
                p.z = max(h, 0)
                return p, "the water" if h < 0 else "the ground", None
        return None

    def boom(self, p, what, thing, size, energy, go):
        g = self.g
        self.booms.append(Boom(g, p, size, what == "the water"))
        near = max(0, 1 - (p - g.camera.getPos(g.render)).length() / 1500)
        g.play("splash" if what == "the water" else "boom", .25 + .75 * near)
        g.shake = max(g.shake, .8 * near ** 6)
        if what == "target":
            thing.blow()
            for _ in range(16):
                g.chip(Vec3(p), random.choice([hexcol("ff5a14"), hexcol("f4f4f0")]), random.uniform(.2, .8), 24, 3)
            if not getattr(thing, "enemy", False) and not getattr(thing, "own_words", False):
                self.score += 1
                g.say("Great shot!  %d target%s" % (self.score, "" if self.score == 1 else "s"), 2)
        elif thing:
            g.world.smash(g, thing, p, go, energy)
        if what == "the ground":
            self.scorch(p, size)
        if energy > .1:                     # the blast also reaches buildings close by
            for q in self.targets:          # and planes that stand on the ground
                if q is not thing and q.gone <= 0 and getattr(q, "still", False) and (q.pos - p).length() < size + q.size * .8:
                    q.blow()
            near = {}
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for s in g.world.solids.get((int(p.x // 50) + i, int(p.y // 50) + j), ()):
                        b = s[7]
                        if b and b is not thing:
                            x, y = max(b.x - b.w, min(b.x + b.w, p.x)), max(b.y - b.l, min(b.y + b.l, p.y))
                            d = math.hypot(x - p.x, y - p.y)
                            if d < size * 1.9 and p.z < b.top + size:
                                near[id(b)] = (d, x, y, b)
            for d, x, y, b in sorted(near.values(), key=lambda q: q[0])[:2]:
                g.world.smash(g, b, Vec3(x, y, max(b.z + 1, min(b.top, p.z + 2))), Vec3(x - p.x, y - p.y, 2) * 1.5, energy * .35 * (1 - d / (size * 2)))

    def scorch(self, p, size):
        """A burnt patch on the ground."""
        w, m = self.g.world, Mesh()
        for i in range(20):
            a, b = i * math.tau / 20, (i + 1) * math.tau / 20
            ring = [(p.x, p.y)] + [(p.x + math.cos(q) * size * 1.5 * r, p.y + math.sin(q) * size * 1.5 * r) for q, r in ((a, random.uniform(.8, 1.1)), (b, random.uniform(.8, 1.1)))]
            m.tri(*[(x - p.x, y - p.y, w.height(x, y) + .12 - p.z) for x, y in ring], hexcol("1d1814", MATT), (0, 0, -50))
        np = m.node(self.g.render)
        np.setPos(p)
        np.setDepthOffset(2)
        np.setTransparency(1)
        np.setAlphaScale(.78)
        self.marks.append(np)
        if len(self.marks) > 24:
            self.marks.pop(0).removeNode()

    # ---------- every frame ----------

    def update(self, dt):
        g = self.g
        for q in self.targets:
            if not getattr(q, "enemy", False):
                q.update(g.t, dt)
        for s in list(self.shots):
            np, v, left = s
            s[2] = left - dt
            a = np.getPos()
            b = a + v * dt
            hit = self.touch(a, b)
            np.setPos(b)
            if hit:
                p, what, thing = hit
                if what == "target":
                    self.holes[thing] = self.holes.get(thing, 0) + 1
                    if self.holes[thing] >= getattr(thing, "tough", 5):
                        self.holes[thing] = 0
                        self.boom(p, what, thing, 4, 0, v)
                elif thing:
                    self.holes[thing] = self.holes.get(thing, 0) + 1
                    if self.holes[thing] >= 9:
                        self.holes[thing] = 0
                        g.world.smash(g, thing, p, v * .1, .02)
                if what == "the water":
                    g.puff(Vec3(0, 0, 9), .8, (.95, .98, 1, .7), .7, 11, at=p)
                else:
                    g.puff(Vec3(random.gauss(0, 2), random.gauss(0, 2), 4), .7, (.6, .55, .47, .7), .8, 0, at=p)
                    g.chip(Vec3(p), hexcol("ffd27a"), .12, 12, .5)
            if hit or s[2] <= 0:
                np.removeNode()
                self.shots.remove(s)
        for s in list(self.flying):
            np, v, age, target, rocket, smoke = s
            s[2] = age = age + dt
            if rocket and age > .25:
                fast = min(230, v.length() + 190 * dt)
                way = v.normalized()
                if target and target.gone <= 0:
                    d = target.pos - np.getPos()
                    to = (d + target.v * (d.length() / fast)).normalized()
                    way = (way + (to - way) * min(1, dt * 4.5)).normalized()
                v = s[1] = way * fast
                s[5] = smoke = smoke - dt
                if smoke <= 0:
                    s[5] = .025
                    g.puff(Vec3(0, 0, .4), .7, (.88, .88, .90, .55), 1.7, 0, at=np.getPos() - way * 2)
                    g.puff(v * .9, .55, (1, .75, .3, .9), .07, 0, True, at=np.getPos() - way * 1.8)
            else:
                v.z -= (4 if rocket else 14) * dt
            a = np.getPos()
            b = a + v * dt
            hit = self.touch(a, b)
            np.setPos(b)
            np.lookAt(b + v)
            if hit:
                self.boom(*hit, 6 if rocket else 9, .5 if rocket else 1.3, Vec3(v) * .4)
            if hit or age > (9 if rocket else 25):
                np.removeNode()
                self.flying.remove(s)
        for q in list(self.booms):
            q.update(dt)
            if q.t > 3:
                q.remove()
                self.booms.remove(q)
        if self.booms and not g.crashed:
            g.render.setShaderInput("fire", self.booms[-1].glow())
        elif self.booms or not g.crashed:
            if not g.crashed:
                g.render.setShaderInput("fire", Vec4(0, 0, 0, 0))

    def spot(self, np, p):
        """Puts a mark on the screen over a place in the world."""
        g, at = self.g, Point2()
        q = g.cam.getRelativePoint(g.render, Point3(p))
        if q.y > 1 and g.camLens.project(q, at) and abs(at.x) < .98 and abs(at.y) < .98:
            np.setPos(at.x * g.camLens.getAspectRatio(), 0, at.y)
            np.show()

    def signs(self, view):
        g, p = self.g, self.g.plane
        for np in (self.sight, self.ring, self.box):
            np.hide()
        if g.state != "fly" or g.crashed or not (p.guns or p.missile_at or p.bomb_at):
            self.words.setText("")
            return
        self.words.setText("   ".join(w for w, on in (("Hold A: guns", p.guns), ("D: missile", p.missile_at), ("V: bomb", p.bomb_at), ("Q: raid" if not g.raid.on else "Q: stop the raid", (p.guns or p.missile_at) and not g.war.on), ("J: war" if not g.war.on else "J: stop the war", not g.raid.on)) if on))
        if view not in ("Behind", "Cockpit", "Nose"):
            return
        fwd = self.ways()
        if p.guns or p.missile_at:
            self.spot(self.sight, g.pos + fwd * 600)
        if self.lock:
            self.spot(self.box, self.lock.pos)
        if p.bomb_at and g.above > 12:          # where a bomb would land
            q, v = Vec3(g.pos), fwd * g.speed
            for _ in range(120):
                v.z -= 14 * .15
                q += v * .15
                if q.z < max(0, g.world.height(q.x, q.y)):
                    self.spot(self.ring, q)
                    break

    def clear(self):
        for s in self.shots + self.flying:
            s[0].removeNode()
        for q in self.booms:
            q.remove()
        self.shots, self.flying, self.booms, self.lock = [], [], [], None
