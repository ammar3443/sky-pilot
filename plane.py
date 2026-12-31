"""The aeroplane: body, moving parts, pilot and cockpit. Nose points along +y, up is +z."""
import math

from panda3d.core import NodePath, TransparencyAttrib

from shapes import Mesh, hexcol

WHITE = hexcol("ffffff")
CREAM = hexcol("fff3d6")
DARK = hexcol("2b2f3a")
GREY = hexcol("8d97a5")
WOOD = hexcol("8a5230")
YELLOW = hexcol("ffc928")
SKIN = hexcol("e0a37c")
LEATHER = hexcol("6b3f26")

WHEEL_HEIGHT = 1.62     # from the middle of the plane down to the ground
PAINTS = [("Red", (0.90, 0.16, 0.14, 1)), ("Blue", (0.12, 0.42, 0.90, 1)),
          ("Green", (0.10, 0.62, 0.30, 1)), ("Orange", (1.0, 0.48, 0.08, 1)),
          ("Purple", (0.52, 0.25, 0.80, 1)), ("Pink", (0.98, 0.36, 0.62, 1)),
          ("Silver", (0.62, 0.68, 0.76, 1)), ("Black", (0.24, 0.26, 0.32, 1)),
          ("Army green", (0.40, 0.47, 0.28, 1))]


def star(mesh, x, y, z, r, col, up=1):
    pts = []
    for i in range(10):
        a, q = math.pi / 2 + i * math.pi / 5, r if i % 2 == 0 else r * .42
        pts.append((x + math.cos(a) * q, y + math.sin(a) * q, z))
    for i in range(10):
        mesh.tri((x, y, z), pts[i], pts[(i + 1) % 10], col, (x, y, z - up))


