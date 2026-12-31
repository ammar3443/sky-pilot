"""The hangar: real airliners in airline colours, warplanes and small planes."""
import math

from panda3d.core import TransparencyAttrib

from plane import CLOTH, CREAM, DARK, GLASS, IRON, PAINTS, RUBBER, STEEL, WHITE, Plane
from shapes import GLASSY, MATT, METAL, Hull, Mesh, hexcol

RED = hexcol("c5281c")
WINGGREY = hexcol("c3c9cf")
RADOME = hexcol("2a2c30", MATT)

# picture name, label, body colour, belly colour, belly height, engine colour
AIRLINES = [("qantas", "Qantas", (1, 1, 1), (.93, .94, .95), -1.2, (.80, .06, .10)),
            ("canada", "Air Canada", (1, 1, 1), (.07, .07, .08), -.62, (.95, .95, .96)),
            ("emirates", "Emirates", (1, 1, 1), (.94, .94, .93), -1.2, (.97, .97, .97)),
            ("american", "American Airlines", (.80, .82, .85), (.70, .72, .76), -.8, (.80, .82, .85)),
            ("united", "United", (1, 1, 1), (.72, .75, .80), -.75, (.05, .18, .50)),
            ("delta", "Delta", (1, 1, 1), (.02, .12, .32), -.85, (.02, .12, .32)),
            ("southwest", "Southwest", (.19, .30, .70), (.83, .10, .18), -.80, (.19, .30, .70)),
            ("british", "British Airways", (1, 1, 1), (.09, .17, .41), -.55, (.09, .17, .41)),
            ("lufthansa", "Lufthansa", (1, 1, 1), (.93, .94, .95), -1.2, (.95, .95, .96)),
            ("singapore", "Singapore Airlines", (1, 1, 1), (.93, .94, .95), -1.2, (.96, .96, .97)),
            ("klm", "KLM", (.20, .66, .88), (.92, .94, .96), -.18, (.20, .66, .88)),
            ("qatar", "Qatar Airways", (.93, .93, .94), (.80, .80, .82), -.7, (.80, .80, .82)),
            ("skypilot", "Sky Pilot Air", (1, 1, 1), (.10, .33, .72), -.55, (.12, .36, .78))]


# ------------------------------------------------------------------ airliners

