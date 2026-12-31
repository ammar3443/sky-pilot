"""Many more planes, built from shared shapes: airliners, jet fighters, propeller planes and a few one of a kind."""
import math

from jets import (B737, B747, B777, B787, A320, A350, A380, RADOME, WINGGREY, Airliner, Biplane, Blackbird, Bomber, Cargo, Falcon, Fighter, Galaxy,
                  Legacy, Stratofortress, Supersonic, TankBuster, Trainer, Warbird)
from plane import CLOTH, CREAM, DARK, GLASS, IRON, STEEL, WHITE, Plane
import speeds
from shapes import GLASSY, MATT, METAL, Hull, Mesh, hexcol

BLACK = hexcol("0b0c0e", MATT)


# ------------------------------------------------------------------ airliners

def liner(title, airline, R, L, W, chord, back, pods, tips="winglet", top=94, turn=31, push=14, **more):
    more.setdefault("group", "Airliner")
    return type(title.replace(" ", "").replace("-", ""), (Airliner,), dict(
        name=title, airline=airline, R=R, L=L, W=W, chord=chord, back=back, pods=pods, tips=tips, top=top, turn=turn, push=push, **more))


AIRLINERS = [
    liner("Boeing 707", "american", 1.55, 32, 15.5, 5.6, 9.0, [(5.4, .62), (9.8, .62)], "none"),
    liner("Boeing 717", "delta", 1.45, 26, 10.6, 4.0, 4.2, [(0, .78)], "none", aft=True),
    liner("Boeing 727", "united", 1.55, 31, 12.2, 5.2, 6.6, [(0, .66)], "none", aft=True, third="duct"),
    liner("Boeing 757", "delta", 1.55, 35, 14.2, 5.2, 6.4, [(4.8, 1.0)], push=17),
    liner("Boeing 767", "united", 1.85, 36, 16.8, 6.4, 8.4, [(5.6, 1.18)], "raked"),
    liner("Boeing 777X", "emirates", 2.05, 46, 22.0, 7.6, 11.2, [(7.2, 1.7)], "raked", top=97, turn=28),
    liner("Airbus A220", "delta", 1.45, 26, 12.4, 4.2, 4.8, [(4.1, .92)], turn=35),
    liner("Airbus A300", "lufthansa", 1.95, 35, 16.0, 7.0, 7.8, [(5.6, 1.18)], "fence"),
    liner("Airbus A319", "british", 1.6, 23, 12.6, 4.8, 5.0, [(4.3, .92)], turn=37),
    liner("Airbus A321", "american", 1.6, 31.5, 12.9, 4.8, 5.0, [(4.3, .98)]),
    liner("Airbus A330", "qatar", 1.95, 40, 19.0, 7.0, 9.4, [(6.0, 1.26)], top=95, turn=29),
    liner("Airbus A340", "lufthansa", 1.95, 45, 20.0, 7.0, 10.0, [(6.2, .92), (12.4, .92)], top=94, turn=27),
    liner("Boeing 747-8", "lufthansa", 2.1, 48, 22.0, 8.4, 12.6, [(7.4, 1.18), (13.4, 1.18)], "raked", top=99, turn=26, hump=True),
    liner("Embraer E190", "klm", 1.4, 25, 10.6, 3.9, 4.4, [(3.7, .78)], turn=37),
    liner("Bombardier CRJ900", "canada", 1.15, 24, 9.2, 3.2, 3.8, [(0, .58)], aft=True, turn=38),
    liner("McDonnell Douglas MD-80", "american", 1.5, 32, 11.6, 4.4, 4.8, [(0, .74)], "none", aft=True),
    liner("McDonnell Douglas DC-10", "united", 2.05, 38, 17.0, 7.4, 8.8, [(5.9, 1.22)], "none", third="fin"),
    liner("McDonnell Douglas MD-11", "klm", 2.05, 42, 18.0, 7.4, 9.2, [(6.1, 1.26)], third="fin"),
    liner("Lockheed TriStar", "british", 2.05, 36, 16.6, 7.2, 8.4, [(5.8, 1.2)], "none", third="duct"),
    liner("ATR 72", "singapore", 1.25, 23, 11.6, 2.9, .5, [(3.6, .48)], "none", 74, 36, 13, high=True, tee=True, blades=6, sound="engine"),
    liner("Dash 8", "canada", 1.2, 26, 12.2, 3.0, .6, [(3.8, .50)], "none", 78, 36, 14, high=True, tee=True, blades=6, sound="engine"),
]
PRIVATE = [
    liner("Gulfstream G650", "skypilot", 1.15, 24, 11.6, 3.8, 5.6, [(0, .66)], group="Private jet", aft=True, top=108, turn=40, push=19),
    liner("Learjet", "skypilot", .82, 13.6, 6.6, 2.2, 1.8, [(0, .40)], group="Private jet", aft=True, top=106, turn=48, push=20),
    liner("Bombardier Global Express", "skypilot", 1.2, 26, 12.4, 4.0, 5.8, [(0, .66)], group="Private jet", aft=True, top=108, turn=38, push=18),
]
GIANTS = [
    liner("Airbus Beluga", "skypilot", 1.95, 38, 17.6, 7.0, 8.0, [(5.8, 1.2)], "fence", 88, 26, 13, group="Giant", bulge=True, twin=False, tail_size=1.25),
    liner("Antonov An-225 Mriya", None, 2.6, 58, 28.0, 9.4, 11.5, [(7.4, 1.08), (12.6, 1.08), (17.8, 1.08)], "none", 90, 22, 12, group="Giant", high=True, twin=True, plain=True, colour="White"),
    liner("Antonov An-124", None, 2.55, 48, 24.0, 9.0, 10.5, [(7.6, 1.15), (13.6, 1.15)], "none", 92, 24, 13, group="Giant", high=True, plain=True, colour="White"),
]
HAULERS = [
    liner("C-17 Globemaster", None, 2.35, 38, 18.0, 8.0, 8.6, [(5.8, 1.1), (10.4, 1.1)], top=94, turn=29, group="Army transport", high=True, tee=True, plain=True, colour="Grey"),
    liner("Airbus A400M", None, 2.1, 32, 15.4, 5.4, 2.6, [(5.0, .62), (9.6, .62)], "none", 84, 32, 14, group="Army transport", high=True, tee=True, blades=8, plain=True, colour="Grey", sound="engine"),
    liner("E-3 AWACS radar plane", None, 1.55, 33, 15.5, 5.6, 9.0, [(5.4, .66), (9.8, .66)], "none", 92, 30, 13, group="Army transport", plain=True, dish=True, colour="Grey"),
    liner("KC-135 tanker", None, 1.55, 32, 15.0, 5.6, 9.0, [(5.4, .78), (9.8, .78)], "none", 94, 30, 14, group="Army transport", plain=True, colour="Grey"),
    liner("E-4 flying command post", None, 2.1, 44, 20.5, 8.2, 12.0, [(7.0, 1.02), (12.6, 1.02)], "none", 97, 27, 13, group="Army transport", plain=True, hump=True, colour="White"),
]


# ------------------------------------------------------------------ jet fighters

