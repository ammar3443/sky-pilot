"""What happens after a crash: the plane breaks into its real parts, and they tumble, burn and smoke."""
import math
import random

import numpy as np
from panda3d.core import (CardMaker, ColorBlendAttrib, Geom, GeomNode, GeomTriangles, NodePath, Point3, TransformState,
                          Vec3, Vec4)

import shaders
from world import NO_SHADOW


def split(plane):
    """Cuts a finished plane into nose, middle, tail, wings and engines. Returns (name, middle point, node) for each."""
    n, wide = plane.length / 2, getattr(plane, "R", plane.length * .055) * 1.12
    skip = {np_.node() for np_, _ in plane.glows} | {d.node() for _, d in plane.props if d}
    for f in plane.flames:
        skip |= {q.node() for q in f.findAllMatches("**/+GeomNode")}
    lots = {}
    for part in plane.shell.findAllMatches("**/+GeomNode"):
        if part.node() in skip or part.isHidden():
            continue
        mat = part.getMat(plane.root)
        m = np.array([[mat.getCell(i, j) for j in range(4)] for i in range(4)], np.float32)
        for g in part.node().getGeoms():
            data = g.getVertexData()
            if not data.hasColumn("vertex"):
                continue
            step = data.getArray(0).getArrayFormat().getStride()
            raw = np.frombuffer(bytes(data.getArray(0).getHandle().getData()), np.uint8).reshape(-1, step)
            p = raw[:, :12].copy().view(np.float32).reshape(-1, 3)
            if len(p) % 3 or g.getPrimitive(0).isIndexed():
                continue
            c = p.reshape(-1, 3, 3).mean(1) @ m[:3, :3] + m[3, :3]
            x, y, z = c.T
            rough = np.sin(np.arctan2(z, x) * 5.0) * .35 + np.sin(np.arctan2(z, x) * 13.0) * .2      # a torn edge, not a clean cut
            t = y + rough * min(2, plane.length * .05)
            where = np.where(t > n * .42, 0, np.where(t > -n * .08, 1, np.where(t > -n * .55, 2, 3)))
            far = (np.abs(x) > wide) & (y > -n * .62)
            where = np.where(far, np.where(x > 0, 4, 6) + (np.abs(x) + rough > plane.span * .55), where)
            for k, (px, py, pz, r, long) in enumerate(plane.pod_list):
                near = (np.hypot(x - px, z - pz) < r * 1.12) & (y < py + r * .3) & (y > py - long * 1.1)
                where = np.where(near, 8 + k, where)
            for w in np.unique(where):
                lots.setdefault(int(w), []).append((part, g, np.nonzero(where == w)[0], c[where == w]))
    out = []
    for w, bits in lots.items():
        c = np.concatenate([b[3] for b in bits])
        if len(c) < 12:
            continue
        low, high = c.min(0), c.max(0)
        mid = Point3(*[float(q) for q in (low + high) / 2])
        piece = NodePath("piece%d" % w)
        for part, g, tris, _ in bits:
            ids = (tris[:, None] * 3 + np.arange(3)).ravel()
            prim = GeomTriangles(Geom.UHStatic)
            prim.setIndexType(Geom.NTUint32)
            v = prim.modifyVertices()
            v.uncleanSetNumRows(len(ids))
            v.modifyHandle().copyDataFrom(ids.astype("<u4").tobytes())
            prim.closePrimitive()
            geom = Geom(g.getVertexData())
            geom.addPrimitive(prim)
            node = GeomNode("bit")
            node.addGeom(geom)
            q = piece.attachNewNode(node)
            q.setState(part.getState(plane.root))
            q.setMat(part.getMat(plane.root))
            q.setPos(q.getPos() - mid)
            q.setTwoSided(True)
        size = sorted(float(q) for q in high - low)
        out.append((w, mid, piece, max(.15, size[0] * .42), size[2]))
    return out


