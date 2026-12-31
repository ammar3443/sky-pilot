"""People: passengers and airport crew, built from simple shapes. Sizes in metres."""
import math
import random

from shapes import MATT, Mesh, hexcol

SKIN = ["e0ac84", "8a5a3c", "c98f6b", "5f3d28", "f0c9a6"]
HAIR = ["2a1c14", "6b4526", "171310", "b08a4a", "8d8d8d", "7a2f1c"]
TOPS = ["c0392b", "2e6fb0", "e0a526", "3f8f5a", "7d4aa0", "e8e8e4", "2f3440", "d9718f", "3aa6a0"]
LEGS = ["2b3448", "3b3b3e", "6d5a43", "1d1f24", "4a5568"]


def person(m, x, y, z, rnd, sitting=False, vest=False, legs=True):
    """Feet (or the seat, when sitting) at z, looking along +y. Returns the height of the hips."""
    skin, hair = hexcol(rnd.choice(SKIN), MATT), hexcol(rnd.choice(HAIR), MATT)
    top, low = hexcol("ff7a1a" if vest else rnd.choice(TOPS), MATT), hexcol(rnd.choice(LEGS), MATT)
    hip = z + (.12 if sitting else .84)
    m.hexa([(x - .15, y - .10, hip), (x + .15, y - .10, hip), (x + .15, y + .10, hip), (x - .15, y + .10, hip)],
           [(x - .20, y - .10, hip + .50), (x + .20, y - .10, hip + .50), (x + .20, y + .09, hip + .50), (x - .20, y + .09, hip + .50)], top)
    if vest:
        for h in (.18, .34):
            m.box(x, y, hip + h, .42, .23, .045, hexcol("f4f6c0"))
    m.tube([(0, .055), (.10, .05)], skin, axis="z", at=(x, y, hip + .50), sides=6)
    m.ball(x, y + .01, hip + .70, .115, skin, 7, 10, 1.18)
    m.ball(x, y - .022, hip + .735, .122, hair, 6, 10, 1.05)
    if rnd.random() < .4:
        m.box(x, y - .07, hip + .60, .20, .10, .26, hair)       # long hair
    for s in (-1, 1):       # eyes and arms
        m.box(x + s * .042, y + .115, hip + .72, .022, .012, .022, hexcol("15110e", MATT))
        if sitting:
            m.bar((x + s * .225, y, hip + .45), (x + s * .24, y + .05, hip + .18), .085, .085, top)
            m.bar((x + s * .24, y + .05, hip + .18), (x + s * .20, y + .30, hip + .16), .07, .07, skin)
            m.bar((x + s * .085, y, hip + .05), (x + s * .10, y + .44, hip + .06), .14, .13, low)
            m.bar((x + s * .10, y + .44, hip + .06), (x + s * .10, y + .48, hip - .36), .11, .11, low)
        else:
            m.bar((x + s * .235, y, hip + .46), (x + s * .25, y + .03, hip + .02), .085, .085, top)
            m.ball(x + s * .25, y + .03, hip - .02, .045, skin, 5, 6)
            if legs:
                leg(m, x + s * .085, y, hip, low)
    return low


def leg(m, x, y, hip, col):
    m.bar((x, y, hip + .04), (x, y, hip - .76), .13, .14, col)
    m.box(x, y + .04, hip - .80, .11, .25, .08, hexcol("1a1a1c", MATT))


class Walker:
    """Somebody who walks along a path, round and round. path = [(x, y, z)], heights in metres."""
    def __init__(self, parent, path, seed, vest=False, speed=1.35, bag=False):
        rnd = random.Random(seed)
        self.root = parent.attachNewNode("walker")
        m = Mesh()
        low = person(m, 0, 0, 0, rnd, vest=vest, legs=False)
        if bag:             # suitcase on wheels
            m.box(.34, -.42, .34, .24, .34, .52, hexcol(rnd.choice(TOPS)))
            m.bar((.30, -.38, .6), (.25, -.02, .84), .02, .02, hexcol("222222"))
        m.node(self.root)
        self.legs = []
        for s in (-1, 1):
            q, np_ = Mesh(), self.root.attachNewNode("leg")
            leg(q, 0, 0, 0, low)
            q.node(np_)
            np_.setPos(s * .085, 0, .84)
            self.legs.append(np_)
        self.path, self.speed = path, speed
        self.long = [math.dist(a, b) for a, b in zip(path, path[1:] + path[:1])]
        self.at = rnd.uniform(0, sum(self.long))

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
        self.root.setH(-math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])))
        swing = math.sin(self.at * 4.2) * 30
        self.legs[0].setP(swing)
        self.legs[1].setP(-swing)
