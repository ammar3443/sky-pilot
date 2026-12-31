"""The other aircraft in the hangar: airliners and military planes."""
import math

from panda3d.core import TransparencyAttrib

from plane import CREAM, DARK, GREY, LEATHER, WHITE, Plane, star
from shapes import Mesh, hexcol

GLASS = hexcol("24344d")
STEEL = hexcol("aeb7c4")
RED = hexcol("e5382c")


def wing(m, s, root, tip, thick, col):
    """Swept wing. root / tip = (x, front y, depth, z); thick = (at root, at tip)."""
    (x0, y0, d0, z0), (x1, y1, d1, z1) = root, tip
    low, high = [], []
    for x, y, d, z, t in ((x0, y0, d0, z0, thick[0]), (x1, y1, d1, z1, thick[1])):
        pair = [(s * x, y, z), (s * x, y - d, z)]
        low += pair if not low else pair[::-1]
        pair = [(s * x, y - d * .12, z + t), (s * x, y - d, z + t * .35)]
        high += pair if not high else pair[::-1]
    m.hexa(low, high, col)


def fin(m, x, front, depth, z0, z1, sweep, tip_depth, col, lean=0.0, thick=.12):
    m.hexa([(x - thick, front - depth, z0), (x + thick, front - depth, z0), (x + thick, front, z0),
            (x - thick, front, z0)],
           [(x + lean - thick / 2, front - sweep - tip_depth, z1), (x + lean + thick / 2, front - sweep - tip_depth, z1),
            (x + lean + thick / 2, front - sweep, z1), (x + lean - thick / 2, front - sweep, z1)], col)


def visor(m, a, b, start, end, col, wide=1.0, parts=6):
    """Dark window glass wrapped over the top of a round body between two profile points."""
    def at(p, deg):
        t = math.radians(deg)
        return (math.cos(t) * p[1] * wide, p[0], math.sin(t) * p[1] + p[2])
    mid = (0, (a[0] + b[0]) / 2, (a[2] + b[2]) / 2)
    for k in range(parts):
        u, v = start + (end - start) * k / parts, start + (end - start) * (k + 1) / parts
        gap = (v - u) * .06
        m.quad(at(a, u + gap), at(a, v - gap), at(b, v - gap), at(b, u + gap), col, mid)


class Jet(Plane):
    jet_sound = True
    cockpit_style = "jet"

    def _build(self):
        self.shell = self.root.attachNewNode("shell")
        self.shell.setScale(self.size)
        self.paint.reparentTo(self.shell)
        self.gear = self.shell.attachNewNode("gear")
        self._shape()
        self._cockpit()
        self.hide_inside.append(self.shell)

    def flap(self, kind, a, b, depth, col=WHITE):
        """Moving panel along the back edge of a wing, from point a to point b."""
        if a[0] > b[0]:
            a, b = b, a
        dx, dy, dz = (b[i] - a[i] for i in range(3))
        holder = self.paint.attachNewNode("holder")
        holder.setPos(*((a[i] + b[i]) / 2 for i in range(3)))
        holder.setHpr(math.degrees(math.atan2(dy, dx)), 0, -math.degrees(math.atan2(dz, dx)))
        part = holder.attachNewNode("flap")
        n = math.sqrt(dx * dx + dy * dy + dz * dz)
        m = Mesh()
        m.hexa([(-n / 2, 0, -.05), (n / 2, 0, -.05), (n / 2, -depth, -.02), (-n / 2, -depth, -.02)],
               [(-n / 2, 0, .1), (n / 2, 0, .1), (n / 2, -depth, .02), (-n / 2, -depth, .02)], col)
        m.node(part)
        self.flaps.append((part, kind))

    def rudder_at(self, x, y, z, depth, high, sweep):
        np = self.paint.attachNewNode("rudder")
        np.setPos(x, y, z)
        m = Mesh()
        m.hexa([(-.05, -depth, 0), (.05, -depth, 0), (.07, 0, 0), (-.07, 0, 0)],
               [(-.04, -depth * .8 - sweep, high), (.04, -depth * .8 - sweep, high), (.05, -sweep, high),
                (-.05, -sweep, high)], CREAM)
        m.node(np)
        self.flaps.append((np, "rudder"))

    def wheels(self, x, y, radius, top, pairs=1):
        m = Mesh()
        ground = -self.wheel / self.size
        m.box(x, y, (ground + radius + top) / 2, .16, .2, top - ground - radius, STEEL)
        for k in range(pairs):
            yy = y + (k - (pairs - 1) / 2) * radius * 2.2
            for s in (-1, 1):
                for r, w, col in ((radius, .13, DARK), (radius * .5, .15, STEEL)):
                    m.tube([(-w, .02), (-w, r), (w, r), (w, .02)], col, axis="x",
                           at=(x + s * .26, yy, ground + radius), smooth=False)
        m.node(self.gear)

    def fan(self, x, y, z, r):
        """Turbine you can see spinning at the front of a jet engine."""
        np = self.shell.attachNewNode("fan")
        np.setPos(x, y, z)
        m = Mesh()
        for k in range(10):
            a, b = math.radians(k * 36), math.radians(k * 36 + 20)
            m.tri((0, .02, 0), (math.cos(a) * r, .02, math.sin(a) * r), (math.cos(b) * r, .02, math.sin(b) * r),
                  STEEL, (0, -1, 0))
        m.tube([(0, r * .3), (r * .5, .02)], WHITE, sides=10)
        m.node(np)
        self.props.append((np, None))