class Airliner(Plane):
    group = "Airliner"
    airline = "american"
    R, L, tall = 1.55, 28, 1.0          # body radius and length
    W, chord, back = 12.6, 5.0, 6.0     # half wingspan, wing depth at the body, how far the tips sweep back
    pods = [(4.3, .92)]                 # engines: distance from the middle, radius
    tips = "winglet"
    hump = decks = aft = False
    high = tee = twin = plain = bulge = dish = False    # high wing, T-shaped tail, two tails, army paint, giant cargo hold on top, radar dish
    blades, third = 0, None             # propellers instead of jets; a third engine: "fin" or "duct"
    tail_size = 1.0
    cockpit = "deck"
    sound = "jet"
    seams = 1.7

    @classmethod
    def paint_names(cls):
        return Plane.paint_names.__func__(cls) if cls.plain else [a[1] for a in AIRLINES]

    def first_paint(self):
        if self.plain:
            return Plane.first_paint(self)
        return [a[0] for a in AIRLINES].index(self.airline)

    def set_paint(self, i):
        if self.plain:
            c = PAINTS[i][1]
            for np in (self.body, self.engines, self.paint, self.tail, *self.rudders):
                np.setColorScale(*c, 1)
            self.body.setShaderInput("belly", (1, 1, 1))
            light = [min(1, q / .74) for q in c]
            for np in [self.wing_node, *self.shell.findAllMatches("holder")]:
                np.setColorScale(*light, 1)
            return
        key, _, body, belly, low, engine = AIRLINES[i]
        self.body.setColorScale(*body, 1)
        self.body.setShaderInput("belly", belly)
        self.body.setShaderInput("box", (low * self.R, self.L * .5 - self.R * 3, .32, 0))
        self.engines.setColorScale(*engine, 1)
        self.paint.setColorScale(*(a * b for a, b in zip(body, belly)), 1)
        for np in (self.tail, *self.rudders):
            np.setShaderInput("decalTex", self.tex("tail_%s.png" % key))
        self.title.setShaderInput("decalTex", self.tex("title_%s.png" % key, repeat=False))
        ratio = self.tex.ratios[key]
        high = self.R * .54
        wide = min(high * ratio, self.L * .40)
        high = wide / ratio
        y1 = self.L * .5 - self.R * (10.6 if self.hump else 4.3)
        for old in self.title.getChildren():
            old.removeNode()
        m, z = Mesh(), self.name_height
        a0, a1 = self.hull.angle(y1, z), self.hull.angle(y1, z + high)
        for s in (0, 1):
            m.patch(self.hull, y1 - wide, y1, 180 - a0 if s else a0, 180 - a1 if s else a1, WHITE, .02, 6, 5)
        m.node(self.title)
        self.title.setShaderInput("box", (y1 - wide, z, y1, z + high))

    def build(self):
        R, L, m = self.R, self.L, self.m
        n = L / 2
        h = self.hull = Hull([(-n, .09 * R, .66 * R), (-n + 1.3 * R, .36 * R, .54 * R), (-n + 3.4 * R, .73 * R, .27 * R),
                              (-n + 6 * R, R, 0), (n - 2.9 * R, R, 0), (n - 1.75 * R, .90 * R, -.08 * R),
                              (n - .8 * R, .62 * R, -.22 * R), (n - .22 * R, .32 * R, -.33 * R), (n, .03 * R, -.37 * R)],
                             1.0, self.tall)
        b = Mesh()
        b.hull(h, WHITE, 44)
        if self.hump:
            top = self.hump_hull = Hull([(n - 11.5 * R, .3 * R, .52 * R), (n - 8.8 * R, .70 * R, .55 * R), (n - 3.2 * R, .72 * R, .56 * R),
                                         (n - 2.0 * R, .56 * R, .42 * R), (n - 1.1 * R, .26 * R, .16 * R)])
            b.hull(top, WHITE, 32)
        if self.bulge:
            b.hull(Hull([(-n + 1.0 * R, .4 * R, .9 * R), (-n + 4 * R, 1.25 * R, .95 * R), (-n + 6.5 * R, 1.62 * R, 1.0 * R), (n - 5.5 * R, 1.62 * R, 1.0 * R),
                         (n - 3.6 * R, 1.25 * R, .9 * R), (n - 2.2 * R, .5 * R, .55 * R)]), WHITE, 40)
        self.bodies.append(b)
        self.body = b.node(self.shell, "airliner")
        self.body.setShaderInput("look", (6, self.seams, 0, 0))
        # cockpit windows
        front = self.hump_hull if self.hump else h
        # windscreen: two big panes in front and two on each side, with a dark frame, corners as (distance back, angle)
        panes = [[(1.02, 87.5), (1.14, 52), (1.60, 58), (1.52, 87.5)],
                 [(1.17, 48), (1.60, 31), (1.92, 45), (1.66, 54)],
                 [(1.66, 30), (2.02, 29), (2.10, 41), (1.97, 43.5)]]
        for s in (0, 1):
            for pane in panes:
                spot = [(n - ((b - 1.02) * .82 + 1.50 if self.hump else b) * R, 180 - a if s else a) for b, a in pane]
                m.pane(front, spot, hexcol("33373c"), .010, 5, .13)
                m.pane(front, spot, GLASS, .020)
        # cabin windows and doors
        row = [(.16 * R, -n + 6.2 * R, n - 3.2 * R)]
        self.name_height = .36 * R
        if self.decks:
            row = [(-.22 * R, -n + 6.2 * R, n - 3.2 * R), (.52 * R, -n + 6.8 * R, n - 3.0 * R)]
            self.name_height = .74 * R
        for z, a, c in () if self.plain or self.bulge else row:
            for k in range(int((c - a) / .46)):
                y = a + k * .46
                q = h.angle(y, z)
                for t in (q, 180 - q):
                    self.window(h, y + .1, t)
        if self.hump:
            for k in range(int(5.2 * R / .5)):
                y = n - 8.4 * R + k * .5
                q = self.hump_hull.angle(y, .92 * R)
                for t in (q, 180 - q):
                    self.window(self.hump_hull, y + .1, t)
            self.name_height = .44 * R
        for y in (-n + 6.6 * R, n - 3.05 * R):
            for s in (0, 1):
                lo, hi = h.angle(y, -.42 * R), h.angle(y, .42 * R)
                for a, c, y0, y1 in ((lo, lo + 1.5, y, y + .8), (hi, hi + 1.5, y, y + .8), (lo, hi, y, y + .05), (lo, hi, y + .75, y + .8)):
                    m.patch(h, y0, y1, 180 - a if s else a, 180 - c if s else c, hexcol("8b9299", METAL), .014, 1, 6)
        self.title = self.shell.attachNewNode("title")
        self.title.setShaderInput("look", (4, 0, 0, 0))
        self.title.setTransparency(TransparencyAttrib.MAlpha)
        self.title.setDepthOffset(1)

        # wings
        W, C, S = self.W, self.chord, self.back
        z0, rise = (.74 * R, -W * .035) if self.high else (-.62 * R, W * .105)
        wy = C * .62 + L * .02
        wings = Mesh()

        def lead(x):
            return wy - S * (x / W)

        def deep(x):
            t = x / W
            return C * (1 - t) ** 1.25 * .86 + C * .24 + (C * .30 * max(0, .38 - t) / .38)

        def lift(x):
            return z0 + rise * (x / W) ** 1.35
        for s in (-1, 1):
            cut = [(s * x, lead(x), lift(x), deep(x), (.125 - .045 * x / W) * deep(x) * .95) for x in (W * k / 9 for k in range(10))]
            wings.foil(cut, WINGGREY)
            for x0, x1, kind in ((.14, .34, "flap"), (.36, .66, "flap"), (.69, .93, "left" if s < 0 else "right")):
                a, c = x0 * W, x1 * W
                self.flap(kind, (s * a, lead(a) - deep(a) * .985, lift(a)), (s * c, lead(c) - deep(c) * .985, lift(c)),
                          C * .15 if kind == "flap" else C * .11, WINGGREY, self.shell, .12)
            for x0, x1 in ((.18, .33), (.36, .50), (.52, .66)):         # spoilers: panels on top that stand up to slow the plane
                a, c = x0 * W, x1 * W
                self.flap("spoiler", (s * a, lead(a) - deep(a) * .60, lift(a) + deep(a) * .050), (s * c, lead(c) - deep(c) * .60, lift(c) + deep(c) * .044),
                          C * .15, WINGGREY, self.shell, .05)
            for x in (.22, .40, .56, .70):      # covers for the flap motors
                a = x * W
                m.tube([(-C * .20, .03), (0, .15), (C * .22, .14), (C * .36, .02)], WINGGREY, at=(s * a, lead(a) - deep(a), lift(a) - .14), sides=8)
            tx, ty, tz, td = W, lead(W), lift(W), deep(W)
            if self.tips == "winglet":
                self.wing_tip = self.fin(wings, s * tx, ty - td * .1, td * .8, tz, tz + W * .15, td * .9, td * .34, WINGGREY, s * W * .035, .06)
            elif self.tips == "fence":
                self.fin(wings, s * tx, ty - td * .2, td * .8, tz, tz + W * .06, td * .6, td * .2, WINGGREY, 0, .05)
                self.fin(wings, s * tx, ty - td * .2, td * .8, tz, tz - W * .05, td * .6, td * .2, WINGGREY, 0, .05)
            self.light(s * tx, ty, tz + .05, (.15, 1, .3) if s > 0 else (1, .1, .08), .7)
            self.light(s * tx, ty - td, tz + .05, (1, 1, 1), 2.2, "strobe")
            self.light(s * R * 1.05, wy - .1, -.7 * R if self.high else z0 + .1, (1, .96, .85), 1.5, "land")
        wings.tube([(-C * .55, .1), (-C * .25, .62 * R), (C * .5, .66 * R), (C * .95, .1)], WHITE, at=(0, wy - C * .62, (.56 if self.high else -.52) * R), sides=20, wide=1.25)
        if self.high:                   # the wheels fold into bulges on the sides
            for s in (-1, 1):
                wings.tube([(-C * .85, .05), (-C * .5, .42 * R), (C * .5, .42 * R), (C * .9, .05)], WHITE, at=(s * .92 * R, wy - C * .78, -.72 * R), sides=16)
        self.bodies.append(wings)
        self.wing_node = wings.node(self.shell, "wings")

        # engines
        self.engines = self.shell.attachNewNode("engines")
        for x, r in self.pods:
            for s in (-1, 1):
                if self.aft:            # engines on the sides of the tail
                    x, y, z = R + r * 1.05, -n + 7.6 * R, .38 * R
                    self.pod(s * x, y, z, r, r * 4.2, self.engines)
                    m.box(s * R * .98, y - r * 1.9, z, r * 1.5, r * 2.4, r * .3, WHITE)
                    continue
                if self.blades:
                    q = Mesh()
                    y, z = lead(x) + r * 3.4, lift(x) - r * .45
                    q.tube([(-r * 7.5, .05), (-r * 4, r * .8), (-r, r), (-r * .1, r * .72)], WHITE, at=(s * x, y, z), sides=20)
                    q.node(self.engines)
                    m.tube([(-r * .5, r * .32), (r * .02, r * .30), (r * .03, .02)], hexcol("0b0c0e", MATT), at=(s * x, y, z - r * .62), sides=12, smooth=False)
                    self.spinner(s * x, y, z, r * 3.3, self.blades, r * .55, IRON, hexcol("2a2c2e"), r * .30)
                    continue
                y, z = lead(x) + r * 1.9, lift(x) - r * 1.32
                self.pod(s * x, y, z, r, r * 3.6, self.engines)
                m.hexa([(s * x - .08, lead(x) - deep(x) * .55, lift(x) - .1), (s * x + .08, lead(x) - deep(x) * .55, lift(x) - .1),
                        (s * x + .10, y - r * .7, z + r * .85), (s * x - .10, y - r * .7, z + r * .85)],
                       [(s * x - .08, lead(x) - deep(x) * .5, lift(x) + .02), (s * x + .08, lead(x) - deep(x) * .5, lift(x) + .02),
                        (s * x + .08, lead(x) - .1, lift(x) + .05), (s * x - .08, lead(x) - .1, lift(x) + .05)], WINGGREY)

        # tail
        k = L / 28
        zt = .55 * R
        high, z1 = 5.0 * k * (1 + .06 * (self.tall > 1)) * self.tail_size, .68 * R
        if self.third:                  # one more engine in the tail
            r = self.pods[0][1] if not self.aft else self.pods[0][1] * .9
            if self.third == "fin":
                z = R + r * 1.5
                self.pod(0, -n + 7.6 * k, z, r, r * 5.2, self.engines)
                m.box(0, -n + 5.6 * k, R + r * .1, r * .5, r * 3.4, r * 1.6, WHITE)
            else:                       # air goes in above the body and out at the very back
                m.tube([(0, r * .95), (r * .1, r * .88), (r * .05, r * .8)], STEEL, at=(0, -n + 8.6 * k, R + r * .55), sides=24, smooth=False)
                m.tube([(-r * .5, .02), (-r * .49, r * .84)], hexcol("0c0d0f", MATT), at=(0, -n + 8.7 * k, R + r * .55), sides=24, smooth=False)
                q = Mesh()
                q.tube([(-5.2 * k, r * .3, -r * .5), (-3 * k, r * .85), (0, r * .96)], WHITE, at=(0, -n + 8.6 * k, R + r * .55), sides=24)
                q.node(self.engines)
                m.tube([(-.9 * k, r * .62), (1.2 * k, r * .75)], IRON, at=(0, -n, .62 * R), sides=20)
                m.tube([(-.85 * k, .02), (-.84 * k, r * .58)], hexcol("0a0808", MATT), at=(0, -n, .62 * R), sides=20, smooth=False)
        for s in (-1, 1):
            if self.aft or self.tee:    # T-shaped tail
                zt = z1 + high * .97
                self.wing(m, s, (0, -n + 2.5 * k, 2.2 * k, zt), (4.2 * k, -n + .9 * k, 1.1 * k, zt - .1 * k), (.22 * k, .10 * k), WINGGREY)
                self.flap("up", (s * .3 * k, -n + .32 * k, zt + .02), (s * 3.9 * k, -n - .18 * k, zt - .08 * k), .5 * k, WINGGREY, self.shell, .08)
                continue
            self.wing(m, s, (.25 * R, -n + 4.3 * k, 3.0 * k, zt), (4.9 * k, -n + 1.5 * k, 1.15 * k, zt + .45 * k), (.30 * k, .10 * k), WINGGREY)
            self.flap("up", (s * .45 * R, -n + 1.42 * k, zt + .14), (s * 4.6 * k, -n + .42 * k, zt + .5 * k), .62 * k, WINGGREY, self.shell)
        f = Mesh()
        sides = (-4.9 * k, 4.9 * k) if self.twin else (0,)
        if self.twin:
            z1 = zt + .1 * k
        for x in sides:
            self.fin(f, x, -n + (2.9 * k if self.twin else 6.0 * k), (3.0 if self.twin else 4.6) * k, z1 - (1.3 * k if self.twin else 0), z1 + high, (1.6 if self.twin else 3.7) * k, 1.75 * k, WHITE, 0, .17 * k)
        if not self.twin:
            f.foil([(0, -n + 8.6 * k, .80 * R, 4.5 * k, .10), (0, -n + 5.6 * k, z1 + .75 * k, 1.5 * k, .10)], WHITE, (1, 0, 0), .5)
        self.tail = f.node(self.shell, "tail")
        box = (-n - .2 * k, z1, -n + 6.6 * k, z1 + high)
        ry, rz = -n + 1.36 * k, z1 + .35 * k
        if self.twin:
            ry = -n + .05 * k
        self.rudders = [self.rudder_at(x, ry, rz, 1.15 * k, high * .86, .70 * k, WHITE, .10 * k) for x in sides]
        if self.dish:
            for s in (-1, 1):
                m.bar((s * .8, -L * .16, R * .8), (s * .35, -L * .16, R * 2.5), .35, 1.6, WHITE)
            m.tube([(-.55, .3), (-.3, 4.1), (.3, 4.1), (.55, .3)], hexcol("2b2e33"), axis="z", at=(0, -L * .16, R * 2.75), sides=40)
            m.box(0, -L * .16, R * 2.75, 8.3, 1.1, .62, WHITE)
        self.tail.setShaderInput("look", (5, self.seams, 0, 0))
        self.tail.setShaderInput("box", box)
        for np in self.rudders:
            np.setColorScaleOff()
            np.setShaderInput("look", (5, self.seams, 0, 0))
            np.setShaderInput("box", (box[0] - ry, box[1] - rz, box[2] - ry, box[3] - rz))
        if self.plain:
            for np in (self.tail, *self.rudders):
                np.setShaderInput("look", (1, self.seams, 0, 0))
        self.light(0, -n - .05, .66 * R, (1, 1, 1), .6)
        self.light(0, 0, R * self.tall + .1, (1, .1, .08), 1.6, "strobe")
        r = .34 * R
        for s in (-1, 1):
            if self.high:
                self.wheels(s * .95 * R, wy - C * .78, r, -.75 * R, 3 if L > 30 else 2, 0, True, "up")
                continue
            self.wheels(s * 1.45 * R, wy - C * .78, r, z0, 2 if L > 30 else 1, r * .55)
            if L > 40:
                self.wheels(s * .62 * R, wy - C * .98, r, z0, 2, r * .5)
        self.wheels(0, n - 3.1 * R, r * .85, -.8 * R, 1, r * .45)

    def window(self, hull, y, deg):
        """An oval passenger window with a frame, and often somebody looking out."""
        m, k = self.m, getattr(self, "seats", 0) + 1
        self.seats = k
        m.oval(hull, y, deg, .135, .20, hexcol("aeb4ba", METAL), .008)
        m.oval(hull, y, deg, .098, .155, GLASS, .014)
        if k * 7919 % 11 < 6:
            skin = hexcol(("e0ac84", "8a5a3c", "c98f6b", "5f3d28")[k * 31 % 4], MATT)
            side = 1 if math.cos(math.radians(deg)) > 0 else -1
            low = deg - side * math.degrees(.05 / hull.at(y)[0])
            m.oval(hull, y, low, .052, .072, skin, .018, 8)
            m.oval(hull, y, low + side * math.degrees(.055 / hull.at(y)[0]), .056, .036, hexcol(("2a1c14", "6b4526", "171310", "b08a4a")[k * 17 % 4], MATT), .020, 8)

    def show_cabin(self, inside):
        """Hides the body, but not the wings and engines, when looking out of a passenger window."""
        for np in [self.body, self.title, self.shell.find("body"), self.tail]:
            np.hide() if inside else np.show()

    def __init_subclass__(cls):
        R, L, W = cls.R, cls.L, cls.W
        cls.airline = None if cls.plain else cls.airline
        n = L / 2
        cls.span, cls.length, cls.sweep, cls.reach = W, L, cls.back, W * .35
        cls.far, cls.wheel = L * 1.45, R * (1.55 if cls.high else 2.05 if cls.tall == 1 else 2.35)
        cls.eye = (0, n - 2.0 * R, (1.0 if cls.hump else .42) * R)
        cls.spots = {
            "Wing": ((-R * 1.25, L * .15, R * .75), (-W * .72, -cls.back * .6, -R * .3)),
            "Nose": ((0, n - 3.6 * R, R * (2.4 if cls.hump else 1.75)), (0, n + 14, -R * .6)),
            "Tail": ((0, -n - 7, R * 4.6), (0, n * .5, 0)),
            "Wheels": ((R * 3.0, -L * .20, -R * 1.45), (0, L * .12, -R * 1.45)),
            "Front": ((W * .75, n + 11, R * 1.6), (0, 1, 0))}


