"""What every aircraft has: moving parts, wheels, engines, lights and paint. Nose points along +y, up is +z."""
import math

import numpy
from panda3d.core import CardMaker, ColorBlendAttrib, PNMImage, Texture, TransparencyAttrib

from shapes import GLASSY, MATT, METAL, Mesh, hexcol

WHITE = hexcol("ffffff")
CREAM = hexcol("f1ead8")
DARK = hexcol("26282c")
RUBBER = hexcol("191a1c", MATT)
STEEL = hexcol("b4bac1", METAL)
IRON = hexcol("55585e", METAL)
GLASS = hexcol("1c2f40", GLASSY)
CLOTH = hexcol("6b4a2c", MATT)

PAINTS = [("Red", (.72, .07, .06)), ("Blue", (.07, .24, .62)), ("Yellow", (.95, .68, .05)), ("White", (.93, .94, .95)),
          ("Orange", (.93, .36, .05)), ("Pink", (.93, .30, .55)), ("Grey", (.56, .60, .65)),
          ("Stealth black", (.15, .16, .18)), ("Army green", (.32, .36, .22)), ("Navy blue", (.10, .15, .30)),
          ("Desert tan", (.70, .59, .42))]

NOTHING = (1e4,) * 4
ZONES = ("nose", "left", "right", "tail")
HALF_WING = .55         # a wing breaks off here

_glow = None


def glow_texture():
    global _glow
    if _glow is None:
        n = 64
        img = PNMImage(n, n, 1)
        for i in range(n):
            for j in range(n):
                r = math.hypot(i - 31.5, j - 31.5) / 31.5
                img.setGray(i, j, min(1, max(0, 1 - r) ** 3 + (.9 if r < .1 else 0)))
        _glow = Texture("glow")
        _glow.load(img)
    return _glow


def see_through(np, alpha):
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setAlphaScale(alpha)
    np.setDepthWrite(False)