class Airliner(Jet):
    name, colour = "Passenger jet", 1
    size, wheel = 1.0, 3.6
    top, turn, push, far = 88, 34, 16, 45
    span, length, sweep, reach = 13, 26, 6, 5
    eye = (0, 10.4, .75)
    engines = [(4.7, 2.9)]
    hump = False
    spots = {"Wing": ((-2.6, 7.5, 2.4), (-8, -3, -.6)), "Nose": ((0, 8, 3.0), (0, 24, -.5)),
             "Tail": ((0, -18, 7.6), (0, 6, 0)), "Wheels": ((5.2, -7.5, -2.3), (0, 4, -2.3)),
             "Front": ((9, 24, 3), (0, 1, 0))}

    def _shape(self):
        body = [(-13, .22, 1.15), (-9.5, .95, .7), (-6, 1.6, .1), (-4.5, 1.7, 0), (8, 1.7, 0), (10, 1.52, -.12),
                (11.4, 1.12, -.32), (12.5, .55, -.52), (13, .04, -.6)]
        m, p = Mesh(), Mesh()
        m.tube(body, WHITE, sides=24)
        visor(m, (10.05, 1.53, -.12), (11.2, 1.21, -.29), 28, 152, GLASS)
        if self.hump:
            m.tube([(-1, .3, 1.0), (1.5, 1.15, .95), (7.5, 1.2, .95), (9.4, .95, .75), (10.8, .3, .5)], WHITE, sides=20)
            visor(m, (8.4, 1.09, .87), (9.6, .9, .73), 30, 150, GLASS)
        for s in (-1, 1):
            for k in range(20):
                m.box(s * 1.64, -5.2 + k * .72, .48, .12, .3, .38, GLASS)
                if self.hump and k < 8:
                    m.box(s * 1.14, 1.9 + k * .7, 1.35, .12, .3, .34, GLASS)
            for y in (-6, 8.9):
                m.box(s * 1.56, y, .15, .1, .75, 1.5, STEEL)
            p.box(s * 1.68, 1.75, -.18, .1, 13.2, .3, WHITE)
            wing(m, s, (1.0, 4.0, 5.4, -1.0), (12.6, -3.6, 1.5, .55), (.55, .14), hexcol("dfe5ee"))
            fin(p, s * 12.6, -3.7, 1.35, .6, 2.1, .9, .6, WHITE, s * .35, .07)      # wing tips
            wing(m, s, (.3, -9.3, 2.7, 1.0), (4.9, -12.0, 1.1, 1.3), (.25, .08), hexcol("dfe5ee"))
            for x, y in self.engines:
                p.tube([(y - 2.9, .55), (y - 1.5, .85), (y, .92)], WHITE, at=(s * x, 0, -1.55), sides=18)
                m.tube([(y, .92), (y + .12, .86), (y + .02, .78)], STEEL, at=(s * x, 0, -1.55), sides=18)
                m.tube([(y - .3, .8), (y - .29, .02)], DARK, at=(s * x, 0, -1.55), sides=18)
                m.tri(*[(s * x + math.cos(a) * .8, y + .03, -1.55 + math.sin(a) * .8) for a in (0, 2.1, 4.2)],
                      DARK, (s * x, y - 1, -1.55))
                for k in range(18):
                    a, b = k * math.tau / 18, (k + 1) * math.tau / 18
                    m.tri((s * x, y + .03, -1.55), (s * x + math.cos(a) * .8, y + .03, -1.55 + math.sin(a) * .8),
                          (s * x + math.cos(b) * .8, y + .03, -1.55 + math.sin(b) * .8), DARK, (s * x, y - 1, -1.55))
                m.tube([(y - 3.7, .12), (y - 2.9, .5)], DARK, at=(s * x, 0, -1.55), sides=12)
                m.box(s * x, y - 1.7, -.8, .2, 2.2, .8, STEEL)
                self.fan(s * x, y + .06, -1.55, .76)
            self.flap("left" if s < 0 else "right", (s * 7.6, -3.45, .02), (s * 11.4, -4.7, .42), .7, CREAM)
            self.flap("up", (s * .6, -12.05, 1.05), (s * 4.6, -13.05, 1.3), .55, CREAM)
            self.wheels(s * 2.1, -.9, .5, -.8, 2)
        self.wheels(0, 9.0, .42, -1.2)
        fin(p, 0, -8.0, 4.0, 1.0, 6.2, 3.0, 1.9, WHITE, 0, .16)
        self.rudder_at(0, -12.05, 1.7, .7, 4.0, .8)
        m.node(self.shell)
        p.node(self.paint)


