"""What happens after a crash: the plane breaks into its real parts, and they tumble, burn and smoke."""
import math
import random

import numpy as np  # noqa: E402
from panda3d.core import (CardMaker, ColorBlendAttrib, Geom, GeomNode, GeomTriangles, NodePath, Point3, TransformState,
                          Vec3, Vec4)

import shaders
from world import NO_SHADOW


def split(plane, zone=None):
    """Cuts a finished plane into nose, middle, tail, wings and engines. Returns (name, middle point, node) for each.
    With a zone (left, right, nose or tail) it gives only the part that has just broken off there."""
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
            if g.getNumPrimitives() != 1:
                continue
            prim = g.getPrimitive(0)
            if prim.isIndexed():        # planes that were made into one piece
                order = np.frombuffer(bytes(prim.getVertices().getHandle().getData()), np.uint16 if prim.getIndexStride() == 2 else np.uint32).astype(np.int64)
                p = p[order]
            else:
                order = np.arange(prim.getFirstVertex(), prim.getFirstVertex() + prim.getNumVertices())
                p = p[order]
            if len(p) % 3 or not len(p):
                continue
            c = p.reshape(-1, 3, 3).mean(1) @ m[:3, :3] + m[3, :3]
            x, y, z = c.T
            rough = np.sin(np.arctan2(z, x) * 5.0) * .35 + np.sin(np.arctan2(z, x) * 13.0) * .2      # a torn edge, not a clean cut
            t = y + rough * min(2, plane.length * .05)
            if zone:
                where = np.where(plane.gone(x, y, z) & {"left": x < -wide, "right": x > wide, "nose": y > 0, "tail": y < 0}[zone], 20, -1)
                for w in np.unique(where[where >= 0]):
                    lots.setdefault(int(w), []).append((part, g, order.reshape(-1, 3)[where == w], c[where == w]))
                continue
            where = np.where(t > n * .42, 0, np.where(t > -n * .08, 1, np.where(t > -n * .55, 2, 3)))
            far = (np.abs(x) > wide) & (y > -n * .62)
            where = np.where(far, np.where(x > 0, 4, 6) + (np.abs(x) + rough > plane.span * .55), where)
            for k, (px, py, pz, r, long) in enumerate(plane.pod_list):
                near = (np.hypot(x - px, z - pz) < r * 1.12) & (y < py + r * .3) & (y > py - long * 1.1)
                where = np.where(near, 8 + k, where)
            where = np.where(plane.gone(x, y, z), -1, where)            # already lost earlier
            for w in np.unique(where[where >= 0]):
                lots.setdefault(int(w), []).append((part, g, order.reshape(-1, 3)[where == w], c[where == w]))
    out = []
    for w, bits in lots.items():
        c = np.concatenate([b[3] for b in bits])
        if len(c) < 12:
            continue
        low, high = c.min(0), c.max(0)
        mid = Point3(*[float(q) for q in (low + high) / 2])
        piece = NodePath("piece%d" % w)
        for part, g, tris, _ in bits:
            ids = tris.ravel()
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
        piece.setShaderInput("frame", (1e4, 1e4, max(.8, plane.length * .05), .8))
        piece.setShaderInput("harm", (0, 0, 0, 0))
        piece.setShaderInput("cuts", (1e4, 1e4, 1e4, 1e4))
        size = sorted(float(q) for q in high - low)
        piece.setPythonTag("spots", (c - np.array([mid.x, mid.y, mid.z]))[np.linspace(0, len(c) - 1, 60).astype(int)])     # places that can catch fire
        out.append((w, mid, piece, max(.15, size[0] * .42), size[2]))
    return out


MOST_FIRES = 18