class Plane:
    """The little propeller plane. The other aircraft (jets.py) build on this one."""
    name, colour = "Propeller plane", 0
    wheel = WHEEL_HEIGHT                    # from the middle of the plane down to the ground
    top, turn, push, far = 78, 42, 15, 17   # top speed, turning, acceleration, chase camera distance
    span, length, sweep, reach = 5.5, 8, .8, 0
    size = 1.0
    eye = (0, -.55, 1.42)
    cockpit_style = "classic"
    jet_sound = False
    # camera name: (where it sits, what it looks at)
    spots = {"Wing": ((-7.6, -4.2, 2.3), (0, 1.0, 0)), "Nose": ((0, 1.0, 1.55), (0, 9, .55)),
             "Tail": ((0, -6.6, 2.9), (0, 3, .3)), "Wheels": ((2.7, -2.6, -.75), (.1, 2.6, -.95)),
             "Front": ((2.6, 9.5, 1.6), (0, 0, .2))}

    def __init__(self, parent):
        self.root = parent.attachNewNode("plane")
        self.paint = self.root.attachNewNode("paint")   # everything that takes the chosen colour
        self.flaps, self.props, self.flames, self.hide_inside = [], [], [], []
        self.gear = self.scarf = None
        self.gear_up = 0.0
        self._build()

    def _build(self):
        self._body()
        self._moving_parts()
        self._pilot()
        self._cockpit()
        self.hide_inside += [self.pilot, self.scarf, self.screen]

    def set_paint(self, i):
        self.paint.setColorScale(*PAINTS[i][1])

    def camera_spot(self, name):
        if name == "Cockpit":
            x, y, z = self.eye
            return self.eye, (x, y + 3.15, z - .47)
        if name in self.spots:
            return [tuple(v * self.size for v in p) for p in self.spots[name]]
        return None, None

    def _disc(self, parent, radius):
        """See-through blur of a spinning propeller."""
        disc = Mesh()
        for k in range(32):
            a, c = 2 * math.pi * k / 32, 2 * math.pi * (k + 1) / 32
            disc.tri((0, .1, 0), (math.cos(a) * radius, .1, math.sin(a) * radius),
                     (math.cos(c) * radius, .1, math.sin(c) * radius), (240, 235, 220, 255))
        np = disc.node(parent)
        np.setTwoSided(True)
        np.setLightOff()
        np.setTransparency(TransparencyAttrib.MAlpha)
        np.setDepthWrite(False)
        np.setBin("fixed", 10)
        return np

    def _body(self):
        m = Mesh()
        m.tube([(-4.3, .12, .28), (-3.2, .36, .18), (-1.6, .66, .04), (-.2, .82, 0),
                (1.2, .86, 0), (2.4, .82, 0)], WHITE, sides=20)
        for s in (-1, 1):       # wings
            m.hexa([(s * .5, -.62, -.52), (s * .5, 1.35, -.52), (s * 5.4, .95, -.16), (s * 5.4, -.32, -.16)],
                   [(s * .5, -.62, -.40), (s * .5, 1.25, -.24), (s * 5.4, .85, 0), (s * 5.4, -.32, -.08)], WHITE)
        for s in (-1, 1):       # tail wings
            m.hexa([(s * .1, -4.0, .30), (s * .1, -3.0, .30), (s * 1.9, -3.4, .30), (s * 1.9, -4.0, .30)],
                   [(s * .1, -4.0, .40), (s * .1, -3.0, .40), (s * 1.9, -3.4, .38), (s * 1.9, -4.0, .38)], WHITE)
        m.hexa([(-.06, -4.0, .4), (.06, -4.0, .4), (.06, -2.8, .4), (-.06, -2.8, .4)],
               [(-.04, -4.0, 1.75), (.04, -4.0, 1.75), (.04, -3.6, 1.75), (-.04, -3.6, 1.75)], WHITE)
        m.node(self.paint)

        d = Mesh()
        d.tube([(2.4, .84), (3.15, .72), (3.3, .55), (3.3, .02)], [CREAM, CREAM, DARK], sides=20)
        for s in (-1, 1):
            star(d, s * 3.7, .3, .0, .42, WHITE)
            d.hexa([(s * 5.4, -.32, -.17), (s * 5.4, .95, -.17), (s * 5.6, .6, -.12), (s * 5.6, -.2, -.12)],
                   [(s * 5.4, -.32, -.07), (s * 5.4, .85, .01), (s * 5.6, .6, -.04), (s * 5.6, -.2, -.04)], CREAM)
            for y in (2.75, 3.0):   # exhaust pipes
                d.box(s * .78, y, -.25, .22, .12, .12, DARK)
            # landing gear
            d.hexa([(s * 1.0, .85, -1.25), (s * 1.12, .85, -1.25), (s * 1.12, 1.05, -1.25), (s * 1.0, 1.05, -1.25)],
                   [(s * .7, .75, -.45), (s * .9, .75, -.45), (s * .9, 1.1, -.45), (s * .7, 1.1, -.45)], CREAM)
            d.tube([(-.13, .02), (-.13, .38), (.13, .38), (.13, .02)], DARK, axis="x",
                   at=(s * 1.18, .95, -1.24), smooth=False)
            d.tube([(-.15, .02), (-.15, .17), (.15, .17), (.15, .02)], YELLOW, axis="x",
                   at=(s * 1.18, .95, -1.24), smooth=False)
        d.box(0, -3.6, -.2, .08, .1, .5, GREY)
        d.tube([(-.06, .02), (-.06, .16), (.06, .16), (.06, .02)], DARK, axis="x", at=(0, -3.65, -.45), smooth=False)
        # cockpit rim
        d.tube([(.74, .62), (.86, .62), (.86, .5), (.74, .5)], LEATHER, axis="z", at=(0, -.35, 0), sides=20)
        d.node(self.root)

    def _hinge(self, x, y, z, build):
        """A part that swings about its front edge."""
        np = self.paint.attachNewNode("hinge")
        np.setPos(x, y, z)
        m = Mesh()
        build(m)
        m.node(np)
        return np

    def _moving_parts(self):
        def aileron(s):
            return lambda m: m.hexa(
                [(-s * 1.1, -.45, -.05), (-s * 1.1, 0, -.05), (s * 1.1, 0, .08), (s * 1.1, -.35, .08)],
                [(-s * 1.1, -.45, -.01), (-s * 1.1, 0, .06), (s * 1.1, 0, .15), (s * 1.1, -.35, .12)], CREAM)
        self.aileron_l = self._hinge(-4.1, -.42, -.24, aileron(-1))
        self.aileron_r = self._hinge(4.1, -.42, -.24, aileron(1))
        self.elevator = self._hinge(0, -4.02, .35, lambda m: m.hexa(
            [(-1.85, -.5, -.03), (1.85, -.5, -.03), (1.85, 0, -.05), (-1.85, 0, -.05)],
            [(-1.85, -.5, .01), (1.85, -.5, .01), (1.85, 0, .05), (-1.85, 0, .05)], CREAM))
        self.rudder = self._hinge(0, -4.02, .45, lambda m: m.hexa(
            [(-.03, -.6, 0), (.03, -.6, 0), (.05, 0, 0), (-.05, 0, 0)],
            [(-.03, -.4, 1.28), (.03, -.4, 1.28), (.04, 0, 1.28), (-.04, 0, 1.28)], CREAM))

        self.prop = self.root.attachNewNode("prop")
        self.prop.setPos(0, 3.42, 0)
        m = Mesh()
        m.tube([(-.12, .3), (.15, .24), (.42, .02)], YELLOW)
        self.blades = self.prop.attachNewNode("blades")
        b = Mesh()
        for s in (-1, 1):
            b.hexa([(-.12, -.05, s * .15), (.12, .02, s * .15), (.12, .06, s * .15), (-.12, 0, s * .15)],
                   [(-.16, -.05, s * 1.3), (.16, .02, s * 1.3), (.16, .06, s * 1.3), (-.16, 0, s * 1.3)], WOOD)
        b.node(self.blades)
        m.node(self.prop)
        self.props.append((self.prop, self._disc(self.prop, 1.32)))
        self.flaps += [(self.aileron_l, "left"), (self.aileron_r, "right"), (self.elevator, "up"),
                       (self.rudder, "rudder")]

    def _pilot(self):
        m = Mesh()
        m.ball(0, -.45, .82, .34, LEATHER, squash=.8)
        m.ball(0, -.42, 1.28, .25, SKIN)
        m.ball(0, -.46, 1.33, .27, LEATHER)
        m.box(0, -.2, 1.34, .36, .1, .13, DARK)
        for s in (-1, 1):
            m.box(s * .09, -.14, 1.34, .13, .04, .09, hexcol("9fe3ff"))
        m.node(self.root).setName("pilot")
        self.pilot = self.root.find("pilot")
        # scarf that trails behind
        self.scarf = self.root.attachNewNode("scarf")
        self.scarf.setPos(0, -.62, 1.1)
        s = Mesh()
        s.box(0, -.45, 0, .16, .9, .04, YELLOW)
        s.node(self.scarf)
        w = Mesh()      # little windscreen in front of the pilot
        w.quad((-.42, .42, .78), (.42, .42, .78), (.34, .2, 1.2), (-.34, .2, 1.2), hexcol("c9f1ff"))
        self.screen = w.node(self.root)
        self.screen.setTwoSided(True)
        self.screen.setTransparency(TransparencyAttrib.MAlpha)
        self.screen.setAlphaScale(.45)

    def _cockpit(self):
        """Only shown in the cockpit view: dashboard, dials and steering wheel."""
        self.cockpit = self.root.attachNewNode("cockpit")
        # The parts below are laid out round the propeller plane's seat, then moved to this plane's seat.
        self.cockpit.setPos(self.eye[0], self.eye[1] + .55, self.eye[2] - 1.42)
        style = self.cockpit_style
        classic = style == "classic"
        panel, trim = (WOOD, LEATHER) if classic else (hexcol("59637a"), hexcol("39415a"))
        frame = CREAM if classic else hexcol("4b556b")
        m = Mesh()
        m.hexa([(-.72, .52, .5), (.72, .52, .5), (.72, .75, .5), (-.72, .75, .5)],
               [(-.60, .52, 1.10), (.60, .52, 1.10), (.60, .75, 1.13), (-.60, .75, 1.13)], panel)
        m.box(0, .5, 1.115, 1.26, .1, .05, trim)
        if style == "jet":      # wide flight deck with big windows, screens and buttons
            for s in (-1, 1):
                m.box(s * 1.12, .62, .8, .9, .2, .6, panel)
                m.box(s * 1.1, .5, 1.115, .95, .1, .05, trim)
                m.box(s * .86, .51, .94, .36, .02, .26, DARK)
                m.box(s * .86, .497, .92, .30, .01, .10, hexcol("3f9b57" if s < 0 else "2f7fd0"))
                m.box(s * .86, .495, .99, .30, .01, .02, WHITE)
                for k in range(4):
                    for r in range(2):
                        m.box(s * (1.13 + k * .09), .505, .90 + r * .09, .05, .03, .05,
                              hexcol(("ff5b4d", "ffc928", "5fd37a", "37b6ff")[(k + r) % 4]))
                m.hexa([(s * .62, .72, 1.1), (s * .68, .72, 1.1), (s * .68, .78, 1.1), (s * .62, .78, 1.1)],
                       [(s * .54, .5, 1.9), (s * .60, .5, 1.9), (s * .60, .56, 1.9), (s * .54, .56, 1.9)], frame)
                m.box(s * 1.55, .3, 1.2, .08, .9, 1.6, frame)
            m.box(0, .3, 1.95, 3.2, .7, .12, frame)
        else:
            for s in (-1, 1):
                m.hexa([(s * .72, -1.2, .5), (s * .82, -1.2, .5), (s * .82, .7, .5), (s * .72, .7, .5)],
                       [(s * .70, -1.2, .84), (s * .80, -1.2, .84), (s * .68, .7, .96), (s * .60, .7, .96)], trim)
                m.hexa([(s * .60, .62, 1.1), (s * .64, .62, 1.1), (s * .64, .66, 1.1), (s * .60, .66, 1.1)],
                       [(s * .50, .52, 1.62), (s * .54, .52, 1.62), (s * .54, .56, 1.62), (s * .50, .56, 1.62)], frame)
            m.box(0, .54, 1.63, 1.08, .04, .04, frame)
        if style == "fighter":  # green aiming lights on the glass
            g, green = Mesh(), hexcol("4dff88")
            for s in (-1, 1):
                g.box(s * .13, .6, 1.36, .12, .004, .006, green)
                g.box(s * .24, .6, 1.36, .006, .004, .22, green)
                for k in range(5):
                    g.box(s * .225, .6, 1.27 + k * .045, .03, .004, .005, green)
            g.node(self.cockpit).setLightOff()
            r = Mesh()
            r.torus(.035, .003, [green], sides=20, ring=4)
            ring = r.node(self.cockpit)
            ring.setPos(0, .6, 1.36)
            ring.setLightOff()
        self.needles = []
        for x, col in ((-.38, "ff5b4d"), (0, "ffc928"), (.38, "37b6ff")):
            m.tube([(.49, .02), (.49, .145), (.53, .145)], CREAM, at=(x, 0, .94), sides=28, smooth=False)
            m.tube([(.482, .01), (.482, .125), (.50, .125)], DARK, at=(x, 0, .94), sides=28, smooth=False)
            for k in range(9):
                a = math.radians(-120 + 30 * k)
                m.box(x + math.sin(a) * .105, .478, .94 + math.cos(a) * .105, .016, .006, .016, CREAM)
            n = self.cockpit.attachNewNode("needle")
            n.setPos(x, .47, .94)
            q = Mesh()
            q.hexa([(-.016, 0, -.02), (.016, 0, -.02), (.016, .006, -.02), (-.016, .006, -.02)],
                   [(-.005, 0, .1), (.005, 0, .1), (.005, .006, .1), (-.005, .006, .1)], hexcol(col))
            q.node(n)
            self.needles.append(n)
        m.node(self.cockpit)
        self.wheel_np = self.cockpit.attachNewNode("wheel")
        self.wheel_np.setPos(0, .28, .79)
        w = Mesh()
        w.torus(.17, .022, [DARK], sides=28)
        w.box(0, 0, 0, .32, .03, .04, GREY)
        w.ball(0, 0, 0, .05, YELLOW)
        w.node(self.wheel_np)
        self.cockpit.hide()

    def show_inside(self, inside):
        for part in self.hide_inside:
            part.hide() if inside else part.show()
        self.cockpit.show() if inside else self.cockpit.hide()

    def animate(self, t, dt, steer, lift, throttle, speed, height, heading):
        for np, disc in self.props:
            np.setR(np.getR() + (300 + 1500 * throttle) * dt)
            if disc:
                disc.setAlphaScale(.08 + .22 * min(1, throttle * 2))
        ease = min(1, dt * 8)
        goals = {"left": steer * 25, "right": -steer * 25, "up": -lift * 25, "rudder": steer * 22}
        for np, kind in self.flaps:
            if kind == "rudder":
                np.setH(np.getH() + (goals[kind] - np.getH()) * ease)
            else:
                np.setP(np.getP() + (goals[kind] - np.getP()) * ease)
        self.wheel_np.setR(self.wheel_np.getR() + (steer * 60 - self.wheel_np.getR()) * ease)
        self.wheel_np.setY(.28 - lift * .05)
        if self.scarf:
            self.scarf.setHpr(math.sin(t * 9) * 10, 8 + math.sin(t * 13) * 7, 0)
        for f in self.flames:
            f.setSy(max(.05, throttle * 1.1 - .1) * (1 + .15 * math.sin(t * 47)))
        if self.gear:       # wheels fold away in the air and come out again near the ground
            goal = 1.0 if height > 28 else 0.0
            self.gear_up += max(-dt, min(dt, goal - self.gear_up))
            self.gear.setZ(self.gear_up * self.wheel / self.size * .62)
            self.gear.hide() if self.gear_up > .98 else self.gear.show()
        self.needles[0].setR(-120 + 240 * min(1, speed / self.top))
        self.needles[1].setR(-120 + 240 * min(1, height / 500))
        self.needles[2].setR(heading)


def make_shadow(parent, craft):
    m = Mesh()
    col = (0, 0, 0, 255)
    n, w = craft.length / 2, craft.length * .055 + .2
    m.quad((-w, -n, .01), (w, -n, .01), (w, n * .85, .01), (-w, n * .85, .01), col)
    for s in (-1, 1):
        root, tip, up = craft.length * .11, craft.length * .06, (0, 0, -5)
        m.quad((0, root - .4, 0), (s * craft.span, root - craft.sweep, 0),
               (s * craft.span, root - craft.sweep - tip, 0), (0, root - 2.4 * root, 0), col, up)
        m.quad((0, -n * .74, .02), (s * craft.span * .36, -n * .9, .02), (s * craft.span * .36, -n, .02),
               (0, -n, .02), col, up)
    np = NodePath("shadow")
    np.reparentTo(parent)
    m.node(np)
    np.setLightOff()
    np.setColor(0, 0, 0, 1)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setDepthWrite(False)
    np.setDepthOffset(3)
    np.setBin("fixed", 5)
    return np