class Jet(Plane):
    """Sizes are in metres; places are (out from the middle, forward)."""
    colour, group = "Grey", "Fighter jet"
    L, R, wide, tall = 15.0, .8, 1.05, 1.0
    engines, burner, gap = 1, .48, .55      # how many, size of the pipe, distance from the middle
    intake = "side"                         # side, belly, under, nose or slot
    # wing: x and front y at the body, depth there, x and front y at the tip, depth there, height
    w = (.8, 2.0, 5.5, 5.0, -2.2, 1.3, 0.0)
    fins = 1                                # tails
    tail = (-3.4, 3.4, 2.7, 2.4, 1.2, 0.0, 1.0)      # front y, depth, height, lean back, tip depth, lean out, x when there are two
    stab = (-5.4, 2.0, 2.4, 1.6)            # front y, depth, span, lean back; None for deltas
    canard = None
    seat, seats = 3.6, 1                    # where the pilot sits
    swing = 0.0                             # wings that fold back at high speed: how many degrees
    rails = (.55, .92)                      # missiles under the wing, as parts of the wing
    cockpit, sound, hide_all = "fighter", "jet", False
    long_nose = .22

    def __init_subclass__(cls):
        n, R = cls.L / 2, cls.R
        x0, y0, d0, x1, y1, d1, z = cls.w
        cls.span, cls.length = x1, cls.L
        cls.sweep = n * .1 - (y1 - d1 * .5)
        cls.wheel, cls.far = R * 1.15 + 1.0, max(18, cls.L * 1.5, x1 * 2.6)
        cls.eye = (0, cls.seat + .32, R * 1.0 + .34)
        cls.reach = 1
        cls.spots = {"Wing": ((-x1 * .55 - 3.4, y1 - 4.6, 2.5), (0, 1.5, 0)), "Nose": ((0, cls.seat - 2.6, R + 1.55), (0, n + 6, .1)),
                     "Tail": ((0, -n - 5, R + 3.0), (0, 4, .2)), "Wheels": ((R + 2.1, -cls.L * .3, -R - .35), (0, 3, -R - .3)), "Front": ((4.4, n + 6, 2), (0, .5, 0))}
        if cls.rails:
            put = [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - 1.0, z - .75) for t in cls.rails]
            cls.missile_at = tuple((s * x, y, h) for x, y, h in put for s in (-1, 1))
            cls.guns = ((R * .8, cls.seat + .4, R * .5),)
            cls.bomb_at = ((-R, 0, -R - .5), (R, 0, -R - .5))

    def body(self, p, m):
        n, R = self.L / 2, self.R
        tip = n - self.L * self.long_nose
        flat = self.engines == 2
        back = -n * (.80 if flat else .88)
        end = self.burner * 1.12
        if self.intake == "nose":
            h = Hull([(back, end), (-n * .3, R), (n * .3, R), (n * .8, R * .82), (n * .97, R * .62), (n, R * .58)], self.wide, self.tall)
            p.hull(h, WHITE, 32)
            m.tube([(0, R * .58), (.07, R * .52), (.03, R * .46)], STEEL, at=(0, n, 0), sides=24, smooth=False)
            m.tube([(-.5, .02), (-.49, R * .5)], BLACK, at=(0, n + .4, 0), sides=24, smooth=False)
            m.tube([(-.3, R * .30), (.35, R * .16), (.75, .015)], RADOME, at=(0, n, 0), sides=18)
            return h
        r = R * .62
        h = Hull([(back, R * .7 if flat else end), (-n * .35, R * .98), (n * .05, R), (n * .32, R * .90, .04), (tip, r, .02)], self.wide, self.tall)
        p.hull(h, WHITE, 34)
        (m if self.radome else p).hull(Hull([(tip, r, .02), (tip + (n - tip) * .5, r * .66, -.03), (n, .015, -.10)], self.wide, self.tall), RADOME if self.radome else WHITE, 24)
        m.bar((0, n - .1, -.1), (0, n + .7, -.12), .03, .03, STEEL)
        return h
    radome = True

    def build(self):
        m, p, n, R = self.m, self.p, self.L / 2, self.R
        h = self.body(p, m)
        back = h.y[0]
        x0, y0, d0, x1, y1, d1, wz = self.w
        g = self.gap if self.engines == 2 else 0
        for s in (-1, 1) if g else (1,):
            r = self.burner
            if g:
                p.tube([(back - .2, r * 1.10), (-n * .45, r * 1.3), (n * .02, r * 1.15), (n * .10, r * .8)], WHITE, at=(s * g, 0, -.05), sides=24)
            m.tube([(-.95, r * .84), (0, r * 1.08)], IRON, at=(s * g, back - .05, -.05 if g else 0), sides=22)
            m.tube([(-.93, .02), (-.92, r * .80)], hexcol("0a0808", MATT), at=(s * g, back - .05, -.05 if g else 0), sides=20, smooth=False)
            self.flame(s * g, back - .9, -.05 if g else 0, r * .74, 4.4)
        for s in (-1, 1):
            if self.intake in ("side", "slot"):
                a, b = R * .70, R * (1.52 if self.intake == "side" else 1.30)
                f = self.seat - 1.5
                lo, hi = -R * .62, R * .50
                p.hexa([(s * a, back * .55, lo), (s * b * .86, back * .55, lo * .8), (s * b, f - .4, lo), (s * a, f - .7, lo)],
                       [(s * a, back * .55, hi), (s * b * .82, back * .55, hi * .7), (s * b * .95, f, hi), (s * a, f + .25, hi)], WHITE)
                m.hexa([(s * (a + .10), f - .62, lo + .08), (s * (b - .06), f - .36, lo + .08), (s * (b - .06), f - .30, lo + .08), (s * (a + .10), f - .50, lo + .08)],
                       [(s * (a + .10), f + .20, hi - .08), (s * (b * .95 - .06), f - .02, hi - .08), (s * (b * .95 - .06), f + .04, hi - .08), (s * (a + .10), f + .28, hi - .08)], BLACK)
            elif self.intake == "under":        # two long boxes under the body, like on a Sukhoi
                q, f = max(g, R * .8), y0 + .6
                p.hexa([(s * q - .42, back * .6, -R * .95), (s * q + .42, back * .6, -R * .95), (s * q + .42, f - .8, -R * 1.45), (s * q - .42, f - .8, -R * 1.45)],
                       [(s * q - .42, back * .6, -.1), (s * q + .42, back * .6, -.1), (s * q + .42, f, -.18), (s * q - .42, f, -.18)], WHITE)
                m.quad((s * q - .36, f - .74, -R * 1.38), (s * q + .36, f - .74, -R * 1.38), (s * q + .36, f + .02, -.26), (s * q - .36, f + .02, -.26), BLACK, (s * q, -3, -.6))
            # wing
            holder = p
            if self.swing:
                node = self.paint.attachNewNode("swing")
                node.setPos(s * x0, y0 - d0 * .55, 0)
                holder = Mesh()
                self.wing(holder, s, (0, d0 * .55, d0, wz), (x1 - x0, y1 - y0 + d0 * .55, d1, wz), (.24, .06))
                holder.node(node)
                self.swings.append((node, s))
                p.foil([(s * R * .4, y0 + 2.2, wz, d0 + 3.4, .28), (s * (x0 + .7), y0 + .3, wz, d0 + .9, .24)], WHITE)
            else:
                self.wing(p, s, (x0 * .6, y0 + (y0 - y1) / (x1 - x0) * x0 * .4, d0, wz), (x1, y1, d1, wz), (.26, .06))
                a, b = .12, .52
                for kind, a, b in (("flap", .16, .50), ("left" if s < 0 else "right", .54, .92)):
                    at = [(s * (x0 + (x1 - x0) * t), (y0 - d0) + ((y1 - d1) - (y0 - d0)) * t + .02, wz + .05) for t in (a, b)]
                    self.flap(kind if self.stab or kind != "flap" else "up", at[0], at[1], min(.55, d1 * .4), WHITE, None, .08)
            if self.chine:
                p.foil([(s * R * .4, y0 + 3.6, wz + .02, 5.0, .08), (s * R * 1.0, y0 + 2.0, wz, 4.4, .14), (s * (x0 + .3), y0, wz, 3.4, .2)], WHITE)
            for t in self.rails:
                x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                Fighter.missile(self, s * x, y - .9, wz - .36)
            y, d, high, sweep, tip, lean, fx = self.tail
            if self.fins == 2:
                self.fin_(p, s * fx, y, d, high, sweep, tip, s * lean)
                self.rudder_at(s * (fx + lean * .22), y - d - sweep * .08 + .05, R * .5 + high * .16, .5, high * .55, sweep * .5, WHITE, .05)
            if self.stab:
                y, d, long, sweep = self.stab
                np = self.paint.attachNewNode("stabiliser")
                np.setPos(s * (R * .8 if not g else g + self.burner * .9), y - d * .5, self.stab_z)
                t = Mesh()
                self.wing(t, s, (0, d * .5, d, 0), (long, d * .5 - sweep, d * .45, self.droop), (.12, .05))
                t.node(np)
                self.flaps.append((np, "up"))
            if self.canard:
                y, d, long, sweep = self.canard
                np = self.paint.attachNewNode("canard")
                np.setPos(s * R * .85, y - d * .5, R * .35)
                t = Mesh()
                self.wing(t, s, (0, d * .5, d, 0), (long, d * .5 - sweep, d * .35, .08), (.09, .04))
                t.node(np)
                self.flaps.append((np, "left"))
            self.light(s * (x1 + .05), y1 - .3, wz, (.15, 1, .3) if s > 0 else (1, .1, .08), .45)
            self.wheels(s * (R * .8 + .5), min(-.4, -n * .16), .34, -R * .5, 1, 0, True)
        if self.fins == 1:
            y, d, high, sweep, tip, _, _ = self.tail
            self.fin_(p, 0, y, d, high, sweep, tip, 0)
            self.rudder_at(0, y - d - sweep * .1 + .05, R * .55 + high * .16, .5, high * .55, sweep * .5, WHITE, .05)
        if self.tee:
            for s in (-1, 1):
                self.wing(p, s, (0, -n * .86, 1.5, R * .5 + self.tail[2]), (1.8, -n * .92, .8, R * .5 + self.tail[2]), (.10, .05), parts=2)
        if self.intake == "belly":
            f = self.seat - 1.4
            p.hexa([(-R * .7, back * .55, -R * 1.0), (R * .7, back * .55, -R * 1.0), (R * .86, f - .7, -R * 1.62), (-R * .86, f - .7, -R * 1.62)],
                   [(-R * .8, back * .55, -R * .3), (R * .8, back * .55, -R * .3), (R * 1.0, f, -R * .66), (-R * 1.0, f, -R * .66)], WHITE)
            m.quad((-R * .8, f - .64, -R * 1.55), (R * .8, f - .64, -R * 1.55), (R * .92, f + .02, -R * .74), (-R * .92, f + .02, -R * .74), BLACK, (0, -3, -R))
        self.light(0, back, R * .9, (1, 1, 1), 1.3, "strobe")
        self.light(0, n * .35, -R * 1.05, (1, .96, .85), .9, "land")
        self.wheels(0, n * .48, .27, -R * .5, 1, .14)
        self.cockpit_(h)
        self.more(p, m)

    swings, chine, droop, stab_z, tee = (), False, -.05, 0.0, False

    def __init__(self, parent, tex):
        self.swings, self.swept = [], 0.0
        super().__init__(parent, tex)

    def more(self, p, m):
        pass

    def fin_(self, p, x, y, d, high, sweep, tip, lean):
        z = self.R * .5
        Plane.fin(self, p, x, y, d, z, z + high, sweep, tip, WHITE, lean, .07)

    def cockpit_(self, h):
        c = Mesh()
        top = [self.seat - q * 1.55 for q in range(self.seats)]
        base = h.at(self.seat)[0] * self.tall + h.at(self.seat)[1]
        for y in top:
            self.pilot(c, 0, y, base + .28)
            c.box(0, y - .40, base + .05, .46, .16, .85, hexcol("2b2d2a", MATT))
        c.box(0, self.seat + .95, base - .06, .5, .25, .28, hexcol("222428", MATT))
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        a, b, z = top[-1] - 2.0, self.seat + 2.0, base - .12
        self.bubble([(a, .05, z), (a + .9, .42, z), (self.seat - .1, .56, z + .06), (self.seat + .95, .45, z - .04), (b, .05, z - .22)], .95)

    def animate(self, t, dt, s):
        super().animate(t, dt, s)
        if self.swings:
            goal = max(0, min(1, (s.speed - 70) / 55))
            self.swept += (goal - self.swept) * min(1, dt * 1.2)
            for np, side in self.swings:
                np.setH(-side * self.swing * self.swept)