class Plane:
    name, colour, group = "Plane", "Red", ""
    size = 1.0
    wheel = 1.7                             # from the middle of the plane down to the ground
    top, turn, push, far = 78, 42, 15, 17   # top speed, turning, acceleration, chase camera distance
    span, length, sweep, reach = 5.5, 8, .8, 0
    eye = (0, 0, 1)
    cockpit = "cabin"
    airline = None                          # airliners carry passengers
    sound = "engine"
    folds = True                            # do the wheels fold away?
    spots = {}                              # camera name: (where it sits, what it looks at)
    hide_all = True                         # hide the whole outside when looking from the cockpit
    seams = 1.35
    guns, missile_at, bomb_at, bomb_gap = (), (), (), .5       # where the weapons are; most planes have none

    def __init__(self, parent, tex):
        self.tex = tex
        self.root = parent.attachNewNode("plane")
        self.shell = self.root.attachNewNode("shell")
        self.shell.setScale(self.size)
        self.shell.setShaderInput("look", (1, self.seams, 1 if self.group == "Airliner" else 0, 0))
        self.paint = self.shell.attachNewNode("paint")  # everything that takes the chosen colour
        self.gear = self.shell.attachNewNode("gear")
        self.gear_up = 0.0
        self.flaps, self.props, self.flames, self.glows, self.inside = [], [], [], [], []
        self.pod_list = []
        self.legs, self.swing, self.doors, self.bodies = [], [], [], []
        self.rollers, self.turning = [], 0.0            # wheels that turn: (node, radius)
        self.deep = False           # after a hit by another plane much more breaks off
        self.hurt = dict.fromkeys(ZONES, 0)             # 0 fine, 1 cracked, 2 broken off
        self.m, self.p = Mesh(), Mesh()     # fixed colours, and painted parts
        self.build()
        skin = numpy.array(sum((b.v for b in self.bodies + [self.m, self.p]), []), numpy.float32).reshape(-1, 3, 3)
        for leg in self.legs:
            self._leg(*leg, skin)
        for mesh, where in ((self.m, self.shell), (self.p, self.paint)):
            if mesh.count:
                mesh.node(where, "body")
        self.set_paint(self.first_paint())
        self.high = self.root.getTightBounds()[1].z     # top of the tail
        self.bent = 0.0
        self.show_harm()

    # ---------- colours ----------

    @classmethod
    def paint_names(cls):
        return [p[0] for p in PAINTS]

    def first_paint(self):
        return self.paint_names().index(self.colour)

    def set_paint(self, i):
        self.paint.setColorScale(*PAINTS[i][1], 1)

    # ---------- shapes the aircraft share ----------

    def wing(self, m, s, root, tip, thick, col=WHITE, parts=4):
        """root / tip = (x, front y, depth, z). thick = (at root, at tip)."""
        cut = []
        for k in range(parts + 1):
            t = k / parts
            x, y, d, z = (a + (b - a) * t for a, b in zip(root, tip))
            h = thick[0] + (thick[1] - thick[0]) * t
            cut.append((s * x, y, z + h / 2, d, h * 1.25))
        m.foil(cut, col)

    def fin(self, m, x, front, depth, z0, z1, sweep, tip_depth, col=WHITE, lean=0.0, thick=.12):
        up = math.hypot(lean, z1 - z0)
        m.foil([(x + lean * k / 3, front - sweep * k / 3, z0 + (z1 - z0) * k / 3, depth + (tip_depth - depth) * k / 3,
                 thick * (2 - k / 3)) for k in range(4)], col, ((z1 - z0) / up, 0, -lean / up), .5)

    def flap(self, kind, a, b, depth, col=WHITE, where=None, thick=.1):
        """Moving panel along the back edge of a wing, from point a to point b."""
        if a[0] > b[0]:
            a, b = b, a
        dx, dy, dz = (b[i] - a[i] for i in range(3))
        holder = (where or self.paint).attachNewNode("holder")
        holder.setPos(*((a[i] + b[i]) / 2 for i in range(3)))
        holder.setHpr(math.degrees(math.atan2(dy, dx)), 0, -math.degrees(math.atan2(dz, math.hypot(dx, dy))))
        part = holder.attachNewNode("flap")
        n = math.sqrt(dx * dx + dy * dy + dz * dz) / 2 - .03
        m = Mesh()
        m.hexa([(-n, .06, -thick * .45), (n, .06, -thick * .45), (n, -depth, -.012), (-n, -depth, -.012)],
               [(-n, .06, thick * .55), (n, .06, thick * .55), (n, -depth, .012), (-n, -depth, .012)], col)
        m.node(part)
        self.flaps.append((part, kind))

    def rudder_at(self, x, y, z, depth, high, sweep, col=WHITE, thick=.09):
        np = self.paint.attachNewNode("rudder")
        np.setPos(x, y, z)
        m = Mesh()
        m.hexa([(-.012, -depth, 0), (.012, -depth, 0), (thick, .05, 0), (-thick, .05, 0)],
               [(-.01, -depth * .7 - sweep, high), (.01, -depth * .7 - sweep, high), (thick * .7, .05 - sweep, high),
                (-thick * .7, .05 - sweep, high)], col)
        m.node(np)
        self.flaps.append((np, "rudder"))
        return np

    def wheels(self, x, y, radius, top, pairs=1, wide=.26, single=False, fold=None):
        """Remember a leg with wheels, from height `top` down to the ground; it is made once the body is finished.
        fold: in, out, forward or up."""
        self.legs.append((x, y, radius, top, pairs, 0 if single else wide, single, fold or ("forward" if abs(x) < .3 else "in")))

    def _leg(self, x, y, radius, top, pairs, wide, single, fold, skin):
        long = self.wheel / self.size + top - radius       # from the hinge to the axle
        holder = self.gear.attachNewNode("leg")
        holder.setPos(x, y, top)
        m = Mesh()
        m.bar((0, 0, 0), (0, 0, -long), radius * .34, radius * .34, STEEL)
        m.bar((0, 0, -long * .55), (0, 0, -long), radius * .46, radius * .46, IRON)
        m.bar((0, radius * 1.5, 0), (0, radius * .1, -long * .6), radius * .18, radius * .18, IRON)
        if pairs > 1:
            m.box(0, 0, -long, radius * .3, radius * 2.3 * (pairs - 1), radius * .3, IRON)
        w = radius * .30
        for k in range(pairs):
            yy = (k - (pairs - 1) / 2) * radius * 2.25
            self.roller(holder, 0, yy, -long, radius, w, (0,) if single else (-wide, wide))
        m.node(holder)
        side = 1 if x > 0 else -1
        self.swing.append((holder, fold, side, long, top))
        if not self.folds:
            return
        # the bay in the belly, and the doors over it
        half, ends = radius * (1.15 + 1.13 * (pairs - 1)), wide + w + radius * .2
        if fold == "forward":
            box = (x - ends, x + ends, y - radius * .7, y + long * .8 + radius * 1.15)
            doors = [(box[0], x, 1, True), (box[1], x, -1, True)]
        elif fold == "up":
            box = (x - ends, x + ends, y - half, y + half)
            doors = [(box[0], x, 1, False), (box[1], x, -1, False)]
        else:
            to = -side if fold == "in" else side
            a, b, c = x - to * (ends if single is False else radius * .5), x + to * radius * .75, x + to * (long * .8 + radius * 1.1)
            if fold == "in":
                c = side * max(.03, side * c)
            box = (min(a, c), max(a, c), y - half, y + half)
            doors = [(a, b, to, True), (c, b, -to, False)]
        surface = self._under(skin, box)
        dark = Mesh()
        self._sheet(dark, surface, box[0], box[1], box[2], box[3], hexcol("08090a", MATT), .012)
        if not dark.count:
            return
        bay = dark.node(self.shell, "bay")
        bay.setShaderInput("look", (0, 0, 0, 0))
        for hinge, end, way, stays in doors:
            d = Mesh()
            z = self._sheet(d, surface, min(hinge, end), max(hinge, end), box[2], box[3], WHITE, .03, 6)
            if not d.count:
                continue
            np = self.paint.attachNewNode("door")
            np.setPos(hinge, 0, z)
            d.v = [(p - hinge, q, r - z) for p, q, r in d.v]
            leaf = d.node(np)
            leaf.setTwoSided(True)
            self.doors.append((np, bay, way, stays))

    def roller(self, parent, x, y, z, radius, w, spots=(0,)):
        """Wheels on one axle: they turn when the plane rolls. Spokes, bolts and a grooved tyre let you see it."""
        np, m = parent.attachNewNode("wheel"), Mesh()
        np.setPos(x, y, z)
        for s in spots:
            m.tube([(-w, radius * .55), (-w, radius * .86), (-w * .6, radius), (w * .6, radius), (w, radius * .86), (w, radius * .55)],
                   RUBBER, axis="x", at=(s, 0, 0), smooth=False, sides=24)
            m.tube([(-w * .72, .02), (-w * .70, radius * .56), (w * .70, radius * .56), (w * .72, .02)], IRON, axis="x", at=(s, 0, 0), smooth=False, sides=16)
            m.tube([(-w * 1.02, .01), (-w * .98, radius * .17), (w * .98, radius * .17), (w * 1.02, .01)], STEEL, axis="x", at=(s, 0, 0), smooth=False, sides=10)
            for k in range(5):
                a = k * math.tau / 5
                c, q = math.cos(a), math.sin(a)
                for e in (-1, 1):
                    m.bar((s + e * w * .80, c * radius * .10, q * radius * .10), (s + e * w * .80, c * radius * .56, q * radius * .56), radius * .15, w * .16, STEEL)
            for k in range(12):         # grooves
                a = k * math.tau / 12
                m.box(s, math.cos(a) * radius * .985, math.sin(a) * radius * .985, w * 1.1, radius * .07, radius * .07, hexcol("3a3b3e", MATT))
            m.box(s, 0, radius * .72, w * 2.04, radius * .10, radius * .16, hexcol("8d9094", MATT))      # a mark on the side of the tyre
        m.node(np)
        self.rollers.append((np, radius))

    @staticmethod
    def _under(skin, box):
        """How low the outside of the plane is inside a box: a grid of heights."""
        x0, x1, y0, y1 = box
        near = (skin[:, :, 0].min(1) < x1) & (skin[:, :, 0].max(1) > x0) & (skin[:, :, 1].min(1) < y1) & (skin[:, :, 1].max(1) > y0)
        t = skin[near]
        gx, gy = numpy.linspace(x0, x1, 21), numpy.linspace(y0, y1, 13)
        out = numpy.full((21, 13), numpy.nan)
        if not len(t):
            return gx, gy, out
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        ok = numpy.abs(d) > 1e-9
        a, b, c, d = a[ok], b[ok], c[ok], d[ok]
        for i, x in enumerate(gx):
            for j, y in enumerate(gy):
                u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / d
                v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / d
                hit = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
                if hit.any():
                    out[i, j] = (u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2])[hit].min()
        return gx, gy, out

    @staticmethod
    def _sheet(m, surface, x0, x1, y0, y1, col, off, n=20):
        gx, gy, h = surface

        def low(x, j):
            i = min(19, max(0, int((x - gx[0]) / (gx[-1] - gx[0]) * 20)))
            t = (x - gx[i]) / (gx[i + 1] - gx[i])
            return h[i, j] * (1 - t) + h[i + 1, j] * t - off
        seen = []
        for k in range(n):
            a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
            for j in range(12):
                z = [low(a, j), low(b, j), low(b, j + 1), low(a, j + 1)]
                if any(q != q for q in z):
                    continue
                seen += z
                m.quad((a, gy[j], z[0]), (b, gy[j], z[1]), (b, gy[j + 1], z[2]), (a, gy[j + 1], z[3]), col, ((a + b) / 2, gy[j], max(z) + 5))
        return max(seen) if seen else 0

    def spinner(self, x, y, z, radius, blades, cone=.3, col=None, blade=None, wide=.17):
        """A propeller."""
        np = self.shell.attachNewNode("prop")
        np.setPos(x, y, z)
        m = Mesh()
        m.tube([(-.12, cone), (.05, cone * .95), (cone * .9, cone * .6), (cone * 1.6, .02)], col or STEEL)
        stops = ((cone * .7, .6, 40), (radius * .45, 1.0, 26), (radius * .9, .8, 14), (radius, .45, 12))
        for k in range(blades):
            c, s = math.cos(2 * math.pi * k / blades), math.sin(2 * math.pi * k / blades)

            def edge(w, d, t):
                t = math.radians(t)
                out = []
                for e, f in ((-1, 0), (0, 1), (1, 0), (0, -1)):     # a thin diamond, twisted by t
                    u, v = e * wide * d * math.cos(t) - f * .02 * math.sin(t), e * wide * d * math.sin(t) + f * .02
                    out.append((u * c + w * s, v, -u * s + w * c))
                return out
            for p, q in zip(stops, stops[1:]):
                m.hexa(edge(*p), edge(*q), hexcol("e8b21c") if q[0] == radius else blade or DARK)
        m.node(np)
        disc = Mesh()
        for k in range(40):
            a, c = 2 * math.pi * k / 40, 2 * math.pi * (k + 1) / 40
            disc.tri((0, .05, 0), (math.cos(a) * radius, .05, math.sin(a) * radius),
                     (math.cos(c) * radius, .05, math.sin(c) * radius), (150, 155, 160, 255))
        d = disc.node(np)
        d.setShaderInput("look", (3, 0, 0, 0))
        d.setTwoSided(True)
        see_through(d, .2)
        d.setBin("fixed", 10)
        self.props.append((np, d))
        return np

    def pod(self, x, y, z, r, long, where=None, lip=STEEL):
        """Jet engine: painted cover, shiny front rim, a fan that turns and a hot pipe at the back."""
        self.pod_list.append((x, y, z, r, long))
        q, m = Mesh(), self.m
        q.tube([(-long * .74, r * .74), (-long * .45, r * .95), (-long * .12, r * 1.02), (0, r * .96)], WHITE, at=(x, y, z), sides=24)
        q.node(where or self.paint)
        m.tube([(0, r * .96), (r * .07, r * .90), (r * .04, r * .83)], lip, at=(x, y, z), sides=24, smooth=False)
        n = 32                  # inside of the intake, which faces inward
        for k in range(n):
            a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            p = [(x + math.cos(t) * r * .84, yy, z + math.sin(t) * r * .84) for t, yy in
                 ((a, y + r * .05), (b, y + r * .05), (b, y - r * .5), (a, y - r * .5))]
            am = (a + b) / 2
            m.quad(*p, hexcol("8e959c", METAL), (x + math.cos(am) * r * 3, y - r * .2, z + math.sin(am) * r * 3))
            m.tri((x, y - r * .5, z), p[2], p[3], hexcol("0c0d0f", MATT), (x, y - r * 2, z))
        m.tube([(-long * .74, r * .74), (-long * .73, r * .5)], IRON, at=(x, y, z), sides=20)
        m.tube([(-long * 1.06, .03), (-long * .95, r * .22), (-long * .8, r * .42), (-long * .7, r * .5)], IRON, at=(x, y, z), sides=16)
        np = self.shell.attachNewNode("fan")
        np.setPos(x, y - r * .42, z)
        f = Mesh()
        for k in range(18):
            a, b = math.radians(k * 20), math.radians(k * 20 + 15)
            f.quad((math.cos(a) * r * .2, .05 * r, math.sin(a) * r * .2), (math.cos(b) * r * .2, -.05 * r, math.sin(b) * r * .2),
                   (math.cos(b + .25) * r * .82, -.05 * r, math.sin(b + .25) * r * .82),
                   (math.cos(a + .25) * r * .82, .08 * r, math.sin(a + .25) * r * .82), hexcol("6b737c", METAL), (0, -9, 0))
        f.tube([(0, r * .24), (r * .2, r * .17), (r * .42, .01)], hexcol("33373c", METAL), sides=14)
        f.quad((r * .02, r * .27, r * .08), (r * .10, r * .22, r * .12), (r * .17, r * .1, 0), (r * .12, r * .16, 0), WHITE, (0, 0, 0))
        f.node(np)
        self.props.append((np, None))

    def flame(self, x, y, z, r, long=3.2):
        np = self.shell.attachNewNode("flame")
        np.setPos(x, y, z)
        for size, stretch, col, alpha in ((1, 1, (255, 120, 30, 255), .35), (.72, .72, (255, 170, 70, 255), .5),
                                          (.45, .5, (255, 236, 190, 255), .85)):
            f = Mesh()
            f.tube([(-long * stretch, .02), (-long * stretch * .6, r * size * .62), (-long * stretch * .2, r * size * .95),
                    (0, r * size * .8)], col, sides=14)
            see_through(f.node(np), alpha)
        np.setShaderInput("look", (3, 0, 0, 0))
        self.flames.append(np)

    def light(self, x, y, z, colour, big=1.0, kind="nav"):
        """A lamp with a glow round it. kind: nav (always on), strobe (blinks) or land (front lights)."""
        cm = CardMaker("glow")
        cm.setFrame(-big, big, -big, big)
        np = self.shell.attachNewNode(cm.generate())
        np.setPos(x, y, z)
        np.setShaderOff(5)
        np.setTexture(glow_texture())
        np.setBillboardPointEye(.15 * big)
        np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOne))
        np.setDepthWrite(False)
        np.setBin("fixed", 20)
        np.setColorScale(*colour, 1)
        self.glows.append((np, kind))

    def pilot(self, m, x, y, z, helmet=None):
        """Head and shoulders; z is the height of the middle of the head."""
        skin = hexcol("c98f6b", MATT)
        m.ball(x, y - .04, z - .50, .27, hexcol("3a4630", MATT), 8, 12, 1.0)
        m.tube([(-.30, .09), (-.05, .085)], skin, axis="z", at=(x, y, z), sides=8)
        m.ball(x, y, z, .135, skin, 10, 14, 1.15)
        m.ball(x, y - .025, z + .03, .155, helmet or hexcol("e9ebee"), 10, 14, 1.08)
        m.box(x, y + .115, z + .03, .22, .06, .09, hexcol("10161c", GLASSY))

    def bubble(self, points, wide=1.0, alpha=.5):
        """See-through canopy."""
        g = Mesh()
        g.tube(points, hexcol("7fa8bd", GLASSY), sides=20, wide=wide)
        np = g.node(self.shell, "canopy")
        see_through(np, alpha)
        self.inside.append(np)

    # ---------- damage ----------

    def edges(self):
        """Where broken parts end: nose (y), left and right wing (distance from the middle), top of the tail (z)."""
        r, far, h = getattr(self, "R", self.length * .05), 1e4, self.hurt
        if self.deep:
            return (self.length * .12 if h["nose"] > 1 else far, self.span * .30 if h["left"] > 1 else far,
                    self.span * .30 if h["right"] > 1 else far, -1e3 if h["tail"] > 1 else far)
        return (self.length / 2 - r * 1.15 if h["nose"] > 1 else far, self.span * HALF_WING if h["left"] > 1 else far,
                self.span * HALF_WING if h["right"] > 1 else far, r + (self.high - r) * .5 if h["tail"] > 1 else far)

    def gone(self, x, y, z):
        """Is this place on a part that broke off? Works for numbers and for whole lists of them."""
        a, b, c, d = self.edges()
        return (y > a) | (x < -b) | (x > c) | ((y < -self.length * .2) & (z > d))

    def set_harm(self, zone, level):
        self.hurt[zone] = level
        self.root.setTwoSided(True)             # you can look into the broken end
        self.show_harm()

    def show_harm(self):
        self.root.setShaderInput("harm", tuple((0, .62, 1)[min(2, self.hurt[k])] for k in ZONES))
        self.root.setShaderInput("cuts", self.edges())
        self.root.setShaderInput("frame", (self.length / 2, self.span, getattr(self, "R", self.length * .05), 0))

    def mend(self):
        self.deep = False
        if any(self.hurt.values()):
            self.hurt = dict.fromkeys(ZONES, 0)
            self.root.clearTwoSided()
            self.show_harm()

    # ---------- every frame ----------

    def camera_spot(self, name):
        return self.spots.get(name, (None, None))

    def hit_points(self):
        """Places that must not touch anything, measured from the middle of the plane."""
        n = self.length / 2
        a, b = (HALF_WING if self.hurt[k] > 1 else 1 for k in ("right", "left"))      # a broken wing is shorter
        return [(0, n, 0), (0, -n * .95, .4), (self.span * a, n * .1 - self.sweep * a, .2), (-self.span * b, n * .1 - self.sweep * b, .2),
                (self.span * .5, n * .12 - self.sweep * .5, 0), (-self.span * .5, n * .12 - self.sweep * .5, 0),
                (0, n * .4, 0), (0, -n * .4, 0), (0, -n * .85, self.length * .16)]

    def show_inside(self, inside):
        for part in [self.shell] if self.hide_all else self.inside:
            part.hide() if inside else part.show()

    def animate(self, t, dt, s):
        """s: the game, which knows steer, lift, rpm, power, flaps (0 to 3), gear_down, lights and engine."""
        for np, disc in self.props:
            np.setR(np.getR() + s.rpm * 1500 * dt)
            if disc:
                disc.setAlphaScale(.24 * min(1, s.rpm * 2.2))
        if s.ground:
            self.turning = getattr(s, "roll_speed", s.speed)
        else:                                   # in the air the wheels slowly stop
            self.turning *= max(0, 1 - dt * .5)
        if self.gear_up < .97 or not self.folds:
            for np, r in self.rollers:
                np.setP((np.getP() - math.degrees(self.turning * dt / r)) % 360)
        load = getattr(s, "load", 0 if s.ground else 1)
        goal = (load * .115 + .012 * math.sin(t * 5.3) * (s.speed > 20)) * self.span if self.span > 8 else 0
        self.bent += (goal - self.bent) * min(1, dt * 2.5)
        self.root.setShaderInput("flex", self.bent)
        self.root.setShaderInput("bodyMat", self.root.getTop().getMat(self.root))
        ease = min(1, dt * 7)
        goals = {"left": s.steer * 22 + s.flaps * 2, "right": -s.steer * 22 + s.flaps * 2, "up": -s.lift * 22,
                 "rudder": s.steer * 20, "flap": s.flaps * 13, "spoiler": -48 * s.spoil}
        for np, kind in self.flaps:
            if kind == "rudder":
                np.setH(np.getH() + (goals[kind] - np.getH()) * ease)
            else:
                np.setP(np.getP() + (goals[kind] - np.getP()) * (ease if kind != "flap" else ease * .25))
        burn = max(0, s.power - .55) / .45 if s.engine else 0
        for f in self.flames:
            f.show() if burn > .02 else f.hide()
            f.setSy(max(.05, burn) * (1 + .12 * math.sin(t * 47) + .07 * math.sin(t * 81)))
        for np, kind in self.glows:
            on = s.lights and (kind != "strobe" or t % 1.1 < .09) and (kind != "land" or self.gear_up < .5)
            np.show() if on and not (self.edges() != NOTHING and self.gone(*np.getPos())) else np.hide()
        goal = 0.0 if s.gear_down or not self.folds else 1.0
        if goal != self.gear_up or dt == 0:
            self.gear_up += max(-dt * .24, min(dt * .24, goal - self.gear_up))
        self.move_gear()

    def move_gear(self):
        """Doors open, the legs swing in, the doors shut again."""
        u = self.gear_up
        k = max(0, min(1, (u - .2) / .6))
        k = k * k * (3 - 2 * k)
        for holder, fold, side, long, top in self.swing:
            if fold == "forward":
                holder.setP(90 * k)
            elif fold == "up":
                holder.setZ(top + long * .62 * k)
            else:
                holder.setR(90 * k * side * (1 if fold == "in" else -1))
            holder.setSz(1 - .2 * k if fold != "up" else 1 - .5 * k)
        shut, moving = min(1, max(0, (u - .8) / .2)), min(1, u / .2, (1 - u) / .2)
        for door, bay, way, stays in self.doors:
            a = 1 - shut if stays else max(0, moving)
            door.setR(way * 88 * a)
            if stays:
                bay.show() if a > .01 else bay.hide()
        self.gear.hide() if self.folds and u > .97 else self.gear.show()
