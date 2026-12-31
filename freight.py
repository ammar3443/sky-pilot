"""Cargo for the player's own cargo plane: a panel with buttons, doors that open, vehicles that drive in and out."""
import math

from panda3d.core import CardMaker, TextNode, TransparencyAttrib, Vec3

from cargo import GREEN, IRON, WOOD, crate, pallet
from rescue import wheels
from shapes import GLASSY, MATT, METAL, Mesh, hexcol

KINDS = (("Tank", 3), ("Army truck", 2), ("Jeep", 1), ("Pallet", 1))
GOLD, WHITE = (1, .86, .30, 1), (1, 1, 1, 1)


def tank(m):
    col, dark = hexcol("6b6d42", MATT), hexcol("25262a", MATT)
    m.box(0, 0, 1.0, 2.5, 5.2, .7, col)
    m.hexa([(-1.0, -1.5, 1.35), (1.0, -1.5, 1.35), (1.0, 1.2, 1.35), (-1.0, 1.2, 1.35)], [(-.8, -1.2, 1.95), (.8, -1.2, 1.95), (.7, .8, 1.95), (-.7, .8, 1.95)], col)
    m.tube([(.8, .13), (3.9, .09), (3.95, .02)], col, at=(0, 0, 1.65), sides=10)
    for s in (-1, 1):
        m.box(s * 1.3, 0, .55, .5, 5.6, .8, dark)
        for k in range(5):
            m.tube([(-.28, .02), (-.28, .32), (.28, .32), (.28, .02)], IRON, axis="x", at=(s * 1.3, -2 + k, .42), sides=12, smooth=False)


def truck(m):
    wheels(m, ((.95, 1.9), (.95, -1.0), (.95, -2.1)), .48)
    m.box(0, 0, .85, 1.9, 6.0, .22, IRON)
    m.hexa([(-1, 1.3, .95), (1, 1.3, .95), (1, 3.1, .95), (-1, 3.1, .95)], [(-.95, 1.3, 2.35), (.95, 1.3, 2.35), (.9, 2.4, 2.35), (-.9, 2.4, 2.35)], GREEN)
    m.hexa([(-.8, 2.86, 1.45), (.8, 2.86, 1.45), (.8, 2.9, 1.45), (-.8, 2.9, 1.45)], [(-.78, 2.5, 2.25), (.78, 2.5, 2.25), (.78, 2.54, 2.25), (-.78, 2.54, 2.25)], hexcol("26343f", GLASSY))
    m.box(0, -.95, 1.75, 2.05, 4.2, 1.5, hexcol("4b5433", MATT))


def jeep(m):
    wheels(m, ((.75, 1.1), (.75, -1.1)), .40)
    m.box(0, 0, .75, 1.55, 3.5, .45, GREEN)
    m.box(0, 1.15, 1.02, 1.4, 1.2, .2, GREEN)
    m.box(0, .45, 1.45, 1.4, .06, .55, hexcol("26343f", GLASSY))
    for s in (-1, 1):
        m.box(s * .35, -.3, 1.1, .5, .5, .5, hexcol("33362a", MATT))
        m.bar((s * .7, -.9, .95), (s * .7, -.9, 1.8), .07, .07, IRON)
    m.bar((-.7, -.9, 1.8), (.7, -.9, 1.8), .07, .07, IRON)