def jet(title, colour="Grey", top=145, turn=58, push=30, **more):
    return type(title.split(" ")[0].replace("-", "") + "Jet", (Jet,), dict(name=title, colour=colour, top=top, turn=turn, push=push, **more))


class Hopper(Jet):
    name, colour = "Harrier jump jet", "Army green"
    L, R, top, turn, push, long_nose, burner = 13.4, .85, 112, 58, 34, .16, .3
    w = (.8, 1.4, 3.6, 4.4, -1.6, 1.4, .62)
    tail, stab, droop = (-3.9, 2.0, 2.0, 1.4, .9, 0, 0), (-4.9, 1.5, 2.1, 1.0), -.45
    seat = 4.0

    def more(self, p, m):
        for s in (-1, 1):       # the turning nozzles that let the real one take off straight up
            for y in (1.2, -1.4):
                m.tube([(-.75, .24), (0, .32), (.3, .30)], IRON, at=(s * 1.35, y, -.45), sides=16)
                m.tube([(-.74, .02), (-.73, .22)], BLACK, at=(s * 1.35, y, -.45), sides=14, smooth=False)


class Lancer(Jet):
    name, colour, group = "B-1 Lancer bomber", "Stealth black", "Bomber"
    L, R, top, turn, push, long_nose, burner, engines, gap = 34, 1.35, 140, 34, 26, .14, .62, 2, 1.7
    w = (2.4, 1.0, 6.4, 13.0, -2.0, 2.0, .1)
    tail, stab, stab_z = (-10.5, 5.2, 5.6, 4.2, 2.0, 0, 0), (-13.0, 3.2, 4.0, 2.4), 1.6
    seat, seats, swing, rails, intake, radome = 11.6, 1, 42.0, (), "under", False
    bomb_at, bomb_gap, cockpit, hide_all = ((-.6, 0, -1.9), (.6, 0, -1.9)), .24, "deck", True

    def cockpit_(self, h):
        for s in (0, 1):
            for a, c in ((26, 54), (58, 88)):
                self.m.patch(h, 11.4, 12.3, 180 - a if s else a, 180 - c if s else c, GLASS, .02, 4, 4)


class RocketPlane(Jet):
    name, colour, group = "X-15 rocket plane", "Stealth black", "Space"
    L, R, top, turn, push, long_nose, burner, intake, radome = 15.2, .72, 200, 40, 44, .2, .5, "none", False
    w = (.8, -.6, 3.0, 3.4, -1.9, 1.1, 0)
    tail, stab, droop = (-4.6, 2.9, 1.9, .5, 2.2, 0, 0), (-5.0, 2.0, 2.2, 1.5), -.4
    seat, rails = 3.7, ()

    def more(self, p, m):
        for s in (-1, 1):       # long tunnels along the body
            p.tube([(-6.2, .24), (3.4, .24), (4.6, .03)], WHITE, at=(s * .68, 0, 0), sides=12)
        Plane.fin(self, p, 0, -4.8, 2.6, -1.5, -.4, 0, 2.6, WHITE, 0, .1)


class SpyGlider(Jet):
    name, colour, group = "U-2 spy plane", "Stealth black", "Fighter jet"
    L, R, top, turn, push, long_nose, burner, radome = 19, .78, 100, 40, 20, .14, .46, False
    w = (.7, 1.6, 3.0, 15.0, .6, 1.2, 0)
    tail, stab = (-6.4, 2.8, 2.5, 1.2, 1.5, 0, 0), (-7.0, 1.8, 3.2, .4)
    seat, rails = 6.0, ()

    def more(self, p, m):
        for s in (-1, 1):
            p.tube([(-2.6, .05), (-1.4, .42), (2.4, .42), (4.0, .05)], WHITE, at=(s * 5.0, .3, -.05), sides=16)