class Wreck:
    """All the pieces and fires of one crash."""
    def __init__(self, game, wet, wall=False, boom=1.0):
        self._start(game, wet)
        plane, root = game.plane, game.plane.root
        a, b = math.radians(game.h), math.radians(game.p)
        go = Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)) * min(70, game.hit_speed)
        self.where = self.middle = Vec3(game.pos)
        for w, mid, np_, rest, size in split(plane):
            np_.reparentTo(self.root)
            np_.setPos(game.render.getRelativePoint(root, mid))
            np_.setHpr(root.getHpr())
            out = np_.getPos() - game.pos
            out.normalize()
            push = .3 if wall else 1        # a building stops most of the plane
            keep = push * {0: .30, 1: .24, 2: .30, 3: .36}.get(w, .42 if w < 8 else .62)
            if wall and 4 <= w < 8:
                keep = -.12                 # the wings are torn off and drop in front of it
            v = go * keep * random.uniform(.8, 1.15) + out * random.uniform(3, 9) + Vec3(random.gauss(0, 2.5), random.gauss(0, 2.5), random.uniform(4, 11 if w < 8 else 15))
            spin = Vec3(random.gauss(0, 50), random.gauss(0, 60), random.gauss(0, 90)) * (6 / max(6, size))
            self.pieces.append([np_, v, spin, rest, size, 0.0])
        self.size = (1.5 + plane.length * .11) * boom
        if not wet:
            big = sorted(self.pieces, key=lambda q: -q[4])
            for q in big[:4] + [q for q in self.pieces if q[0].getName() in ("piece8", "piece9")]:
                self._fire(q[0], min(self.size * 1.5, 1.2 + q[4] * .30))
            for k in range(13):
                self._ball(Vec3(random.gauss(0, 1), random.gauss(0, 1), abs(random.gauss(.5, .8))) * self.size * .55, self.size * random.uniform(.9, 1.7),
                           random.uniform(1.0, 2.3), k * .045)

    def _start(self, game, wet):
        self.g, self.wet, self.t, self.smoke = game, wet, 0.0, 0.0
        self.root = game.render.attachNewNode("wreck")
        self.pieces, self.fires, self.balls, self.lit, self.spread, self.pools = [], [], [], {}, 0.0, 0
        self.quenched, self.most = 0.0, MOST_FIRES       # how far the fire fighters are; how many fires at once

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

    def _fire(self, piece, size, spot=None):
        """Flames on a piece (at a spot measured on that piece), or on the ground when piece is None."""
        flames, many = [], 3 if spot is None else 2
        lot = piece.getPythonTag("spots") if piece is not None else None
        if lot is not None:                 # every flame gets its own place on the skin, and stays there
            if spot is None:
                spot = lot[random.randrange(len(lot))]
            far = np.linalg.norm(lot - np.array(spot, float), axis=1)
            near = lot[np.argsort(far)[:max(many, int((far < size * .8).sum()))]]
            spots = [Point3(*[float(v) for v in near[k]]) for k in random.sample(range(len(near)), min(many, len(near)))]
        else:
            spots = [Point3(*(spot or (0, 0, 0))) + Vec3(random.gauss(0, .5), random.gauss(0, .5), 0) * size for _ in range(many)]
        for at in spots:
            c = self._card(0)
            seed = random.random() * 9
            c.setShaderInput("look", (0, 0, seed, 0))
            flames.append((c, at, size * random.uniform(.6, 1.1), seed))
        spot = tuple(float(v) for v in spot) if spot is not None else (0, 0, 0)
        self.fires.append((piece, size, flames, Point3(*spot), self.t))
        if piece is not None and piece not in self.lit:
            self.lit[piece] = (Vec3(*spot), self.t)

    def _place(self, piece, spot):
        return self.root.getRelativePoint(piece, spot) if piece is not None else Vec3(spot)

    def _spread(self, dt):
        """The fire jumps along the pieces, to other pieces close by, and over the ground where fuel ran out."""
        self.spread -= dt
        if self.spread > 0 or not self.fires or self.t > 40 or self.quenched > .1 or len(self.fires) >= self.most:
            return
        self.spread = .16 if self.t < 5 else .4
        g, world = self.g, self.g.world
        piece, _, _, spot, _ = random.choice(self.fires)
        at = self._place(piece, spot)
        ground = world.ground(at.x, at.y)
        if self.pools < self.most // 3 and at.z < ground + 4 and ground > .3 and random.random() < .45:
            a, d = random.uniform(0, math.tau), self.size * random.uniform(.3, .8)
            x, y = at.x + math.cos(a) * d, at.y + math.sin(a) * d
            if world.ground(x, y) > .3:
                p = Vec3(x, y, world.ground(x, y) + .3)
                self._fire(None, random.uniform(.8, 1.0 + self.size * .28), p)
                self.pools += 1
                if self.pools % 3 == 1:
                    g.arms.scorch(Vec3(x, y, world.ground(x, y)), self.size * .55)
            return
        best = None
        for q in random.sample(self.pieces, min(4, len(self.pieces))):
            spots = q[0].getPythonTag("spots")
            for k in (random.randrange(len(spots)) for _ in range(5)) if spots is not None else ():
                c = Point3(*[float(v) for v in spots[k]])
                d = (self._place(q[0], c) - at).length()
                if 1.0 < d < self.size * 2.5 and (best is None or d < best[0]):
                    best = (d, q[0], c, q[4])
        if best:
            self._fire(best[1], min(self.size * .7, random.uniform(.6, 1.0) + best[3] * .07), best[2])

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
            np_.setShaderInput("bodyMat", g.render.getMat(np_))
            if np_ in self.lit:                     # paint burns away; rust, soot and bare metal are left
                spot, since = self.lit[np_]
                np_.setShaderInput("burn", Vec4(spot, min(getattr(self, "char", 99), .3 + (self.t - since) * (1.2 + size * .13))))
        if not self.wet:
            self._spread(dt)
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
        grow, dying = min(1, self.t / .7), max(.4, 1 - max(0, self.t - 14) * .03) * (1 - self.quenched)
        self.smoke -= dt
        spot, fires = Vec3(0), 0
        busy = {id(q) for q in random.sample(self.fires, min(3, len(self.fires)))}      # not all of them smoke at once
        for one in self.fires:
            piece, size, flames, spot_, since = one
            p = self._place(piece, spot_)
            young = min(1, (self.t - since) / .8)
            if world.ground(p.x, p.y) < 0 and p.z < 1 or self.quenched > .97:
                for c, *_ in flames:
                    c.hide()
                continue
            fires += 1
            spot += p
            for c, at, s, seed in flames:
                c.setPos(self._place(piece, at) - Vec3(0, 0, .15 * s))
                c.show()
                c.setScale(max(.02, s * grow * young * dying) * (.92 + .12 * math.sin(g.t * 9 + seed)))
            if self.smoke <= 0 and id(one) in busy:
                shade = random.uniform(.03, .12)
                g.puff(Vec3(2.2 + random.gauss(0, .7), random.gauss(0, .7), 7 + size), size * random.uniform(.9, 1.5), (shade, shade, shade, .62), random.uniform(3.2, 5.2), -.8,
                       at=p + Vec3(random.gauss(0, .3) * size, random.gauss(0, .3) * size, size * 1.1))
        if self.smoke <= 0:
            self.smoke = .15 + .5 * self.quenched
        flash = max(0, 1.3 - self.t) * 3
        self.middle = sum((q[0].getPos() for q in self.pieces), Vec3(0)) / max(1, len(self.pieces))
        self.light = Vec4(*(spot / fires + Vec3(0, 0, 4)), (1.0 + flash) * (.35 + .65 * float(g.now["night"])) * (.85 + .15 * math.sin(g.t * 23) * math.sin(g.t * 13))) if fires else Vec4(0, 0, 0, 0)

    def remove(self):
        self.root.removeNode()


class Loose(Wreck):
    """Part of a wing, the nose or the tail that broke off while the rest of the plane goes on."""
    def __init__(self, game, zone):
        self._start(game, False)
        self.where = self.middle = Vec3(game.pos)
        self.size, root = 1, game.plane.root
        a, b = math.radians(game.h), math.radians(game.p)
        go = Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)) * game.speed
        side = game.render.getRelativeVector(root, Vec3({"left": -1, "right": 1}.get(zone, 0), 0, .4))
        for _, mid, np_, rest, size in split(game.plane, zone):
            np_.reparentTo(self.root)
            np_.setPos(game.render.getRelativePoint(root, mid))
            np_.setHpr(root.getHpr())
            spin = Vec3(random.uniform(-40, 40), random.uniform(60, 130) * random.choice((-1, 1)), random.uniform(70, 150) * random.choice((-1, 1))) * (6 / max(6, size))
            self.pieces.append([np_, go * .62 + side * 5 + Vec3(0, 0, 3), spin, rest, size, 0.0])
        if game.speed > 20 and self.pieces and zone in ("left", "right"):
            self._fire(self.pieces[0][0], 1 + self.pieces[0][4] * .12)