class Jumbo(Airliner):
    name, colour = "Jumbo jet", 0
    size, wheel = 1.28, 4.6
    top, turn, push, far = 84, 30, 14, 58
    span, length, sweep, reach = 16.6, 33, 8, 7
    eye = (0, 11.0, 2.7)
    engines = [(4.4, 3.0), (8.4, .5)]
    hump = True


class Fighter(Jet):
    name, colour = "Fighter jet", 6
    size, wheel = 1.0, 2.1
    top, turn, push, far = 125, 54, 30, 25
    span, length, sweep, reach = 5.4, 14, 5, 1
    eye = (0, 3.0, 1.28)
    cockpit_style = "fighter"
    spots = {"Wing": ((-7.6, -6.5, 2.6), (0, 1.5, 0)), "Nose": ((0, 1.2, 2.3), (0, 12, .2)),
             "Tail": ((0, -11.5, 3.6), (0, 4, .2)), "Wheels": ((3.0, -4.6, -1.1), (0, 3, -1.2)),
             "Front": ((4.6, 14, 2), (0, .5, 0))}

    def _shape(self):
        m, p = Mesh(), Mesh()
        p.tube([(-6, .78), (-2, .95), (2, .88, .02), (4.5, .68, .02), (6.8, .38, -.05), (8.0, .16, -.1)],
               WHITE, sides=18)
        m.tube([(8.0, .16, -.1), (9.0, .02, -.12)], DARK)
        for s in (-1, 1):
            p.hexa([(s * .4, -5, -.75), (s * 1.35, -5, -.65), (s * 1.45, 1.6, -.7), (s * .5, 1.6, -.8)],
                   [(s * .4, -5, .45), (s * 1.3, -5, .35), (s * 1.35, 2.3, .4), (s * .5, 2.3, .55)], WHITE)
            m.quad((s * .62, 1.68, -.66), (s * 1.36, 1.68, -.6), (s * 1.28, 2.31, .3), (s * .62, 2.31, .42), DARK,
                   (s * .9, 0, 0))
            wing(p, s, (1.1, 1.6, 5.8, -.1), (5.1, -2.6, 1.5, -.05), (.28, .08), WHITE)
            fin(p, s * 1.1, -2.6, 2.9, .3, 2.7, 1.9, 1.2, WHITE, s * .75, .08)
            m.tube([(-4.6, .14), (-1.6, .14), (-.9, .02)], [WHITE, RED], at=(s * 5.2, 0, -.02), sides=10)
            m.tube([(-3.8, .16), (-.4, .16), (.5, .02)], [WHITE, RED], at=(s * 3.2, 0, -.42), sides=10)
            m.box(s * 3.2, -1.9, -.2, .1, 1.4, .3, STEEL)
            star(m, s * 3.0, -1.9, .16, .55, WHITE)
            self.flap("left" if s < 0 else "right", (s * 2.2, -4.22, -.04), (s * 4.7, -4.12, -.02), .6, CREAM)
            # the whole tail wing moves on a fighter
            np = self.paint.attachNewNode("tail")
            np.setPos(s * .9, -5.0, 0)
            t = Mesh()
            wing(t, s, (0, 1.0, 2.3, 0), (2.3, -.9, 1.0, 0), (.12, .05), WHITE)
            t.node(np)
            self.flaps.append((np, "up"))
            m.tube([(-6.9, .42), (-5.9, .6), (-5.4, .62)], DARK, at=(s * .5, 0, 0), sides=14)
            flame = self.shell.attachNewNode("flame")
            flame.setPos(s * .5, -6.7, 0)
            f = Mesh()
            f.tube([(-3.2, .02), (-1.0, .3), (0, .4)], (255, 140, 30, 255), sides=12)
            f.tube([(-1.7, .02), (-.5, .2), (.05, .26)], (255, 244, 190, 255), sides=12)
            f.node(flame)
            flame.setLightOff()
            self.flames.append(flame)
            self.wheels(s * 1.35, -1.6, .36, -.4)
        self.wheels(0, 4.6, .28, -.4)
        # pilot under a glass bubble
        m.ball(0, 2.9, .95, .27, hexcol("f4f6fa"))
        m.box(0, 3.12, .95, .34, .1, .18, GLASS)
        m.box(0, 2.45, .85, .5, .2, .8, LEATHER)
        g = Mesh()
        g.tube([(.9, .05, .72), (1.8, .46, .7), (2.9, .62, .72), (3.9, .5, .6), (5.2, .05, .42)],
               hexcol("8fd8ff"), sides=18)
        m.node(self.shell)
        p.node(self.paint)
        glass = g.node(self.shell)
        glass.setTransparency(TransparencyAttrib.MAlpha)
        glass.setAlphaScale(.45)