class Nighthawk(Plane):
    name, colour, group = "F-117 Nighthawk stealth jet", "Stealth black", "Fighter jet"
    wheel, top, turn, push, far = 2.0, 110, 46, 24, 28
    span, length, sweep, reach = 6.6, 17, 7.2, 1
    eye = (0, 3.7, 1.35)
    cockpit, sound, hide_all, seams = "fighter", "jet", True, 0
    bomb_at = ((-.6, 0, -1), (.6, 0, -1))
    spots = {"Wing": ((-9, -7, 3), (0, 1.5, 0)), "Nose": ((0, 2.0, 2.6), (0, 14, 0)), "Tail": ((0, -14, 4), (0, 4, .2)),
             "Wheels": ((3.4, -5, -1.2), (0, 3, -1.2)), "Front": ((5, 15, 2.4), (0, .5, 0))}

    def build(self):
        m, p = self.m, self.p
        nose, mid = (0, 8.4, -.25), (0, 0, .2)
        top, ridge, tail = (0, 3.0, 1.75), (0, -1.5, 1.35), (0, -6.6, .15)
        for s in (-1, 1):
            a, b, c, d = (s * 1.0, 5.4, .45), (s * 2.4, .6, .95), (s * 2.5, -4.6, .35), (s * 2.0, 5.0, -.25)
            e, f = (s * 3.6, 1.2, -.25), (s * 3.3, -5.4, -.1)
            for q in ((nose, a, top), (nose, d, a), (a, b, top), (top, b, ridge), (d, e, b), (d, b, a), (b, e, f), (b, f, c), (ridge, b, c), (ridge, c, tail), (c, f, tail)):
                p.tri(*q, WHITE, mid)
            for q in ((nose, d, e), (nose, e, f), (nose, f, tail)):
                p.tri(*q, WHITE, (0, 0, 3))
            p.hexa([(s * 3.2, -5.4, -.22), (s * 3.2, 1.9, -.25), (s * 6.6, -5.4, -.12), (s * 6.4, -7.6, -.12)],
                   [(s * 3.2, -5.4, -.08), (s * 3.2, 1.6, .02), (s * 6.6, -5.45, -.08), (s * 6.4, -7.55, -.08)], WHITE)
            self.fin(p, s * .5, -5.2, 2.0, .3, 2.7, 1.7, 1.3, WHITE, s * 1.7, .06)
            self.flap("left" if s < 0 else "right", (s * 3.4, -5.55, -.12), (s * 6.0, -7.25, -.1), .5)
            self.flap("up", (s * .5, -6.3, .05), (s * 2.6, -5.7, 0), .5)
            m.quad((s * 1.15, 2.6, .62), (s * 2.2, 1.6, .55), (s * 2.1, 1.1, 1.02), (s * 1.15, 1.9, 1.2), hexcol("16181b", MATT), mid)
            for q in ([(0, 4.75, 1.02), (s * .62, 4.35, .98), (s * .12, 3.25, 1.66)], [(s * .74, 4.15, .95), (s * .98, 2.7, 1.12), (s * .18, 3.0, 1.70)]):
                m.tri(*[(x + s * .02, y + .03, z + .06) for x, y, z in q], GLASS, mid)
            self.light(s * 6.5, -5.4, -.1, (.15, 1, .3) if s > 0 else (1, .1, .08), .5)
            self.wheels(s * 1.7, -1.2, .34, -.2, 1, 0, True)
        m.bar(nose, (0, 9.6, -.3), .04, .04, STEEL)
        self.light(0, 5, -.3, (1, .96, .85), .9, "land")
        self.wheels(0, 4.2, .27, -.2, 1, 0, True)


class Shuttle(Plane):
    name, colour, group = "Space Shuttle", "White", "Space"
    R = 2.2
    wheel, top, turn, push, far = 3.6, 175, 34, 40, 50
    span, length, sweep, reach = 9.0, 30, 9.6, 3
    eye = (0, 11.3, 1.5)
    cockpit, sound, seams = "deck", "jet", 1.1
    spots = {"Wing": ((-11, -13, 5), (0, 2, 0)), "Nose": ((0, 7, 4.4), (0, 26, -1)), "Tail": ((0, -24, 8), (0, 5, 0)),
             "Wheels": ((6, -11, -2.2), (0, 4, -2.4)), "Front": ((8, 24, 3), (0, 2, 0))}

    def build(self):
        m, p, tile = self.m, self.p, hexcol("17181a", MATT)
        h = Hull([(-13, 2.05, .2), (-9, 2.2, .1), (6, 2.2, .1), (9.5, 1.95, -.05), (12.4, 1.3, -.42), (14.4, .55, -.80), (15, .04, -.92)], 1.0, 1.0)
        p.hull(h, WHITE, 40)
        for s in (0, 1):
            def side(a):
                return 180 - a if s else a
            m.patch(h, -13, 14.9, side(-90), side(-24), tile, .03, 40, 8)       # black heat tiles underneath
            m.patch(h, 13.2, 14.98, side(-24), side(40), hexcol("8b8e92", MATT), .03, 6, 8)
            for y0, y1, a, c in ((10.6, 11.5, 62, 88), (10.2, 11.2, 40, 59), (9.6, 10.6, 24, 37)):
                m.patch(h, y0, y1, side(a), side(c), GLASS, .04, 4, 4)
            m.patch(h, -8.8, 7.0, side(18), side(20), hexcol("7d8288"), .03, 24, 1)     # edge of the big doors
            for y in (-8.8, -3.5, 1.8, 7.0):
                m.patch(h, y, y + .07, side(18), side(90), hexcol("7d8288"), .03, 1, 12)
        for s in (-1, 1):
            cut = [(s * 1.2, 7.6, -1.5, 19.6, .5), (s * 2.6, 3.0, -1.5, 15.2, .55), (s * 4.0, -2.4, -1.45, 9.9, .5), (s * 9.0, -8.2, -1.35, 3.6, .2)]
            p.foil(cut, WHITE)
            m.foil([(x, y + .05, z - .10, d, t) for x, y, z, d, t in cut], tile)
            self.flap("up", (s * 2.6, -12.2, -1.45), (s * 5.4, -12.15, -1.4), 1.2, WHITE, None, .2)
            self.flap("left" if s < 0 else "right", (s * 5.6, -12.1, -1.4), (s * 8.7, -11.8, -1.35), 1.0, WHITE, None, .14)
            p.tube([(-14.0, .75), (-12, 1.1), (-9, .95), (-6.6, .1)], WHITE, at=(s * 1.55, 0, 1.75), sides=20)
            m.tube([(-14.7, .5), (-14.0, .3)], IRON, at=(s * 1.55, 0, 1.75), sides=16)
            self.light(s * 9.0, -9, -1.3, (.15, 1, .3) if s > 0 else (1, .1, .08), .7)
            self.wheels(s * 3.0, -5.0, .55, -1.5, 1, .4)
        for x, z in ((-1.15, -.45), (1.15, -.45), (0, 1.25)):
            m.tube([(-15.0, .92), (-14.2, .72), (-13.0, .38)], IRON, at=(x, 0, z), sides=22)
            m.tube([(-14.98, .02), (-14.97, .86)], hexcol("0a0808", MATT), at=(x, 0, z), sides=20, smooth=False)
            self.flame(x, -14.9, z, .8, 8)
        m.box(0, -13.02, .3, 3.2, .1, 3.2, hexcol("3a3c40"))
        self.fin(p, 0, -7.6, 6.2, 2.0, 8.0, 5.4, 2.8, WHITE, 0, .3)
        self.rudder_at(0, -14.1, 3.0, 1.6, 4.2, 3.2, WHITE, .16)
        self.light(0, 0, 2.5, (1, .1, .08), 1.5, "strobe")
        self.light(0, 10, -2.2, (1, .96, .85), 1.6, "land")
        self.wheels(0, 9.6, .42, -1.8, 1, .3)


