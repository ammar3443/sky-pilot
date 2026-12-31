"""What every aircraft has: moving parts, wheels, engines, lights and paint. Nose points along +y, up is +z."""
import math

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
    sound = "engine"
    folds = True                            # do the wheels fold away?
    spots = {}                              # camera name: (where it sits, what it looks at)
    hide_all = True                         # hide the whole outside when looking from the cockpit
    seams = 1.35

    def __init__(self, parent, tex):
        self.tex = tex
        self.root = parent.attachNewNode("plane")
        self.shell = self.root.attachNewNode("shell")
        self.shell.setScale(self.size)
        self.shell.setShaderInput("look", (1, self.seams, 0, 0))
        self.paint = self.shell.attachNewNode("paint")  # everything that takes the chosen colour
        self.gear = self.shell.attachNewNode("gear")
        self.gear_up = 0.0
        self.flaps, self.props, self.flames, self.glows, self.inside = [], [], [], [], []
        self.m, self.p = Mesh(), Mesh()     # fixed colours, and painted parts
        self.build()
        for mesh, where in ((self.m, self.shell), (self.p, self.paint)):
            if mesh.count:
                mesh.node(where, "body")
        self.set_paint(self.first_paint())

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

    def wheels(self, x, y, radius, top, pairs=1, wide=.26, single=False):
        """A leg with wheels, from height `top` down to the ground."""
        m = Mesh()
        ground = -self.wheel / self.size
        m.bar((x, y, top), (x, y, ground + radius), radius * .34, radius * .34, STEEL)
        m.bar((x, y + radius * 1.6, top), (x, y, ground + radius * 1.6), radius * .2, radius * .2, IRON)
        if pairs > 1:
            m.box(x, y, ground + radius, radius * .3, radius * 2.3 * (pairs - 1), radius * .3, IRON)
        w = radius * .30
        for k in range(pairs):
            yy = y + (k - (pairs - 1) / 2) * radius * 2.25
            for s in ((0,) if single else (-1, 1)):
                at = (x + s * wide, yy, ground + radius)
                m.tube([(-w, radius * .55), (-w, radius * .86), (-w * .6, radius), (w * .6, radius), (w, radius * .86), (w, radius * .55)],
                       RUBBER, axis="x", at=at, smooth=False, sides=22)
                m.tube([(-w * .9, .02), (-w * .85, radius * .56), (w * .85, radius * .56), (w * .9, .02)], STEEL, axis="x",
                       at=at, smooth=False, sides=14)
        m.node(self.gear)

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

    def bubble(self, points, wide=1.0, alpha=.34):
        """See-through canopy."""
        g = Mesh()
        g.tube(points, hexcol("7fa8bd", GLASSY), sides=20, wide=wide)
        np = g.node(self.shell, "canopy")
        see_through(np, alpha)
        self.inside.append(np)

    # ---------- every frame ----------

    def camera_spot(self, name):
        return self.spots.get(name, (None, None))

    def hit_points(self):
        """Places that must not touch anything, measured from the middle of the plane."""
        n = self.length / 2
        return [(0, n, 0), (0, -n * .95, .4), (self.span, n * .1 - self.sweep, .2), (-self.span, n * .1 - self.sweep, .2),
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
        ease = min(1, dt * 7)
        goals = {"left": s.steer * 22 + s.flaps * 2, "right": -s.steer * 22 + s.flaps * 2, "up": -s.lift * 22,
                 "rudder": s.steer * 20, "flap": s.flaps * 13}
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
            np.show() if on else np.hide()
        goal = 0.0 if s.gear_down or not self.folds else 1.0
        self.gear_up += max(-dt * .6, min(dt * .6, goal - self.gear_up))
        self.gear.setZ(self.gear_up * self.wheel / self.size * .66)
        self.gear.hide() if self.gear_up > .97 else self.gear.show()
