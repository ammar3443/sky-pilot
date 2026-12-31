"""Two planes hit each other: both break, each at the place where it was hit, and the pieces fly on by themselves."""
import copy
import math
import random

import numpy as np
from panda3d.core import Point3, Vec3

from crash import Loose, split


def husk(model, np):
    """A light copy of a plane, with only its measures and its shape, for planes that are one single piece."""
    p = copy.copy(model)
    p.root = p.shell = np
    p.glows, p.props, p.flames = [], [], []
    p.hurt, p.deep = dict.fromkeys(("nose", "left", "right", "tail"), 0), False
    return p


def inside(n, q, more=0.0):
    """Is q, measured from the middle of plane n, in its body, its wings or its tail fin?"""
    r = getattr(n, "R", max(.8, n.length * .05))
    if abs(q.y) < n.length / 2 and abs(q.x) < r * 1.05 + more and -r * 1.1 - more < q.z < r * 1.3 + more:
        return True
    deep = max(1.6, n.length * .055)
    if r < abs(q.x) < n.span and abs(q.y + abs(q.x) / n.span * n.sweep) < deep + more and abs(q.z) < 1.3 + more:
        return True
    return abs(q.x) < .8 + more and -n.length / 2 < q.y < -n.length * .36 and 0 < q.z < n.high


def zone_of(n, q):
    r = getattr(n, "R", max(.8, n.length * .05))
    if abs(q.x) > r * 1.25 and q.y > -n.length * .3:
        return "left" if q.x < 0 else "right"
    return "nose" if q.y > 0 else "tail"


def touch(g, dt):
    """Looks for a plane that the player touches: (target, zone of the player, zone of the other, place), or None."""
    me = g.plane
    mine = [Point3(*q) for q in me.hit_points()]
    zones = ("nose", "tail", "right", "left", "right", "left", "nose", "tail", "tail")
    for t in g.arms.targets + g.war.friends:
        him = getattr(t, "shape", None)
        if him is None or t.gone > 0 or getattr(t, "falling", False):
            continue
        away = t.pos - g.pos
        if away.length() > (me.length + him.length) * .5 + 12:
            continue
        slip = (g.arms.ways() * g.speed - t.v) * dt
        for k in (0, .33, .66):                 # fast planes move far in one picture: look in between too
            off = slip * -k
            for i, q in enumerate(mine):
                p = g.render.getRelativePoint(me.root, q) + off
                at = him.root.getRelativePoint(g.render, p)
                if inside(him, at):
                    return t, zones[i], zone_of(him, at), Vec3(p)
            for q in him.hit_points():
                p = g.render.getRelativePoint(him.root, Point3(*q)) - off
                at = me.root.getRelativePoint(g.render, p)
                if inside(me, at) and not me.gone(at.x, at.y, at.z):
                    return t, zone_of(me, at), zone_of(him, Vec3(*q)), Vec3(p)
    return None


class Broken(Loose):
    """The other plane after the hit: the torn-off half, and the rest of it, which falls or slides on and burns."""
    def __init__(self, g, plane, zone, spot, v, push):
        self._start(g, False)
        self.where = self.middle = Vec3(spot)
        self.size, self.zone, self.landed = 1.5 + plane.length * .05, zone, False
        self.char = 2 + plane.length * .16              # only the part round the break burns black
        root = plane.root
        self.air = root.getZ(g.render) - g.world.ground(root.getX(g.render), root.getY(g.render)) > plane.wheel + 3
        self.most = 14 if self.air else 7
        plane.set_harm(zone, 2)
        r = getattr(plane, "R", plane.length * .05)
        for _, mid, np_, rest, size in split(plane, zone):
            np_.reparentTo(self.root)
            np_.setPos(g.render.getRelativePoint(root, mid))
            np_.setHpr(root.getHpr(g.render))
            out = np_.getPos() - root.getPos(g.render)
            out.normalize()
            spin = Vec3(random.uniform(-60, 60), random.uniform(50, 110) * random.choice((-1, 1)), random.uniform(60, 130) * random.choice((-1, 1))) * (8 / max(8, size))
            self.pieces.append([np_, v * .7 + push * .45 + out * 6 + Vec3(0, 0, 4), spin, rest, size, 0.0])
        self.torn = len(self.pieces)
        body = root.copyTo(self.root)
        body.show()
        body.setPosHprScale(root.getPos(g.render), root.getHpr(g.render), root.getScale(g.render))
        roll = {"left": -1, "right": 1}.get(zone, random.choice((-.4, .4)))        # it rolls to the side where the wing is gone
        spin = Vec3(random.uniform(-14, 14), -26 if zone != "tail" else 18, roll * 70) if self.air else Vec3(random.uniform(-5, 5), 0, 0)
        self.pieces.append([body, v * .92 + push * (.08 if self.air else .04), spin, r * .9 if self.air else plane.wheel, plane.length, 0.0])
        self.body = body
        n, w = plane.length / 2, plane.span
        spots = [(0, n * k, r * .6) for k in (-.8, -.6, -.4, -.2, 0, .2, .4, .6, .8)] + [(s * w * k, -plane.sweep * k, .3) for s in (-1, 1) for k in (.25, .45, .65, .85)]
        body.setPythonTag("spots", np.array([q for q in spots if not plane.gone(*q)]))
        torn = {"nose": (0, plane.edges()[0] - .4, 0), "tail": (0, -n * .7, r), "left": (.4 - plane.edges()[1], -plane.sweep * .5, 0), "right": (plane.edges()[2] - .4, -plane.sweep * .5, 0)}[zone]
        self._fire(self.pieces[0][0], min(5, 1 + self.pieces[0][4] * .16))
        if len(self.pieces) > 1:
            self._fire(body, min(6, 1.2 + plane.length * .08), torn)
        for k in range(6):
            self._ball(Vec3(random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, .6)) * self.size * .4, self.size * random.uniform(.7, 1.2), random.uniform(.7, 1.4), k * .04)
        for _ in range(26):
            g.chip(Vec3(spot), random.choice([(213, 217, 221, 200), (80, 85, 91, 200), (255, 210, 122, 255)]), random.uniform(.08, .5), 17, 2.2)

    def update(self, dt):
        fall = self.pieces[-1][1].z
        super().update(dt)
        g, p = self.g, self.body.getPos()
        if self.air and not self.landed and fall < -9 and p.z < max(0, g.world.ground(p.x, p.y)) + 6:
            self.landed = True
            g.arms.boom(Vec3(p), "the water" if g.world.ground(p.x, p.y) < 0 else "the ground", None, 9 + self.size, .4, Vec3(0))