FIGHTERS = [
    jet("F-15 Eagle", top=152, L=17, R=.95, engines=2, gap=.78, burner=.52, w=(1.5, 1.6, 6.0, 5.8, -2.6, 1.5, .25), fins=2,
        tail=(-4.2, 2.6, 2.9, 1.7, 1.0, 0, 1.75), stab=(-6.0, 2.4, 2.6, 1.7), seat=4.6),
    jet("F-14 Tomcat", top=150, L=17.4, R=.92, engines=2, gap=1.25, burner=.52, w=(2.3, .6, 3.2, 9.0, -2.0, 1.4, .2), swing=42.0, fins=2,
        tail=(-4.8, 2.6, 2.2, 1.5, 1.0, .25, 1.45), stab=(-6.4, 2.6, 2.6, 1.8), seat=5.0, seats=2, rails=(), missile_at=((-2.2, 0, -1), (2.2, 0, -1)), guns=((-.8, 5, 0),), bomb_at=((0, 0, -1.4),)),
    jet("F-18 Super Hornet", top=140, turn=62, L=16, R=.82, engines=2, gap=.62, burner=.46, w=(1.2, .9, 4.4, 5.9, -1.2, 1.9, .15), chine=True, fins=2,
        tail=(-2.8, 2.6, 2.4, 1.5, 1.1, .95, .95), stab=(-5.8, 2.2, 2.3, 1.5), seat=4.5),
    jet("F-35 Lightning", top=142, L=14.4, R=1.0, tall=.92, burner=.56, w=(1.3, 1.8, 5.6, 5.0, -1.8, 1.4, .05), fins=2,
        tail=(-3.0, 2.4, 2.3, 1.4, 1.1, .85, 1.15), stab=(-4.9, 2.4, 2.3, 1.4), seat=3.7, rails=(.55,)),
    jet("F-4 Phantom", "Army green", 146, 50, L=17, R=.92, engines=2, gap=.55, burner=.48, w=(1.0, 1.6, 6.2, 5.6, -2.6, 1.4, -.35), stab=(-6.2, 2.2, 2.4, 1.6),
        droop=-.7, tail=(-4.0, 3.8, 2.0, 2.6, 1.2, 0, 0), seat=4.7, seats=2),
    jet("F-5 Tiger", "Desert tan", 136, 62, L=14, R=.62, engines=2, gap=.36, burner=.30, w=(.7, .5, 3.6, 4.0, -.9, .9, -.15), stab=(-4.9, 1.6, 1.8, 1.0), tail=(-3.4, 2.6, 2.2, 1.4, .8, 0, 0), seat=3.4),
    jet("F-86 Sabre", "Grey", 116, 56, 24, L=11.6, R=.80, intake="nose", burner=.42, w=(.7, 1.6, 3.4, 5.4, -2.2, 1.4, -.25), stab=(-3.9, 1.4, 1.9, 1.1), tail=(-2.6, 2.4, 2.1, 1.6, .9, 0, 0), seat=1.9, rails=(.6,)),
    jet("F-104 Starfighter", "White", 158, 44, 34, L=16.4, R=.72, burner=.5, w=(.7, .0, 3.2, 3.3, -1.0, 1.5, -.05), stab=None, tail=(-4.6, 2.8, 2.6, 1.7, 1.3, 0, 0), seat=3.8, rails=(1.0,), long_nose=.24, tee=True),
    jet("Eurofighter Typhoon", top=150, turn=66, push=34, L=15, R=.80, intake="belly", engines=2, gap=.42, burner=.42, w=(.8, 1.9, 7.2, 5.5, -3.6, 1.2, -.1), stab=None,
        canard=(4.9, 1.4, 1.5, .8), tail=(-3.0, 3.6, 2.8, 2.6, 1.3, 0, 0), seat=3.4),
    jet("Dassault Rafale", top=146, turn=66, push=33, L=14.6, R=.80, intake="slot", engines=2, gap=.40, burner=.40, w=(.8, 1.6, 6.8, 5.3, -3.4, 1.2, .05), stab=None,
        canard=(3.0, 1.6, 1.5, 1.0), tail=(-3.0, 3.2, 2.7, 2.3, 1.2, 0, 0), seat=3.5),
    jet("Mirage 2000", "Navy blue", 150, 60, 30, L=14.2, R=.76, burner=.5, w=(.7, 2.2, 7.6, 4.6, -3.8, .9, -.1), stab=None, tail=(-2.4, 3.8, 2.8, 2.7, 1.1, 0, 0), seat=3.5),
    jet("Saab Gripen", top=142, turn=66, L=13.6, R=.74, burner=.44, w=(.7, 1.2, 6.0, 4.3, -3.0, 1.0, .05), stab=None, canard=(2.5, 1.6, 1.5, 1.0), tail=(-2.8, 3.0, 2.5, 2.1, 1.1, 0, 0), seat=3.5),
    jet("MiG-21", "Grey", 148, 52, 32, L=14.6, R=.70, intake="nose", burner=.46, w=(.6, 1.2, 5.6, 3.7, -3.4, .4, -.05), stab=(-5.2, 1.6, 1.9, 1.5), tail=(-3.6, 3.2, 2.3, 2.6, 1.1, 0, 0), seat=3.0, rails=(.5,)),
    jet("MiG-29", "Navy blue", 150, 64, 33, L=16, R=.78, intake="under", engines=2, gap=.95, burner=.46, w=(1.3, .8, 5.0, 5.6, -2.6, 1.3, .1), chine=True, fins=2,
        tail=(-3.8, 2.6, 2.5, 2.0, 1.0, .35, 1.55), stab=(-5.8, 2.2, 2.4, 1.7), seat=4.3),
    jet("Sukhoi Su-27", "Navy blue", 152, 60, 32, L=20, R=.95, intake="under", engines=2, gap=1.2, burner=.56, w=(1.7, 1.0, 5.8, 7.2, -3.4, 1.8, .1), chine=True, fins=2,
        tail=(-5.2, 3.0, 3.1, 1.9, 1.2, 0, 1.9), stab=(-7.4, 2.8, 2.9, 1.9), seat=5.6),
    jet("Sukhoi Su-57", "Grey", 156, 62, 34, L=19.4, R=.95, tall=.85, intake="under", engines=2, gap=1.35, burner=.54, w=(1.6, 3.4, 8.6, 6.9, -3.4, 1.6, .05), chine=True, fins=2,
        tail=(-5.6, 2.4, 2.0, 1.4, 1.0, .8, 2.1), stab=(-7.4, 2.6, 2.4, 1.6), seat=5.4),
    Hopper, SpyGlider, Nighthawk,
]


# ------------------------------------------------------------------ propeller planes

