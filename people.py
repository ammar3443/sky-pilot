"""People: passengers, crew and everybody in the streets. Sizes in metres. They walk with knees, arms and all."""
import math
import random

import numpy as np

from shapes import MATT, Mesh, hexcol

SKIN = ["e0ac84", "8a5a3c", "c98f6b", "5f3d28", "f0c9a6", "a8734f"]
HAIR = ["2a1c14", "6b4526", "171310", "b08a4a", "8d8d8d", "7a2f1c", "3a2a20"]
TOPS = ["8f3a32", "3d6690", "c79a45", "4f7d5c", "6b5486", "d9d8d2", "33383f", "b56a7c", "4c8f8a", "20252d", "a7b4c0", "5d6f4a"]
LEGS = ["2b3448", "33363b", "6d5f4a", "1d1f24", "4a5568", "39465c", "857a66"]
HIP, KNEE = .92, .48


def loft(m, rings, col, x=0, y=0, z=0, sides=10):
    """A soft shape made of ovals on top of each other: (height, half width, half depth, shift forward)."""
    turn = [(math.cos(k * math.tau / sides), math.sin(k * math.tau / sides)) for k in range(sides + 1)]
    pts = [[(x + c * r[1], y + r[3] + s * r[2], z + r[0]) for c, s in turn] for r in rings]
    for a, b, r, q in zip(pts, pts[1:], rings, rings[1:]):
        mid = (x, y + (r[3] + q[3]) / 2, z + (r[0] + q[0]) / 2)
        for k in range(sides):
            m.quad(a[k], a[k + 1], b[k + 1], b[k], col, mid)
    for ring, r, off in ((pts[0], rings[0], .1), (pts[-1], rings[-1], -.1)):
        for k in range(sides):
            m.tri(ring[k], ring[k + 1], (x, y + r[3], z + r[0]), col, (x, y + r[3], z + r[0] + off))