class B737(Airliner):
    name, airline = "Boeing 737", "american"
    R, L, W, chord, back = 1.55, 28, 12.6, 4.6, 5.6
    pods = [(4.1, .84)]
    top, turn, push = 92, 34, 14


class B787(Airliner):
    name, airline = "Boeing 787 Dreamliner", "canada"
    R, L, W, chord, back, tips = 1.85, 36, 18.6, 6.0, 9.4, "raked"
    pods = [(5.6, 1.18)]
    top, turn, push = 96, 31, 14


class B747(Airliner):
    name, airline = "Boeing 747 Jumbo", "qantas"
    R, L, W, chord, back, hump = 2.1, 44, 20.5, 8.2, 12.0, True
    pods = [(7.0, 1.02), (12.6, 1.02)]
    top, turn, push = 98, 28, 13


class A380(Airliner):
    name, airline = "Airbus A380", "emirates"
    R, L, W, chord, back, tall, tips, decks = 2.25, 45, 21.5, 10.0, 11.0, 1.22, "fence", True
    pods = [(7.4, 1.16), (13.2, 1.16)]
    top, turn, push = 95, 26, 13


class A320(Airliner):
    name, airline = "Airbus A320", "delta"
    R, L, W, chord, back, tips = 1.6, 27, 12.9, 4.8, 5.0, "fence"
    pods = [(4.3, .92)]
    top, turn, push = 91, 35, 14


class B777(Airliner):
    name, airline = "Boeing 777", "united"
    R, L, W, chord, back, tips = 2.05, 43, 20.0, 7.6, 9.8, "raked"
    pods = [(6.9, 1.55)]
    top, turn, push = 97, 29, 15


class A350(Airliner):
    name, airline = "Airbus A350", "singapore"
    R, L, W, chord, back = 1.95, 39, 19.2, 6.6, 9.6
    pods = [(6.1, 1.30)]
    top, turn, push = 97, 30, 14


class Legacy(Airliner):
    name, airline, group = "Embraer Legacy private jet", "skypilot", "Private jet"
    R, L, W, chord, back, aft = .98, 17.5, 8.4, 2.9, 3.6, True
    pods = [(0, .50)]
    top, turn, push = 104, 42, 18


# ------------------------------------------------------------------ fast jets

class Fighter(Plane):
    name, colour, group = "F-22 style fighter", "Grey", "Military"
    wheel, top, turn, push, far = 2.05, 150, 56, 32, 24
    guns, missile_at, bomb_at = ((.95, 2.6, .35),), ((-3.6, -1, -.9), (3.6, -1, -.9)), ((-.5, -1, -1.3), (.5, -1, -1.3))
    span, length, sweep, reach = 5.6, 15.5, 5, 1
    eye = (0, 4.1, 1.12)
    cockpit, sound, hide_all = "fighter", "jet", False
    spots = {"Wing": ((-7.8, -6.5, 2.6), (0, 1.5, 0)), "Nose": ((0, 1.6, 2.1), (0, 14, .2)),
             "Tail": ((0, -12.5, 3.6), (0, 4, .2)), "Wheels": ((3.0, -4.6, -1.2), (0, 3, -1.2)),
             "Front": ((4.6, 14.5, 2), (0, .5, 0))}

    def build(self):
        m, p = self.m, self.p
        h = Hull([(-6.2, .72), (-3, .92), (1, .90, .03), (3.6, .74, .06), (5.6, .50, .03), (7.0, .28, -.03), (7.6, .16, -.05)], 1.25, .92)
        p.hull(h, WHITE, 36)
        m.hull(Hull([(7.6, .16, -.05), (8.1, .09, -.06), (8.5, .015, -.07)], 1.25, .92), RADOME, 24)
        for s in (-1, 1):
            p.foil([(s * .30, 6.4, .02, 6.0, .10), (s * .85, 4.9, .02, 6.2, .22), (s * 1.35, 2.9, .0, 7.5, .5)], WHITE)     # chine
            p.hexa([(s * .4, -5.6, -.62), (s * 1.45, -5.6, -.45), (s * 1.55, 2.3, -.62), (s * .62, 2.0, -.74)],
                   [(s * .4, -5.6, .50), (s * 1.35, -5.6, .32), (s * 1.42, 2.9, .22), (s * .62, 2.9, .36)], WHITE)
            m.quad((s * .72, 2.12, -.64), (s * 1.48, 2.36, -.54), (s * 1.37, 2.93, .15), (s * .72, 2.93, .26), hexcol("0b0c0e", MATT), (s, 0, -.3))
            self.wing(p, s, (1.2, 1.9, 6.0, -.08), (5.5, -2.5, 1.5, -.12), (.26, .06))
            self.fin(p, s * 1.25, -2.7, 3.0, .3, 2.75, 1.9, 1.35, WHITE, s * 1.15, .07)
            self.rudder_at(s * 1.62, -5.5, .95, .5, 1.35, .28, WHITE, .05)
            self.flap("flap", (s * 1.6, -4.12, -.04), (s * 3.3, -4.05, -.05), .7)
            self.flap("left" if s < 0 else "right", (s * 3.45, -4.04, -.06), (s * 5.1, -3.98, -.08), .55)
            np = self.paint.attachNewNode("stabiliser")      # the whole tail wing moves on a fighter
            np.setPos(s * 1.2, -5.7, 0)
            t = Mesh()
            self.wing(t, s, (0, 1.3, 2.7, 0), (2.5, -.7, 1.1, 0), (.12, .05))
            t.node(np)
            self.flaps.append((np, "up"))
            m.hexa([(s * .12, -7.3, -.30), (s * .95, -7.3, -.30), (s * 1.12, -5.6, -.5), (s * .12, -5.6, -.5)],
                   [(s * .12, -7.3, .22), (s * .95, -7.3, .22), (s * 1.12, -5.6, .40), (s * .12, -5.6, .40)], IRON)
            m.quad((s * .2, -7.32, -.24), (s * .87, -7.32, -.24), (s * .87, -7.32, .16), (s * .2, -7.32, .16), hexcol("0a0808", MATT), (s * .5, -7, 0))
            self.flame(s * .53, -7.3, -.04, .27, 4.2)
            self.missile(s * 3.6, -1.0, -.42)
            self.missile(s * 2.5, -.4, -.45)
            self.light(s * 5.55, -2.6, -.05, (.15, 1, .3) if s > 0 else (1, .1, .08), .5)
            self.light(s * 1.6, 1.8, -.7, (1, .96, .85), .9, "land")
            self.wheels(s * 1.45, -1.8, .36, -.4, 1, 0, True)
        self.light(0, -5.2, 1.0, (1, 1, 1), 1.4, "strobe")
        self.wheels(0, 4.4, .28, -.5, 1, .16)
        c = Mesh()
        self.pilot(c, 0, 3.75, 1.02)
        c.box(0, 3.35, .82, .5, .16, .95, hexcol("2b2d2a", MATT))
        c.box(0, 4.75, .72, .62, .25, .3, hexcol("222428", MATT))
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        self.bubble([(1.9, .05, .72), (2.7, .42, .66), (3.8, .58, .72), (4.7, .52, .64), (5.9, .05, .40)])

    def missile(self, x, y, z):
        m = self.m
        m.tube([(-1.5, .09), (.9, .09), (1.25, .07), (1.5, .01)], [WHITE, hexcol("c9a227"), hexcol("d8d8d4")], at=(x, y, z), sides=12)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            m.bar((x + math.cos(a) * .05, y - 1.3, z + math.sin(a) * .05), (x + math.cos(a) * .3, y - 1.42, z + math.sin(a) * .3), .02, .25, STEEL)
            m.bar((x + math.cos(a) * .05, y + .55, z + math.sin(a) * .05), (x + math.cos(a) * .22, y + .48, z + math.sin(a) * .22), .02, .16, STEEL)
        m.box(x, y - .2, z + .17, .08, 1.3, .25, IRON)