class Bomber(Jet):
    name, colour = "Stealth bomber", 7
    size, wheel = 1.0, 2.5
    top, turn, push, far = 105, 38, 20, 40
    span, length, sweep, reach = 13, 12, 10, 5
    eye = (0, 3.4, 1.25)
    cockpit_style = "fighter"
    spots = {"Wing": ((-15, -8, 5), (0, 1.5, 0)), "Nose": ((0, 1.0, 2.6), (0, 14, 0)),
             "Tail": ((0, -15, 5.5), (0, 4, 0)), "Wheels": ((5, -6, -1.4), (0, 3, -1.4)),
             "Front": ((8, 17, 5), (0, 0, 0))}

    def _shape(self):
        m, p = Mesh(), Mesh()
        nose, tip, tip2 = (0, 6.4), (13, -4.5), (11.9, -5.9)
        a, b, c = (7.6, -2.3), (3.8, -5.4), (0, -2.8)
        for s in (-1, 1):
            for tri in ((nose, tip, a), (tip, tip2, a), (nose, a, b), (nose, b, c)):
                for z in (-.16, .16):
                    p.tri(*[(s * q[0], q[1], z) for q in tri], WHITE, (s * 4, 0, 0))
            edge = [nose, tip, tip2, a, b, c]
            for q, r in zip(edge, edge[1:]):
                n = (q[1] - r[1], r[0] - q[0])      # points forward/outward along the front, back along the rear
                mid = ((q[0] + r[0]) / 2, (q[1] + r[1]) / 2)
                back = (s * (mid[0] - n[0]), mid[1] - n[1], 0)
                p.quad((s * q[0], q[1], -.16), (s * r[0], r[1], -.16), (s * r[0], r[1], .16), (s * q[0], q[1], .16),
                       WHITE, back)
            p.tube([(-3.4, .1), (-1.6, .55), (1.0, .72), (2.6, .5)], WHITE, at=(s * 3.1, 0, .1), sides=14, wide=1.5)
            m.tube([(2.6, .5), (2.61, .02)], DARK, at=(s * 3.1, 0, .1), sides=14, wide=1.5)
            for k in range(14):
                u, v = k * math.tau / 14, (k + 1) * math.tau / 14
                m.tri((s * 3.1, 2.63, .1), (s * 3.1 + math.cos(u) * .7, 2.63, .1 + math.sin(u) * .46),
                      (s * 3.1 + math.cos(v) * .7, 2.63, .1 + math.sin(v) * .46), DARK, (s * 3.1, 0, .1))
            self.flap("left" if s < 0 else "right", (s * 8.3, -2.95, 0), (s * 11.2, -5.35, 0), .8, CREAM)
            self.flap("up", (s * .7, -3.35, 0), (s * 3.2, -5.05, 0), .7, CREAM)
            self.wheels(s * 3.1, -.6, .42, -.2, 2)
        p.tube([(-3.4, .1), (-1.0, .85), (1.8, 1.12), (4.2, .8), (5.6, .3), (6.3, .03)], WHITE, sides=20, wide=1.6)
        visor(m, (3.3, .99, 0), (4.7, .72, 0), 28, 152, GLASS, wide=1.6)
        self.wheels(0, 3.8, .36, -.3)
        m.node(self.shell)
        p.node(self.paint)