class Prop(Plane):
    colour, group = "Army green", "Old warplane"
    L, R, tall = 9.8, .66, 1.12
    layers = ((-.42, 1.3, 2.5, 1.3, .3, .09, 5.6),)     # wings: height, front y, depth, tip depth, lean back, rise per metre, half span
    motors = ((0, 4.5, 0, .62),)                        # x, y, z, radius
    blades, blade, spin = 4, 1.7, "e0a91d"
    nose = "sharp"                                      # sharp, radial (round engine in front), glass or plain
    fins, tail = 1, (1.6, 1.35, 2.0)                    # number, height, half span of the tail wing
    seat, roof = -.6, "bubble"                          # bubble, open, deck (windscreen) or cabin
    tricycle, gull, big = False, 0.0, False
    cockpit, hide_all = "warbird", False
    spats = False
    push_back = False                                   # propeller at the back

    def __init_subclass__(cls):
        n, R = cls.L / 2, cls.R
        z, y, d, d1, lean, rise, half = cls.layers[0]
        cls.length, cls.span = cls.L, max(q[6] for q in cls.layers)
        cls.sweep = n * .1 - (y - lean - d1 * .5)
        cls.wheel = max(cls.blade * .55 + .55 - min(q[2] for q in cls.motors), R * 1.7) if cls.nose != "plain" else R + .9
        if cls.big:
            cls.wheel = R * 1.9
        cls.far = max(16, cls.L * 1.55, cls.span * 2.3)
        if cls.roof == "deck":
            cls.eye = (0, cls.seat, R * .62)
            cls.hide_all, cls.cockpit = True, "deck"
        elif cls.roof == "cabin":
            cls.eye = (-.2, cls.seat + .3, R * .78)
        else:
            cls.eye = (0, cls.seat + .08, R * cls.tall + .30)
        w = cls.span
        cls.spots = {"Wing": ((-w * .6 - 4, y - 5 - cls.L * .2, 2.4 + R), (0, 1.0, 0)), "Nose": ((0, cls.seat + 1.2, R * 1.2 + 1.0), (0, n + 8, .3)),
                     "Tail": ((0, -n - 3.4 - R, R + 2.4), (0, 3, .3)), "Wheels": ((R + 2.4, -cls.L * .33, -cls.wheel * .55), (0, 2.6, -cls.wheel * .55)),
                     "Front": ((cls.L * .32, n + cls.L * .7, 1.2 + R), (0, 0, .1))}

    def build(self):
        m, p, n, R, big = self.m, self.p, self.L / 2, self.R, self.big
        front = self.motors[0][1] if self.motors[0][0] == 0 and not self.push_back else n
        shape = [(-n, .08 if not big else .2 * R, .45 * R), (-n * .66, R * .46, .32 * R), (-n * .2, R * .92, .08 * R), (n * .2, R), (n * .55, R * .96)]
        if self.nose == "radial":
            shape += [(front, R * .92)]
        elif self.nose == "sharp":
            shape += [(front * .84, R * .78), (front, R * .56)]
        else:
            shape += [(n * .82, R * .74, -.08 * R), (n * .96, R * .36, -.18 * R), (n, .04, -.22 * R)]
        h = Hull(shape, .94 if not big else 1.0, self.tall)
        p.hull(h, WHITE, 34)
        if self.nose == "glass":
            m.patch(h, n * .87, n * .995, 0, 360, GLASS, .02, 6, 30)
        for x, y, z, r in self.motors:
            for s in (-1, 1) if x else (1,):
                back = -1 if self.push_back else 1
                if x:
                    p.tube([(-r * 5.2, .05), (-r * 2.6, r * .82), (-r * .8, r), (-.05, r * .92)], WHITE, at=(s * x, y, z), sides=22)
                if self.nose in ("radial", "glass", "deck") or x and self.round:
                    m.tube([(-.02, r * .93), (.06, r * .86), (0, r * .74)], STEEL, at=(s * x, y, z), sides=24, smooth=False)
                    m.tube([(-.30, .02), (-.29, r * .8)], BLACK, at=(s * x, y + .18, z), sides=22, smooth=False)
                    for k in range(9):
                        a = k * math.tau / 9
                        m.bar((s * x + math.cos(a) * r * .2, y - .02, z + math.sin(a) * r * .2), (s * x + math.cos(a) * r * .72, y - .02, z + math.sin(a) * r * .72), r * .20, .16, hexcol("6c7076", METAL))
                elif self.nose == "sharp":
                    for e in (-1, 1):
                        for k in range(6):
                            m.bar((s * x + e * r * .66, y - 1.9 + k * .22, z + .2), (s * x + e * r * .98, y - 2.0 + k * .22, z + .2), .07, .1, IRON)
                cone = .22 if self.nose == "radial" else min(.40, r * .62)
                np = self.spinner(s * x, y + .10 * back, z, self.blade, self.blades, cone, hexcol(self.spin), hexcol("1c1d1f"), .10 + self.blade * .035)
                if self.push_back:
                    np.setH(180)
        for z, y, d, d1, lean, rise, half in self.layers:
            for s in (-1, 1):
                if self.gull:                   # bent wings: down first, then up
                    k = half * .28
                    self.wing(p, s, (R * .5, y, d, z), (k, y, d * .98, z - self.gull), (d * .14, d * .13), parts=2)
                    self.wing(p, s, (k, y, d * .98, z - self.gull), (half, y - lean, d1, z - self.gull + (half - k) * .13), (d * .13, d1 * .08))
                else:
                    cut = []
                    for k in range(8):
                        t = k / 7
                        x = R * .3 + (half - R * .3) * t
                        dd = d + (d1 - d) * t
                        if t > .8:
                            dd *= math.sqrt(max(.05, 1 - ((t - .8) / .21) ** 2)) * .6 + .4
                        cut.append((s * x, y - lean * t, z + x * rise, dd, dd * (.135 - .04 * t)))
                    p.foil(cut, WHITE)
                low = z - self.gull if self.gull else z
                for kind, a, b in (("flap", .16, .46), ("left" if s < 0 else "right", .52, .86)):
                    xy = []
                    for t in (a, b):
                        x = half * t
                        hh = (low + max(0, x - half * .28) * .13 if self.gull else z + x * rise)
                        xy.append((s * x, y - lean * t - (d + (d1 - d) * t) * .99, hh + .03))
                    self.flap(kind, xy[0], xy[1], d1 * .24, WHITE, None, d * .03)
        tz = .32 * R if not big else .45 * R
        high, half = self.tail[0], self.tail[2]
        deep = self.tail[1]
        for s in (-1, 1):
            self.wing(p, s, (R * .1, -n + deep * 1.15, deep, tz), (half, -n + deep * .85, deep * .6, tz), (deep * .10, deep * .06), parts=3)
            self.flap("up", (s * R * .3, -n + deep * .16, tz + .03), (s * half * .92, -n + deep * .22, tz + .03), deep * .32)
            if self.fins == 2:
                x = half * .98
                self.fin(p, s * x, -n + deep * 1.2, deep * 1.05, tz - high * .4, tz + high * .6, deep * .3, deep * .55, WHITE, 0, deep * .05)
                self.rudder_at(s * x, -n + deep * .16, tz - high * .2, deep * .4, high * .6, .1, WHITE, deep * .04)
            self.light(s * self.span * 1.01, self.layers[-1][1] - self.layers[-1][4] - .3, self.layers[-1][0] + self.span * self.layers[-1][5], (.15, 1, .3) if s > 0 else (1, .1, .08), .45)
        if self.fins == 1:
            self.fin(p, 0, -n + deep * 1.3, deep * 1.25, tz * .8, tz + high, deep * .55, deep * .6, WHITE, 0, deep * .055)
            self.rudder_at(0, -n + deep * .10, tz + high * .16, deep * .42, high * .7, deep * .10, WHITE, deep * .04)
        self.light(0, 1.0, -R * 1.1, (1, .96, .85), .8 + big * .8, "land")
        self.light(0, -n * .4, R * 1.15, (1, .1, .08), 1.0, "strobe")
        self.feet(m, n, R)
        self.top_(h, m, n, R)
        self.more(p, m)
    round = False

    def feet(self, m, n, R):
        z, y, d = self.layers[0][:3]
        r = .36 if not self.big else R * .42
        inner = [q for q in self.motors if q[0]]
        x = inner[0][0] if inner and self.big else self.span * .21 + .2
        top = (inner[0][2] - .1) if inner and self.big else z + .02 - self.gull * .9
        at = (y - d * .25) if not self.tricycle else y - d * .72
        if self.folds:
            for s in (-1, 1):
                self.wheels(s * x, at, r, top, 1, 0, True, "forward" if inner and self.big else "in" if not self.gull else "up")
        else:
            for s in (-1, 1):
                q = (s * (R + .55), at, -self.wheel + r)
                m.bar((s * R * .6, at - .1, -R * .7), q, .07, .12, IRON)
                m.bar((s * R * .6, at + .5, -R * .7), q, .05, .08, IRON)
                self.roller(self.gear, *q, r, .09)
        if self.tricycle:
            self.wheels(0, n * .62, r * .8, -R * .6, 1, 0, True)
        elif self.folds and self.big:
            self.wheels(0, -n * .82, r * .55, .0, 1, 0, True, "up")
        else:
            m.bar((0, -n * .86, .1), (0, -n * .92, -.32), .05, .08, STEEL)
            self.roller(self.gear, 0, -n * .93, -.36, .14, .05)

    def top_(self, h, m, n, R):
        base = h.at(self.seat)[0] * self.tall + h.at(self.seat)[1]
        if self.roof == "deck":
            for s in (0, 1):
                for y0, y1, a, c in ((self.seat - .15, self.seat + .55, 58, 88), (self.seat - .55, self.seat + .25, 30, 55)):
                    m.patch(h, y0, y1, 180 - a if s else a, 180 - c if s else c, GLASS, .02, 4, 4)
                for k in range(self.windows):
                    y = self.seat - 2.2 - k * 1.25
                    a = h.angle(y, R * .3)
                    m.patch(h, y, y + .55, 180 - a - 11 if s else a - 11, 180 - a + 11 if s else a + 11, GLASS, .015, 2, 4)
            return
        if self.roof == "none":
            return
        c = Mesh()
        self.pilot(c, 0, self.seat, base + .22 if self.roof != "cabin" else base - .1, CLOTH if self.group != "Classic" else None)
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        if self.roof == "bubble":
            self.bubble([(self.seat - 1.5, .05, base - .10), (self.seat - .7, .36, base - .08), (self.seat + .1, .43, base - .04), (self.seat + .7, .36, base - .1), (self.seat + 1.4, .05, base - .2)])
        elif self.roof == "open":
            m.tube([(.42, .44), (.55, .46), (.58, .40), (.44, .36)], hexcol("3c2416", MATT), axis="z", at=(0, self.seat, base - .55), sides=24)
            m.quad((-.3, self.seat + .62, base), (.3, self.seat + .62, base), (.24, self.seat + .5, base + .32), (-.24, self.seat + .5, base + .32), GLASS, (0, self.seat, base))
        else:                   # a cabin with windows
            g = Mesh()
            z = self.layers[0][0]
            a = [(-R * .8, self.seat + 1.3, R * .5), (R * .8, self.seat + 1.3, R * .5), (R * .7, self.seat + .75, z), (-R * .7, self.seat + .75, z)]
            b = [(-R * .8, self.seat - 1.5, R * .45), (R * .8, self.seat - 1.5, R * .45), (R * .6, self.seat - .9, z), (-R * .6, self.seat - .9, z)]
            for i in range(4):
                j = (i + 1) % 4
                g.quad(a[i], a[j], b[j], b[i], GLASS, (0, self.seat, R * .5))
            g.quad(*a, GLASS, (0, self.seat, R * .5))
            g.quad(*b, GLASS, (0, self.seat, R * .5))
            self.inside.append(g.node(self.shell))
    windows = 0

    def more(self, p, m):
        pass