class TankBuster(Plane):
    name, colour, group = "A-10 style tank buster", "Army green", "Military"
    wheel, top, turn, push, far = 2.25, 92, 50, 18, 26
    guns, missile_at, bomb_at = ((0, 8.8, -.38),), ((-5.8, .6, -1.3), (5.8, .6, -1.3)), ((-2, .4, -1.5), (2, .4, -1.5))
    span, length, sweep, reach = 8.6, 15.5, .3, 2
    eye = (0, 4.75, 1.35)
    cockpit, sound, hide_all = "fighter", "jet", False
    spots = {"Wing": ((-10.5, -5.5, 3.4), (0, 1, .3)), "Nose": ((0, 2.6, 2.7), (0, 14, .2)),
             "Tail": ((0, -13, 4.6), (0, 4, .4)), "Wheels": ((4.2, -5, -1.3), (0, 3, -1.3)), "Front": ((5, 15, 1.8), (0, 0, .3))}

    def build(self):
        m, p = self.m, self.p
        p.hull(Hull([(-7.6, .12, .30), (-5.5, .42, .18), (-2, .72, .02), (3, .80, 0), (5.6, .70, -.02), (7.0, .46, -.10), (7.7, .10, -.16)], 1.0, 1.08), WHITE, 32)
        m.tube([(6.9, .16), (8.3, .15), (8.32, .10)], IRON, at=(0, 0, -.38), sides=14)         # the famous big gun
        for k in range(7):
            a = k * math.tau / 7
            m.tube([(8.2, .035), (8.55, .035), (8.56, .01)], hexcol("1b1c1e", METAL), at=(math.cos(a) * .1, 0, -.38 + math.sin(a) * .1), sides=8)
        for s in (-1, 1):
            self.wing(p, s, (.5, 1.9, 3.2, -.62), (3.4, 1.8, 3.1, -.60), (.42, .40), parts=2)
            self.wing(p, s, (3.4, 1.8, 3.1, -.60), (8.5, 1.2, 2.0, .05), (.40, .20))
            self.flap("flap", (s * .9, -1.28, -.42), (s * 4.0, -1.28, -.38), .6)
            self.flap("left" if s < 0 else "right", (s * 4.3, -1.24, -.34), (s * 8.0, -.83, .10), .5)
            self.pod(s * 1.35, -1.6, 1.25, .74, 3.3)
            p.hexa([(s * .4, -3.7, .5), (s * 1.0, -3.7, .75), (s * 1.0, -2.0, .75), (s * .4, -1.8, .5)],
                   [(s * .3, -3.7, .75), (s * .9, -3.7, 1.0), (s * .9, -2.0, 1.0), (s * .3, -1.8, .75)], WHITE)
            self.wing(p, s, (.2, -5.6, 1.9, .28), (3.0, -5.7, 1.7, .32), (.2, .16))
            self.fin(p, s * 3.0, -5.4, 2.2, -.25, 2.2, .9, 1.2, WHITE, 0, .09)
            self.flap("up", (s * .4, -7.48, .38), (s * 2.8, -7.38, .40), .5)
            self.rudder_at(s * 3.0, -7.5, .1, .45, 1.7, .35, WHITE, .05)
            p.tube([(-1.3, .1), (0, .34), (2.2, .34), (3.0, .05)], WHITE, at=(s * 3.1, .1, -.95), sides=14)
            for x in (2.0, 4.6, 5.8, 7.0):
                m.box(s * x, .4, -.66 + x * .03, .1, 1.2, .3, IRON)
                m.tube([(-1.3, .05), (-.8, .19), (.8, .19), (1.4, .02)], hexcol("51583a", MATT), at=(s * x, .4, -1.0 + x * .03), sides=12)
            self.light(s * 8.6, 1.0, .2, (.15, 1, .3) if s > 0 else (1, .1, .08), .5)
            self.wheels(s * 3.1, .4, .44, -.9, 1, 0, True)
        self.light(0, 7.2, -.9, (1, .96, .85), 1, "land")
        self.light(0, -7.7, .3, (1, 1, 1), 1.4, "strobe")
        self.wheels(.18, 5.6, .32, -.6, 1, 0, True)
        # shark mouth
        h = Hull([(-7.6, .12, .30), (-5.5, .42, .18), (-2, .72, .02), (3, .80, 0), (5.6, .70, -.02), (7.0, .46, -.10), (7.7, .10, -.16)], 1.0, 1.08)
        for s in (0, 1):
            def side(a):
                return 180 - a if s else a
            m.patch(h, 5.5, 7.1, side(-34), side(-14), RED, .015, 8, 5)
            for k in range(6):
                y = 5.55 + k * .26
                for a, c in ((-14, -22), (-34, -27)):
                    m.tri(h.point(y, side(a), .025), h.point(y + .24, side(a), .025), h.point(y + .12, side(c), .03), WHITE, (0, y, -.1))
            m.patch(h, 6.25, 6.5, side(16), side(32), WHITE, .015, 3, 3)
            m.patch(h, 6.34, 6.46, side(20), side(29), hexcol("0c0d0f"), .02, 3, 3)
        c = Mesh()
        self.pilot(c, 0, 4.4, 1.22, hexcol("6d7355"))
        c.box(0, 4.0, 1.0, .5, .16, 1.0, hexcol("2b2d2a", MATT))
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        self.bubble([(2.7, .05, .72), (3.4, .42, .78), (4.5, .58, .84), (5.4, .48, .74), (6.2, .05, .5)])


class Bomber(Plane):
    name, colour, group = "B-2 style stealth bomber", "Stealth black", "Military"
    wheel, top, turn, push, far = 2.7, 112, 36, 20, 42
    bomb_at, bomb_gap = ((-1, 0, -1.5), (1, 0, -1.5)), .28
    span, length, sweep, reach = 15.5, 13, 11, 5
    eye = (0, 4.4, 1.35)
    cockpit, sound = "deck", "jet"
    spots = {"Wing": ((-17, -9, 6), (0, 1.5, 0)), "Nose": ((0, 1.6, 2.9), (0, 16, 0)),
             "Tail": ((0, -17, 6), (0, 4, 0)), "Wheels": ((6, -7, -1.6), (0, 3, -1.6)), "Front": ((9, 19, 5), (0, 0, 0))}

    def build(self):
        m, p = self.m, self.p
        # slices of the flying wing: distance out, front edge, back edge, thickness
        cut = [(0, 7.4, -3.4, 1.5), (1.6, 6.05, -4.9, 1.45), (3.2, 4.7, -6.4, 1.1), (4.9, 3.3, -4.85, .85), (6.6, 1.85, -3.3, .72),
               (8.3, .45, -4.7, .55), (11.5, -2.3, -7.4, .36), (14.6, -4.9, -8.0, .2), (15.4, -5.6, -7.3, .1)]
        for s in (-1, 1):
            p.foil([(s * x, a, 0, a - b, t) for x, a, b, t in cut], WHITE, points=12)
            p.tube([(-4.4, .08), (-2.6, .55), (.6, .85), (2.6, .55)], WHITE, at=(s * 3.2, 0, .28), sides=18, wide=1.55)
            m.hexa([(s * 2.35, 2.5, .15), (s * 4.05, 2.5, .15), (s * 4.0, 2.75, .12), (s * 2.4, 2.75, .12)],
                   [(s * 2.45, 2.5, .72), (s * 3.95, 2.5, .72), (s * 3.9, 2.62, .70), (s * 2.5, 2.62, .70)], hexcol("08090a", MATT))
            self.flap("flap", (s * 5.0, -4.85, 0), (s * 6.4, -3.5, 0), .6)
            self.flap("up", (s * .4, -3.75, 0), (s * 2.9, -6.15, 0), .6)
            self.flap("left" if s < 0 else "right", (s * 8.7, -5.05, 0), (s * 11.3, -7.25, 0), .7)
            self.light(s * 15.2, -5.8, .1, (.15, 1, .3) if s > 0 else (1, .1, .08), .6)
            self.light(s * 3.2, 4.4, -.5, (1, .96, .85), 1.2, "land")
            self.wheels(s * 3.6, -.8, .45, -.3, 2)
        h = Hull([(-3.6, .1), (-1.4, .8, .1), (1.8, 1.15, .16), (4.2, .86, .16), (6.2, .38, .05), (7.3, .05)], 1.55, 1.0)
        p.hull(h, WHITE, 32)
        for s in (0, 1):
            for a, c in ((30, 58), (61, 89)):
                m.patch(h, 4.3 - (a < 40) * .35, 5.25 - (a < 40) * .3, 180 - a if s else a, 180 - c if s else c, GLASS, .02, 5, 5)
        self.light(0, 0, 1.4, (1, .1, .08), 1.6, "strobe")
        self.wheels(0, 4.6, .36, -.4)