class Fallen(Loose):
    """A plane that was shot down hits the ground: it breaks into its real parts, which tumble and burn."""
    def __init__(self, g, plane, np, v):
        p = np.getPos(g.render)
        self._start(g, g.world.ground(p.x, p.y) < 0)
        self.where = self.middle = Vec3(p)
        self.size, self.most = 1.5 + plane.length * .10, 12
        turn = np.getHpr(g.render)
        go = Vec3(v.x, v.y, 0) * .42
        away = plane.root.isHidden()        # an airliner hides while a copy of it falls, and hidden parts are not cut
        plane.root.show()
        parts = split(plane)
        if away:
            plane.root.hide()
        for w, mid, piece, rest, size in parts:
            piece.reparentTo(self.root)
            piece.setPos(g.render.getRelativePoint(np, mid))
            piece.setHpr(turn)
            out = piece.getPos() - p
            out.normalize()
            spin = Vec3(random.gauss(0, 60), random.gauss(0, 70), random.gauss(0, 90)) * (6 / max(6, size))
            self.pieces.append([piece, go * random.uniform(.5, 1.3) + out * random.uniform(3, 10) + Vec3(0, 0, random.uniform(5, 14)), spin, rest, size, 0.0])
        if not self.wet:
            for q in sorted(self.pieces, key=lambda q: -q[4])[:4]:
                self._fire(q[0], min(self.size * 1.4, 1.2 + q[4] * .28))
        while len(g.smashed) > 3:           # not too many wrecks at once
            g.smashed.pop(0).remove()
        g.smashed.append(self)


def crash(g, hit, rolling):
    """What the hit does to both planes."""
    t, zone, his, spot = hit
    if zone in g.sore:
        return
    go = g.arms.ways() * g.speed
    force = (go - t.v).length()
    ground = g.world.ground(g.pos.x, g.pos.y)
    if not g.crashes:
        g.crash("another plane", ground)
        return
    if force < 6:                               # only a little bump on the ground
        g.break_part(zone, 1, spot)
        a = math.radians(g.h)
        g.pos -= Vec3(-math.sin(a), math.cos(a), 0) * 1.4
        g.speed = g.throttle = g.power = 0
        g.say("Bump!  You touched another plane", 3)
        return
    g.play("crunch", 1)
    g.play("boom", .7)
    g.shake = 1.0
    plane = t.shape
    bits = Broken(g, plane, his, spot, Vec3(t.v), go)
    g.smashed.append(bits)
    t.struck()
    words = {"nose": "nose", "left": "wing", "right": "wing", "tail": "tail"}
    if getattr(plane, "airline", None):
        from rescue import bail_out         # (it needs this file itself)
        bail_out(g, spot, 6, t.v * .6, 7 if bits.air else 15)
    if g.plane.hurt[zone] < 2 and sum(v > 1 for v in g.plane.hurt.values()) < 2:       # only what was hit breaks; the plane flies on
        g.break_part(zone, 2, spot)
        g.speed *= .82 if not g.ground else .5
        g.shake = 1.0
        g.r += {"left": -16, "right": 16}.get(zone, 0) * (not g.ground)
        g.say("Your %s tore off its %s!%s" % (words[zone], words[his], "" if g.ground else "  Land carefully"), 4)
    else:
        g.crash("another plane", ground)
        g.say("Crash!  Its %s broke off too" % words[his], 4)
