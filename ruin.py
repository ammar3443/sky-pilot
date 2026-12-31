"""Buildings that crack, lose pieces, and come down bit by bit, floor by floor."""
import math
import random

import numpy as np
from panda3d.core import LMatrix4f, LQuaternionf, Point3, Vec3, Vec4

from shapes import MATT, Mesh, from_arrays, hexcol

DUST = (.80, .75, .67)
BIG = {"the terminal"}


class Building:
    """What the world remembers about every building, so that it can break later."""
    def __init__(self, world, name, x, y, w, l, z):
        self.world, self.name, self.x, self.y, self.w, self.l, self.z = world, name, x, y, w, l, z
        self.solids, self.top, self.ruin = [], z, None

    def add(self, thing):
        self.solids.append(thing)
        self.top = max(self.top, thing[3])


def cut(v, n, c, axis, at):
    """Splits triangles along a flat plane. Returns the lower and the upper half as (corners, normals, colours)."""
    d = v[:, :, axis] - at
    low, high = (d <= 1e-4).all(1), (d >= -1e-4).all(1) & ~(d <= 1e-4).all(1)
    halves = [[(v[k], n[k], c[k])] for k in (low, high)]
    i = np.nonzero(~low & ~high)[0]
    if len(i):                      # one corner is on one side and two are on the other: that gives three smaller triangles
        up = d[i] > 0
        one = up.sum(1) == 1
        alone = np.where(one, up.argmax(1), (~up).argmax(1))
        turn = (alone[:, None] + np.arange(3)) % 3
        rows = i[:, None]
        dd, vv, nn, cc = d[rows, turn], v[rows, turn], n[rows, turn], c[rows, turn]
        t = (dd[:, :1] / (dd[:, :1] - dd[:, 1:]))[:, :, None]
        pv, pn = vv[:, :1] + (vv[:, 1:] - vv[:, :1]) * t, nn[:, :1] + (nn[:, 1:] - nn[:, :1]) * t

        def corners(own, cutting):
            return np.stack([own[:, 0], cutting[:, 0], cutting[:, 1]], 1), np.concatenate([
                np.stack([cutting[:, 0], own[:, 1], own[:, 2]], 1), np.stack([cutting[:, 0], own[:, 2], cutting[:, 1]], 1)])
        (v1, v2), (n1, n2), (c1, c2) = corners(vv, pv), corners(nn, pn), corners(cc, cc[:, 1:])
        two = np.concatenate([one, one])
        halves[1] += [(v1[one], n1[one], c1[one]), (v2[~two], n2[~two], c2[~two])]
        halves[0] += [(v1[~one], n1[~one], c1[~one]), (v2[two], n2[two], c2[two])]
    return [tuple(np.concatenate([h[k] for h in half]) for k in range(3)) for half in halves]