class Cargo(Jet):
    name, colour = "Army cargo plane", 8
    size, wheel = 1.0, 2.9
    top, turn, push, far = 74, 34, 15, 44
    span, length, sweep, reach = 13.5, 24, 1, 5
    jet_sound = False
    eye = (0, 9.6, 1.0)
    spots = {"Wing": ((-15, -7, 4.6), (0, 2, .8)), "Nose": ((0, 6.5, 3.6), (0, 22, 0)),
             "Tail": ((0, -17, 7), (0, 6, 0)), "Wheels": ((5.6, -5.5, -1.5), (0, 4, -1.6)),
             "Front": ((8, 22, 2.4), (0, 0, .4))}

    def _shape(self):
        m, p = Mesh(), Mesh()
        p.tube([(-12.6, .2, 1.7), (-10, .75, 1.25), (-5, 1.75, .25), (-3.5, 1.9, 0), (7.6, 1.9, 0), (9.4, 1.65, -.15),
                (10.8, 1.05, -.5), (11.6, .55, -.7)], WHITE, sides=22)
        m.tube([(11.6, .55, -.7), (12.1, .3, -.75), (12.25, .02, -.75)], DARK, sides=16)
        visor(m, (9.5, 1.70, -.17), (10.6, 1.24, -.45), 24, 156, GLASS)
        for s in (-1, 1):
            wing(p, s, (0, 3.6, 3.9, 1.65), (13.5, 2.7, 1.9, 2.0), (.5, .16), WHITE)
            wing(p, s, (.2, -9.6, 2.6, 1.7), (5.2, -10.3, 1.4, 1.8), (.24, .1), WHITE)
            star(m, s * 9.5, 1.7, 2.32, .75, WHITE)
            star(m, s * 9.5, 1.7, 1.86, .75, WHITE, -1)
            for k in range(3):
                m.box(s * 1.85, 6.2 - k * 1.2, .7, .12, .4, .4, GLASS)
            m.box(s * 1.8, -2.7, .1, .16, 1.0, 1.7, DARK)
            p.tube([(-2.4, .1), (-1.4, .75), (2.2, .75), (3.4, .1)], WHITE, at=(s * 1.7, 0, -1.3), sides=12)
            for x in (4.4, 8.2):
                p.tube([(-.2, .25), (1.2, .6), (4.6, .6), (5.0, .4)], WHITE, at=(s * x, 0, 1.55), sides=14)
                np = self.shell.attachNewNode("prop")
                np.setPos(s * x, 5.1, 1.55)
                b = Mesh()
                b.tube([(-.1, .36), (.6, .02)], STEEL, sides=12)
                for w, h in ((3.3, .22), (.22, 3.3)):
                    b.box(0, .12, 0, w, .06, h, DARK)
                for q in (-1, 1):
                    b.box(q * 1.72, .12, 0, .16, .06, .22, hexcol("ffc928"))
                    b.box(0, .12, q * 1.72, .22, .06, .16, hexcol("ffc928"))
                b.node(np)
                self.props.append((np, self._disc(np, 1.8)))
            self.flap("left" if s < 0 else "right", (s * 7.5, .35, 1.9), (s * 12.6, .75, 2.0), .75, CREAM)
            self.flap("up", (s * .5, -12.2, 1.75), (s * 5.0, -11.7, 1.82), .7, CREAM)
            self.wheels(s * 1.7, .3, .5, -1.2, 2)
        fin(p, 0, -8.4, 4.0, 1.5, 6.4, 2.0, 2.0, WHITE, 0, .16)
        self.rudder_at(0, -12.4, 2.1, .8, 4.1, 0)
        self.wheels(0, 8.2, .4, -1.4)
        m.node(self.shell)
        p.node(self.paint)


HANGAR = [Plane, Airliner, Jumbo, Fighter, Bomber, Cargo]
