"""Hangars with a door that rolls up. Drive a broken plane in and mechanics repair it, or leave it there for later."""
import math
import random

from panda3d.core import TextNode, Vec3

from clash import husk
from layout import GROUND, HANGARS
from people import Body
from ruin import Building
from shapes import MATT, METAL, Mesh, hexcol

W, L, HIGH = 30, 24, 21


class Hangar:
    def __init__(self, game, number, x, y):
        self.g, self.x, self.y, self.number = game, x, y, number
        self.open, self.work, self.stored, self.blocked, self.spark = 0.0, 0.0, None, True, 0.0
        z, w = GROUND, game.world
        self.root = game.render.attachNewNode("open hangar")
        self.root.setPos(x, y, z)
        m, glow = Mesh(), Mesh()
        out, inn, rib = hexcol("8fa3b3"), hexcol("c9ced1", MATT), hexcol("6b747b", METAL)
        n = 20
        ring = [(math.cos(math.pi * i / n), math.sin(math.pi * i / n)) for i in range(n + 1)]
        for a, b in zip(ring, ring[1:]):
            for r, col, mid in ((1.0, out, (0, 0, 0)), (.975, inn, ((a[0]) * 0, 0, 200))):
                q = [(-L, a[0] * W * r, a[1] * HIGH * r), (L, a[0] * W * r, a[1] * HIGH * r), (L, b[0] * W * r, b[1] * HIGH * r), (-L, b[0] * W * r, b[1] * HIGH * r)]
                if r == 1:
                    m.quad(*q, col, mid)
                else:                       # seen from below
                    far = (0, a[0] * W * 3, a[1] * HIGH * 3)
                    m.quad(*q, col, far)
            m.quad((-L, a[0] * W, a[1] * HIGH), (-L, b[0] * W, b[1] * HIGH), (-L, b[0] * W * .975, b[1] * HIGH * .975), (-L, a[0] * W * .975, a[1] * HIGH * .975), rib, (0, 0, 5))
            m.tri((L, 0, 0), (L, a[0] * W, a[1] * HIGH), (L, b[0] * W, b[1] * HIGH), out, (0, 0, 5))
            m.tri((L - .4, 0, 0), (L - .4, a[0] * W, a[1] * HIGH), (L - .4, b[0] * W, b[1] * HIGH), inn, (L + 9, 0, 5))
            for x0 in (-16, -8, 0, 8, 16):
                m.bar((x0, a[0] * W * .965, a[1] * HIGH * .965), (x0, b[0] * W * .965, b[1] * HIGH * .965), .35, .35, rib)
        m.box(0, 0, .05, L * 2 - .6, W * 1.93, .06, hexcol("8f9496", MATT))
        for s in (-1, 1):
            m.box(-1, s * 8, .10, L * 1.7, .25, .02, hexcol("e8b21c", MATT))
            for k in range(3):                      # tool chests, shelves and barrels along the walls
                m.box(-12 + k * 11, s * 24.5, .75, 2.4, 1.0, 1.5, hexcol(("c8322a", "2f6fb0", "c8322a")[k]))
                for j in range(3):
                    m.box(-12 + k * 11, s * 23.97, .45 + j * .4, 2.1, .03, .05, hexcol("d6d9db", METAL))
                m.tube([(0, .4), (1.1, .4), (1.1, .02)], hexcol(("3d6b46", "e0a526", "3b5d8a")[k]), axis="z", at=(-8.5 + k * 11, s * 24.3, .08), sides=12, smooth=False)
            m.box(L - 2, s * 14, 1.1, 1.2, 7, .12, hexcol("9a7748", MATT))      # work bench
            for j in (-3, 3):
                m.box(L - 2, s * 14 + j, .55, 1.0, .12, 1.1, rib)
            for x0 in (-14, 0, 14):
                glow.box(x0, s * 9, HIGH * .905, 1.0, 7, .12, hexcol("fff6e0"))
        m.v = [(a + x, b + y, c + z) for a, b, c in m.v]
        w.blocks.append(m.node(w.root, "repair hangar"))        # like all buildings: so that it can break
        w.blocks[-1].setShaderInput("look", (0, 0, 0, 0))
        self.b = home = Building(w, "a hangar", x, y, L + .4, W, z)
        self.whole = True
        glow.node(self.root).setShaderInput("look", (3, 0, 0, 0))
        door = Mesh()
        for a, b in zip(ring, ring[1:]):
            for x0, away in ((-.12, 9), (.12, -9)):
                door.tri((x0, 0, -HIGH), (x0, a[0] * W * .97, (a[1] - 1) * HIGH), (x0, b[0] * W * .97, (b[1] - 1) * HIGH), hexcol("7b8690"), (away, 0, -HIGH / 2))
        for k in range(1, 9):
            half = W * .96 * math.sqrt(max(0, 1 - (k / 9) ** 2))
            door.box(-.16, 0, (k / 9 - 1) * HIGH, .10, half * 2, .12, rib)
        self.door = door.node(self.root)
        self.door.setPos(-L + .5, 0, HIGH)
        t = TextNode("sign")
        if game.font:
            t.setFont(game.font)
        t.setText("REPAIR  HANGAR  %d" % number)
        t.setAlign(TextNode.ACenter)
        t.setTextColor(1, .86, .25, 1)
        for k, dx in enumerate((-L - .3,)):
            sign = self.root.attachNewNode(t)
            board = Mesh()
            board.box(dx + .35, 0, HIGH + 1.7, .4, 34, 4.2, hexcol("16263c"))
            for y0 in (-13, 0, 13):
                board.bar((dx + .8, y0, HIGH - 3), (dx + .8, y0, HIGH + 1.5), .3, .3, rib)
            board.node(self.root)
            sign.setPosHprScale(dx, 0, HIGH + .75, -90, 0, 0, 3, 3, 3)
            sign.setShaderOff(5)
        for s in (-1, 1):
            home.add(w.solid(x, y + s * (W - .9), z, z + 8, L, .9, "a hangar", home))
        home.add(w.solid(x + L - .4, y, z, z + HIGH * .9, .5, W * .95, "a hangar", home))
        home.add(w.solid(x, y, z + HIGH - .8, z + HIGH, L, W * .25, "a hangar", home))
        self.shut = w.solid(x - L + .5, y, z, z + HIGH * .95, .5, W * .95, "a hangar", home)
        self.crew = []
        for k, (dx, dy) in enumerate(((-6, 15), (6, -15), (12, 12))):
            one = Body(self.root, k, "vest")
            one.root.setPos(dx, dy, .08)
            one.home, one.phase = Vec3(dx, dy, .08), k * 1.7
            self.crew.append(one)

    def inside(self, p, more=0.0):
        return abs(p.x - self.x) < L - 3 + more and abs(p.y - self.y) < W - 7 + more and p.z < GROUND + 12

    # ---------- storing ----------

    def keep(self):
        """The player takes another plane while this one stands here: it stays."""
        g = self.g
        if not self.inside(g.pos) or not g.ground or g.speed > 1 or g.crashed:
            return False
        if self.stored:
            self.stored["np"].removeNode()
        p = g.plane
        np = p.root.copyTo(g.render)
        np.setPosHpr(g.pos, Vec3(g.h, 0, 0))
        np.show()
        np.setShaderInput("bodyMat", g.render.getMat(np))
        body = husk(p, np)
        body.hurt, body.deep = dict(p.hurt), p.deep
        self.stored = {"i": g.plane_i, "paint": g.paint, "np": np, "body": body, "pos": Vec3(g.pos), "h": g.h}
        return True

    def take(self):
        """Gets into the stored plane."""
        g, q = self.g, self.stored
        self.stored = None
        q["np"].removeNode()
        g.state = "title"
        g.choose_plane(q["i"])
        g.paint = q["paint"]
        g.plane.set_paint(g.paint)
        g.state = "fly"
        g.show_title(False)
        g.pos, g.h = Vec3(q["pos"]), q["h"]
        g.chase = None
        g.nose = False
        g.set_camera(0)
        g.say("You are back in your %s.  Hold S to roll out" % g.plane.name, 3)

    def key(self):
        """The Y key, when the player is in this hangar."""
        g = self.g
        if self.work > 0:
            return
        body = self.patient()
        if not body:
            g.say("Park a plane in here first", 2)
        elif any(body.hurt.values()):
            self.work = 6.0
            g.play("click", 1)
            g.radio("repair", True)
            g.say("The mechanics are fixing your plane...", 4)
        elif g.foot.mode == "outside" and self.stored:
            self.take()
        else:
            g.say("This plane is fine.  Nothing to repair!", 2)

    def patient(self):
        """The plane that stands in here."""
        g = self.g
        if self.stored:
            return self.stored["body"]
        return g.plane if g.state == "fly" and g.ground and g.speed < 1 and not g.crashed and self.inside(g.pos) else None

    # ---------- every frame ----------

    def guide(self, dt):
        """Rolls the player's plane to the right place, like at the gate."""
        g = self.g
        if g.state != "fly" or not g.ground or g.crashed or g.foot.mode or g.speed < .3 or self.stored:
            return
        turn = (g.h + 90 + 180) % 360 - 180
        left, off = self.x + min(1.0, L - 1.6 - g.plane.length / 2) - g.pos.x, g.pos.y - self.y
        if -4 < left < 95 and abs(off) < 24 and abs(turn) < 60:
            if self.open < .9:
                left = min(left, self.x - L - 4 - g.plane.length / 2 - g.pos.x)       # wait for the door
            aim = max(-28, min(28, off * 3.4))
            g.h += max(-42 * dt, min(42 * dt, -aim - turn)) * min(1, g.speed / 2)
            g.speed = min(g.speed, math.sqrt(max(0, left) * 2.4) + (.25 if left > 0 else 0), 12)
            if 0 < left < .6 and self.open > .9:
                g.speed = g.throttle = g.power = 0
                if g.msg_left <= 0 or g.h_msg.getText() != "":
                    g.say("Parked in the hangar!  Hold S to roll out again" if not any(g.plane.hurt.values()) else "Press Y to repair your plane", 4)

    def update(self, dt):
        g = self.g
        if self.b.ruin:                     # somebody crashed into it
            if self.whole:
                self.whole, self.work = False, 0.0
                self.root.hide()
                g.world.unsolid([self.shut])
            return
        if not self.whole:                  # built up again
            self.whole, self.blocked, self.open = True, False, 1.0
            self.root.show()
        eye = g.foot.pos if g.foot.mode == "outside" else g.pos
        d = max(abs(eye.x - self.x) - L, abs(eye.y - self.y) - W)
        foot = g.foot.mode == "outside"
        want = g.state != "title" and d < (30 if foot else 95) and (foot or not self.stored) and (foot or g.ground or g.above < 12)
        self.open += max(-dt * .45, min(dt * .45, want - self.open))
        if self.open < 1 or self.door.getSz() > .06:
            self.door.setSz(max(.03, 1 - self.open))
            self.door.hide() if self.open >= 1 else self.door.show()
        if (self.open < .75) != self.blocked:
            self.blocked = not self.blocked
            g.world.put_solid(self.shut) if self.blocked else g.world.unsolid([self.shut])
        self.guide(dt)
        if d > 400:
            return
        body = self.patient()
        busy = self.work > 0 and body is not None
        for k, one in enumerate(self.crew):
            aim = one.home
            if busy:
                a = k * 2.1 + .6
                p = body.root.getPos(g.render) - self.root.getPos()
                aim = Vec3(p.x + math.cos(a) * 7, p.y + math.sin(a) * (4 + body.span * .3), .08)
            to = aim - one.root.getPos()
            go = to.length() > .4
            if go:
                one.root.setPos(one.root.getPos() + to.normalized() * min(3.4 * dt, to.length()))
                one.root.setH(-math.degrees(math.atan2(to.x, to.y)))
            elif busy:
                q = body.root.getPos(g.render) - self.root.getPos() - one.root.getPos()
                one.root.setH(-math.degrees(math.atan2(q.x, q.y)))
            one.phase += dt * 8
            one.step(one.phase, 1 if go else 0)
            if busy and not go:
                one.arms[1].setP(95 + 40 * math.sin(one.phase * 1.6))
                one.arms[0].setP(60)
        if self.work > 0:
            if not body:
                self.work = 0.0
                return
            self.work -= dt
            self.spark -= dt
            if self.spark <= 0:
                self.spark = .07
                n, s = body.length / 2, body.span
                spots = {"nose": (0, n * .7, .5), "left": (-s * .55, 0, .6), "right": (s * .55, 0, .6), "tail": (0, -n * .8, 1.5)}
                at = g.render.getRelativePoint(body.root, Vec3(*spots[random.choice([k for k, v in body.hurt.items() if v] or ["nose"])]))
                for _ in range(3):          # welding
                    g.puff(Vec3(random.gauss(0, 4), random.gauss(0, 4), random.uniform(0, 5)), random.uniform(.12, .3), (1, .85, .5, 1), .5, 12, True, at=at)
                g.puff(Vec3(0, 0, 1), .8, (.6, .8, 1, .8), .08, 0, True, at=at)
            if self.work <= 0:
                body.mend()
                g.sore = {}
                g.play("win", .7)
                g.radio("fixed", True)
                g.say("Good as new!", 3)