class Ruin:
    """A building after its first hit: a grid of blocks that stand, hang on for a moment, or fall."""
    def __init__(self, game, b):
        self.g, self.b, self.t = game, b, 0.0
        self.root = game.render.attachNewNode("ruin")
        self.root.setShaderInput("look", (8, 0, 0, 0))
        self.root.setTwoSided(True)
        self.hurt, self.wounds, self.plan, self.noise = 0.0, [], [], 0.0
        for k in range(3):
            self.root.setShaderInput("wound%d" % k, Vec4(0))
        W, L, H = b.w * 2, b.l * 2, b.top - b.z
        self.windows = False
        tris, self.saved = self._take()
        self.root.setShaderInput("look", (8, 0, 0, 0 if self.windows else 1))
        house = b.name in ("a house", "the church")
        size = 3.4 if house else 11 if H > 26 or b.name in BIG else 7
        self.n = tuple(int(max(lo, min(hi, round(s / q)))) for s, q, lo, hi in ((W, size, 2, 4), (L, size, 2, 24 if b.name in BIG else 5), (H, size * .85, 2, 17)))
        lo = np.array([b.x - b.w, b.y - b.l, b.z])
        self.size = np.array([W, L, H]) / self.n
        self.low = lo
        rnd = random.Random(int(b.x * 7 + b.y))
        nx, ny, nz = self.n
        self.stand = np.ones(self.n, bool)
        self.cells, self.forms = {}, None
        floors = 0 if b.name in ("a hangar", "a fuel tank") else 1
        for k in range(nz):
            if k < nz - 1:
                layer, tris = cut(*tris, 2, lo[2] + self.size[2] * (k + 1))
            else:
                layer = tris
            for i in range(nx):
                if i < nx - 1:
                    row, layer = cut(*layer, 0, lo[0] + self.size[0] * (i + 1))
                else:
                    row = layer
                for j in range(ny):
                    if j < ny - 1:
                        block, row = cut(*row, 1, lo[1] + self.size[1] * (j + 1))
                    else:
                        block = row
                    self.cells[i, j, k] = self._block(block, i, j, k, rnd, floors, house)
        self.still, self.dirty = None, True
        self.falling = []           # [node, middle, place, speed, turning, spin, half height, when it lets go, landed]
        self.pile = 0
        if b.name == "a hangar":         # it had a floor
            m = Mesh()
            m.box(b.x, b.y, b.z + .05, b.w * 2 - 1, b.l * 1.94, .06, hexcol("83878a", MATT))
            m.node(self.root, "floor")
        self.lean = None
        self._solids()

    # ---------- taking the building out of the big city mesh ----------

    def _take(self):
        """Lifts this building's triangles out of the shared meshes, and remembers how to put them back."""
        b, got, saved = self.b, [], []
        pad = 1.6
        for np_ in b.world.blocks:
            low, high = np_.getTightBounds()
            if low.x > b.x + b.w or high.x < b.x - b.w or low.y > b.y + b.l or high.y < b.y - b.l:
                continue
            geom = np_.node().modifyGeom(0)
            data = geom.modifyVertexData().modifyArrayHandle(0)
            raw = bytes(data.getData())
            a = np.frombuffer(raw, np.dtype([("p", "<f4", 3), ("n", "<f4", 3), ("c", "u1", 4)])).copy()
            v = a["p"].reshape(-1, 3, 3)
            mid = v.mean(1)
            inside = (np.abs(v[:, :, 0] - b.x) < b.w + pad).all(1) & (np.abs(v[:, :, 1] - b.y) < b.l + pad).all(1) & (mid[:, 2] < b.top + 60)
            if not inside.any():
                continue
            self.windows |= np_.getShaderInput("look").getVector()[0] == 2
            rows = np.repeat(inside, 3)
            got.append((v[inside].copy(), a["n"].reshape(-1, 3, 3)[inside].copy(), a["c"].reshape(-1, 3, 4)[inside].copy()))
            saved.append((np_, np.nonzero(rows)[0], a["p"][rows].copy()))
            a["p"][rows] = (b.x, b.y, b.z - 40)
            data.copyDataFrom(a.tobytes())
        return tuple(np.concatenate([q[k] for q in got]) for k in range(3)), saved

    def put_back(self):
        for np_, rows, p in self.saved:
            data = np_.node().modifyGeom(0).modifyVertexData().modifyArrayHandle(0)
            a = np.frombuffer(bytes(data.getData()), np.dtype([("p", "<f4", 3), ("n", "<f4", 3), ("c", "u1", 4)])).copy()
            a["p"][rows] = p
            data.copyDataFrom(a.tobytes())
        self.b.world.unsolid(self.new)
        for s in self.b.solids:
            self.b.world.put_solid(s)
        self.b.ruin = None
        self.root.removeNode()

    # ---------- blocks ----------

    def middle(self, i, j, k):
        return self.low + self.size * (np.array((i, j, k)) + .5)

    def _block(self, tris, i, j, k, rnd, floors, house):
        """The piece of wall, with broken floors and pillars behind it."""
        if self.forms is None:          # five kinds of broken inside, used again and again
            self.forms = [self._inside(rnd, floors, house) for _ in range(5)]
        v, n, c = tris
        arrays = [(v.reshape(-1, 3), n.reshape(-1, 3), c.reshape(-1, 4))]
        form = self.forms[rnd.randrange(5)]
        if form:
            arrays.append((form[0] + (self.low + self.size * (i, j, k)).astype(np.float32), form[1], form[2]))
        if not sum(len(q[0]) for q in arrays):
            return None
        return tuple(np.concatenate([q[s] for q in arrays]) for s in range(3))

    def _inside(self, rnd, floors, house):
        m = Mesh()
        lo, hi = np.zeros(3), self.size
        grey, dark = hexcol("8f8a82", MATT), hexcol("6a655e", MATT)
        if floors:
            many = max(1, round(self.size[2] / 3.5))
            for q in range(many):
                z = lo[2] + self.size[2] * q / many + .2
                e = [rnd.uniform(.12, .7) for _ in range(8)]
                x0, x1, y0, y1 = lo[0] + .15, hi[0] - .15, lo[1] + .15, hi[1] - .15
                p = [(x0 + e[0], y0 + e[1]), (x1 - e[2], y0 + e[3]), (x1 - e[4], y1 - e[5]), (x0 + e[6], y1 - e[7])]
                m.hexa([(x, y, z) for x, y in p], [(x, y, z + (.18 if house else .42)) for x, y in p], grey)
            r = .12 if house else .38
            for x, y in ((lo[0] + self.size[0] * .3, lo[1] + self.size[1] * .3), (hi[0] - self.size[0] * .25, hi[1] - self.size[1] * .3)):
                m.bar((x, y, lo[2] + .1), (x + rnd.uniform(-.3, .3), y, hi[2] - rnd.uniform(0, .8)), r, r, dark)
            if not house:
                for _ in range(4):          # bent steel rods sticking out
                    x, y, z = rnd.choice((lo[0], hi[0])), rnd.uniform(lo[1], hi[1]), lo[2] + .4
                    m.bar((x, y, z), (x + rnd.uniform(-1, 1) * .8, y + rnd.uniform(-1, 1), z + rnd.uniform(.3, 1.4)), .07, .07, hexcol("5a3b28", MATT))
        if m.count:
            q = np.array(m.v, np.float32).reshape(-1, 3, 3)
            flat = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            flat /= np.maximum(np.linalg.norm(flat, axis=1), 1e-9)[:, None]
            return q.reshape(-1, 3), np.repeat(flat, 3, 0), np.array(m.c, np.uint8)
        return None

    def _rebuild(self):
        """All blocks that still stand are drawn as one."""
        if self.still:
            self.still.removeNode()
            self.still = None
        lots = [self.cells[q] for q in zip(*np.nonzero(self.stand)) if self.cells[q]]
        if lots:
            self.still = from_arrays(*(np.concatenate([q[s] for q in lots]) for s in range(3)), self.root, "standing")
        self.dirty = False

    def _solids(self):
        """Things to bump into follow what is still standing."""
        w, b = self.b.world, self.b
        w.unsolid(getattr(self, "new", b.solids))
        self.new = []
        for i in range(self.n[0]):
            for j in range(self.n[1]):
                ks = np.nonzero(self.stand[i, j])[0]
                if len(ks):
                    x, y, _ = self.middle(i, j, 0)
                    z0, z1 = self.low[2] + ks[0] * self.size[2], self.low[2] + (ks[-1] + 1) * self.size[2]
                    self.new.append(w.solid(x, y, z0, z1, self.size[0] / 2, self.size[1] / 2, b.name, b))
        if self.pile > 6:
            self.new.append(w.solid(b.x, b.y, b.z, b.z + self.heap() * .6, b.w * .9, b.l * .9, "the rubble", b))

    def heap(self):
        """How high the pile of rubble is in the middle."""
        lost = 1 - self.stand.mean()
        return (1.0 + (self.b.top - self.b.z) * .13) * min(1, lost * 1.2)

    # ---------- being hit ----------

    def hit(self, spot, go, energy):
        """spot: where. go: which way the plane was flying. energy: 1 is a Boeing 737 at flying speed."""
        b, H = self.b, self.b.top - self.b.z
        near = min(math.sqrt(4 * b.w * b.l), 44)
        strong = max(.02, H / 60 * near / 30)
        blow = min(1.4, 1.12 * (energy / strong) ** .4)
        if b.name == "a hangar":          # only the part that was hit comes down; the second big hit takes the rest
            blow = (.5 if energy > .05 else min(blow, .4)) if self.hurt < .42 else blow + .4
        self.hurt += blow
        spot = np.array(spot, float)
        spot = np.clip(spot, self.low + .3, self.low + self.size * self.n - .3)
        r = max(float(self.size.max()) * .62, 3 + 7.5 * energy ** .4)
        self.wounds = (self.wounds + [[spot, r * 1.2, r * (1.7 + 2.6 * min(1, self.hurt))]])[-3:]
        go = np.array(go, float)
        cells = np.array(list(np.ndindex(*self.n)))
        d = np.linalg.norm((self.low + self.size * (cells + .5) - spot) / np.maximum(1, self.size / 11), axis=1)
        first = [tuple(q) for q, e in zip(cells, d) if self.stand[tuple(q)] and (e < r or e == d.min())]
        if blow > .12:
            for q in first[:26]:
                self._let_go(q, random.uniform(0, .12), go * random.uniform(.05, .22) + np.array([random.gauss(0, 3), random.gauss(0, 3), random.uniform(0, 5)]))
        level = int((spot[2] - self.low[2]) / self.size[2])
        big = b.name in BIG
        reach = r * (1.2 + 2.2 * self.hurt) if big else 1e9
        side = Vec3(*go[:2], 0)
        side.normalize()
        self.plan.append((self.t + .9, "loose", spot, reach))
        if self.hurt > .85:                 # it all comes down
            self.plan.append((self.t + 1.7, "fall", spot, reach, level, side))
        elif self.hurt > .42:               # the part above the hole comes down
            tin = b.name == "a hangar"
            self.plan.append((self.t + 1.6, "corner", spot, max(r * 1.7, float(self.size.max()) * (1.9 if tin else 1.3))))
        self.dirty = True
        self._dust(spot, r * .7, 10)
        self.g.play("collapse" if self.hurt > .42 else "crumble", 1 if self.hurt > .42 else .7)

    def _let_go(self, q, wait, speed):
        if not self.stand[q]:
            return
        self.stand[q] = False
        self.dirty = True
        for np_, x, y in self.b.world.attached:         # signs that hang on this part of the wall
            if abs(x - self.middle(*q)[0]) < self.size[0] + 3 and abs(y - self.middle(*q)[1]) < self.size[1] + 3:
                np_.hide()
        if not self.cells[q]:
            return
        np_ = from_arrays(*self.cells[q], self.root, "block")
        mid = self.middle(*q)
        self.falling.append([np_, Vec3(*mid), Vec3(*mid), Vec3(*speed), LQuaternionf(1, 0, 0, 0),
                             Vec3(random.gauss(0, 26), random.gauss(0, 26), random.gauss(0, 16)), float(self.size.min()) * .30, wait, False])

    def _work(self, job):
        what, spot = job[1], job[2]
        nx, ny, nz = self.n
        near = {(i, j): np.hypot(*(self.middle(i, j, 0)[:2] - spot[:2])) for i in range(nx) for j in range(ny)}
        if what == "loose":                 # blocks with nothing under them follow, one after another
            lost = []
            for i, j, k in zip(*np.nonzero(self.stand)):
                if k == 0 or self.stand[i, j, k - 1]:
                    continue
                held = sum(self.stand[i + a, j + c, k] and self.stand[i + a, j + c, k - 1] for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= i + a < nx and 0 <= j + c < ny)
                if held < (1 if self.b.name == "a hangar" and self.hurt < .85 else 2) or self.b.name != "a hangar" and random.random() < .35 * min(1, self.hurt):
                    lost.append((i, j, k))
            for q in lost:
                self._let_go(q, random.uniform(0, .25), (random.gauss(0, 1), random.gauss(0, 1), -1))
            if lost:
                self.plan.append((self.t + .35, "loose", spot, job[3]))
        elif what == "corner":
            level = max(0, int((spot[2] - self.low[2]) / self.size[2]))
            if self.b.name == "a hangar":
                level = min(level, 1)
            for (i, j), d in near.items():
                if d < job[3]:
                    out = self.middle(i, j, 0)[:2] - np.array((self.b.x, self.b.y))
                    out = out / max(1, np.linalg.norm(out))
                    for k in range(level, nz):
                        self._let_go((i, j, k), (k - level) * .07 + random.uniform(0, .3), (*(out * random.uniform(1, 4)), -1))
            self.plan.append((self.t + .6, "loose", spot, 1e9))
        else:
            level, side = min(nz - 1, max(1, job[4])), job[5]
            low = nz <= 3 or self.b.name in BIG
            tilt = not low and self.stand[:, :, level:].any() and (nz - level) * self.size[2] < 70
            if tilt:                        # the top leans over the hole and topples
                hinge = Point3(self.b.x + side.x * self.b.w * .8, self.b.y + side.y * self.b.l * .8, self.low[2] + level * self.size[2])
                axis = Vec3(-side.y, side.x, 0)
                self.lean = [0.0, .10, hinge, axis, []]
            for i, j, k in list(zip(*np.nonzero(self.stand))):
                d = near[i, j]
                if d > job[3]:
                    continue
                if tilt and k >= level:
                    start = len(self.falling)
                    self._let_go((i, j, k), 1e9, (0, 0, 0))
                    self.lean[4] += self.falling[start:]
                else:                       # the rest pancakes from the top down
                    wait = (.9 if tilt else 0) + (level - k if not low else nz - 1 - k) * .11 + (d * .035 if self.b.name in BIG else 0) + random.uniform(0, .16)
                    self._let_go((i, j, k), max(0, wait), (random.gauss(0, 1.4), random.gauss(0, 1.4), -3))
            self.plan.append((self.t + 2.6, "loose", spot, 1e9))

    # ---------- every frame ----------

    def _dust(self, p, size, many=1, up=2.0):
        for _ in range(many):
            v = Vec3(random.gauss(0, 1), random.gauss(0, 1), abs(random.gauss(0, .35))) * size * .8
            k = random.uniform(.85, 1.1)
            self.g.puff(v + Vec3(0, 0, up), size * random.uniform(.6, 1.1), (DUST[0] * k, DUST[1] * k, DUST[2] * k, .80), random.uniform(3.5, 7), -.25,
                        at=Vec3(*p) + Vec3(random.gauss(0, .4), random.gauss(0, .4), random.gauss(0, .3)) * size)

    def busy(self):
        return bool(self.plan or self.lean or self.falling and any(not f[8] for f in self.falling))

    def update(self, dt):
        self.t += dt
        for q, w in enumerate(self.wounds):         # the cracks grow
            if w[1] < w[2]:
                w[1] = min(w[2], w[1] + dt * w[2] * .55)
            self.root.setShaderInput("wound%d" % q, Vec4(*w[0], w[1]))
        for job in [j for j in self.plan if j[0] <= self.t]:
            self.plan.remove(job)
            self._work(job)
        if self.dirty:
            self._rebuild()
            self._solids()
        if self.lean:
            lean = self.lean
            lean[1] += dt * (.10 + math.sin(lean[0]) * 1.1)
            step = lean[1] * dt
            lean[0] += step
            turn = LQuaternionf()
            turn.setFromAxisAngleRad(step, lean[3])
            for f in lean[4]:
                f[2] = Vec3(lean[2]) + turn.xform(f[2] - Vec3(lean[2]))
                f[4] = f[4] * turn
                self._place(f)
            if random.random() < dt * 14:
                self._dust(lean[2], float(self.size.max()) * .8, 1, -2)
            if lean[0] > .42:                       # now it breaks up
                for f in lean[4]:
                    f[3] = lean[3].cross(f[2] - Vec3(lean[2])) * lean[1] + Vec3(random.gauss(0, 1.5), random.gauss(0, 1.5), random.gauss(0, 1))
                    f[7] = random.uniform(0, .25)
                self.lean = None
        world, b, heap, landed = self.b.world, self.b, self.heap(), 0
        for f in list(self.falling):
            np_, mid, p, v, turn, spin, half, wait, down = f
            if down or wait > 1e8:
                continue
            if wait > 0:
                f[7] = wait - dt
                continue
            v.z -= 9.8 * dt
            p += v * dt
            q = LQuaternionf()
            q.setHpr(spin * dt)
            f[4] = turn = turn * q
            i, j = int((p.x - self.low[0]) // self.size[0]), int((p.y - self.low[1]) // self.size[1])
            if 0 <= i < self.n[0] and 0 <= j < self.n[1]:
                k = int((p.z - half - self.low[2]) // self.size[2])
                if 0 <= k < self.n[2] and self.stand[i, j, k]:      # lands on a part that still stands, and slides off
                    out = Vec3(p.x - b.x, p.y - b.y, 0)
                    out.normalize()
                    v += out * 30 * dt
                    v.z = max(v.z, -3)
                    p.z = max(p.z, self.low[2] + (k + 1) * self.size[2] + half * .5)
            far = max(abs(p.x - b.x) / (b.w * 1.45 + 5), abs(p.y - b.y) / (b.l * 1.45 + 5))
            floor = max(0, world.ground(p.x, p.y)) + heap * max(0, 1 - far) + half * .55
            if p.z < floor:
                landed += 1
                p.z = floor
                self.pile += 1
                if v.z < -9 and random.random() < .45 or not b.w > 2:       # smashed to dust
                    self._dust(p, float(self.size.max()) * random.uniform(.5, .9))
                    np_.removeNode()
                    self.falling.remove(f)
                    self.dirty |= self.pile % 24 == 0
                    continue
                if random.random() < .3:
                    self._dust(p, float(self.size.max()) * random.uniform(.5, .9))
                if abs(v.z) > 6 and random.random() < .5:       # one small bounce outwards
                    v.x, v.y, v.z = v.x * .5 + random.gauss(0, 2.5), v.y * .5 + random.gauss(0, 2.5), 2.2
                    f[5] = spin * 1.6
                else:
                    f[8] = True
            self._place(f)
        moving = sum(1 for f in self.falling if not f[8] and f[7] <= 0)
        if moving > 3 and random.random() < dt * 22:        # a cloud of dust rolls out along the streets
            a, r = random.uniform(0, math.tau), max(b.w, min(b.l, 40)) * random.uniform(.6, 1.1)
            size = float(self.size.max()) * random.uniform(.9, 1.6)
            x, y = (b.x, b.y) if b.name not in BIG else (self.falling[-1][2].x, self.falling[-1][2].y)
            out = Vec3(math.cos(a), math.sin(a), 0)
            k = random.uniform(.85, 1.1)
            self.g.puff(out * 15 + Vec3(0, 0, 1.5), size, (DUST[0] * k, DUST[1] * k, DUST[2] * k, .75), random.uniform(5, 9), -.1, at=Vec3(x, y, b.z + size * .5) + out * r)
        if landed > 2 and self.noise <= 0:
            self.noise = .22
            self.g.shake = max(self.g.shake, min(1.0, landed * .08))
        self.noise -= dt
        if not self.busy() and self.pile and not getattr(self, "settled", 0) == self.pile:
            self.settled = self.pile
            self._solids()

    def _place(self, f):
        """The corners stay where they were in the whole building, so windows stay on their wall; only the matrix moves."""
        m = LMatrix4f.translateMat(-f[1])
        r = LMatrix4f()
        f[4].normalize()
        f[4].extractToMatrix(r)
        f[0].setMat(m * r * LMatrix4f.translateMat(f[2]))