def prop(title, colour, top, turn, push, **more):
    name = "".join(q for q in title.split(" ")[0] + title.split(" ")[-1] if q.isalnum())
    return type(name + "Prop", (Prop,), dict(name=title, colour=colour, top=top, turn=turn, push=push, **more))


def wing_guns(*xs, y=1.6, z=-.3):
    return tuple((s * x, y, z) for x in xs for s in (-1, 1))


class Fortress(Prop):
    name, colour, group = "B-17 Flying Fortress", "Army green", "Bomber"
    L, R, tall, top, turn, push, big, round = 22, 1.15, 1.12, 84, 32, 14, True, True
    layers = ((-.65, 4.2, 5.0, 2.2, 1.6, .08, 15.5),)
    motors = ((3.9, 5.6, -.35, .62), (7.9, 5.0, -.02, .62))
    blades, blade, spin, nose = 3, 1.8, "3a3c40", "glass"
    tail, seat, roof = (3.9, 3.2, 6.2), 6.2, "deck"
    guns, bomb_at, bomb_gap = ((-.3, 10.4, -.7), (.3, 10.4, -.7)), ((0, 1, -1.6),), .3

    def more(self, p, m):
        m.ball(0, 3.4, 1.25, .55, GLASS, 8, 14)         # gun turrets
        m.ball(0, -2.4, -1.15, .55, GLASS, 8, 14)
        for s in (-1, 1):
            m.bar((s * .15, 3.6, 1.5), (s * .15, 4.9, 1.6), .05, .05, IRON)
            m.bar((s * .15, -2.2, -1.4), (s * .15, -.9, -1.5), .05, .05, IRON)


class DamBuster(Fortress):
    name, colour, group = "Avro Lancaster", "Navy blue", "Bomber"
    L, R, top, turn, push, fins = 21, 1.1, 86, 32, 14, 2
    layers = ((-.2, 3.4, 4.6, 2.0, .7, .06, 15.2),)
    motors = ((3.3, 5.4, -.1, .55), (7.2, 5.0, .15, .55))
    nose, tail, seat = "glass", (3.4, 2.6, 5.0), 6.4
    round = False


class Triplane(Prop):
    name, colour, group = "Red triplane", "Red", "Old warplane"
    L, R, tall, top, turn, push, folds = 6.2, .50, 1.1, 72, 66, 16, False
    layers = ((-.45, 1.2, 1.1, 1.05, 0, 0, 3.0), (.55, 1.5, 1.1, 1.05, 0, 0, 3.4), (1.6, 1.8, 1.1, 1.05, 0, 0, 3.8))
    motors, blades, blade, spin, nose = ((0, 2.5, 0, .48),), 2, 1.25, "8a9097", "radial"
    tail, seat, roof, cockpit = (1.0, .8, 1.35), -.7, "open", "open"
    guns = ((-.2, 2.7, .7), (.2, 2.7, .7))

    def more(self, p, m):
        for s in (-1, 1):
            m.bar((s * 2.4, .95, -.45), (s * 2.4, 1.3, 1.6), .05, .16, CREAM)
            m.bar((s * .3, .9, .4), (s * .5, 1.3, 1.6), .04, .10, CREAM)
            m.bar((s * .2, .5, .72), (s * .2, 2.0, .74), .07, .09, IRON)


class Flyer(Plane):
    name, colour, group = "Wright Flyer, the first plane", "Desert tan", "Classic"
    wheel, top, turn, push, far, folds = 1.5, 58, 44, 14, 18, False
    span, length, sweep, reach = 6.1, 6.6, .4, .5
    eye = (-.35, .6, .30)
    cockpit, hide_all = "open", False
    spots = {"Wing": ((-8.4, -4.6, 2.6), (0, .4, .4)), "Nose": ((0, -.4, .5), (0, 9, .1)), "Tail": ((0, -7.4, 2.8), (0, 3, .3)),
             "Wheels": ((3.4, -4.0, -.8), (0, 1.4, -.7)), "Front": ((3.4, 8.8, 1.5), (0, 0, .4))}

    def build(self):
        m, p = self.m, self.p
        wood, cloth = hexcol("a9793f", MATT), hexcol("f2ead6", MATT)
        for s in (-1, 1):
            for z in (-.7, 1.05):
                self.wing(m, s, (0, .9, 1.9, z), (6.1, .9, 1.85, z - .12), (.09, .06), cloth, 5)
            for x in (.9, 2.3, 3.8, 5.6):
                for y in (.8, -.75):
                    m.bar((s * x, y, -.68), (s * x, y, 1.02), .05, .05, wood)
            for a, b in ((.9, 2.3), (2.3, 3.8), (3.8, 5.6)):
                m.bar((s * a, .8, -.65), (s * b, .8, 1.0), .012, .012, STEEL)
                m.bar((s * b, .8, -.65), (s * a, .8, 1.0), .012, .012, STEEL)
            for z0, z1 in ((-1.05, .1), (-.65, .75)):       # frame that holds the front elevator
                m.bar((s * .75, .7, z0), (s * .65, 3.2, z1 - .2), .05, .05, wood)
            m.bar((s * .75, -1.0, -1.05), (s * .75, 2.2, -1.05), .06, .08, wood)
            for y in (.7, -.7):
                m.bar((s * .75, y, -1.05), (s * .75, y, -.7), .05, .05, wood)
                self.roller(self.gear, s * .75, y, -1.27, .23, .06)
            m.bar((s * .45, -.7, -.6), (s * .2, -3.1, .1), .04, .04, wood)
            m.bar((s * .45, -.7, 1.0), (s * .2, -3.1, .5), .04, .04, wood)
            self.fin(m, s * .28, -2.7, .55, -.5, 1.15, .02, .55, cloth, 0, .03)
            self.rudder_at(s * .28, -3.24, -.45, .35, 1.5, 0, WHITE, .02)
            self.flap("left" if s < 0 else "right", (s * 3.9, -.95, .98), (s * 6.0, -.95, .95), .22, cloth, self.shell, .05)
            np = self.spinner(s * 1.75, -1.35, .15, 1.28, 2, .08, wood, wood, .12)
            np.setH(180)
            m.bar((s * 1.75, -1.3, .15), (s * .5, .1, -.4), .025, .025, IRON)           # bicycle chain
            for z in (.45, -.25):
                np = self.paint.attachNewNode("elevator")
                np.setPos(0, 3.0, z)
                t = Mesh()
                self.wing(t, s, (0, .35, .75, 0), (1.9, .30, .65, 0), (.05, .04), cloth, 3)
                t.node(np)
                self.flaps.append((np, "left"))
        m.box(.45, .15, -.42, .45, .8, .42, IRON)       # the engine next to the pilot
        m.tube([(-.4, .03), (.4, .03)], IRON, axis="z", at=(.45, .3, 0), sides=8)
        c = Mesh()
        suit, skin = hexcol("23262c", MATT), hexcol("c98f6b", MATT)
        c.box(-.35, .0, -.45, .42, 1.1, .28, suit)      # the pilot lies on the wing
        for s in (-.12, .12):
            c.box(-.35 + s, -.85, -.5, .15, .9, .16, suit)
        c.ball(-.35, .72, -.33, .14, skin, 8, 12)
        c.ball(-.35, .70, -.27, .15, hexcol("3a2a1c", MATT), 8, 12, .7)
        c.node(self.shell)
        self.inside.append(self.shell.getChild(self.shell.getNumChildren() - 1))
        t = Mesh()
        t.box(0, 0, -.7, .02, .02, .02, WHITE)
        t.node(self.paint)