class Blackbird(Plane):
    name, colour, group = "SR-71 style spy plane", "Stealth black", "Military"
    wheel, top, turn, push, far = 2.4, 185, 40, 36, 36
    span, length, sweep, reach = 6.6, 24, 6, 2
    eye = (0, 7.6, 1.02)
    cockpit, sound, hide_all = "fighter", "jet", False
    spots = {"Wing": ((-10, -9, 3.4), (0, 1, 0)), "Nose": ((0, 5.0, 2.1), (0, 18, 0)),
             "Tail": ((0, -17, 4.4), (0, 4, 0)), "Wheels": ((4.4, -6, -1.4), (0, 3, -1.4)), "Front": ((6, 20, 2.6), (0, 2, 0))}

    def build(self):
        m, p = self.m, self.p
        p.hull(Hull([(-11.6, .06, .1), (-8, .5, .05), (-3, .78), (3, .80), (7, .70, .05), (9.6, .42, .02), (11.4, .16), (12.6, .02)], 1.0, 1.0), WHITE, 30)
        for s in (-1, 1):
            p.foil([(s * .1, 11.8, 0, 12, .10), (s * .75, 9.6, 0, 14, .20), (s * 1.25, 6.2, -.02, 13, .22), (s * 1.5, 1.8, -.03, 10.6, .24)], WHITE)
            p.foil([(s * 1.3, 1.6, -.03, 10.6, .30), (s * 3.4, -1.4, -.03, 7.6, .26), (s * 5.4, -4.4, -.03, 4.4, .14), (s * 6.5, -6.4, -.03, 2.2, .06)], WHITE)
            p.tube([(-8.6, .52), (-6, .74), (-1, .76), (1.0, .60)], WHITE, at=(s * 3.7, 0, .02), sides=24)
            m.tube([(1.0, .60), (1.04, .52)], STEEL, at=(s * 3.7, 0, .02), sides=24)
            m.tube([(.6, .5), (1.1, .42), (1.9, .18), (2.7, .01)], hexcol("33363b", METAL), at=(s * 3.7, 0, .02), sides=20)
            m.tube([(-9.3, .40), (-8.6, .53)], IRON, at=(s * 3.7, 0, .02), sides=20)
            m.tube([(-9.28, .02), (-9.27, .36)], hexcol("0a0808", MATT), at=(s * 3.7, 0, .02), sides=20, smooth=False)
            self.flame(s * 3.7, -9.2, .02, .42, 6.5)
            self.fin(p, s * 3.75, -4.8, 3.2, .6, 2.9, 1.5, 1.7, WHITE, -s * .55, .10)
            self.rudder_at(s * 3.55, -8.0, 1.0, .4, 1.4, .1, WHITE, .05)
            self.flap("up", (s * 1.5, -8.95, -.03), (s * 2.9, -8.95, -.03), .55)
            self.flap("left" if s < 0 else "right", (s * 4.6, -8.8, -.03), (s * 6.3, -8.55, -.03), .5)
            self.light(s * 6.6, -6.8, 0, (.15, 1, .3) if s > 0 else (1, .1, .08), .5)
            self.wheels(s * 2.4, -2.6, .38, -.2, 1, .28)
        self.light(0, 5.2, -.9, (1, .96, .85), 1, "land")
        self.light(0, -11.6, .1, (1, 1, 1), 1.4, "strobe")
        self.wheels(0, 6.2, .32, -.5, 1, .2)
        c = Mesh()
        for y in (7.2, 5.0):
            self.pilot(c, 0, y, .88)
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        self.bubble([(3.9, .05, .55), (4.8, .42, .50), (6.0, .40, .52), (7.2, .46, .56), (8.2, .36, .46), (8.9, .05, .3)], alpha=.42)


class Supersonic(Plane):
    name, colour, group = "Concorde style supersonic jet", "White", "Airliner"
    wheel, top, turn, push, far = 3.5, 170, 32, 24, 48
    span, length, sweep, reach = 8.6, 37, 11, 4
    eye = (0, 14.6, .55)
    cockpit, sound = "deck", "jet"
    spots = {"Wing": ((-1.6, 7, 1.6), (-7, -9, -.6)), "Nose": ((0, 10.5, 2.8), (0, 30, -1.4)),
             "Tail": ((0, -26, 7), (0, 6, 0)), "Wheels": ((6, -13, -2.3), (0, 3, -2.3)), "Front": ((8, 30, 3), (0, 2, 0))}

    def build(self):
        m, p = self.m, self.p
        h = Hull([(-18.6, .05, .75), (-14, .55, .42), (-9, .98, .08), (-6, 1.08), (11, 1.08), (14, .88, -.08), (16.4, .50, -.38),
                  (18.6, .14, -.82), (19.2, .02, -.95)], 1.0, 1.06)
        p.hull(h, WHITE, 36)
        for s in (0, 1):
            for k in range(44):
                y = -8.5 + k * .43
                a = h.angle(y, .28)
                m.patch(h, y, y + .15, 180 - a - 5 if s else a - 5, 180 - a + 5 if s else a + 5, GLASS)
            for a, c in ((28, 57), (60, 89)):
                m.patch(h, 14.2, 15.1 + (a > 50) * .2, 180 - a if s else a, 180 - c if s else c, GLASS, .015, 4, 4)
        for s in (-1, 1):
            p.foil([(s * .6, 9.6, -.72, 20.6, .34), (s * 1.6, 5.4, -.70, 16.8, .36), (s * 2.8, 1.4, -.67, 13.2, .34), (s * 4.4, -2.6, -.62, 9.4, .28),
                    (s * 6.4, -6.6, -.55, 5.4, .18), (s * 8.0, -10.0, -.48, 1.9, .08)], WHITE)
            for x in (3.1, 4.5):
                p.hexa([(s * x - .62, -12.4, -1.62), (s * x + .62, -12.4, -1.62), (s * x + .62, -4.8, -1.78), (s * x - .62, -4.8, -1.78)],
                       [(s * x - .62, -12.4, -.72), (s * x + .62, -12.4, -.72), (s * x + .62, -4.2, -.72), (s * x - .62, -4.2, -.72)], hexcol("d5d9dd"))
                m.quad((s * x - .52, -4.72, -1.66), (s * x + .52, -4.72, -1.66), (s * x + .52, -4.28, -.86), (s * x - .52, -4.28, -.86), hexcol("0b0c0e", MATT), (s * x, -8, -1.2))
                m.tube([(-13.4, .40), (-12.2, .50)], IRON, at=(s * x, 0, -1.18), sides=18)
                m.tube([(-13.38, .02), (-13.37, .37)], hexcol("0a0808", MATT), at=(s * x, 0, -1.18), sides=18, smooth=False)
                self.flame(s * x, -13.3, -1.18, .32, 4)
            self.flap("up", (s * 1.0, -11.1, -.70), (s * 4.4, -11.95, -.62), .9)
            self.flap("left" if s < 0 else "right", (s * 4.6, -11.98, -.62), (s * 7.6, -11.95, -.5), .8)
            self.light(s * 8.0, -10.4, -.45, (.15, 1, .3) if s > 0 else (1, .1, .08), .6)
            self.light(s * 1.4, 9, -.8, (1, .96, .85), 1.4, "land")
            self.wheels(s * 2.6, -6.4, .46, -.7, 2)
        self.fin(p, 0, -8.6, 6.6, .7, 5.2, 5.0, 2.2, WHITE, 0, .13)
        self.rudder_at(0, -15.4, 1.3, .8, 3.3, .35, hexcol("2c5fa8"), .07)
        for s in (0, 1):
            m.patch(h, -6, 11, 180 + 4 if s else -4, 180 - 1 if s else 1, hexcol("2c5fa8"), .012, 20, 1)
        self.light(0, -18.6, .75, (1, 1, 1), 1.8, "strobe")
        self.wheels(0, 10.2, .4, -.8)


class Falcon(Plane):
    name, colour, group = "F-16 style fighter", "Grey", "Military"
    wheel, top, turn, push, far = 1.9, 146, 62, 32, 21
    guns, missile_at, bomb_at = ((-.8, 2.4, .5),), ((-4.72, -2, -.4), (4.72, -2, -.4)), ((-2, -1, -1.1), (2, -1, -1.1))
    span, length, sweep, reach = 4.7, 14, 3, 1
    eye = (0, 3.3, 1.16)
    cockpit, sound, hide_all = "fighter", "jet", False
    spots = {"Wing": ((-6.6, -5.5, 2.4), (0, 1.5, 0)), "Nose": ((0, 1.0, 2.2), (0, 13, .2)),
             "Tail": ((0, -11.5, 3.6), (0, 4, .2)), "Wheels": ((2.8, -4.4, -1.1), (0, 3, -1.1)), "Front": ((4.2, 13.5, 1.9), (0, .5, 0))}

    def build(self):
        m, p = self.m, self.p
        p.hull(Hull([(-6.0, .50, .06), (-3.5, .66, .02), (0, .74, 0), (2.6, .66, .10), (4.6, .46, .10), (6.0, .28, .02)], 1.08, 1.0), WHITE, 36)
        m.hull(Hull([(6.0, .28, .02), (7.0, .14, -.04), (7.8, .015, -.08)], 1.08, 1.0), RADOME, 24)
        p.hexa([(-.42, -2.5, -1.02), (.42, -2.5, -1.02), (.46, 2.1, -1.14), (-.46, 2.1, -1.14)],       # the big mouth under the belly
               [(-.62, -2.5, -.40), (.62, -2.5, -.40), (.60, 2.5, -.42), (-.60, 2.5, -.42)], WHITE)
        m.quad((-.38, 2.13, -1.08), (.38, 2.13, -1.08), (.50, 2.50, -.50), (-.50, 2.50, -.50), hexcol("0b0c0e", MATT), (0, 0, -.8))
        m.tube([(-7.0, .40), (-6.0, .50)], IRON, at=(0, 0, .06), sides=20)
        m.tube([(-6.99, .02), (-6.98, .37)], hexcol("0a0808", MATT), at=(0, 0, .06), sides=18, smooth=False)
        self.flame(0, -6.95, .06, .36, 4.4)
        for s in (-1, 1):
            p.foil([(s * .35, 4.0, .12, 4.6, .08), (s * .75, 2.2, .06, 4.2, .16), (s * 1.0, .9, .02, 4.0, .22)], WHITE)
            self.wing(p, s, (.9, 1.0, 4.3, .02), (4.6, -1.9, 1.1, .02), (.20, .05))
            self.flap("flap", (s * 1.0, -3.34, .03), (s * 2.6, -3.18, .03), .6)
            self.flap("left" if s < 0 else "right", (s * 2.75, -3.16, .03), (s * 4.3, -3.02, .03), .5)
            m.tube([(-1.5, .07), (.9, .07), (1.4, .01)], WHITE, at=(s * 4.72, -2.3, .02), sides=12)
            for x, r, long in ((2.0, .22, 1.9), (3.1, .12, 1.4)):
                m.tube([(-long, .03), (-long * .6, r), (long * .5, r), (long, .01)], hexcol("6b6d42") if r > .2 else WHITE, at=(s * x, -1.3, -.42), sides=14)
                m.box(s * x, -1.4, -.18, .06, 1.2, .34, IRON)
            np = self.paint.attachNewNode("stabiliser")
            np.setPos(s * .55, -5.2, 0)
            t = Mesh()
            self.wing(t, s, (0, 1.0, 2.0, 0), (2.1, -.5, .9, -.25), (.10, .05))
            t.node(np)
            self.flaps.append((np, "up"))
            self.light(s * 4.75, -1.0, .02, (.15, 1, .3) if s > 0 else (1, .1, .08), .45)
            self.wheels(s * .95, -1.2, .32, -.55, 1, 0, True)
            self.fin(p, s * .4, -3.9, 1.3, -.5, -1.15, .3, .8, WHITE, s * .28, .05)
        self.fin(p, 0, -2.9, 2.9, .5, 3.3, 2.0, 1.2, WHITE, 0, .08)
        self.rudder_at(0, -5.65, .95, .55, 1.9, .35, WHITE, .05)
        self.light(0, -5.9, 3.2, (1, 1, 1), 1.3, "strobe")
        self.light(0, 2.4, -1.0, (1, .96, .85), .9, "land")
        self.wheels(0, 1.4, .26, -.75, 1, 0, True)
        c = Mesh()
        self.pilot(c, 0, 2.95, 1.06)
        c.box(0, 2.5, .82, .46, .16, .9, hexcol("2b2d2a", MATT))
        c.box(0, 3.9, .72, .5, .25, .3, hexcol("222428", MATT))
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        self.bubble([(.9, .05, .66), (1.8, .42, .66), (3.0, .56, .72), (4.0, .46, .62), (5.0, .05, .42)])