class Freight:
    def __init__(self, game):
        self.g, self.on, self.row, self.door, self.moving, self.drops = game, False, 1, 0.0, None, []
        self.have, self.want_open, self.plane = dict.fromkeys((k for k, _ in KINDS), 0), False, None
        self.models = []
        for make in (tank, truck, jeep, lambda m: pallet(m, 0, 0, 0)):
            m = Mesh()
            make(m)
            np = m.node(game.render, "freight")
            np.detachNode()
            self.models.append(np)
        self.root = game.render.attachNewNode("ramp")
        self.root.hide()
        self.box = game.a2dRightCenter.attachNewNode("cargo panel")
        self._card(-1.02, -.04, -.50, .46, (.03, .07, .12, .86))
        text = game.text
        text(self.box, -.53, .36, .070, TextNode.ACenter, WHITE, "Cargo")
        self.lines = []
        for k in range(len(KINDS) + 1):
            z = .22 - k * .115
            card = self._card(-.99, -.07, z - .035, z + .060, (.13, .20, .28, 1))
            name = text(self.box, -.95 if k else -.53, z, .048, TextNode.ALeft if k else TextNode.ACenter, WHITE)
            many = text(self.box, -.26, z, .050, TextNode.ACenter, GOLD)
            if k:
                text(self.box, -.40, z, .065, TextNode.ACenter, WHITE, "-")
                text(self.box, -.12, z, .060, TextNode.ACenter, WHITE, "+")
            self.lines.append((card, name, many, z))
        self.full = text(self.box, -.53, -.375, .044, TextNode.ACenter, GOLD)
        text(self.box, -.53, -.455, .034, TextNode.ACenter, (.72, .82, .92, 1), "Click - or +, or use the arrow keys.   I: close")
        self.box.hide()

    def _card(self, x0, x1, z0, z1, col):
        cm = CardMaker("card")
        cm.setFrame(x0, x1, z0, z1)
        np = self.box.attachNewNode(cm.generate())
        np.setColorScale(*col)
        np.setTransparency(TransparencyAttrib.MAlpha)
        return np

    # ---------- what fits ----------

    def fits(self):
        return self.g.plane.group in ("Army transport", "Giant")

    def room(self):
        return 3 if self.g.plane.length < 30 else 6 if self.g.plane.length < 42 else 9

    def used(self):
        return sum(self.have[k] * w for k, w in KINDS)

    def heavy(self):
        """0 empty, 1 full."""
        return self.used() / self.room() if self.plane is self.g.plane and self.fits() else 0.0

    def fresh(self):
        """Another plane: an empty hold."""
        g = self.g
        self.close()
        self.plane = g.plane
        self.have = dict.fromkeys(self.have, 0)
        self.have["Tank"] = int(hasattr(g.plane, "nose_open"))
        self.door, self.want_open = 0.0, False
        self.hold_tank()
        for q in self.drops:
            q[0].removeNode()
        self.drops = []
        self.root.node().removeAllChildren()
        self.root.hide()
        if not self.fits():
            return
        p = g.plane
        self.front = hasattr(p, "nose_open")
        r = getattr(p, "R", 1.9)
        self.at = p.length / 2 - 6.8 if self.front else -p.length * .25
        self.high, half = (2.95, 2.3) if self.front else (p.wheel * .48, min(2.2, r * .82))
        self.long = self.high * 2.6
        m = Mesh()
        top = [(-half, -.4, self.high), (half, -.4, self.high), (half, self.long, .06), (-half, self.long, .06)]
        m.hexa([(a, b, c - .14) for a, b, c in top], top, hexcol("6d7276", METAL))
        for k in range(1, 9):
            m.bar((-half, self.long * k / 9, self.high * (1 - k / 9) + .06), (half, self.long * k / 9, self.high * (1 - k / 9) + .06), .10, .05, IRON)
        self.ramp = m.node(self.root)
        m = Mesh()                          # what is waiting next to the plane
        crate(m, -7, self.long + 4, 0, .9, .8, .6, WOOD)
        crate(m, -8, self.long + 4.4, 0, .9, .8, .6, GREEN)
        m.node(self.root)

    def hold_tank(self):
        q = getattr(self.g.plane, "hold", None)
        if q:
            q.show() if self.have["Tank"] else q.hide()

    # ---------- keys and buttons ----------

    def switch(self):
        g = self.g
        if g.state != "fly" or g.crashed or g.foot.mode:
            return
        if self.on:
            self.close()
        elif not self.fits():
            g.say("Pick a cargo plane first: Army transport or Giant", 2.5)
        elif not g.ground or g.speed > 1:
            g.say("Stop on the ground first, then you can load.  N drops cargo" if self.used() else "Stop on the ground first, then you can load", 2.5)
        else:
            self.on = True
            self.box.show()
            self.draw()

    def close(self):
        self.on = False
        self.box.hide()

    def doors(self):
        """The N key: nose or ramp. In the air something is dropped with a parachute."""
        g = self.g
        if g.state != "fly" or g.crashed or g.foot.mode or not self.fits():
            return
        if not g.ground:
            return self.drop()
        if g.speed > 1:
            g.say("Stop first, then the door can open", 2)
            return
        self.want_open = not self.want_open
        g.play("click", .8)
        words = "Nose" if self.front else "Ramp"
        g.say("%s %s" % (words, "opening" if self.want_open else "closing"), 1.8)
        self.draw()

    def change(self, k, step):
        g = self.g
        name, size = KINDS[k]
        if self.moving:
            g.say("Wait, we are still loading", 1.5)
            return
        if step > 0 and self.used() + size > self.room():
            g.say("The plane is full", 1.8)
            return
        if step < 0 and not self.have[name]:
            g.say("There is no %s in the plane" % name.lower(), 1.8)
            return
        self.want_open = True
        np = self.models[k].copyTo(self.root)
        np.hide()
        if step < 0:
            self.have[name] -= 1
            self.hold_tank()
        self.moving = [np, k, step, 0.0]
        g.play("click", .8)
        g.say("Loading the %s" % name.lower() if step > 0 else "Taking out the %s" % name.lower(), 2)
        self.draw()

    def press(self, up, side):
        """Arrow keys while the panel is open."""
        if up:
            self.row = (self.row - up) % len(self.lines)
        elif side:
            self.doors() if self.row == 0 else self.change(self.row - 1, side)
        self.draw()

    def click(self, mx, my):
        if not self.on:
            return False
        x, z = mx * self.g.camLens.getAspectRatio() - self.g.camLens.getAspectRatio(), my
        if not (-1.02 < x < -.04 and -.50 < z < .46):
            return False
        for k, (_, _, _, at) in enumerate(self.lines):
            if at - .045 < z < at + .068:
                self.row = k
                if k == 0:
                    self.doors()
                elif x > -.48:
                    self.change(k - 1, -1 if x < -.26 else 1)
                self.draw()
        return True

    def draw(self):
        if not self.on:
            return
        for k, (card, name, many, _) in enumerate(self.lines):
            card.setColorScale(*((.16, .45, .80, 1) if k == self.row else (.13, .20, .28, 1)))
            if k == 0:
                name.setText("%s the %s" % ("Close" if self.want_open else "Open", "nose" if self.front else "ramp"))
            else:
                name.setText(KINDS[k - 1][0])
                many.setText(str(self.have[KINDS[k - 1][0]]))
        self.full.setText("%d of %d places used" % (self.used(), self.room()))

    def drop(self):
        g = self.g
        name = next((k for k, _ in reversed(KINDS) if self.have[k]), None)
        if not name:
            g.say("No cargo to drop", 1.8)
            return
        if g.above < 60:
            g.say("Fly higher to drop cargo", 1.8)
            return
        self.have[name] -= 1
        self.hold_tank()
        np = self.models[[k for k, _ in KINDS].index(name)].copyTo(g.render)
        top = g.raid.canopy.copyTo(np)
        top.setScale(1.9)
        top.setZ(1.5)
        np.setPos(g.render.getRelativePoint(g.plane.root, Vec3(0, -g.plane.length * .5 - 2, -2)))
        np.setH(g.h)
        self.drops.append([np, top, g.arms.ways() * g.speed * .7, 0.0])
        g.play("pop", .6)
        g.say("Cargo away!  %s on its parachute" % name, 2.5)

    # ---------- every frame ----------

    def floor(self, y):
        return max(0, min(self.high, self.high * (1 - y / self.long)))

    def update(self, dt):
        g = self.g
        for q in list(self.drops):
            np, top, v, t = q
            q[3] += dt
            p = np.getPos()
            ground = g.world.ground(p.x, p.y)
            low = max(0, ground)
            if p.z > low + .05:
                v += (Vec3(1, .6, -9) - v) * min(1, dt * 1.3)
                p += v * dt
                p.z = max(p.z, low)
                np.setPos(p)
                np.setR(math.sin(q[3] * 1.4) * 5)
                if p.z <= low + .05:
                    top.removeNode()
                    np.setR(0)
                    q[3] = 0.0
                    if ground < 0:
                        q[3] = 58.0
                    g.say("The cargo landed safely", 2)
            elif q[3] > 60:
                np.removeNode()
                self.drops.remove(q)
        if self.plane is not g.plane or not self.fits() or g.state == "title":
            return
        still = g.ground and g.speed < 1 and abs(g.roll_speed) < 1 and not g.crashed
        if not still:
            self.want_open = False
            if self.moving:                 # driving off: it goes back where it was
                np, k, step, _ = self.moving
                np.removeNode()
                if step < 0:
                    self.have[KINDS[k][0]] += 1
                    self.hold_tank()
                self.moving = None
            if self.on:
                self.close()
        self.door += max(-dt * .5, min(dt * .5, self.want_open - self.door))
        if self.front:
            g.nose = self.want_open
        if self.door <= 0:
            self.root.hide()
            return
        self.root.show()
        a = math.radians(g.h)
        y = self.at
        self.root.setPos(g.pos.x - math.sin(a) * y, g.pos.y + math.cos(a) * y, g.pos.z - g.plane.wheel + .06)
        self.root.setH(g.h if self.front else g.h + 180)
        self.ramp.setP((1 - self.door) * 80)
        if self.moving and self.door >= 1:
            m = self.moving
            np, k, step, _ = m
            m[3] += dt / 5.0
            u = min(1, m[3])
            np.show()
            if step < 0:
                u = 1 - u
            u = u * u * (3 - 2 * u)
            n = self.long
            path = [(8, n + 9, 60), (3, n + 7, 100), (0, n + 3.5, 180), (0, n * .5, 180), (0, -1.5, 180), (0, -7.5, 180)]
            s = u * (len(path) - 1)
            i = min(len(path) - 2, int(s))
            f, p, q = s - i, path[i], path[i + 1]
            x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
            np.setPos(x, y, self.floor(y))
            np.setHpr(p[2] + (q[2] - p[2]) * f, math.degrees(math.atan2(self.high, n)) if .4 < y < n - .4 else 0, 0)
            if m[3] >= 1:
                np.removeNode()
                self.moving = None
                if step > 0:
                    self.have[KINDS[k][0]] += 1
                    self.hold_tank()
                g.play("chime", .5)
                self.draw()