class Drone(Prop):
    name, colour, group = "MQ-9 Reaper robot plane", "Grey", "Fighter jet"
    L, R, tall, top, turn, push, push_back, tricycle = 11, .56, 1.0, 84, 42, 16, True, True
    layers = ((-.1, .6, 1.5, .7, .3, .05, 9.4),)
    motors, blades, blade, spin, nose = ((0, -5.4, .2, .4),), 3, 1.35, "8a9097", "plain"
    tail, fins, seat, roof = (.1, .9, 1.0), 0, 3.6, "none"
    missile_at, bomb_at = ((-3, .4, -.8), (3, .4, -.8)), ((-1.8, .2, -.8), (1.8, .2, -.8))

    def more(self, p, m):
        p.tube([(-1.5, .1), (0, .62), (1.3, .5), (2.0, .03)], WHITE, at=(0, 3.4, .22), sides=22)
        for s in (-1, 1):
            self.fin(p, s * .2, -3.9, 1.3, .2, 2.0, .5, .8, WHITE, s * 1.7, .07)
            for x in (3.0, 4.3):
                Fighter.missile(self, s * x, .1, -.32)
        m.ball(0, 4.3, -.62, .30, GLASS, 10, 14)


OLD = [
    prop("P-51 Mustang", "Grey", 114, 54, 23, tricycle=False, guns=wing_guns(2.2, 2.6), bomb_at=((-2, 0, -1), (2, 0, -1)), spin="b3202a"),
    prop("F4U Corsair", "Navy blue", 112, 50, 24, L=10.4, R=.72, nose="radial", blade=2.0, motors=((0, 4.6, 0, .70),), gull=.75, seat=-.9, spin="8a9097",
         layers=((-.35, 1.4, 2.6, 1.4, .1, .0, 6.2),), guns=wing_guns(2.6, 3.0, z=-.8), bomb_at=((0, 0, -1.1),)),
    prop("Mitsubishi Zero", "White", 104, 62, 20, L=9.2, R=.64, nose="radial", blades=3, motors=((0, 4.1, 0, .62),), spin="3a3c40",
         layers=((-.40, 1.3, 2.4, 1.0, .3, .09, 6.0),), guns=wing_guns(2.4)),
    prop("Messerschmitt 109", "Desert tan", 110, 56, 23, L=9.0, R=.60, blades=3, spin="2f4a2c", motors=((0, 4.2, 0, .58),), layers=((-.42, 1.3, 2.1, 1.1, .3, .10, 5.0),), guns=wing_guns(2.0)),
    prop("P-47 Thunderbolt", "Grey", 112, 48, 23, L=10.8, R=.86, tall=1.2, nose="radial", blade=2.0, motors=((0, 4.8, 0, .82),), spin="b3202a",
         layers=((-.5, 1.6, 2.9, 1.5, .4, .08, 6.2),), guns=wing_guns(2.4, 2.8), bomb_at=((-2.2, 0, -1.1), (2.2, 0, -1.1))),
    Triplane]
BOMBERS = [Fortress, DamBuster, Lancer]
CLASSIC = [
    prop("Piper Cub", "Yellow", 68, 48, 13, group="Classic", L=6.8, R=.52, tall=1.05, folds=False, blades=2, blade=1.0, nose="plain", motors=((0, 3.45, -.12, .3),), spin="b4bac1",
         layers=((.98, .9, 1.55, 1.5, 0, .012, 5.4),), tail=(1.0, .95, 1.5), seat=-.2, roof="cabin", cockpit="cabin", more=lambda self, p, m: [
             m.bar((s * .42, .3, -.35), (s * 2.6, .4, 1.0), .04, .11, WHITE) for s in (-1, 1)]),
    prop("Spirit of St. Louis", "Grey", 74, 42, 14, group="Classic", L=8.2, R=.66, tall=1.1, folds=False, blades=2, blade=1.3, nose="radial", motors=((0, 4.0, 0, .5),), spin="b4bac1",
         layers=((1.0, 1.5, 2.0, 1.9, 0, .012, 7.0),), tail=(1.1, 1.1, 1.9), seat=-.6, roof="cabin", cockpit="cabin", more=lambda self, p, m: [
             m.bar((s * .5, .7 + q, -.4), (s * 3.6, .4 + q, 1.0), .05, .14, WHITE) for s in (-1, 1) for q in (0, .7)]),
    prop("Douglas DC-3", "Grey", 82, 34, 14, group="Classic", L=19.6, R=1.2, tall=1.06, big=True, round=True, blades=3, blade=1.75, nose="plain", spin="b4bac1", windows=7,
         motors=((2.9, 5.4, -.35, .68),), layers=((-.75, 4.4, 4.4, 1.6, 2.6, .07, 14.2),), tail=(3.2, 2.8, 4.2), seat=7.2, roof="deck"),
    prop("Beechcraft King Air", "White", 92, 40, 17, group="Private jet", L=13.4, R=.82, tall=1.08, big=True, tricycle=True, blades=4, blade=1.2, nose="plain", spin="b4bac1", windows=5,
         motors=((2.5, 3.2, -.15, .42),), layers=((-.55, 1.8, 2.3, 1.0, .4, .09, 8.0),), tail=(2.7, 1.9, 2.8), seat=4.0, roof="deck"),
    Flyer]

for cls, words in ((Fighter, "Fighter jet"), (Falcon, "Fighter jet"), (TankBuster, "Fighter jet"), (Blackbird, "Fighter jet"), (Bomber, "Bomber"), (Stratofortress, "Bomber"),
                   (Galaxy, "Giant"), (Cargo, "Army transport"), (Warbird, "Old warplane")):
    cls.group = words
Supersonic.group = "Airliner"

HANGAR = [Trainer, *CLASSIC[:3], Flyer, Biplane,
          B737, A320, B787, B777, A350, B747, A380, Supersonic, *AIRLINERS,
          Legacy, *PRIVATE, CLASSIC[3],
          Fighter, Falcon, *FIGHTERS, TankBuster, Blackbird, Drone,
          Bomber, Stratofortress, *BOMBERS,
          Galaxy, *GIANTS, Cargo, *HAULERS,
          Warbird, *OLD, Shuttle, RocketPlane]
# where each kind starts, for the TAB key
GROUPS = [i for i, c in enumerate(HANGAR) if not i or c.group != HANGAR[i - 1].group]
assert len({c.name for c in HANGAR}) == len(HANGAR)
FIRST = HANGAR.index(B737)
speeds.fit(HANGAR)