class Stratofortress(Plane):
    name, colour, group = "B-52 style giant bomber", "Grey", "Military"
    R = 1.75
    wheel, top, turn, push, far = 3.5, 98, 27, 13, 62
    bomb_at, bomb_gap = ((-.6, 1, -2.6), (.6, 1, -2.6)), .24
    span, length, sweep, reach = 23, 42, 12, 6
    eye = (0, 17.6, 1.15)
    cockpit, sound, seams = "deck", "jet", 1.9
    spots = {"Wing": ((-3.0, 9, 4.2), (-16, -6, 0)), "Nose": ((0, 14.5, 4.0), (0, 40, -2)),
             "Tail": ((0, -29, 9), (0, 10, 0)), "Wheels": ((7, -13, -2.4), (0, 6, -2.6)), "Front": ((14, 32, 4), (0, 2, 0))}

    def build(self):
        m, p = self.m, self.p
        h = Hull([(-21, .35, .9), (-15, 1.0, .5), (-8, 1.6, .1), (-3, 1.75), (14, 1.75), (17.5, 1.45, 0), (19.6, .9, -.35), (21, .08, -.6)], .92, 1.12)
        p.hull(h, WHITE, 40)
        for s in (0, 1):
            for pane in ([(18.6, 87), (18.4, 62), (17.6, 64), (17.7, 87)], [(18.3, 58), (17.6, 40), (17.0, 48), (17.5, 61)], [(17.5, 38), (16.8, 36), (16.6, 47), (16.9, 47)]):
                m.pane(h, [(y, 180 - a if s else a) for y, a in pane], GLASS, .02)
        for s in (-1, 1):
            self.wing(p, s, (0, 8.6, 9.0, 1.45), (9, 2.4, 5.8, 1.15), (1.1, .62))
            self.wing(p, s, (9, 2.4, 5.8, 1.15), (23, -7.6, 2.6, .35), (.62, .20))
            for x, y, z in ((7.6, 7.0, -.15), (14.0, 2.4, -.5)):       # eight engines, two by two
                for t in (-.78, .78):
                    self.pod(s * x + t, y, z, .72, 4.0)
                m.box(s * x, y - 2.3, z + .85, .25, 3.0, 1.0, WINGGREY)
            for a, b in (((2.2, -1.05, 1.42), (8.6, -3.2, 1.2)), ((9.4, -3.65, 1.1), (14.5, -5.9, .85))):
                self.flap("flap", (s * a[0], a[1], a[2]), (s * b[0], b[1], b[2]), 1.3, WHITE, None, .16)
            self.flap("left" if s < 0 else "right", (s * 15, -6.1, .82), (s * 21.5, -9.4, .45), .8, WHITE, None, .12)
            self.wing(p, s, (.2, -15.2, 4.4, .9), (7.8, -18.6, 2.0, .95), (.45, .14))
            self.flap("up", (s * .8, -19.75, .92), (s * 7.2, -20.55, .95), .8, WHITE, None, .12)
            for y in (9.5, -5.5):
                self.wheels(s * 1.05, y, .62, -.9, 1, .36)
            self.light(s * 23.1, -8, .35, (.15, 1, .3) if s > 0 else (1, .1, .08), .8)
            self.light(s * 2.2, 8, .9, (1, .96, .85), 1.9, "land")
        self.fin(p, 0, -13.4, 6.4, 1.2, 8.6, 4.4, 2.6, WHITE, 0, .24)
        self.rudder_at(0, -19.9, 2.0, 1.0, 5.6, 1.0, WHITE, .12)
        self.light(0, -21, .9, (1, 1, 1), 2.2, "strobe")


class Galaxy(Plane):
    name, colour, group = "C-5 Galaxy giant cargo jet", "Grey", "Military"
    R, L = 2.55, 46
    wheel, top, turn, push, far = 4.5, 94, 26, 13, 68
    span, length, sweep, reach = 21, 46, 9, 7
    eye = (0, 16.6, 3.05)
    cockpit, sound, seams = "deck", "jet", 2.1
    nose_open = 0.0
    spots = {"Wing": ((-3.6, 9, 5.6), (-15, -4, 1.6)), "Nose": ((0, 13.4, 6.2), (0, 40, -2)),
             "Tail": ((0, -31, 13), (0, 10, 0)), "Wheels": ((8, -9, -3.2), (0, 6, -3.2)), "Front": ((15, 35, 4), (0, 2, 0))}

    def build(self):
        m, p, R = self.m, self.p, self.R
        n = self.L / 2
        h = Hull([(-n, .2, 2.5), (-n + 4, 1.0, 1.95), (-n + 10, 2.05, .75), (-n + 15, R), (n - 7.5, R), (n - 4.6, 2.35, -.12),
                  (n - 2.2, 1.68, -.45), (n - .6, .85, -.78), (n, .06, -.9)], 1.0, 1.12)
        cut = n - 6.2
        p.patch(h, -n, cut, 0, 360, WHITE, 0, 44, 48)
        deck = Hull([(-6, .5, 1.6), (0, 1.45, 1.75), (n - 9, 1.5, 1.85), (n - 6.6, 1.05, 1.95), (n - 5.6, .35, 1.9)])
        p.hull(deck, WHITE, 28)
        for s in (0, 1):
            for a, c in ((24, 44), (46, 66), (68, 89)):
                m.patch(deck, n - 7.9, n - 7.0, 180 - a if s else a, 180 - c if s else c, GLASS, .02, 5, 4)
        # the nose is a door: it swings up so that tanks can drive in
        self.nose = self.paint.attachNewNode("nose")
        top = h.point(cut, 90)
        self.nose.setPos(0, cut, top[2])
        q = Mesh()
        q.patch(h, cut, n, 0, 360, WHITE, 0, 22, 48)
        q.v = [(x, y - cut, z - top[2]) for x, y, z in q.v]
        q.node(self.nose).setTwoSided(True)
        dark, floor = hexcol("2c3034", MATT), hexcol("5d6266", MATT)
        r, lift = h.at(cut)
        for k in range(40):     # the hold: walls you can look into, with a tank parked inside
            a, b = k * math.tau / 40, (k + 1) * math.tau / 40
            ring = [(math.cos(t) * r * .97, y, math.sin(t) * r * 1.08 + lift) for t, y in ((a, cut), (b, cut), (b, cut - 13), (a, cut - 13))]
            out = (math.cos((a + b) / 2) * 9, cut - 6, math.sin((a + b) / 2) * 9)
            m.quad(*ring, dark, out)
            m.tri((0, cut - 13, 0), ring[2], ring[3], dark, (0, cut - 20, 0))
        m.box(0, cut - 6.5, -1.55, 3.9, 13, .1, floor)
        t = Mesh()
        tank = hexcol("6b6d42", MATT)
        t.box(0, cut - 5.2, -.75, 2.5, 5.2, .7, tank)
        t.box(0, cut - 5.5, -.15, 1.7, 2.4, .6, tank)
        t.tube([(-1.2, .11), (2.7, .09), (2.75, .02)], tank, at=(0, cut - 3.6, -.1), sides=10)
        for s in (-1, 1):
            t.box(s * 1.3, cut - 5.2, -1.12, .5, 5.6, .75, hexcol("25262a", MATT))
            for k in range(5):
                t.tube([(-.28, .30), (.28, .30)], IRON, axis="x", at=(s * 1.3, cut - 7.2 + k, -1.2), sides=12, smooth=False)
        self.hold = self.paint.attachNewNode("hold")
        t.node(self.hold)
        for s in (-1, 1):
            self.wing(p, s, (0, 5.4, 9.0, 2.35), (7.2, 1.6, 6.2, 1.95), (1.05, .72))
            self.wing(p, s, (7.2, 1.6, 6.2, 1.95), (21, -6.4, 2.6, 1.0), (.72, .26))
            for x, y, z in ((7.6, 4.6, .15), (13.2, 1.3, -.2)):
                self.pod(s * x, y, z, 1.18, 4.2)
                m.box(s * x, y - 2.2, z + 1.35, .2, 3.0, 1.0, WINGGREY)
            for x0, y0, z0, x1, y1, z1 in ((2.8, -3.95, 2.55, 7.0, -4.45, 2.25), (7.4, -4.6, 2.22, 13.4, -6.65, 1.75)):
                self.flap("flap", (s * x0, y0, z0), (s * x1, y1, z1), 1.4, WHITE, None, .2)
            self.flap("left" if s < 0 else "right", (s * 14, -6.9, 1.70), (s * 20, -8.75, 1.18), 1.0, WHITE, None, .15)
            p.tube([(-9, .2), (-6, 1.15), (3, 1.2), (6.5, .2)], WHITE, at=(s * 2.1, -.5, -1.75), sides=20)
            self.wing(p, s, (0, -n + 1.6, 4.0, 9.7), (7.6, -n - 1.6, 1.9, 9.6), (.42, .16))
            self.flap("up", (s * .4, -n - 2.35, 9.85), (s * 7.2, -n - 3.4, 9.7), .8, WHITE, None, .14)
            for y in (-5, 1.6):
                self.wheels(s * 2.5, y, .62, -1.6, 2, .45, fold="up")
            self.light(s * 21.2, -7, 1.2, (.15, 1, .3) if s > 0 else (1, .1, .08), .9)
            self.light(s * 3.2, 5.2, 2.4, (1, .96, .85), 2, "land")
        self.fin(p, 0, -n + 9.4, 7.6, 1.9, 9.8, 6.2, 4.6, WHITE, 0, .30)
        self.rudder_at(0, -n + 1.75, 2.9, 1.5, 6.3, 2.4, WHITE, .17)
        self.light(0, -n - 2.5, 9.9, (1, 1, 1), 2.4, "strobe")
        self.wheels(0, n - 9.2, .56, -2.2, 1, .5)

    def animate(self, t, dt, s):
        super().animate(t, dt, s)
        self.nose_open += max(-dt * .4, min(dt * .4, float(s.nose and s.ground and s.speed < 1) - self.nose_open))
        self.nose.setP(self.nose_open * 78)