def limb(m, a, b, r0, r1, col, sides=8):
    """An arm or a leg: round, and thinner at one end."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, (1, 0, 0) if abs(d[0]) < .8 else (0, 1, 0))
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    ends = [(a - d * r0 * .5, r0 * .6), (a, r0), (a + (b - a) * .35, r0 * .97), (b, r1), (b + d * r1 * .5, r1 * .6)]
    rings = [[tuple(c + (u * math.cos(t) + v * math.sin(t)) * r) for t in (k * math.tau / sides for k in range(sides + 1))] for c, r in ends]
    for p, q, e, f in zip(rings, rings[1:], ends, ends[1:]):
        mid = tuple((e[0] + f[0]) / 2)
        for k in range(sides):
            m.quad(p[k], p[k + 1], q[k + 1], q[k], col, mid)


class Look:
    """What somebody wears."""
    def __init__(self, rnd, kind=""):
        pick = lambda lot: hexcol(rnd.choice(lot), MATT)      # noqa: E731
        self.kind, self.skin, self.hair, self.top, self.low = kind, pick(SKIN), pick(HAIR), pick(TOPS), pick(LEGS)
        self.woman = rnd.random() < .5
        self.short = rnd.random() < .45                     # short sleeves
        self.coat = rnd.random() < .3
        self.shoe = hexcol(rnd.choice(("1a1a1c", "4a3324", "e4e4e0", "2b3040")), MATT)
        self.wide = rnd.uniform(.93, 1.10)
        self.cap = rnd.random() < .10
        if kind == "vest":
            self.top, self.short, self.cap = hexcol("f0741c", MATT), False, True
        if kind == "fireman":
            self.top, self.low, self.short, self.coat, self.cap = hexcol("c9a83a", MATT), hexcol("3a3d33", MATT), False, True, True
        if kind == "medic":
            self.top, self.low, self.short, self.coat, self.cap = hexcol("d8382c", MATT), hexcol("24324a", MATT), False, False, False
        if kind == "army":
            self.top, self.low, self.short, self.coat, self.cap = hexcol("59613f", MATT), hexcol("4a5136", MATT), rnd.random() < .4, False, True
        if kind == "pilot":
            self.top, self.low, self.short, self.coat, self.cap, self.woman = hexcol("eef0f2", MATT), hexcol("1c2436", MATT), False, False, True, False
        if kind == "astro":
            self.top = self.low = self.shoe = hexcol("eceef0", MATT)
            self.skin, self.short, self.coat, self.cap, self.woman = hexcol("eceef0", MATT), False, False, False, False
        if kind == "crew":
            self.top, self.low, self.short, self.coat, self.cap, self.woman = hexcol("1f3a6b", MATT), hexcol("1c2436", MATT), False, False, False, True


def torso(m, look, x, y, z):
    """Hips at z. Body and head, without arms and legs."""
    w, t = look.wide, look
    chest = .150 if t.woman else .172
    loft(m, [(-.10, .13 * w, .095, 0), (-.02, .162 * w, .112, 0), (.07, .150 * w, .102, 0)], t.low, x, y, z)
    end = -.16 if t.coat else .03
    loft(m, [(end, .168 * w, .116, 0), (.16, (.122 if t.woman else .143) * w, .092, 0), (.30, chest * w, .112, .008), (.41, chest * w * 1.06, .108, 0), (.48, .13 * w, .082, -.005), (.52, .062, .06, -.005)], t.top, x, y, z)
    if t.kind == "vest":
        for h in (.14, .32):
            loft(m, [(h, .165 * w, .122, .004), (h + .045, .168 * w, .124, .004)], hexcol("eef2b0"), x, y, z)
    if t.kind in ("pilot", "crew"):                          # tie or scarf, and stripes on the shoulders
        m.box(x, y + .112, z + .36, .045, .02, .24, hexcol("12161f" if t.kind == "pilot" else "c8352b", MATT))
        for s in (-1, 1):
            m.box(x + s * .125 * w, y, z + .475, .07, .10, .025, hexcol("c9a227"))
    head(m, t, x, y, z + .68)


def head(m, t, x, y, z):
    skin = t.skin
    lip = tuple(int(c * k) for c, k in zip(skin[:3], (.80, .58, .55))) + (MATT,)
    limb(m, (x, y - .012, z - .19), (x, y, z - .07), .052, .050, skin)
    loft(m, [(-.118, .030, .034, .030), (-.100, .048, .056, .020), (-.060, .066, .080, .008), (-.010, .074, .093, 0), (.035, .077, .098, -.004), (.080, .070, .090, -.008), (.112, .048, .064, -.010), (.126, .014, .02, -.012)], skin, x, y, z, 14)
    m.hexa([(x - .017, y + .085, z - .030), (x + .017, y + .085, z - .030), (x + .010, y + .118, z - .026), (x - .010, y + .118, z - .026)],
           [(x - .008, y + .088, z + .022), (x + .008, y + .088, z + .022), (x + .005, y + .097, z + .020), (x - .005, y + .097, z + .020)], skin)
    m.box(x, y + .083, z - .060, .040, .012, .011, lip)
    dark = tuple(int(c * .7) for c in t.hair[:3]) + (MATT,)
    for s in (-1, 1):
        m.ball(x + s * .030, y + .080, z + .016, .0125, hexcol("f2f0ea"), 5, 7)
        m.ball(x + s * .030, y + .0885, z + .016, .0065, hexcol("231a14"), 4, 6)
        m.box(x + s * .030, y + .092, z + .037, .030, .010, .006, dark)
        m.ball(x + s * .078, y - .004, z + .002, .017, skin, 5, 6, 1.5)
    if t.cap:
        col = hexcol({"pilot": "1a2233", "vest": "f0c21c", "army": "4a5136"}.get(t.kind, "3b4a63"), MATT)
        loft(m, [(.048, .084, .106, -.006), (.10, .086, .108, -.008), (.142, .06, .08, -.012), (.150, .02, .03, -.012)], col, x, y, z, 14)
        m.box(x, y + .118, z + .055, .125, .075, .010, col)
        if t.kind == "pilot":
            loft(m, [(.050, .087, .109, -.006), (.068, .087, .109, -.006)], hexcol("c9a227"), x, y, z, 14)
        loft(m, [(-.05, .070, .066, -.040), (.05, .081, .080, -.026)], t.hair, x, y, z, 12)
        return
    loft(m, [(.040, .0815, .080, -.026), (.075, .080, .100, -.012), (.115, .060, .080, -.014), (.140, .022, .034, -.016)], t.hair, x, y, z, 14)
    loft(m, [(-.055, .068, .062, -.042), (.045, .0815, .080, -.026)], t.hair, x, y, z, 14)
    if t.woman:             # long hair
        loft(m, [(-.25, .055, .030, -.078), (-.14, .082, .045, -.062), (0, .085, .066, -.044), (.07, .080, .080, -.026)], t.hair, x, y, z, 12)


def arm(m, t, s, a, elbow, wrist):
    """From the shoulder a over the elbow to the wrist."""
    limb(m, a, elbow, .050, .040, t.top)
    limb(m, elbow, wrist, .037, .028, t.skin if t.short else t.top)
    d = np.array(wrist, float) - np.array(elbow, float)
    d /= np.linalg.norm(d)
    limb(m, tuple(np.array(wrist) + d * .015), tuple(np.array(wrist) + d * .105), .031, .022, t.skin, 6)


def shoe(m, t, x, y, z):
    loft(m, [(0, .043, .125, .055), (.035, .044, .125, .055), (.065, .038, .080, .020), (.10, .036, .042, -.012)], t.shoe, x, y, z, 10)


def person(m, x, y, z, rnd, sitting=False, vest=False, kind=""):
    """Feet (or the seat, when sitting) at z, looking along +y."""
    t = Look(rnd, "vest" if vest else kind)
    if sitting:
        hip = z + .13
        torso(m, t, x, y, hip)
        for s in (-1, 1):
            arm(m, t, s, (x + s * .195 * t.wide, y, hip + .43), (x + s * .215, y + .03, hip + .17), (x + s * .13, y + .25, hip + .10))
            limb(m, (x + s * .085, y + .02, hip), (x + s * .10, y + .44, hip + .02), .080, .062, t.low)
            limb(m, (x + s * .10, y + .44, hip), (x + s * .10, y + .46, hip - .38), .056, .042, t.low)
            shoe(m, t, x + s * .10, y + .45, hip - .50)
        return
    hip = z + HIP
    torso(m, t, x, y, hip)
    for s in (-1, 1):
        arm(m, t, s, (x + s * .195 * t.wide, y, hip + .43), (x + s * .235, y - .01, hip + .16), (x + s * .235, y + .06, hip - .07))
        limb(m, (x + s * .085, y, hip - .02), (x + s * .088, y + .01, z + KNEE), .080, .058, t.low)
        limb(m, (x + s * .088, y + .01, z + KNEE), (x + s * .088, y, z + .10), .055, .042, t.low)
        shoe(m, t, x + s * .088, y, z)


class Body:
    """Somebody with moving arms and legs. People who look the same share their shapes, so a crowd costs little memory."""
    made = {}

    def __init__(self, parent, seed, kind="", bag=False):
        self.root = parent.attachNewNode("person")
        key = (kind or seed % 14, bag)
        if key not in Body.made:
            Body.made[key] = self._make(random.Random(str(key)), kind, bag)
        body, limbs = Body.made[key]
        self.body = body.copyTo(self.root)
        self.arms, self.legs, self.shins = [], [], []
        for s, (one, thigh, shin) in zip((-1, 1), limbs):
            a = one.copyTo(self.body)
            a.setPos(s * .195, 0, .43)
            b = thigh.copyTo(self.root)
            b.setPos(s * .087, 0, HIP)
            c = shin.copyTo(b)
            c.setPos(0, 0, KNEE - HIP)
            self.arms.append(a)
            self.legs.append(b)
            self.shins.append(c)
        self.step(0, 0)

    @staticmethod
    def _make(rnd, kind, bag):
        from panda3d.core import NodePath
        t = Look(rnd, kind)
        hold = NodePath("shapes")
        m = Mesh()
        torso(m, t, 0, 0, 0)
        if bag:             # a suitcase on wheels
            col = hexcol(rnd.choice(("33475e", "7a2f2f", "2c2f33", "4c6b58")))
            m.box(.36, -.46, -.56, .22, .36, .54, col)
            m.bar((.36, -.36, -.30), (.27, -.06, -.06), .018, .018, hexcol("222222"))
        body, limbs = m.node(hold), []
        for s in (-1, 1):
            a, b, c = Mesh(), Mesh(), Mesh()
            arm(a, t, s, (0, 0, 0), (s * .035, -.01, -.27), (s * .035, .07, -.50))
            limb(b, (0, 0, 0), (0, 0, KNEE - HIP), .080, .058, t.low)
            limb(c, (0, 0, 0), (0, -.005, .10 - KNEE), .055, .042, t.low)
            shoe(c, t, 0, 0, -KNEE)
            limbs.append(tuple(q.node(hold) for q in (a, b, c)))
        return body, limbs

    def step(self, phase, much=1.0):
        """phase: where in the step. much: 0 standing, 1 walking, 1.7 running."""
        for k, s in enumerate((1, -1)):
            q = math.sin(phase) * s
            self.legs[k].setP(24 * much * q)
            self.shins[k].setP(-much * (8 + 44 * max(0, math.cos(phase) * s)) if much else 0)
            self.arms[k].setP(-21 * much * q)
        self.body.setPos(0, 0, HIP - .012 * much + .022 * much * abs(math.cos(phase)))
        self.body.setP(-3.5 * max(0, much - .8))


class Walker(Body):
    """Somebody who walks along a path, round and round. path = [(x, y, z)], heights in metres."""
    def __init__(self, parent, path, seed, vest=False, speed=1.35, bag=False):
        super().__init__(parent, seed, "vest" if vest else "", bag)
        rnd = random.Random(seed)
        self.speed = speed
        self.root.setScale(rnd.uniform(.94, 1.06))
        self.set_path(path)
        self.at = rnd.uniform(0, sum(self.long))

    def set_path(self, path):
        self.path = path
        self.long = [math.dist(a, b) for a, b in zip(path, path[1:] + path[:1])]
        self.at = 0.0

    def update(self, t, dt):
        if self.speed:
            self.at = (self.at + self.speed * dt) % sum(self.long)
        d = self.at
        for k, n in enumerate(self.long):
            if d <= n or k == len(self.long) - 1:
                break
            d -= n
        a, b = self.path[k], self.path[(k + 1) % len(self.path)]
        u = min(1, d / max(n, .01))
        self.root.setPos(*(p + (q - p) * u for p, q in zip(a, b)))
        want = -math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))
        h = self.root.getH()
        self.root.setH(h + ((want - h + 180) % 360 - 180) * min(1, dt * 6) if dt < .2 else want)
        self.step(self.at * 4.3, 1.0 if self.speed > .3 else .5)