class Wreck:
    """All the pieces and fires of one crash."""
    def __init__(self, game, wet):
        self.g, self.wet, self.t, self.smoke = game, wet, 0.0, 0.0
        plane, root = game.plane, game.plane.root
        self.root = game.render.attachNewNode("wreck")
        self.pieces, self.fires, self.balls = [], [], []
        a, b = math.radians(game.h), math.radians(game.p)
        go = Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)) * min(70, game.hit_speed)
        self.where = self.middle = Vec3(game.pos)
        for w, mid, np_, rest, size in split(plane):
            np_.reparentTo(self.root)
            np_.setPos(game.render.getRelativePoint(root, mid))
            np_.setHpr(root.getHpr())
            out = np_.getPos() - game.pos
            out.normalize()
            keep = {0: .30, 1: .24, 2: .30, 3: .36}.get(w, .42 if w < 8 else .62)
            v = go * keep * random.uniform(.8, 1.15) + out * random.uniform(3, 9) + Vec3(random.gauss(0, 2.5), random.gauss(0, 2.5), random.uniform(4, 11 if w < 8 else 15))
            spin = Vec3(random.gauss(0, 50), random.gauss(0, 60), random.gauss(0, 90)) * (6 / max(6, size))
            self.pieces.append([np_, v, spin, rest, size, 0.0])
        self.size = 1.5 + plane.length * .11
        if not wet:
            big = sorted(self.pieces, key=lambda q: -q[4])
            for q in big[:4] + [q for q in self.pieces if q[0].getName() in ("piece8", "piece9")]:
                self._fire(q[0], min(self.size * 1.5, 1.2 + q[4] * .30))
            for k in range(13):
                self._ball(Vec3(random.gauss(0, 1), random.gauss(0, 1), abs(random.gauss(.5, .8))) * self.size * .55, self.size * random.uniform(.9, 1.7),
                           random.uniform(1.0, 2.3), k * .045)

    def _card(self, mode):
        cm = CardMaker("fire")
        cm.setFrame(-1, 1, -1 if mode else -.12, 1 if mode else 2.1)
        np_ = self.root.attachNewNode(cm.generate())
        np_.setShader(shaders.make(shaders.FIRE_V, shaders.FIRE_F), 5)
        np_.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOneMinusIncomingAlpha))
        np_.setDepthWrite(False)
        np_.setBin("fixed", 16)
        np_.hide(NO_SHADOW)
        np_.setTwoSided(True)
        np_.setBillboardPointEye() if mode else np_.setBillboardAxis()
        return np_

    def _fire(self, piece, size):
        flames = []
        for k in range(4):
            c = self._card(0)
            flames.append((c, Vec3(random.gauss(0, .5), random.gauss(0, .5), 0) * size, size * random.uniform(.6, 1.1), random.random() * 9))
        self.fires.append((piece, size, flames))

    def _ball(self, off, size, life, wait):
        c = self._card(1)
        c.setPos(self.where + off)
        c.hide()
        self.balls.append([c, off * 1.1 + Vec3(0, 0, 3), size, life, -wait, random.random() * 9])

    def update(self, dt):
        g, world = self.g, self.g.world
        self.t += dt
        for q in self.pieces:
            np_, v, spin, rest, size, down = q
            p = np_.getPos() + v * dt
            ground = world.ground(p.x, p.y)
            if ground < 0 and p.z < 0:              # in the sea: float a little, then sink
                v *= max(0, 1 - dt * 3)
                spin *= max(0, 1 - dt * 2)
                v.z += (-1.1 - v.z) * min(1, dt * 2)
                if self.t > 1 and random.random() < dt * 5:
                    g.puff(Vec3(0, 0, 2), size * .10, (.95, .98, 1, .5), 1.6, 0, at=Vec3(p.x, p.y, .5))
                p.z = max(p.z, ground + rest)
            else:
                v.z -= 9.8 * dt
                if p.z < ground + rest:
                    n = Vec3(world.ground(p.x - 3, p.y) - world.ground(p.x + 3, p.y), world.ground(p.x, p.y - 3) - world.ground(p.x, p.y + 3), 6)
                    n.normalize()
                    into = v.dot(n)
                    if into < 0:
                        v -= n * into * (1.32 if into < -3 else 1)
                        spin *= .72
                        if into < -4:
                            for _ in range(3):
                                g.puff(Vec3(random.gauss(0, 3), random.gauss(0, 3), 3), 1.6, (.36, .30, .22, .6), 1.4, 0, at=p)
                    p.z = ground + rest
                    drag = max(0, 1 - dt * 1.7)
                    v.x, v.y = v.x * drag, v.y * drag
                    spin *= max(0, 1 - dt * 2.4)
                    if n.z > .85 and v.length() < 1.2:
                        v *= 0
                        spin *= 0
            np_.setPos(p)
            np_.setHpr(np_.getHpr() + spin * dt)
            burnt = 1 if self.wet else max(.24, 1 - self.t * .16)
            np_.setColorScale(burnt, burnt, burnt, 1)
        for b in list(self.balls):
            c, v, size, life, age, seed = b
            b[4] = age = age + dt
            if age < 0:
                continue
            c.show()
            k = age / life
            if k >= 1:
                c.removeNode()
                self.balls.remove(b)
                continue
            c.setPos(c.getPos() + v * dt * (1 - k * .5))
            c.setScale(size * (.55 + 1.5 * k ** .5))
            c.setShaderInput("look", (1, k, seed, 0))
        grow, dying = min(1, self.t / .7), max(.35, 1 - self.t * .05)
        self.smoke -= dt
        spot, fires = Vec3(0), 0
        for piece, size, flames in self.fires:
            p = piece.getPos()
            if world.ground(p.x, p.y) < 0 and p.z < 1:
                for c, *_ in flames:
                    c.hide()
                continue
            fires += 1
            spot += p
            for c, off, s, seed in flames:
                c.setPos(p + off - Vec3(0, 0, .3))
                c.setScale(s * grow * dying * (.92 + .12 * math.sin(g.t * 9 + seed)))
                c.setShaderInput("look", (0, 0, seed, 0))
            if self.smoke <= 0:
                shade = random.uniform(.03, .12)
                g.puff(Vec3(2.2 + random.gauss(0, .7), random.gauss(0, .7), 7 + size), size * random.uniform(.9, 1.5), (shade, shade, shade, .62), random.uniform(3.2, 5.2), -.8,
                       at=p + Vec3(random.gauss(0, .3) * size, random.gauss(0, .3) * size, size * 1.1))
        if self.smoke <= 0:
            self.smoke = .13
        flash = max(0, 1.3 - self.t) * 3
        self.middle = sum((q[0].getPos() for q in self.pieces), Vec3(0)) / max(1, len(self.pieces))
        self.light = Vec4(*(spot / fires + Vec3(0, 0, 4)), (1.0 + flash) * (.35 + .65 * float(g.now["night"])) * (.85 + .15 * math.sin(g.t * 23) * math.sin(g.t * 13))) if fires else Vec4(0, 0, 0, 0)

    def remove(self):
        self.root.removeNode()