# ------------------------------------------------------------------ propeller planes

class Cargo(Plane):
    name, colour, group = "C-130 style army cargo plane", "Army green", "Military"
    wheel, top, turn, push, far = 3.0, 80, 34, 14, 46
    span, length, sweep, reach = 15.5, 25, 1, 5
    eye = (0, 9.6, 1.0)
    cockpit = "deck"
    spots = {"Wing": ((-17, -8, 5), (0, 2, .8)), "Nose": ((0, 6.5, 3.9), (0, 24, 0)),
             "Tail": ((0, -19, 8), (0, 6, 0)), "Wheels": ((6, -6, -1.7), (0, 4, -1.7)), "Front": ((9, 24, 2.4), (0, 0, .4))}

    def build(self):
        m, p = self.m, self.p
        h = Hull([(-12.8, .16, 1.75), (-10, .72, 1.30), (-5.4, 1.70, .28), (-3.6, 1.90), (7.8, 1.90), (9.6, 1.62, -.17), (11.0, 1.05, -.55),
                  (11.8, .55, -.72), (12.2, .04, -.76)])
        p.hull(h, WHITE, 40)
        m.patch(h, 11.55, 12.1, 0, 360, RADOME, .02, 4, 30)
        for s in (0, 1):
            for a, c in ((22, 43), (45, 66), (68, 89)):
                m.patch(h, 9.55, 10.5, 180 - a if s else a, 180 - c if s else c, GLASS, .02, 4, 4)
            for a, c in ((4, 14), (6, 16)):
                m.patch(h, 9.4 + (a - 4) * .5, 9.9 + (a - 4) * .5, 180 - a if s else a, 180 - c if s else c, GLASS, .02, 3, 3)
            for k in range(3):
                a = h.angle(5.5 - k * 1.6, .75)
                m.patch(h, 5.4 - k * 1.6, 5.8 - k * 1.6, 180 - a - 6 if s else a - 6, 180 - a + 6 if s else a + 6, GLASS, .015, 2, 3)
        for s in (-1, 1):
            self.wing(p, s, (0, 3.6, 4.1, 1.62), (5.5, 3.4, 3.9, 1.72), (.62, .54), parts=2)
            self.wing(p, s, (5.5, 3.4, 3.9, 1.72), (15.4, 2.5, 2.0, 2.0), (.54, .22))
            self.wing(p, s, (.2, -9.4, 2.9, 1.7), (6.0, -10.2, 1.5, 1.8), (.32, .14))
            p.tube([(-3.4, .1), (-2.0, .78), (2.6, .78), (4.0, .1)], WHITE, at=(s * 1.75, 0, -1.25), sides=20)
            for x in (4.9, 9.2):
                p.tube([(-.8, .12), (.8, .5), (3.4, .62), (5.2, .5), (5.7, .36)], WHITE, at=(s * x, 0, 1.48), sides=20)
                m.tube([(4.9, .24), (5.72, .22), (5.73, .02)], hexcol("0b0c0e", MATT), at=(s * x, 0, 1.12), sides=12, smooth=False)
                self.spinner(s * x, 5.78, 1.55, 2.0, 4, .34, IRON, hexcol("2a2c2e"), .22)
            self.flap("flap", (s * 2.0, -.45, 1.92), (s * 9.6, .02, 2.0), .9)
            self.flap("left" if s < 0 else "right", (s * 9.9, .05, 2.02), (s * 14.8, .45, 2.12), .7)
            self.flap("up", (s * .5, -12.2, 1.84), (s * 5.6, -11.72, 1.88), .75)
            self.light(s * 15.6, 2.0, 2.1, (.15, 1, .3) if s > 0 else (1, .1, .08), .7)
            self.light(s * 1.4, 8.6, -1.5, (1, .96, .85), 1.5, "land")
            self.wheels(s * 1.8, .4, .52, -1.2, 2, 0, True, "up")
        self.fin(p, 0, -7.6, 4.8, 1.5, 6.9, 2.6, 2.2, WHITE, 0, .18)
        self.rudder_at(0, -12.3, 2.2, .95, 4.2, .02, WHITE, .09)
        self.light(0, -12.8, 1.8, (1, 1, 1), 1.8, "strobe")
        self.wheels(0, 8.4, .42, -1.4)


class Warbird(Plane):
    name, colour, group = "Spitfire style fighter", "Army green", "Classic"
    wheel, top, turn, push, far = 2.0, 108, 54, 22, 18
    guns, bomb_at = ((-2.7, 2.2, -.2), (2.7, 2.2, -.2), (-3.2, 2.2, -.18), (3.2, 2.2, -.18)), ((0, 0, -1.2),)
    span, length, sweep, reach = 6.1, 9.6, .8, .5
    eye = (0, -.65, 1.02)
    cockpit, hide_all = "warbird", False
    spots = {"Wing": ((-8.2, -4.6, 2.4), (0, 1.0, 0)), "Nose": ((0, .9, 1.7), (0, 12, .4)),
             "Tail": ((0, -8.2, 2.9), (0, 3, .3)), "Wheels": ((2.9, -3.2, -1.1), (0, 2.6, -1.1)), "Front": ((3, 11, 1.6), (0, 0, .2))}

    def build(self):
        m, p = self.m, self.p
        p.hull(Hull([(-4.9, .08, .38), (-3.4, .30, .30), (-1.4, .60, .12), (.4, .70, .02), (2.4, .64, 0), (3.6, .52, 0), (4.3, .38, 0)], .86, 1.12), WHITE, 32)
        self.spinner(0, 4.42, 0, 1.75, 4, .40, hexcol("e0a91d"), hexcol("1c1d1f"), .15)
        for s in (-1, 1):
            cut = []
            for k in range(10):         # the famous oval wing
                x = 6.0 * k / 9
                d = 2.75 * math.sqrt(max(.012, 1 - (x / 6.15) ** 2))
                cut.append((s * (x + .25), 1.55 - (2.75 - d) * .34, -.48 + x * .085, d, d * .13))
            p.foil(cut, WHITE)
            tail = [(s * (.1 + 1.9 * k / 6), -3.55 - .55 * (k / 6) ** 2, .42, 1.25 * math.sqrt(max(.03, 1 - (k / 6.2) ** 2)), .10) for k in range(7)]
            p.foil(tail, WHITE)
            self.flap("flap", (s * .9, -1.18, -.36), (s * 3.0, -1.0, -.18), .3)
            self.flap("left" if s < 0 else "right", (s * 3.2, -.98, -.17), (s * 5.4, -.32, .02), .3)
            self.flap("up", (s * .2, -4.80, .42), (s * 1.6, -4.70, .42), .32)
            m.hexa([(s * 1.7, -.9, -.62), (s * 2.3, -.9, -.60), (s * 2.3, .4, -.62), (s * 1.7, .4, -.64)],
                   [(s * 1.7, -.9, -.32), (s * 2.3, -.9, -.28), (s * 2.3, .5, -.32), (s * 1.7, .5, -.36)], hexcol("7d8790"))
            for x in (2.7, 3.2):
                m.tube([(0, .035), (.8, .03)], IRON, at=(s * x, 1.3, -.22 + (x - 2.7) * .08), sides=8)
            for k in range(6):      # exhaust stubs
                m.bar((s * .50, 2.0 + k * .24, .26), (s * .66, 1.9 + k * .24, .25), .07, .1, IRON)
            for z, up in ((.30, 1), (-.62, -1)):
                self.badge(s * 4.1, .35, -.02 if up > 0 else -.40, .55, up)
            self.light(s * 6.2, .5, .06, (.15, 1, .3) if s > 0 else (1, .1, .08), .45)
            self.wheels(s * 1.15, .9, .36, -.4, 1, 0, True, "out")
        self.fin(p, 0, -3.5, 1.5, .4, 1.75, .55, .75, WHITE, 0, .06)
        self.rudder_at(0, -4.88, .30, .42, 1.35, .0, WHITE, .05)
        self.light(0, 1.0, -.75, (1, .96, .85), .8, "land")
        q = Mesh()
        q.bar((0, -4.2, .15), (0, -4.35, -.15), .06, .08, STEEL)
        self.roller(self.gear, 0, -4.38, -.2, .14, .05)
        q.node(self.gear)
        c = Mesh()
        self.pilot(c, 0, -.75, .98, CLOTH)
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        self.bubble([(-2.0, .05, .55), (-1.3, .34, .62), (-.5, .42, .66), (.1, .38, .62), (.75, .05, .5)])

    def badge(self, x, y, z, r, up):
        for k, (size, col) in enumerate(((1, "1f3f7a"), (.68, "f2f2ee"), (.36, "b3202a"))):
            for i in range(20):
                a, b = i * math.tau / 20, (i + 1) * math.tau / 20
                h = z + up * (.012 + k * .004) + .0
                tilt = .085 * (1 if x > 0 else -1)
                self.m.tri((x, y, h), (x + math.cos(a) * r * size, y + math.sin(a) * r * size, h + tilt * math.cos(a) * r * size),
                           (x + math.cos(b) * r * size, y + math.sin(b) * r * size, h + tilt * math.cos(b) * r * size), hexcol(col), (x, y, z - up))