class Hangars:
    def __init__(self, game):
        self.g, self.lot = game, [Hangar(game, k + 1, *q) for k, q in enumerate(HANGARS)]
        self.tip = game.text(game.a2dBottomCenter, 0, .36, .050, TextNode.ACenter, (1, .86, .30, 1))

    def here(self):
        g = self.g
        p = g.foot.pos if g.foot.mode == "outside" else g.pos
        return next((h for h in self.lot if h.inside(p, 3) and not h.b.ruin), None)

    def key(self):
        g = self.g
        if g.state != "fly" or g.crashed:
            return
        h = self.here()
        if h and (g.foot.mode or g.ground and g.speed < 1):
            h.key()
        else:
            g.say("Park in a repair hangar first (east of the big runway)", 2.5)

    def keep(self):
        for h in self.lot:
            if h.keep():
                return h

    def update(self, dt):
        g = self.g
        for h in self.lot:
            h.update(dt)
        h = self.here() if g.state == "fly" and not g.crashed else None
        words = ""
        if h and h.work <= 0 and (g.foot.mode or g.ground and g.speed < 1):
            body = h.patient()
            if body and any(body.hurt.values()):
                words = "Y: repair this plane"
            elif body and h.stored and g.foot.mode:
                words = "Y: fly this plane"
        if self.tip.getText() != words:
            self.tip.setText(words)
