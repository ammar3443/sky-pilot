"""The inside of the plane: roof, windows, dials, screens and controls you can click.

The pilot's eye is at 0,0,0, looking along +y. Sizes are in metres.
"""
import math
import random

from panda3d.core import NodePath, TextNode, TransparencyAttrib, Vec3

import shaders
from people import Body, person
from shapes import GLASSY, MATT, METAL, Mesh, hexcol

BLACK = hexcol("17181a", MATT)
TRIM = hexcol("26282b", MATT)
GREY = hexcol("565c63")
ROOF = hexcol("8d8f8b", MATT)
FRAME = hexcol("44494f")
STEEL = hexcol("b8bdc3", METAL)
WOOD = hexcol("5c3a21")
LEATHER = hexcol("4a2f1f", MATT)
GREEN = hexcol("4a5a44")

# what each control does, for the label when you point at it
WORDS = {"engine": "Engine (E)", "lights": "Lights (L)", "brake": "Brakes (B)", "pilot": "Autopilot (P)",
         "sign": "Seat belt sign", "gear": "Wheels up / down (G)", "flaps": "Flaps (F)", "throttle": "Throttle: drag up or down"}


class Cockpit:
    def __init__(self, room, tex, font, style):
        self.style, self.tex, self.font = style, tex, font
        self.root = room.attachNewNode("cockpit")
        self.speed_face, self.top = None, 350
        self.controls = []      # (action, node to aim at, how close the mouse must be)
        self.lamps, self.needles, self.words, self.horizons, self.levers = [], [], [], [], {}
        self.body = Mesh()
        getattr(self, "_" + style)()
        self.body.node(self.root, "body")
        self._alarm({"deck": (-.17, .66, -.142), "cabin": (-.20, .66, -.148), "fighter": (-.20, .63, -.158),
                     "warbird": (-.14, .64, -.155), "open": (-.17, .68, -.165)}[style])
        self.roof = {"deck": (.92, .84, .40, 1), "cabin": (.62, .80, .36, 1)}.get(style, (0, 0, 0, 0))
        self.root.setShaderInput("roof", self.roof)

    def _alarm(self, at):
        """Red light on top of the panel that says what is wrong."""
        np = self.root.attachNewNode("alarm")
        np.setPos(*at)
        m = Mesh()
        m.box(0, .012, 0, .128, .02, .034, BLACK)
        m.node(np)
        g = Mesh()
        g.box(0, 0, 0, .118, .006, .026, hexcol("ffffff"))
        self.alarm = g.node(np)
        self.alarm.setShaderInput("look", (4, 0, 0, 0))
        self.alarm_words = self.text(np, 0, -.006, .019)

    # ---------- small parts ----------

    def text(self, parent, x, z, size, words="", align=TextNode.ACenter, colour=(.92, .94, .95, 1), y=-.004):
        t = TextNode("words")
        if self.font:
            t.setFont(self.font)
        t.setText(words)
        t.setAlign(align)
        t.setTextColor(*colour)
        np = parent.attachNewNode(t)
        np.setPos(x, y, z)
        np.setScale(size)
        np.setShaderOff(5)
        np.setDepthOffset(2)
        np.setTransparency(TransparencyAttrib.MAlpha)
        return t

    def panel(self, y=.74, z=-.35, tilt=-14):
        """The board that holds the instruments. Children are placed by x and z on its face."""
        np = self.root.attachNewNode("panel")
        np.setPos(0, y, z)
        np.setP(tilt)
        return np

    def dial(self, parent, name, x, z, r, needle="f4f4f0"):
        m = Mesh()
        m.tube([(-.012, r * 1.02), (-.012, r * 1.13), (.02, r * 1.13)], hexcol("3a3d42", METAL), sides=32, smooth=False)
        holder = parent.attachNewNode("dial")
        holder.setPos(x, -.008, z)
        m.node(holder)
        f = Mesh()
        for k in range(40):
            a, b = math.tau * k / 40, math.tau * (k + 1) / 40
            f.tri((0, 0, 0), (math.cos(a) * r, 0, math.sin(a) * r), (math.cos(b) * r, 0, math.sin(b) * r), BLACK, (0, 1, 0))
        face = f.node(holder)
        face.setShaderInput("look", (1 if name != "horizon" else 2, 1, 0, 0))
        face.setShaderInput("box", (-r, -r, r, r))
        if name == "horizon":
            self.horizons.append(face)
            return
        face.setShaderInput("decalTex", self.tex("dial_%s.png" % name))
        if name == "speed":
            self.speed_face = face
        if name == "compass":
            self.needles.append((name, face))
            q = Mesh()
            q.hexa([(-.004, -.006, -r * .4), (.004, -.006, -r * .4), (.004, -.003, -r * .4), (-.004, -.003, -r * .4)],
                   [(-.001, -.006, r * .55), (.001, -.006, r * .55), (.001, -.003, r * .55), (-.001, -.003, r * .55)], hexcol("ffb020"))
            q.node(holder)
            return
        for part, long, wide in (((name, .86, .05),) if name != "alt" else (("alt", .86, .05), ("alt10", .55, .08))):
            q = Mesh()
            q.hexa([(-r * wide, -.007, -r * .18), (r * wide, -.007, -r * .18), (r * wide, -.004, -r * .18), (-r * wide, -.004, -r * .18)],
                   [(-r * .012, -.007, r * long), (r * .012, -.007, r * long), (r * .012, -.004, r * long), (-r * .012, -.004, r * long)], hexcol(needle))
            q.tube([(-.012, r * .02), (-.012, r * .11), (-.002, r * .11)], BLACK, sides=16, smooth=False)
            self.needles.append((part, q.node(holder)))

    def screen(self, parent, kind, x, z, w, h):
        """kind: horizon, map or engine."""
        np = parent.attachNewNode("screen")
        np.setPos(x, -.01, z)
        m = Mesh()
        b = .012
        for s in (-1, 1):
            m.box(s * (w / 2 + b / 2), 0, 0, b, .016, h + 2 * b, BLACK)
            m.box(0, 0, s * (h / 2 + b / 2), w, .016, b, BLACK)
        for k in range(6):
            m.box((k - 2.5) * w / 6.5, -.010, -h / 2 - b * .5, .014, .006, .007, hexcol("6b7077"))
        m.node(np)
        g = Mesh()
        g.quad((-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2), BLACK, (0, 1, 0))
        face = g.node(np)
        face.setShaderInput("look", ({"horizon": 2, "map": 3, "engine": 5}[kind], 2.0 if kind == "engine" else w / h, 0, 0))
        face.setShaderInput("box", (-w / 2, -h / 2, w / 2, h / 2))
        if kind == "engine":
            self.engine_face = face
            self.words.append(("power", self.text(np, 0, h * .36, h * .10)))
            self.words.append(("flaps", self.text(np, -w * .25, -h * .22, h * .085)))
            self.words.append(("gear", self.text(np, w * .25, -h * .22, h * .085)))
        elif kind == "horizon":
            self.horizons.append(face)
            self.text(np, -w * .405, h * .36, h * .07, "KM/H")
            self.text(np, w * .405, h * .36, h * .07, "M")
            self.words.append(("speed", self.text(np, -w * .405, -h * .03, h * .115)))
            self.words.append(("height", self.text(np, w * .405, -h * .03, h * .115)))
            self.words.append(("heading", self.text(np, 0, -h * .45, h * .10)))
        else:
            self.words.append(("heading", self.text(np, 0, h * .38, h * .09)))

    def switch(self, parent, action, x, z, label, big=1.0):
        np = parent.attachNewNode("switch")
        np.setPos(x, -.004, z)
        m = Mesh()
        m.box(0, 0, 0, .042 * big, .008, .046 * big, BLACK)
        m.tube([(-.010, .008 * big), (.0, .009 * big)], STEEL, sides=12, smooth=False)
        m.node(np)
        arm = np.attachNewNode("arm")
        a = Mesh()
        a.tube([(0, .0035 * big), (.020 * big, .0052 * big), (.026 * big, .003 * big)], STEEL, axis="z", sides=10, smooth=False)
        a.node(arm)
        lamp = np.attachNewNode("lamp")
        l = Mesh()
        l.box(0, -.006, .031 * big, .026 * big, .006, .009 * big, hexcol("ffffff"))
        l.node(lamp)
        lamp.setShaderInput("look", (4, 0, 0, 0))
        self.text(np, 0, -.041 * big, .0135 * big, label)
        self.lamps.append((action, arm, lamp))
        self.controls.append((action, np, .034 * big))

    def lever(self, action, x, y, z, long, knob, twin=False):
        """A lever that swings forward and back in a slot."""
        base = Mesh()
        base.box(0, 0, -.01, .085 if twin else .055, .16, .03, TRIM)
        base.box(0, 0, .006, .012, .13, .004, BLACK)
        b = base.node(self.root)
        b.setPos(x, y, z)
        arm = self.root.attachNewNode("lever")
        arm.setPos(x, y, z - .05)
        m = Mesh()
        for s in ((-1, 1) if twin else (0,)):
            m.bar((s * .018, 0, 0), (s * .018, 0, long), .010, .014, STEEL)
            if action == "flaps":
                m.box(s * .018, 0, long + .006, .046, .016, .02, knob)
            else:
                m.ball(s * .018, 0, long + .008, .017, knob, 8, 12, .85)
        m.node(arm)
        tip = arm.attachNewNode("tip")
        tip.setPos(0, 0, long)
        self.levers[action] = arm
        self.controls.append((action, tip, .05))
        self.text(self.root, x, z - .035, .015, "POWER" if action == "throttle" else "FLAPS", y=y - .09)

    def gear_lever(self, parent, x, z):
        np = parent.attachNewNode("gear")
        np.setPos(x, -.01, z)
        m = Mesh()
        m.box(0, .004, 0, .05, .01, .15, BLACK)
        m.box(0, -.002, 0, .010, .006, .12, hexcol("050505"))
        m.node(np)
        arm = np.attachNewNode("arm")
        a = Mesh()
        a.bar((0, 0, 0), (0, -.045, 0), .010, .010, STEEL)
        a.tube([(-.011, .004), (-.011, .021), (.011, .021), (.011, .004)], hexcol("e9e9e4"), axis="x", at=(0, -.05, 0), sides=18, smooth=False)
        a.node(arm)
        self.levers["gear"] = arm
        self.text(np, 0, .085, .0145, "WHEELS")
        self.gear_lamps = []
        for lx, lz in ((0, -.092), (-.017, -.112), (.017, -.112)):
            l = Mesh()
            l.box(lx, -.004, lz, .013, .006, .013, hexcol("ffffff"))
            q = l.node(np)
            q.setShaderInput("look", (4, 0, 0, 0))
            self.gear_lamps.append(q)
        self.controls.append(("gear", arm, .055))

    def yoke(self, x, y, z, colour=BLACK, moving=True):
        np = self.root.attachNewNode("yoke")
        np.setPos(x, y, z)
        m = Mesh()
        m.tube([(0, .014), (.22, .014)], STEEL, sides=12)
        m.box(0, 0, 0, .07, .035, .045, colour)
        for s in (-1, 1):
            pts = [(s * .03, 0, -.005), (s * .10, 0, -.018), (s * .128, 0, .02), (s * .122, 0, .085), (s * .098, 0, .105)]
            for a, b in zip(pts, pts[1:]):
                m.bar(a, b, .022, .026, colour)
            m.box(s * .10, -.014, .098, .012, .01, .012, hexcol("c23a2c"))
        m.node(np)
        if moving:
            self.levers["yoke"] = np
            self.yoke_y = y
        return np

    def stick(self, x, y, z, long=.24):
        np = self.root.attachNewNode("stick")
        np.setPos(x, y, z)
        m = Mesh()
        m.tube([(0, .011), (long * .6, .011)], STEEL, axis="z", sides=12)
        m.tube([(long * .55, .017), (long * .8, .020), (long, .023), (long + .02, .008)], BLACK, axis="z", sides=14)
        m.box(0, -.018, long * .92, .012, .01, .014, hexcol("c23a2c"))
        m.node(np)
        self.levers["stick"] = np

    def buttons(self, parent, x, z, across, down, step=.030):
        """Rows of small push buttons that are just for show."""
        m = Mesh()
        cols = ["d9dbd6", "d9dbd6", "e0a92a", "d9dbd6", "4b8fd0", "d9dbd6", "57b36a", "c6493a"]
        for i in range(across):
            for j in range(down):
                m.box(x + (i - (across - 1) / 2) * step, -.006, z + (j - (down - 1) / 2) * step, step * .62, .010, step * .52,
                      hexcol(cols[(i * 5 + j * 3 + i * j) % 8]))
        m.node(parent)

    def seat(self, x, y=-.12):
        m = self.body
        m.box(x, y - .1, -.72, .5, .55, .12, LEATHER)
        m.box(x, y - .38, -.36, .5, .12, .75, LEATHER)

    def floor(self, x0, x1, deep, front, back=-1.25, side=GREY, mat="3b3f44", at=0.0, legs="33415c"):
        """The floor with a rubber mat, closed walls round your feet, pedals, and your own legs. at: where the pilot sits."""
        m, mid, wide = self.body, (x0 + x1) / 2, x1 - x0
        m.box(mid, (front + back) / 2, deep - .03, wide + .1, front - back + .1, .06, TRIM)
        for k in range(int((front - back - .1) / .06)):         # ribs of the mat
            m.box(mid, back + .08 + k * .06, deep + .006, wide - .06, .036, .014, hexcol(mat, MATT))
        m.box(mid, front, deep / 2 - .30, wide + .1, .05, -deep - .50, side)
        for s, x in ((-1, x0), (1, x1)):
            m.box(x, (front + back) / 2, (deep - .55) / 2, .05, front - back, -deep - .5, side)
        m.box(mid, back, deep / 2 - .1, wide + .1, .05, -deep + .1, side)
        for s in (-1, 1):       # rudder pedals
            x = at + s * .13
            m.bar((x, front - .02, deep + .34), (x, front - .16, deep + .16), .03, .03, STEEL)
            m.hexa([(x - .055, front - .20, deep + .08), (x + .055, front - .20, deep + .08), (x + .055, front - .17, deep + .07), (x - .055, front - .17, deep + .07)],
                   [(x - .055, front - .14, deep + .25), (x + .055, front - .14, deep + .25), (x + .055, front - .11, deep + .24), (x - .055, front - .11, deep + .24)], hexcol("8b9097", METAL))
            # legs and shoes
            cloth, shoe, knee = hexcol(legs, MATT), hexcol("1b1a1a", MATT), (at + s * .15, .30, -.56)
            foot = (x, front - .27, deep + .13)
            m.bar((at + s * .10, -.12, -.60), knee, .15, .14, cloth)
            m.ball(*knee, .078, cloth, 7, 10)
            m.bar(knee, foot, .11, .11, cloth)
            m.bar((x, front - .33, deep + .07), (x, front - .17, deep + .16), .095, .07, shoe)

    # ---------- the kinds of cockpit ----------

    def _deck(self):
        """Airliner flight deck: big screens, two steering yokes and a roof panel."""
        m = self.body
        m.hexa([(-.95, .60, -.19), (.95, .60, -.19), (.95, 1.05, -.21), (-.95, 1.05, -.21)],
               [(-.95, .63, -.165), (.95, .63, -.165), (.93, 1.05, -.19), (-.93, 1.05, -.19)], BLACK)
        m.hexa([(-.95, .62, -.62), (.95, .62, -.62), (.95, .95, -.62), (-.95, .95, -.62)],
               [(-.95, .745, -.19), (.95, .745, -.19), (.95, .95, -.19), (-.95, .95, -.19)], GREY)
        p = self.panel(.688, -.36, -16)
        for kind, x in (("horizon", -.49), ("map", -.21), ("engine", .07), ("map", .36)):
            self.screen(p, kind, x, .038, .25, .175)
        for k, (action, label) in enumerate((("engine", "ENGINE"), ("lights", "LIGHTS"), ("brake", "BRAKE"), ("pilot", "AUTOPILOT"), ("sign", "BELTS"))):
            self.switch(p, action, -.52 + k * .092, -.100, label, .8)
        self.gear_lever(p, .565, .02)
        self.buttons(p, -.675, .02, 2, 6)
        # throttle box between the seats
        m.box(.30, .40, -.52, .26, .46, .20, GREY)
        self.lever("throttle", .25, .50, -.41, .15, hexcol("e6e6e0"), True)
        self.lever("flaps", .37, .50, -.41, .13, hexcol("d8d8d2"))
        self.yoke(-.02, .47, -.47)
        self.yoke(.66, .50, -.47, moving=False)
        # window frames
        for s in (-1, 1):
            m.bar((s * .52, 1.0, -.20), (s * .40, .84, .31), .05, .06, FRAME)
            m.bar((s * .93, .60, -.18), (s * .78, .55, .36), .06, .08, FRAME)
            m.bar((s * .95, .05, -.18), (s * .82, .05, .40), .06, .10, FRAME)
            m.bar((s * .95, -.60, -.18), (s * .82, -.60, .42), .06, .12, FRAME)
            m.hexa([(s * .95, -1.2, -.95), (s * 1.02, -1.2, -.95), (s * 1.02, 1.0, -.95), (s * .95, 1.0, -.95)],
                   [(s * .93, -1.2, -.16), (s * 1.02, -1.2, -.16), (s * 1.02, 1.0, -.16), (s * .93, 1.0, -.16)], GREY)
            m.hexa([(s * .80, -1.2, .36), (s * .92, -1.2, .36), (s * .92, .58, .34), (s * .80, .58, .34)],
                   [(s * .60, -1.2, .55), (s * .70, -1.2, .60), (s * .60, .58, .52), (s * .50, .58, .47)], ROOF)
        m.bar((-.03, 1.03, -.20), (0, .84, .32), .04, .05, FRAME)
        m.bar((-.80, .58, .335), (-.40, .84, .315), .07, .07, FRAME)
        m.bar((.80, .58, .335), (.40, .84, .315), .07, .07, FRAME)
        m.bar((-.42, .84, .315), (.42, .84, .315), .07, .07, FRAME)
        m.hexa([(-.80, .58, .345), (.80, .58, .345), (.42, .86, .33), (-.42, .86, .33)],
               [(-.60, .50, .49), (.60, .50, .49), (.42, .90, .37), (-.42, .90, .37)], ROOF)
        m.hexa([(-.62, -1.2, .50), (.62, -1.2, .50), (.62, .55, .46), (-.62, .55, .46)],
               [(-.62, -1.2, .56), (.62, -1.2, .56), (.62, .55, .52), (-.62, .55, .52)], ROOF)
        # overhead panel, for when you look up
        o = self.root.attachNewNode("overhead")
        o.setPos(0, .42, .405)
        o.setP(62)
        q = Mesh()
        q.box(0, .02, 0, .62, .03, .36, GREY)
        q.node(o)
        for k, (action, label) in enumerate((("engine", "START"), ("lights", "LIGHTS"), ("sign", "BELTS"))):
            self.switch(o, action, -.20 + k * .20, .12, label)
        self.buttons(o, -.15, -.01, 8, 3)
        self.buttons(o, .17, -.01, 7, 3)
        self.buttons(o, 0, -.13, 17, 2)
        m.box(0, -1.22, -.2, 2.1, .06, 1.6, GREY)
        self.floor(-.98, .98, -1.12, .95)
        self.seat(0)
        self.seat(.68)

    def _six(self, p, x=0.0, step=.165, r=.070):
        for k, name in enumerate(("speed", "horizon", "alt", "turn", "compass", "climb")):
            self.dial(p, name, x + (k % 3 - 1) * step, .055 if k < 3 else -.103, r)

    def _switches(self, p, x, z, step, big=.8, across=2):
        for k, (action, label) in enumerate((("engine", "ENGINE"), ("lights", "LIGHTS"), ("brake", "BRAKE"), ("pilot", "PILOT"))):
            self.switch(p, action, x + (k % across) * step, z - (k // across) * step * 1.25, label, big)

    def _cabin(self):
        """Small plane: round dials, a high wing above and a proper roof with side windows."""
        m = self.body
        c = .24         # the pilot sits on the left, so the middle of the plane is to the right
        m.hexa([(c - .60, .60, -.20), (c + .60, .60, -.20), (c + .55, .92, -.22), (c - .55, .92, -.22)],
               [(c - .60, .63, -.170), (c + .60, .63, -.170), (c + .55, .92, -.20), (c - .55, .92, -.20)], BLACK)
        m.hexa([(c - .60, .64, -.62), (c + .60, .64, -.62), (c + .60, .85, -.62), (c - .60, .85, -.62)],
               [(c - .60, .745, -.19), (c + .60, .745, -.19), (c + .60, .85, -.19), (c - .60, .85, -.19)], hexcol("6b6f70"))
        p = self.panel(.696, -.36, -13.7)
        self._six(p)
        self.screen(p, "map", .345, .025, .18, .18)
        self.dial(p, "power", .52, .065, .052)
        self.gear_lever(p, .645, .02)
        self._switches(p, .485, -.045, .075, .66)
        self.buttons(p, .345, -.105, 6, 1, .028)
        m.box(.30, .56, -.55, .22, .24, .12, hexcol("6b6f70"))
        self.lever("throttle", .27, .55, -.47, .13, hexcol("17181a"))
        self.lever("flaps", .37, .55, -.47, .11, hexcol("d8d8d2"))
        self.yoke(0, .50, -.46)
        self.yoke(.52, .50, -.52, moving=False)
        for s in (-1, 1):
            x = c + s * .60
            m.bar((x, .84, -.20), (c + s * .52, .55, .30), .04, .05, FRAME)
            m.bar((x, -.10, -.22), (c + s * .52, -.10, .32), .045, .07, FRAME)
            m.bar((x, -.95, -.22), (c + s * .50, -.95, .32), .045, .07, FRAME)
            m.box(x + s * .03, -.15, -.58, .06, 2.0, .72, hexcol("8b8272", MATT))
            m.box(x, -.15, -.215, .09, 1.95, .03, TRIM)
            m.bar((c + s * .52, .56, .31), (c + s * .50, -1.1, .33), .06, .06, FRAME)
        m.bar((c - .53, .56, .31), (c + .53, .56, .31), .06, .055, FRAME)
        m.hexa([(c - .53, -1.1, .33), (c + .53, -1.1, .33), (c + .53, .58, .315), (c - .53, .58, .315)],
               [(c - .53, -1.1, .38), (c + .53, -1.1, .38), (c + .53, .58, .36), (c - .53, .58, .36)], hexcol("b8b2a4", MATT))
        for s in (-1, 1):       # sun visors
            m.box(c + s * .26, .47, .285, .34, .16, .012, hexcol("4c5a4a", MATT))
        m.box(c, -1.12, -.2, 1.2, .05, 1.2, hexcol("8b8272", MATT))
        self.floor(c - .62, c + .62, -1.08, .85, -1.12, hexcol("8b8272", MATT), "5b5348")
        self.seat(0)
        self.seat(.48)

    def _fighter(self):
        """Fast jet: glass canopy with a strong frame, three screens and a head-up display."""
        m = self.body
        m.hexa([(-.40, .56, -.21), (.40, .56, -.21), (.26, 1.05, -.24), (-.26, 1.05, -.24)],
               [(-.36, .60, -.180), (.36, .60, -.180), (.20, 1.05, -.20), (-.20, 1.05, -.20)], BLACK)
        m.hexa([(-.46, .56, -.75), (.46, .56, -.75), (.46, .85, -.75), (-.46, .85, -.75)],
               [(-.42, .665, -.19), (.42, .665, -.19), (.42, .85, -.19), (-.42, .85, -.19)], TRIM)
        p = self.panel(.626, -.36, -10.6)
        self.screen(p, "horizon", -.26, .045, .185, .165)
        self.screen(p, "map", 0, .025, .21, .205)
        self.screen(p, "engine", .26, .045, .185, .165)
        self._switches(p, -.325, -.082, .056, .66, 4)
        self.gear_lever(p, .405, .0)
        self.buttons(p, .26, -.085, 6, 2, .026)
        for s in (-1, 1):       # side panels
            m.hexa([(s * .30, -.6, -.62), (s * .56, -.6, -.62), (s * .56, .62, -.62), (s * .30, .62, -.62)],
                   [(s * .32, -.6, -.44), (s * .56, -.6, -.40), (s * .56, .62, -.40), (s * .32, .62, -.44)], TRIM)
            q = self.root.attachNewNode("side")
            q.setPos(s * .44, .16, -.405)
            q.setHpr(0, -90, 0)
            q.setR(-s * 10)
            self.buttons(q, 0, 0, 6, 9, .032)
            m.box(s * .56, 0, -.27, .07, 2.0, .28, hexcol("3a3f45"))
            m.bar((s * .54, -.95, -.12), (s * .46, .74, -.15), .05, .05, FRAME)
        self.lever("throttle", -.39, .53, -.40, .13, hexcol("2b2d30"), True)
        self.lever("flaps", -.30, .53, -.42, .10, hexcol("d8d8d2"))
        self.stick(.0, .40, -.62)
        for y, r, top, w in ((.74, .46, .50, .045), (-.55, .54, .56, .07)):       # canopy hoops
            pts = [(math.cos(a) * r, y - (.18 * math.sin(a) if y > 0 else 0), -.15 + math.sin(a) * (top + .15)) for a in (math.pi * k / 14 for k in range(15))]
            for a, b in zip(pts, pts[1:]):
                m.bar(a, b, w, w * .8, FRAME)
        # head-up display: glass plate with green writing
        g = Mesh()
        g.quad((-.10, .62, -.165), (.10, .62, -.165), (.085, .56, .095), (-.085, .56, .095), hexcol("9fd8c0", GLASSY))
        glass = g.node(self.root, "glass")
        glass.setTwoSided(True)
        glass.setTransparency(TransparencyAttrib.MAlpha)
        glass.setAlphaScale(.10)
        for s in (-1, 1):
            m.bar((s * .105, .62, -.175), (s * .09, .56, .10), .010, .012, BLACK)
        h = self.root.attachNewNode("hud")
        h.setPos(0, .59, -.03)
        green, k = Mesh(), hexcol("56ff9a")
        green.torus(.012, .0011, [k], 24, 5)
        for s in (-1, 1):
            green.box(s * .028, 0, 0, .026, .001, .0018, k)
            green.box(s * .066, 0, 0, .0016, .001, .10, k)
            for i in range(6):
                green.box(s * .062, 0, -.05 + i * .02, .008, .001, .0014, k)
        n = green.node(h)
        n.setShaderInput("look", (4, 0, 0, 0))
        self.ladder = h.attachNewNode("ladder")
        bars = Mesh()
        for i in range(-3, 4):
            for s in (-1, 1):
                bars.box(s * .030, 0, i * .034, .022 if i else .034, .001, .0013, k)
        bars.node(self.ladder).setShaderInput("look", (4, 0, 0, 0))
        col = (.34, 1, .6, 1)
        self.words.append(("speed", self.text(h, -.066, .056, .015, colour=col)))
        self.words.append(("height", self.text(h, .066, .056, .015, colour=col)))
        self.words.append(("heading", self.text(h, 0, .072, .015, colour=col)))
        m.box(0, -.42, -.2, .5, .14, 1.0, hexcol("2f3430", MATT))
        self.floor(-.56, .56, -1.08, .85, -.95, TRIM, "2b2e31", legs="4b5540")
        self.seat(0, -.02)

    def _warbird(self):
        """Old fighter: green metal, round dials, a framed sliding hood and a ring gun sight."""
        m = self.body
        m.hexa([(-.36, .60, -.22), (.36, .60, -.22), (.30, .85, -.26), (-.30, .85, -.26)],
               [(-.30, .62, -.175), (.30, .62, -.175), (.24, .85, -.21), (-.24, .85, -.21)], BLACK)
        m.hexa([(-.44, .62, -.75), (.44, .62, -.75), (.44, .80, -.75), (-.44, .80, -.75)],
               [(-.38, .685, -.19), (.38, .685, -.19), (.38, .80, -.19), (-.38, .80, -.19)], BLACK)
        p = self.panel(.658, -.36, -6.6)
        self._six(p, 0, .145, .062)
        self.dial(p, "power", .30, .07, .050)
        self._switches(p, -.335, .08, .062, .62)
        self.gear_lever(p, .30, -.08)
        for s in (-1, 1):
            m.box(s * .47, -.05, -.50, .06, 1.7, .66, GREEN)
            m.bar((s * .45, -.95, -.15), (s * .40, .66, -.18), .05, .05, GREEN)
            m.bar((s * .26, .74, -.18), (s * .17, .56, .24), .028, .035, GREEN)       # windscreen
            m.bar((s * .42, .50, -.17), (s * .30, .42, .27), .030, .035, GREEN)
            m.bar((s * .17, .56, .24), (s * .30, .42, .27), .026, .03, GREEN)
            m.bar((s * .30, .42, .27), (s * .30, -.7, .33), .026, .03, GREEN)
            for y in (.05, -.32, -.7):
                m.bar((s * .44, y, -.16), (s * .30, y, .31), .024, .03, GREEN)
        m.bar((-.17, .56, .24), (.17, .56, .24), .026, .03, GREEN)
        for y in (.42, .05, -.32, -.7):
            m.bar((-.30, y, .30), (.30, y, .30), .026, .03, GREEN)
        for r in (.018, .045):
            t = Mesh()
            t.torus(r, .0016, [BLACK], 30, 6)
            t.node(self.root).setPos(0, .66, -.075)
        m.bar((0, .66, -.18), (0, .66, -.12), .010, .010, BLACK)
        m.box(0, .66, -.075, .09, .002, .002, BLACK)
        m.box(0, .66, -.075, .002, .002, .09, BLACK)
        self.lever("throttle", -.36, .52, -.39, .13, hexcol("8a2f22"))
        self.lever("flaps", -.28, .52, -.40, .10, hexcol("d8d8d2"))
        self.stick(0, .42, -.62)
        m.box(0, -.42, -.2, .5, .1, .9, GREEN)
        self.floor(-.48, .48, -1.06, .80, -.95, GREEN, "5c6355", legs="6b5a3a")
        self.seat(0, -.02)

    def _open(self):
        """Biplane: no roof except the top wing, a small windscreen and a wooden dashboard."""
        m = self.body
        m.hexa([(-.42, .66, -.75), (.42, .66, -.75), (.42, .78, -.75), (-.42, .78, -.75)],
               [(-.36, .70, -.20), (.36, .70, -.20), (.34, .78, -.20), (-.34, .78, -.20)], WOOD)
        m.bar((-.37, .70, -.20), (.37, .70, -.20), .07, .05, LEATHER)
        p = self.panel(.681, -.37, -4.2)
        self._six(p, 0, .145, .062)
        self.dial(p, "power", .285, .07, .046)
        self._switches(p, -.315, .08, .062, .62)
        for s in (-1, 1):
            m.box(s * .46, -.05, -.56, .06, 1.7, .62, WOOD)
            m.bar((s * .46, -.9, -.24), (s * .37, .70, -.21), .075, .06, LEATHER)
            m.bar((s * .24, .80, -.20), (s * .20, .72, .05), .016, .02, STEEL)
            m.bar((s * .24, .80, -.20), (s * .36, .62, -.19), .016, .02, STEEL)
            m.bar((s * .20, .72, .05), (s * .31, .58, .0), .016, .02, STEEL)
            m.bar((s * .36, .62, -.19), (s * .31, .58, .0), .016, .02, STEEL)
        m.bar((-.20, .72, .05), (.20, .72, .05), .016, .02, STEEL)
        self.lever("throttle", -.35, .53, -.40, .12, hexcol("a3702c"))
        self.lever("flaps", -.28, .53, -.40, .09, hexcol("d8d8d2"))
        self.stick(0, .42, -.62)
        m.box(0, -.42, -.55, .7, .1, .6, LEATHER)
        self.floor(-.48, .48, -1.06, .78, -.95, WOOD, "6b4a2c", legs="6b5a3a")
        self.seat(0, -.02)

    # ---------- every frame ----------

    def update(self, dt, g):
        """g: the game."""
        ease = min(1, dt * 9)

        def go(get, put, goal):
            put(get() + (goal - get()) * ease)
        real, up, heading = g.shown_speed(), g.above, (-g.h) % 360
        top = 350 if g.plane.fast <= 350 else 700
        if self.speed_face and top != self.top:     # slow and fast planes have different numbers on the clock
            self.top = top
            self.speed_face.setShaderInput("decalTex", self.tex("dial_speed%s.png" % ("" if top == 350 else "2")))
        angle = {"speed": -140 + 280 * min(1, real / top), "alt": (g.pos.z % 100) * 3.6, "alt10": g.pos.z * .36,
                 "climb": -90 + max(-150, min(150, g.climb / 5 * 30)), "turn": max(-90, min(90, g.r * 1.6)),
                 "power": -120 + 240 * g.power, "compass": -heading}
        for name, np in self.needles:
            np.setR(angle[name])
        for f in self.horizons:
            f.setShaderInput("att", Vec3(math.radians(g.p), math.radians(g.r), 0))
        if hasattr(self, "engine_face"):
            self.engine_face.setShaderInput("att", Vec3(g.power, g.flaps / 3, 0))
        if hasattr(self, "ladder"):
            self.ladder.setR(-g.r)
            self.ladder.setZ(-(g.p % 10) * .0034)
        said = {"speed": "%d" % real, "height": "%d" % up, "heading": "%03d" % heading, "power": "POWER %d%%" % (g.power * 100),
                "flaps": "FLAPS %d" % g.flaps, "gear": "WHEELS %s" % ("DOWN" if g.gear_down else "UP")}
        for name, t in self.words:
            if t.getText() != said[name]:
                t.setText(said[name])
        flash = g.warning and g.t % .5 < .3
        self.alarm.setColorScale(*((.95, .07, .04) if flash else (.13, .03, .03)), 1)
        words = g.warning or "WARNING"
        if self.alarm_words.getText() != words:
            self.alarm_words.setText(words)
            self.alarm_words.setTextColor(1, 1, 1, 1 if g.warning else .25)
        on = {"engine": g.engine, "lights": g.lights, "brake": g.brake, "pilot": g.autopilot, "sign": g.sign}
        for action, arm, lamp in self.lamps:
            go(arm.getP, arm.setP, 28 if not on[action] else -28)
            lamp.setColorScale(*((.25, 1, .4) if on[action] else (.18, .10, .09)), 1)
        for action, np in self.levers.items():
            if action == "throttle":
                go(np.getP, np.setP, 28 - 56 * g.throttle)
            elif action == "flaps":
                go(np.getP, np.setP, -26 + 52 * g.flaps / 3)
            elif action == "gear":
                go(np.getZ, np.setZ, -.045 if g.gear_down else .045)
            elif action == "yoke":
                go(np.getR, np.setR, g.steer * 45)
                go(np.getY, np.setY, self.yoke_y - g.lift * .05)
            else:
                go(np.getR, np.setR, g.steer * 14)
                go(np.getP, np.setP, g.lift * 10)
        if hasattr(self, "gear_lamps"):
            for q in self.gear_lamps:
                q.setColorScale(*((.2, 1, .35) if g.gear_down else (.16, .16, .16)), 1)


class Cabin:
    """The passenger cabin, seen from a window seat on the left."""
    def __init__(self, room, font):
        self.root = room.attachNewNode("cabin")
        rnd, m = random.Random(12), Mesh()
        wall, plastic, cloth = hexcol("d9d8d2"), hexcol("c6c5bf"), hexcol("2f466e", MATT)
        left, right, low, high, step = -.44, 3.44, -1.16, 1.02, .84
        rows = range(-6, 9)
        for k in rows:
            y = k * step - .10
            for x, s in ((left, -1), (right, 1)):       # the wall, with an oval hole for each window
                n = 24
                rim = [(y + math.cos(t * math.tau / n) * .185, .08 + math.sin(t * math.tau / n) * .255) for t in range(n)]
                edge = []
                for t in range(n):
                    c, q = math.cos(t * math.tau / n), math.sin(t * math.tau / n)
                    f = 1 / max(abs(c) / (step / 2), abs(q) / .62)
                    edge.append((y + c * f, .03 + q * f))
                for t in range(n):
                    j = (t + 1) % n
                    if abs(abs(edge[t][0] - y) - abs(edge[j][0] - y)) > 1e-6 and abs(abs(edge[t][1] - .03) - abs(edge[j][1] - .03)) > 1e-6:     # the corner
                        far = max((edge[t], edge[j]), key=lambda e: abs(e[0] - y))[0], max((edge[t], edge[j]), key=lambda e: abs(e[1] - .03))[1]
                        m.tri((x, *edge[t]), (x, *far), (x, *edge[j]), wall, (x + s, y, 0))
                    m.quad((x, *edge[t]), (x, *edge[j]), (x, *rim[j]), (x, *rim[t]), wall, (x + s, y, 0))
                    m.quad((x, *rim[t]), (x, *rim[j]), (x + s * .09, y + (rim[j][0] - y) * .86, .03 + (rim[j][1] - .03) * .86),
                           (x + s * .09, y + (rim[t][0] - y) * .86, .03 + (rim[t][1] - .03) * .86), plastic, (x + s * .05, y + (rim[t][0] - y) * 9, rim[t][1] * 9))
                m.quad((x, y - step / 2, -.59), (x, y + step / 2, -.59), (x + s * -.03, y + step / 2, low), (x + s * -.03, y - step / 2, low), wall, (x + s, y, -.8))
                m.quad((x, y - step / 2, .65), (x, y + step / 2, .65), (x - s * .12, y + step / 2, high), (x - s * .12, y - step / 2, high), wall, (x + s, y, .8))
            sy = k * step - .13         # the back of the seat
            for seat, x in enumerate((0, .49, .98, 2.02, 2.51, 3.0)):
                m.box(x, sy + .30, -.74, .45, .50, .14, cloth)
                if (k, seat) != (0, 0):
                    m.hexa([(x - .22, sy, -.72), (x + .22, sy, -.72), (x + .22, sy + .12, -.72), (x - .22, sy + .12, -.72)],
                           [(x - .21, sy - .20, .02), (x + .21, sy - .20, .02), (x + .21, sy - .10, .02), (x - .21, sy - .10, .02)], cloth)
                    m.box(x, sy - .155, .02, .30, .10, .22, hexcol("e9e7df", MATT))
                    m.quad((x - .13, sy - .235, -.26), (x + .13, sy - .235, -.26), (x + .13, sy - .255, -.08), (x - .13, sy - .255, -.08), hexcol("0a0d12", GLASSY), (x, sy + 1, -.2))
                    if rnd.random() < .82:
                        person(m, x, sy + .16, -.70, rnd, sitting=True)
                for a in (-.245, .245):
                    m.box(x + a, sy + .26, -.50, .045, .42, .04, hexcol("3a3f47", MATT))
        self.rows_begin, self.rows_end = rows[0] * step - .5, rows[-1] * step + .6
        y0, y1 = self.back, self.front = self.rows_begin - 1.7, self.rows_end + 2.1
        steel, dark, grey = hexcol("b9bec2", METAL), hexcol("23272c"), hexcol("a9aba8")
        for a, b, s in ((self.rows_end, y1, 1), (y0, self.rows_begin, -1)):      # a kitchen, a way out and the last wall, front and back
            mid = (a + b) / 2
            for x, k in ((left, -1), (right, 1)):
                m.box(x + k * .05, mid, 0, .10, b - a, 2.4, wall)
                m.box(x - k * .02, mid + .1, -.16, .06, .86, 1.86, hexcol("ecebe6"))          # door to the outside
                m.box(x - k * .06, mid + .1, -.30, .05, .50, .09, hexcol("c8352b"))
                m.box(x - k * .055, mid + .1, .36, .02, .20, .26, hexcol("9fc4de", GLASSY))
                m.box(x - k * .06, mid + .1, .86, .05, .44, .11, hexcol("2c9a4a"))
            wy = b if s > 0 else a
            m.box(1.5, wy - s * .03, 0, 4, .06, 2.4, wall)
            m.box(1.5, wy - s * .08, -.12, .74, .05, 1.96, hexcol("d3d1c8"))                 # cockpit door, or the toilet
            m.box(1.78, wy - s * .12, -.20, .05, .05, .16, steel)
            m.box(1.5, wy - s * .115, .42, .16, .02, .10, hexcol("e0a526"))
            for x in (.62, 2.42) if s < 0 else (2.86,):             # cupboards and a coffee machine
                m.box(x, wy - s * .30, -.62, .78, .46, 1.1, grey)
                m.box(x, wy - s * .30, -.05, .82, .50, .05, steel)
                m.box(x, wy - s * .20, .62, .78, .28, .70, grey)
                m.box(x - .18, wy - s * .26, .12, .22, .26, .30, dark)
                m.box(x + .16, wy - s * .26, .06, .16, .16, .18, steel)
                for q in (-.19, .19):
                    m.box(x + q, wy - s * .535, -.62, .34, .012, .96, hexcol("c3c5c2"))
                    m.box(x + q, wy - s * .55, -.30, .16, .02, .03, dark)
        long, mid = y1 - y0, (y0 + y1) / 2
        m.box(1.5, mid, low - .05, 4, long, .1, hexcol("3a4254", MATT))
        m.box(1.5, mid, high + .05, 4, long, .1, hexcol("e6e5df"))
        for s, x in ((-1, .15), (1, 2.85)):             # lockers for the bags
            a, b = self.rows_begin, self.rows_end
            m.hexa([(x - .52, a, .72), (x + .52, a, .72), (x + .52, b, .72), (x - .52, b, .72)],
                   [(x - .56, a, 1.0), (x + .56, a, 1.0), (x + .56, b, 1.0), (x - .56, b, 1.0)], hexcol("eceae4"))
            for k in rows:
                y = k * step + .3           # the gap between two lockers
                m.hexa([(x - s * .515, y, .73), (x - s * .523, y, .73), (x - s * .523, y + .015, .73), (x - s * .515, y + .015, .73)],
                       [(x - s * .555, y, .99), (x - s * .563, y, .99), (x - s * .563, y + .015, .99), (x - s * .555, y + .015, .99)], hexcol("9a9a94"))
        m.node(self.root)
        g = Mesh()
        for x in (.86, 2.14):
            g.box(x, mid, .99, .05, long, .02, hexcol("fff1d2"))
        lights = g.node(self.root)
        lights.setShaderInput("look", (4, 0, 0, 0))
        self.root.setShaderInput("look", (0, 0, 0, 1))
        self.root.setZ(-.07)
        self.crew = [Body(self.root, k, "crew") for k in (0, 0)]      # flight attendants
        for q, (x, y, h) in zip(self.crew, ((2.55, self.rows_end + .55, 75), (.30, self.rows_begin - .55, -100))):
            q.root.setPosHprScale(x, y, low, h, 0, 0, .97, .97, .97)
            q.legs[0].setP(0)
        self.signs = []
        for k in (0, 2, 4):
            t = TextNode("sign")
            if font:
                t.setFont(font)
            t.setText("FASTEN SEAT BELT")
            t.setAlign(TextNode.ACenter)
            np = self.root.attachNewNode(t)
            np.setPosHprScale(.16, k * step + .5, .705, 0, 60, 0, .05, .05, .05)
            np.setShaderOff(5)
            self.signs.append(np)
        self.root.hide()

    def update(self, g):
        for k, q in enumerate(self.crew):       # they breathe, look around and wave when you come close
            hello = g.foot.mode == "cabin" and abs(g.foot.y - q.root.getY()) < 2.2
            q.body.setH(math.sin(g.t * .5 + k * 2) * 9)
            q.arms[1].setP(q.arms[1].getP() + ((155 if hello else 4) - q.arms[1].getP()) * .12)
            q.arms[1].setR(math.sin(g.t * 9) * 16 if hello else 0)
        on = g.sign or g.ground or g.above < 120
        for s in self.signs:
            s.setColorScale(*((1, .75, .2) if on else (.25, .25, .25)), 1)


def make_room():
    room = NodePath("room")
    room.setShader(shaders.make(shaders.ROOM_V, shaders.ROOM_F))
    for name, value in (("look", (0, 0, 0, 0)), ("box", (0, 0, 1, 1)), ("att", Vec3(0)), ("mapAt", Vec3(0, 0, 900)), ("roof", (0, 0, 0, 0)),
                        ("sunL", Vec3(0, 0, 1)), ("upL", Vec3(0, 0, 1))):
        room.setShaderInput(name, value)
    return room