class Biplane(Plane):
    name, colour, group = "Stunt biplane", "Red", "Classic"
    wheel, top, turn, push, far, folds = 1.75, 74, 62, 16, 17, False
    span, length, sweep, reach = 4.9, 7.2, .3, .5
    eye = (0, -1.05, 1.12)
    cockpit, hide_all = "open", False
    spots = {"Wing": ((-7, -4.4, 2.6), (0, .6, .4)), "Nose": ((0, -.15, 1.35), (0, 9, .55)),
             "Tail": ((0, -7, 2.7), (0, 3, .3)), "Wheels": ((2.5, -2.8, -.8), (.1, 2.4, -.95)), "Front": ((2.8, 9, 1.4), (0, 0, .4))}

    def build(self):
        m, p = self.m, self.p
        p.hull(Hull([(-3.7, .08, .30), (-2.4, .32, .20), (-.8, .54, .06), (.9, .62), (2.3, .60), (2.9, .52)], .92, 1.05), WHITE, 32)
        m.tube([(2.9, .50), (3.15, .40), (3.16, .1)], IRON, sides=24)
        for k in range(7):
            a = k * math.tau / 7
            m.bar((math.cos(a) * .25, 3.0, math.sin(a) * .25), (math.cos(a) * .62, 3.0, math.sin(a) * .62), .16, .2, hexcol("6c7076", METAL))
        self.spinner(0, 3.25, 0, 1.35, 2, .2, STEEL, hexcol("6b3f1f"), .15)
        for s in (-1, 1):
            self.wing(p, s, (0, 1.9, 1.35, 1.62), (4.8, 1.75, 1.2, 1.72), (.13, .10))
            self.wing(p, s, (.3, 1.05, 1.3, -.46), (4.5, .95, 1.15, -.22), (.13, .10))
            for x, z0, z1 in ((3.6, -.22, 1.68),):
                m.bar((s * x, .75, z0), (s * x, 1.55, z1), .05, .12, CREAM)
                m.bar((s * x, .1, z0), (s * x, .9, z1), .05, .12, CREAM)
            for y0, y1 in ((1.3, 1.55), (.5, .8)):
                m.bar((s * .42, y0, .45), (s * .62, y1, 1.66), .045, .10, CREAM)
            m.bar((s * .55, .9, -.4), (s * 3.55, 1.4, 1.66), .012, .012, STEEL)       # rigging wires
            m.bar((s * .62, 1.3, 1.62), (s * 3.55, .6, -.2), .012, .012, STEEL)
            self.wing(p, s, (.1, -2.7, 1.0, .28), (1.65, -2.95, .7, .28), (.07, .05), parts=2)
            self.flap("up", (s * .15, -3.68, .31), (s * 1.5, -3.64, .31), .4)
            self.flap("left" if s < 0 else "right", (s * 2.2, -.22, -.31), (s * 4.3, -.19, -.2), .28)
            m.bar((s * .35, .9, -.45), (s * .95, .95, -1.35), .07, .14, CREAM)
            self.roller(self.gear, s * 1.02, .95, -1.38, .37, .10)
            self.star(s * 3.0, 1.2, 1.80, .42)
            self.light(s * 4.9, 1.4, 1.75, (.15, 1, .3) if s > 0 else (1, .1, .08), .4)
        m.bar((-.95, .95, -1.35), (.95, .95, -1.35), .06, .1, STEEL)
        self.fin(p, 0, -2.6, 1.0, .3, 1.35, .45, .6, WHITE, 0, .045)
        self.rudder_at(0, -3.62, .22, .5, 1.15, .02, WHITE, .035)
        m.bar((0, -3.4, .1), (0, -3.6, -.25), .04, .06, STEEL)
        self.roller(self.gear, 0, -3.62, -.30, .11, .04)
        for y in (-1.15, .2):
            m.tube([(.42, .44), (.55, .46), (.58, .40), (.44, .36)], hexcol("3c2416", MATT), axis="z", at=(0, y, .03), sides=24)
        c = Mesh()
        self.pilot(c, 0, -1.15, .98, CLOTH)
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))

    def star(self, x, y, z, r):
        pts = []
        for i in range(10):
            a, q = math.pi / 2 + i * math.pi / 5, r if i % 2 == 0 else r * .42
            pts.append((x + math.cos(a) * q, y + math.sin(a) * q, z))
        for i in range(10):
            self.m.tri((x, y, z), pts[i], pts[(i + 1) % 10], WHITE, (x, y, z - 1))


class Trainer(Plane):
    name, colour, group = "Cessna style light plane", "White", "Classic"
    wheel, top, turn, push, far, folds = 1.75, 72, 46, 14, 17, False
    span, length, sweep, reach = 5.7, 8.2, .2, .5
    eye = (-.24, .10, .72)
    cockpit, hide_all = "cabin", False
    spots = {"Wing": ((-7.4, -4.2, 2.2), (0, .8, .3)), "Nose": ((0, 1.35, 1.05), (0, 9, .15)),
             "Tail": ((0, -7.4, 2.7), (0, 3, .3)), "Wheels": ((2.5, -2.8, -.85), (.1, 2.6, -1.0)), "Front": ((2.8, 9, 1.2), (0, 0, .2))}

    def build(self):
        m, p = self.m, self.p
        p.hull(Hull([(-4.7, .10, .42), (-3.0, .30, .30), (-1.3, .56, .08), (.3, .66, -.02), (1.6, .60, -.08), (2.7, .50, -.10), (3.15, .36, -.10)], .98, 1.0), WHITE, 32)
        self.spinner(0, 3.28, -.08, 1.18, 2, .22, WHITE, hexcol("2a2c30"), .13)
        for s in (-1, 1):       # air inlets and nose lamp
            m.box(s * .24, 3.12, -.02, .2, .1, .12, hexcol("0b0c0e", MATT))
        # glass cabin under the high wing: its own piece, hidden from inside
        cab, glass = Mesh(), hexcol("1d2f3d", GLASSY)

        def slice_(y, w, z0, z1, w1):
            return [(-w, y, z0), (w, y, z0), (w1, y, z1), (-w1, y, z1)]
        a, b, c, d = slice_(1.55, .52, .42, .50, .46), slice_(.75, .60, .30, 1.10, .50), slice_(-.85, .56, .30, 1.10, .46), slice_(-2.3, .26, .40, .58, .16)
        for q, r in ((a, b), (b, c), (c, d)):
            mid = (0, (q[0][1] + r[0][1]) / 2, .6)
            for i in range(4):
                j = (i + 1) % 4
                cab.quad(q[i], q[j], r[j], r[i], glass, mid)
        for s in (-1, 1):
            for lo, hi in ((a, b), ):
                k = 1 if s > 0 else 0
                cab.bar(lo[k], hi[3 - k], .05, .05, WHITE)
            for y in (.75, -.05, -.85):
                cab.bar((s * .605, y, .28), (s * .50, y, 1.12), .05, .07, WHITE)
        cab_np = cab.node(self.paint)
        self.inside.append(cab_np)
        for s in (-1, 1):
            self.wing(p, s, (0, .95, 1.55, 1.08), (3.0, .95, 1.55, 1.13), (.20, .20), parts=2)
            self.wing(p, s, (3.0, .95, 1.55, 1.13), (5.6, .80, 1.12, 1.20), (.20, .13))
            m.bar((s * .55, .35, -.32), (s * 2.9, .35, 1.12), .05, .14, WHITE)
            self.flap("flap", (s * .6, -.60, 1.17), (s * 2.9, -.60, 1.20), .32)
            self.flap("left" if s < 0 else "right", (s * 3.05, -.60, 1.21), (s * 5.4, -.34, 1.25), .28)
            self.wing(p, s, (.1, -3.5, 1.1, .40), (1.85, -3.7, .75, .40), (.08, .06), parts=2)
            self.flap("up", (s * .15, -4.58, .44), (s * 1.75, -4.44, .44), .4)
            m.bar((s * .35, .1, -.55), (s * 1.12, .0, -1.40), .10, .10, WHITE)
            p.tube([(-.55, .02), (-.3, .13), (.2, .15), (.5, .02)], WHITE, at=(s * 1.18, 0, -1.28), sides=12)
            self.roller(self.gear, s * 1.18, 0, -1.45, .30, .08)
            self.light(s * 5.7, .5, 1.27, (.15, 1, .3) if s > 0 else (1, .1, .08), .4)
        m.bar((0, 2.5, -.5), (0, 2.65, -1.4), .07, .07, STEEL)
        self.roller(self.gear, 0, 2.68, -1.49, .26, .07)
        self.fin(p, 0, -3.1, 1.6, .5, 2.05, 1.05, .75, hexcol("d23c2a"), 0, .06)
        self.rudder_at(0, -4.72, .45, .5, 1.5, .10, WHITE, .05)
        h = Hull([(-4.7, .10, .42), (-3.0, .30, .30), (-1.3, .56, .08), (.3, .66, -.02), (1.6, .60, -.08), (2.7, .50, -.10), (3.15, .36, -.10)], .98, 1.0)
        for s in (0, 1):        # stripe
            m.patch(h, -4.4, 2.9, 180 - 2 if s else 2, 180 - 14 if s else 14, hexcol("d23c2a"), .01, 24, 2)
        self.light(0, 3.1, -.35, (1, .96, .85), .8, "land")
        self.light(0, -4.6, 2.05, (1, .1, .08), 1.0, "strobe")


HANGAR = [Trainer, B737, A320, B787, B777, A350, B747, A380, Supersonic, Legacy, Fighter, Falcon, TankBuster, Bomber, Stratofortress, Blackbird,
          Galaxy, Cargo, Warbird, Biplane]
assert all(len(p) == 2 for p in PAINTS)
