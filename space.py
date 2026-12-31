"""The secret: the Space Shuttle can fly out of the sky. Up there are the Moon and all the planets, warp speed, a space
station, floating rocks and somebody in a flying saucer. Press U to get out and walk on a planet. Fly into the Earth to go home."""
import math
import random

import numpy as np
from panda3d.core import (BitMask32, CardMaker, ColorBlendAttrib, CullFaceAttrib, LineSegs, NodePath, Point2, Point3, Quat, TextNode,
                          TransparencyAttrib, Vec3, Vec4)

import shaders
from people import Body
from shapes import GLASSY, MATT, METAL, Mesh, from_arrays, hexcol

NO_SHADOW = BitMask32.bit(1)
DARK, SPACE = 1450.0, 6000.0            # the sky gets dark from here; here space begins
WARP = 2800.0
HOT = 13.0                              # seconds of glowing on the way home

# name, picture, place, size, how it is made (rock, gas, earth), colour of its air, bumps, what to say
WORLDS = [
    ("Earth", "earth", (0, 0, 0), 1500, "earth", (.30, .55, 1.0), 0, ""),
    ("Moon", "moon", (1700, 5600, 2900), 420, "rock", None, 1.0, "The Moon!  People walked here in 1969"),
    ("Mercury", "mercury", (-23000, 7000, 5200), 560, "rock", None, 1.0, "Mercury!  The smallest planet, closest to the Sun"),
    ("Venus", "venus", (-10500, 9500, 1500), 1350, "rock", (1.0, .80, .45), .25, "Venus!  The hottest planet, even hotter than an oven"),
    ("Mars", "mars", (10500, 10500, 1900), 800, "rock", (.95, .55, .35), .9, "Mars!  The red planet, with giant volcanoes"),
    ("Jupiter", "jupiter", (17500, 25000, 3500), 3600, "gas", (.95, .80, .62), 0, "Jupiter!  The biggest planet.  The red spot is a storm"),
    ("Saturn", "saturn", (-7500, 33000, 6500), 3000, "gas", (.98, .88, .62), 0, "Saturn!  Its rings are made of ice and rocks"),
    ("Uranus", "uranus", (32000, 36000, -2500), 1900, "gas", (.62, .92, .95), 0, "Uranus!  It rolls around the Sun on its side"),
    ("Neptune", "neptune", (9000, 50000, -1500), 1850, "gas", (.30, .50, 1.0), 0, "Neptune!  The windiest planet, dark and very cold"),
    ("Pluto", "pluto", (27000, 54000, 4500), 380, "rock", (.45, .55, .75), .9, "Pluto!  A tiny world with a big heart"),
]
SUN, SUN_SIZE = Vec3(-62000, -4000, 21000), 6500
STATION = Vec3(330, 1150, 1900)
ALIENS = {"Moon": "7fd45a", "Mercury": "e8b23c", "Venus": "f08a4a", "Mars": "58c86a", "Pluto": "6ab8f0"}


def way(h, p):
    a, b = math.radians(h), math.radians(p)
    return Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b))


def globe(parent, r, name, rows=72, cols=144):
    """A round ball with smooth sides."""
    a = np.linspace(-np.pi / 2, np.pi / 2, rows + 1)[:, None].repeat(cols + 1, 1)
    b = np.linspace(0, 2 * np.pi, cols + 1)[None].repeat(rows + 1, 0)
    n = np.stack([np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)], -1).reshape(-1, 3)
    k = (np.arange(rows)[:, None] * (cols + 1) + np.arange(cols)[None]).ravel()
    ids = np.stack([k, k + 1, k + cols + 2, k, k + cols + 2, k + cols + 1], 1).ravel()
    return from_arrays(n * r, n, np.full((len(n), 4), 255), parent, name, ids)


def alien(parent, col):
    m, skin, dark = Mesh(), hexcol(col, 255), hexcol("101014", GLASSY)
    m.ball(0, 0, .42, .27, skin, 10, 16, 1.25)
    m.ball(0, .02, 1.02, .40, skin, 14, 20, .86)
    for s in (-1, 1):
        m.ball(s * .15, .31, 1.07, .125, dark, 10, 14, 1.25)
        m.ball(s * .12, .42, 1.12, .035, hexcol("ffffff"), 6, 8)
        m.tube([(0, .02), (.34, .014)], skin, axis="z", at=(s * .15, 0, 1.32), sides=8)
        m.ball(s * .15, 0, 1.70, .065, hexcol("ffe05a"), 8, 10)
        m.ball(s * .13, .06, .07, .11, skin, 8, 10, .7)
    m.box(0, .385, .83, .16, .02, .025, dark)
    np_ = m.node(parent, "alien")
    arms = []
    for s in (-1, 1):
        a = Mesh()
        a.tube([(0, .055), (.42, .045)], skin, axis="z", sides=8)
        a.ball(0, 0, .45, .075, skin, 8, 10)
        q = a.node(np_, "arm")
        q.setPos(s * .24, 0, .58)
        q.setR(s * 48)
        arms.append(q)
    return np_, arms


class Space:
    def __init__(self, game):
        self.g, self.on, self.made = game, False, False
        self.flash, self.heat, self.warp, self.roll, self.told, self.tint = 0.0, 0.0, 0.0, 0.0, set(), (1, 1, 1)
        self.visited, self.flags, self.hidden, self.keep, self.loading = set(), {}, [], None, []
        self.walk, self.boost, self.due = None, 0.0, 0.0
        cm = CardMaker("flash")
        cm.setFrame(-1, 1, -1, 1)
        self.sheet = game.render2d.attachNewNode(cm.generate())
        self.sheet.setTransparency(TransparencyAttrib.MAlpha)
        self.sheet.setBin("fixed", 90)
        self.sheet.setDepthTest(False)
        self.sheet.hide()

    # ---------- on the way up ----------

    def can(self):
        return self.g.plane.name == "Space Shuttle"

    def dark(self):
        """How far the sky has turned into space: 0 to 1."""
        if self.on:
            return 1.0
        k = max(0, min(1, (self.g.pos.z - DARK) / (SPACE * .8 - DARK))) if self.can() and self.g.state != "title" else 0
        return k * k * (3 - 2 * k)

    def climb(self, dt):
        """High up the shuttle fires its big rockets. Gives how much faster it flies."""
        g = self.g
        if not self.can() or self.heat > 0:
            self.boost = 0.0
            return 1.0
        z = g.pos.z
        full = z > 750 and g.throttle > .75 and g.p > 12 and g.engine
        self.boost += (float(full) - self.boost) * min(1, dt * .9)
        if self.boost > .3 and g.shake < .16:
            g.shake = .16
        if z > 800 and "rocket" not in self.told and full:
            self.told.add("rocket")
            g.say("Rocket power!  Keep going up!", 3)
            g.play("missile", .8)
        if z > DARK + 150:
            if "dark" not in self.told:
                self.told.add("dark")
                g.say("The sky is getting dark...", 4)
                g.radio("dark", True)
            self.prepare()
        if z > SPACE:
            self.enter()
        return 1 + self.boost * 2.6 * max(0, min(1, (z - 750) / 1500))

    def prepare(self):
        """Loads one planet picture after another while the shuttle climbs, so that nothing stutters later."""
        if self.made:
            return
        if not self.loading:
            self.loading = [n for _, q, _, _, kind, _, bump, _ in WORLDS for n in [q] + ([q + "_h"] if bump else []) + (["earth_x"] if kind == "earth" else [])]
            self.loading.append("")
        n = self.loading.pop(0)
        if n:
            self.g.tex("p_%s.jpg" % n)
        else:
            self.build()

    # ---------- building ----------

    def build(self):
        g = self.g
        self.made = True
        self.root = root = g.render.attachNewNode("space")
        ball, halo = shaders.make(shaders.PLANET_V, shaders.PLANET_F), shaders.make(shaders.PLANET_V, shaders.HALO_F)
        self.worlds = []
        for name, pic, at, r, kind, air, bump, words in WORLDS:
            np_ = globe(root, r, name)
            np_.setPos(*at)
            np_.setShader(ball)
            np_.setShaderInput("mapTex", g.tex("p_%s.jpg" % pic))
            np_.setShaderInput("highTex", g.tex("p_%s.jpg" % ("earth_x" if kind == "earth" else pic + "_h" if bump else pic)))
            np_.setShaderInput("look", (("rock", "earth", "gas").index(kind), bump, r, 0))
            np_.setShaderInput("air", Vec4(*(air or (0, 0, 0)), 1 if air else 0))
            np_.setShaderInput("ring", Vec4(0, 0, 0, 0))
            np_.setR({"Earth": 23, "Mars": 25, "Saturn": 24, "Neptune": 28, "Uranus": 82}.get(name, 4))
            np_.setH({"Earth": 15, "Pluto": 100, "Mars": 110, "Jupiter": 40, "Moon": -110}.get(name, 0))
            if air:
                shell = globe(root, r * 1.045, "air", 48, 96)
                shell.setPos(*at)
                shell.setShader(halo)
                shell.setShaderInput("air", Vec4(*air, 1.25 if kind == "earth" else .8))
                shell.setAttrib(CullFaceAttrib.make(CullFaceAttrib.MCullCounterClockwise))
                shell.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOne))
                shell.setDepthWrite(False)
                shell.setBin("fixed", 5)
            if name in ("Saturn", "Uranus"):
                self.rings(np_, r, name)
            self.worlds.append((name, Vec3(*at), r, kind, words, np_))
        sun = globe(root, SUN_SIZE, "sun")
        sun.setPos(SUN)
        sun.setShader(ball)
        sun.setShaderInput("mapTex", g.tex("noise.png"))
        sun.setShaderInput("highTex", g.tex("noise.png"))
        sun.setShaderInput("look", (3, 0, SUN_SIZE, 0))
        sun.setShaderInput("air", Vec4(0))
        sun.setShaderInput("ring", Vec4(0))
        cm = CardMaker("glow")
        cm.setFrame(-1, 1, -1, 1)
        glow = root.attachNewNode(cm.generate())
        glow.setPos(SUN)
        glow.setScale(SUN_SIZE * 5)
        glow.setBillboardPointEye()
        glow.setShader(shaders.make(shaders.FIRE_V, shaders.GLOW_F))
        glow.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOne))
        glow.setDepthWrite(False)
        glow.setBin("fixed", 6)
        self.station()
        self.rocks()
        self.saucer()
        self.dust()
        self.suit = Body(root, 0, "astro")
        self.dress(self.suit)
        self.suit.root.hide()
        self.friend = None
        self.rope = None
        self.tags = [g.text(g.aspect2d, 0, 0, .042) for _ in WORLDS]
        self.count = g.text(g.a2dTopLeft, .06, -.11, .055, TextNode.ALeft, (1, .86, .30, 1))
        root.hide(NO_SHADOW)
        for q in (self.suit.root, self.base):
            q.showThrough(NO_SHADOW)
        root.hide()
        for q in self.tags + [self.count]:
            q.hide()

    def rings(self, planet, r, name):
        n, lot, ids = 160, [], []
        low, high = (1.22, 2.32) if name == "Saturn" else (1.62, 1.98)
        for k in range(n + 1):
            a = k * math.tau / n
            for q in (low, high):
                lot.append((math.cos(a) * r * q, math.sin(a) * r * q, 0))
            if k < n:
                ids += [2 * k, 2 * k + 1, 2 * k + 3, 2 * k, 2 * k + 3, 2 * k + 2]
        lot = np.array(lot)
        np_ = from_arrays(lot, np.tile((0, 0, 1.0), (len(lot), 1)), np.full((len(lot), 4), 255), planet, "ring", np.array(ids))
        np_.setShader(shaders.make(shaders.PLANET_V, shaders.RING_F), 1)
        np_.setShaderInput("ring", Vec4(*planet.getPos(), r))
        np_.setShaderInput("look", (0 if name == "Saturn" else 1, low, high, 0))
        np_.setTwoSided(True)
        np_.setTransparency(TransparencyAttrib.MAlpha)
        np_.setDepthWrite(False)
        np_.setBin("fixed", 7)
        if name == "Saturn":
            up = self.g.render.getRelativeVector(planet, Vec3(0, 0, 1))
            up.normalize()
            planet.setShaderInput("ring", Vec4(up, 1))

    def station(self):
        """A space station with long blue solar panels."""
        m, white, steel, gold, blue = Mesh(), hexcol("e6e8ea"), hexcol("a8adb3", METAL), hexcol("c99a3c", METAL), hexcol("3566c8")
        for y0, y1, r in ((-22, -8, 2.2), (-7.5, 6, 2.4), (6.5, 19, 2.1)):
            m.tube([(y0, r * .55), (y0 + .8, r), (y1 - .8, r), (y1, r * .55)], white, sides=24)
            for k in range(1, 4):
                y = y0 + (y1 - y0) * k / 4
                m.tube([(y, r + .07), (y + .25, r + .07)], steel, sides=24)
        m.tube([(-9, 1.0), (-8.2, 1.9), (8.2, 1.9), (9, 1.0)], white, axis="x", at=(0, 10, 0), sides=20)
        m.tube([(-7, 1.7), (-2, 1.7)], gold, axis="z", at=(0, -3, 0), sides=18)
        for k in range(8):
            m.box(-1.2 + k % 4 * .8, 19.1, .4 - k // 4 * .8, .45, .1, .45, blue)
        m.box(0, 0, 4.2, 74, 1.4, 1.4, steel)
        m.box(0, 0, 3.0, 1.2, 1.2, 2.4, steel)
        for x in (-34, -24, 24, 34):
            for s in (-1, 1):
                m.box(x, s * 14, 4.2, 7, 24, .12, blue)
                m.box(x, s * 14, 4.2, .35, 25, .3, gold)
                for k in range(9):
                    m.box(x, s * (3 + k * 2.75), 4.28, 7, .10, .06, steel)
        for x in (-12, 12):
            m.box(x, -5, 4.2, 5, 9, .12, white)
        self.base = m.node(self.root, "station")
        self.base.setPos(STATION)
        self.base.setHpr(25, 52, 14)
        self.crew = []
        for k, at in enumerate(((7, 17, 3.4), (-6, 14, 5), (3, -14, 4.6))):
            b = Body(self.base, 0, "astro")
            self.dress(b)
            b.root.setPos(*at)
            self.crew.append(b)

    @staticmethod
    def dress(b):
        """Helmet and backpack."""
        m = Mesh()
        m.ball(0, .01, .70, .205, hexcol("f2f3f5"), 14, 20)
        m.ball(0, .075, .705, .168, hexcol("c98f1e", GLASSY), 12, 18)
        m.box(0, -.22, .10, .40, .22, .56, hexcol("dfe2e6"))
        m.box(0, -.335, .30, .28, .02, .12, hexcol("c8352b"))
        m.box(0, .145, .22, .20, .06, .14, hexcol("9aa0a8"))
        m.box(.05, .18, .24, .04, .02, .04, hexcol("d23a2e"))
        m.node(b.body, "helmet")
        for q in b.arms + b.legs:
            q.setSx(1.5)
            q.setSy(1.45)

    def rocks(self):
        rnd, shapes = random.Random(9), []
        for k in range(4):
            m = Mesh()
            m.ball(0, 0, 0, 1, hexcol(("7d746a", "8a7a68", "6b6864", "93806b")[k], MATT), 9, 14)
            np_ = m.node(NodePath("rock"), "rock")
            shapes.append(np_)
        self.stones = []
        for k in range(70):
            u, t = (rnd.random(), rnd.uniform(-1, 1))
            at = Vec3(10500, 10500, 1900) * (1 - u) + Vec3(17500, 25000, 3500) * u + Vec3(rnd.gauss(0, 2600), rnd.gauss(0, 1500), rnd.gauss(0, 700))
            if k < 12:
                at = Vec3(600 + 1700 * t, 3300 + rnd.gauss(0, 500), 2300 + rnd.gauss(0, 350))
            r = rnd.choice((6, 9, 14, 22, 40)) * rnd.uniform(.7, 1.3) if k >= 12 else rnd.uniform(5, 15)
            q = self.root.attachNewNode("stone")
            for n in range(3):              # a few balls pushed into each other look like a rock
                b = shapes[(k + n) % 4].copyTo(q)
                b.setPos(rnd.gauss(0, .38), rnd.gauss(0, .38), rnd.gauss(0, .3))
                b.setScale(rnd.uniform(.6, .95), rnd.uniform(.6, .95), rnd.uniform(.5, .8))
                b.setHpr(rnd.uniform(0, 360), rnd.uniform(0, 360), 0)
            q.setScale(r)
            q.setPos(at)
            q.flattenLight()
            q.setPos(at)
            self.stones.append([q, at, r, Vec3(0), Vec3(rnd.uniform(-20, 20), rnd.uniform(-20, 20), 0)])

    def saucer(self):
        m, steel = Mesh(), hexcol("b9bfc8", METAL)
        m.tube([(-1.1, .8), (-.9, 2.6), (-.1, 6.2), (.1, 6.3), (.3, 6.1), (1.1, 2.7), (1.25, 2.3)], steel, axis="z", sides=40)
        self.ufo = m.node(self.root, "saucer")
        lamps = Mesh()
        for k in range(12):
            a = k * math.tau / 12
            lamps.ball(math.cos(a) * 5.3, math.sin(a) * 5.3, .42, .34, hexcol(("ff5a4a", "ffe05a", "5affa0", "5ac8ff")[k % 4]), 8, 10)
        self.lamps = lamps.node(self.ufo, "lamps")
        self.lamps.setShaderInput("look", (3, 0, 0, 0))
        one, self.ufo_arms = alien(self.ufo, "7fe05a")
        one.setPos(0, .2, .9)
        one.setScale(1.7)
        self.pilot = one
        dome = Mesh()
        dome.ball(0, 0, 1.2, 2.35, hexcol("9fd8ff"), 16, 28, 1.35)
        d = dome.node(self.ufo, "dome")
        d.setTransparency(TransparencyAttrib.MAlpha)
        d.setColorScale(1, 1, 1, .22)
        d.setDepthWrite(False)
        self.ufo.setScale(1.5)
        self.ufo_state, self.ufo_t, self.ufo_v = "wait", 0.0, Vec3(0)

    def dust(self):
        """Little stars that rush past, so that you can see how fast you are."""
        rnd = random.Random(4)
        self.specks = np.array([[rnd.uniform(-1, 1), rnd.uniform(0, 1), rnd.uniform(-1, 1)] for _ in range(130)])
        self.streaks = None

    # ---------- in and out ----------

    def enter(self):
        g = self.g
        while not self.made:
            self.prepare()
        self.on = True
        g.crashcam.stop()
        for b in g.bits:
            b[0].removeNode()
        g.bits.clear()
        for q in g.ribbons:
            q.removeNode()
        g.ribbons, g.tips = [], {}
        g.camera.reparentTo(g.render)
        stay = {g.camera, g.plane.root, g.world.sky, g.sun_cam, self.root}
        self.hidden = [q for q in g.render.getChildren() if q not in stay and not q.isHidden()]
        for q in self.hidden:
            q.hide()
        self.keep = (g.time_i, g.weather)
        g.time_i, g.weather = 1, 0
        g.now = {k: np.array(v, float) for k, v in g.day.items()}
        g.rain = g.wet = g.white = g.gust = g.flash = 0.0
        g.world.nowhere = True
        g.render.setShaderInput("cloudy", Vec3(0))
        g.render.setShaderInput("lampOn", 0.0)
        self.root.show()
        self.count.show()
        g.pos = Vec3(0, -120, 1500 + 330)
        g.h, g.p, g.r = -12.0, 4.0, 0.0
        g.speed, g.throttle, g.power, g.climb, g.above = 120.0, .45, .45, 0.0, 999.0
        g.gear_down, g.gear_mine, g.ground, g.stalled, g.warning = False, True, False, False, ""
        g.autopilot, g.brakes_up, g.flaps, g.spoil, g.load, g.chase, g.flyby = False, False, 0, 0.0, 1.0, None, None
        self.warp, self.roll, self.boost, self.spin = 0.0, 0.0, 0.0, 0.0
        self.home_open = 2.5
        self.flash, self.tint = 1.0, (1, 1, 1)
        g.say("Welcome to space!  Hold SPACE for warp speed", 7)
        g.radio("space", True)
        g.play("win", .5)

    def leave(self):
        """Everything as it was on the ground."""
        g = self.g
        self.heat, self.boost = 0.0, 0.0
        self.told = set()
        if not self.on:
            return
        self.get_in()
        self.on = False
        g.world.nowhere = False
        self.root.hide()
        for q in self.tags + [self.count]:
            q.hide()
        for q in self.hidden:
            if not q.isEmpty():
                q.show()
        self.hidden = []
        for b in g.bits:
            b[0].removeNode()
        g.bits.clear()
        g.time_i, g.weather = self.keep
        g.gear_mine = False

    def home(self):
        """Back into the air, glowing hot."""
        g = self.g
        self.leave()
        self.told = {"dark", "rocket"}
        g.pos = Vec3(0, -8600, 3300)
        g.h, g.p, g.r = 0.0, -20.0, 0.0
        g.speed, g.throttle, g.power, g.chase, g.flyby, g.autopilot = 150.0, .25, .25, None, None, False
        g.ground, g.bounce, g.above = False, 0.0, 1400.0
        self.flash, self.tint, self.heat = 1.0, (1, .55, .2), HOT
        g.say("The shuttle glows red hot!  Glide home, the runway is in front of you", 7)
        g.radio("reentry", True)
        g.play("missile", .8)

    # ---------- flying in space ----------

    def sun(self):
        v = SUN - (self.walk["at"] if self.walk else self.g.pos)
        v.normalize()
        return v

    def next_world(self):
        lot = [w for w in self.worlds if w[0] != "Earth" and w[0] not in self.visited]
        return min(lot, key=lambda w: (w[1] - self.g.pos).length() - w[2]) if lot else None

    def fly(self, dt):
        g = self.g
        g.above, g.climb, g.load, g.stalled, g.warning, g.ground = 999.0, 0.0, 1.0, False, "", False
        self.home_open -= dt
        out = self.walk is not None
        steer = 0 if out else g.down("right") - g.down("left")
        lift = 0 if out else g.down("up") - g.down("down")
        fast = not out and g.down("space")
        if g.autopilot and not out:
            goal = self.next_world() or self.worlds[0]
            if steer or lift or fast:
                g.autopilot = False
                g.say("Autopilot off", 1.2)
            else:
                v = goal[1] - g.pos
                far = v.length()
                side = (math.degrees(math.atan2(-v.x, v.y)) - g.h + 180) % 360 - 180
                rise = math.degrees(math.asin(max(-1, min(1, v.z / far)))) - g.p
                steer, lift = max(-1, min(1, -side / 8)), max(-1, min(1, rise / 8))
                fast = abs(side) < 12 and abs(rise) < 12 and far - goal[2] > 1200
                g.throttle = .7
                for name, at, r, *_ in self.worlds:         # round whatever is in the way
                    u = at - g.pos
                    f = way(g.h, g.p)
                    if name != goal[0] and 0 < u.dot(f) < 2600 + r and (u - f * u.dot(f)).length() < r + 220:
                        steer, lift, fast = steer, 1.0 if g.p < 70 else 0, False
        if not out:
            if g.down("w"):
                g.throttle = min(1, g.throttle + dt * .7)
            if g.down("s"):
                g.throttle = max(0, g.throttle - dt * 1.1)
        g.steer += (steer - g.steer) * min(1, dt * 7)
        g.lift += (lift - g.lift) * min(1, dt * 7)
        self.warp = max(0, min(1, self.warp + (dt * .55 if fast else -dt * 1.6)))
        g.power += ((max(g.throttle, self.warp) if g.engine and not out else 0) - g.power) * min(1, dt * 1.8)
        g.rpm = g.power
        near = min((w[1] - g.pos).length() - w[2] for w in self.worlds)
        near = min(near, (SUN - g.pos).length() - SUN_SIZE)
        limit = 95 + max(0, near) * .55         # slower close to a planet: easy to steer
        goal = 0 if out or g.throttle < .03 or not g.engine else 15 + 245 * g.throttle
        goal = min(limit, goal + (WARP - goal) * self.warp ** 2)
        g.speed += (goal - g.speed) * min(1, dt * (1.7 if goal > g.speed else 2.6))
        g.speed = min(g.speed, limit * 1.3)
        g.h -= g.steer * 52 * dt * (1 - .45 * self.warp)
        g.p = max(-75, min(75, g.p + g.lift * 46 * dt * (1 - .45 * self.warp)))
        self.roll *= max(0, 1 - dt * 1.3)
        g.r = g.steer * 38 + self.roll
        g.pos += way(g.h, g.p) * g.speed * dt
        if self.warp > .5:
            g.shake = max(g.shake, .05 * self.warp)
        self.bump()
        if self.on:
            self.arrive()
            self.saucer_flies(dt)
            self.move_stones(dt)
            if out:
                self.stroll(dt)

    def boing(self, spot, r, words, hard=1.0):
        """Nothing breaks in space: the shuttle bounces off like a ball."""
        g = self.g
        n = g.pos - spot
        n.normalize()
        g.pos = spot + n * r
        f = way(g.h, g.p)
        k = f.dot(n)
        if k < .25:
            f = f - n * k * 2 if k < -.2 else f + n * .6
            f.normalize()
            g.h, g.p = math.degrees(math.atan2(-f.x, f.y)), max(-75, min(75, math.degrees(math.asin(max(-1, min(1, f.z))))))
        g.speed = max(50, g.speed * .5) * hard
        self.warp, g.chase = 0.0, None
        self.roll = 360.0
        g.autopilot = False
        g.shake = max(g.shake, .5)
        g.play("boing", 1)
        g.say(words, 2.5)
        for _ in range(16):
            v = Vec3(random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))
            g.puff(v * 16, random.uniform(.6, 1.6), random.choice(((1, .9, .3, 1), (.5, .9, 1, 1), (1, .6, .8, 1))), 1.1, 0, True, at=g.pos - n * 12)

    def bump(self):
        g = self.g
        for name, at, r, kind, words, _ in self.worlds:
            d = (g.pos - at).length()
            if name == "Earth":
                if d < r + 130 and self.home_open <= 0 and not self.walk:
                    self.home()
                    return
                if d < r + 130:
                    n = (g.pos - at) / d
                    g.pos = at + n * (r + 130)
            elif d < r + 17:
                self.boing(at, r + 19, "Boing!  %s is bouncy!" % ("The Moon" if name == "Moon" else name) if kind == "rock" else "Boing!  %s is one big ball of clouds" % name)
        if (g.pos - SUN).length() < SUN_SIZE * 1.55:
            self.boing(SUN, SUN_SIZE * 1.58, "Ouch, hot, hot, hot!  That is the Sun", 2.5)
            g.radio("hot", True)
        if (g.pos - STATION).length() < 48:
            self.boing(STATION, 50, "Boing!  Careful with the space station")
        middle = Vec3(-10000, 22000, 3000)
        if (g.pos - middle).length() > 72000:
            v = middle - g.pos
            g.h, g.p, g.chase = math.degrees(math.atan2(-v.x, v.y)), 0.0, None
            g.say("That is the end of the map!  Turning back to the planets", 4)
            g.pos += v * .01

    def arrive(self):
        g = self.g
        if (g.pos - STATION).length() < 190 and "station" not in self.told:
            self.told.add("station")
            g.say("The space station!  Astronauts live here", 5)
            g.radio("station", True)
        for name, at, r, kind, words, _ in self.worlds:
            if name == "Earth" or name in self.visited or (g.pos - at).length() - r > max(420, r * .75):
                continue
            self.visited.add(name)
            g.say(words, 6)
            g.play("win", .6)
            if g.autopilot:
                g.autopilot = False
            if len(self.visited) == len(WORLDS) - 1:
                g.say("You visited every planet!  Rainbow rockets for you!", 8)
                g.radio("alldone", True)
            else:
                g.radio("planet%d" % (1 + len(self.visited) % 2), True)

    def move_stones(self, dt):
        g = self.g
        for q in self.stones:
            np_, at, r, v, turn = q
            d = g.pos - at
            if abs(d.x) < 6000 and abs(d.y) < 6000:
                np_.setHpr(np_.getHpr() + turn * dt)
                if v.lengthSquared() > .01:
                    at += v * dt
                    v *= max(0, 1 - dt * .25)
                    np_.setPos(at)
                if d.length() < r + 14:
                    q[3] = way(g.h, g.p) * min(160, 30 + g.speed * .5)
                    self.boing(Vec3(at), r + 15, "Boing!  A space rock")

    def saucer_flies(self, dt):
        """Somebody is curious: comes, flies next to you, waves, and is gone."""
        g, u = self.g, self.ufo
        self.ufo_t += dt
        t = self.ufo_t
        self.lamps.setH(self.lamps.getH() + 120 * dt)
        for k, a in enumerate(self.ufo_arms):
            a.setR((-1, 1)[k] * (48 + 26 * math.sin(t * 9 + k)))
        side = Vec3(math.cos(math.radians(g.h)), math.sin(math.radians(g.h)), 0)
        if self.ufo_state == "wait":
            u.setPos(Vec3(10500, 10500, 1900) + Vec3(math.cos(t * .12) * 1250, math.sin(t * .12) * 1250, 260 + 60 * math.sin(t)))
            if (u.getPos() - g.pos).length() < 1500 and g.speed < 700 or len(self.visited) >= 1 and t > 45 and g.speed < 300 and not self.walk:
                if (u.getPos() - g.pos).length() > 1500:
                    u.setPos(g.pos + way(g.h, 0) * 900 + side * 500 + Vec3(0, 0, 200))
                self.ufo_state, self.ufo_t = "come", 0.0
                g.radio("ufo", True)
                g.say("What is that?!", 3)
        elif self.ufo_state == "come":
            want = g.pos + way(g.h, g.p) * 34 + side * (24 + 5 * math.sin(t * 1.4)) + Vec3(0, 0, 4 + 3 * math.sin(t * 2.3))
            step = want - u.getPos()
            u.setPos(u.getPos() + step * min(1, dt * (1.2 + t * .5)) + way(g.h, g.p) * g.speed * dt * .8)
            u.setHpr(math.degrees(math.atan2(-(g.camera.getX(g.render) - u.getX()), g.camera.getY(g.render) - u.getY())), 0, 10 * math.sin(t * 2.6))
            if 5 < t < 5.1:
                g.say("An alien!  It is waving at you", 4)
                g.play("ring", .6)
            if t > 15 or step.length() > 6000 and t > 4:
                self.ufo_state, self.ufo_t = "go", 0.0
                self.ufo_v = way(g.h + 35, 40)
                g.play("missile", .5)
        else:
            u.setPos(u.getPos() + self.ufo_v * (60 + t * t * 2600) * dt)
            if t > 3:
                self.ufo_state, self.ufo_t = "wait", -60.0

    # ---------- getting out ----------

    def step_out(self):
        """The U key."""
        g = self.g
        if g.state != "fly":
            return
        if self.walk:
            self.get_in()
            g.say("Back in the shuttle!", 2)
            return
        near = min(self.worlds, key=lambda w: (w[1] - g.pos).length() - w[2])
        name, at, r, kind, *_ = near
        gap = (at - g.pos).length() - r
        g.autopilot, g.throttle, g.speed, self.warp, self.roll = False, 0.0, 0.0, 0.0, 0.0
        g.look_h = g.look_p = 0.0
        g.plane.show_inside(False)
        g.play("chime", .5)
        self.suit.root.show()
        self.walk = {"at": Vec3(g.pos), "f": way(g.h, 0), "n": Vec3(0, 0, 1), "v": 0.0, "up": 0.0, "world": None, "phase": 0.0, "much": 0.0, "cam": None}
        q = self.walk
        if kind == "rock" and gap < max(700, r):
            n = g.pos - at
            n.normalize()
            f = way(g.h, g.p)
            f = f - n * f.dot(n)
            if f.length() < .05:
                f = n.cross(Vec3(1, 0, .2))
            f.normalize()
            q.update(world=near, n=n, f=f, up=16.0, v=0.0)
            side = f.cross(n)
            g.pos = at + n * (r + 30) - f * 26 - side * 22          # the shuttle waits above
            g.chase = None
            q["at"] = at + n * (r + q["up"])
            self.camp(near, n, f)
            g.say("Jump!  You are floating down to %s" % ("the Moon" if name == "Moon" else name), 4)
        else:
            q["at"] = g.pos + Vec3(math.cos(math.radians(g.h)), math.sin(math.radians(g.h)), 0) * 13 + Vec3(0, 0, 3)
            g.say("%s has no ground, only clouds.  You are floating!" % name if kind == "gas" and gap < r else "A spacewalk!  You are floating", 4)

    def camp(self, world, n, f):
        """What stands where you land: your flag, some stones, and somebody who lives here."""
        name, at, r, *_ = world
        old = self.flags.pop(name, None)
        if old:
            old.removeNode()
        spot = self.root.attachNewNode("camp")
        self.flags[name] = spot
        rnd = random.Random(name)
        stone = hexcol({"Mars": "8a4a30", "Moon": "8d8b86", "Venus": "a5814a", "Mercury": "857a6e", "Pluto": "a58c74"}.get(name, "888888"), MATT)

        def put(np_, ahead, side, up=0.0):
            np_.reparentTo(spot)
            m = n * r + f * ahead + f.cross(n) * side
            m.normalize()
            np_.setPos(at + m * (r + up))
            np_.lookAt(self.root, Point3(at + n * (r + up)), m)
        for k in range(46):
            m, s = Mesh(), rnd.choice((.12, .2, .3, .5, 1.1))
            m.ball(0, 0, 0, s, stone, 6, 8, rnd.uniform(.5, .9))
            a, d = rnd.uniform(0, math.tau), rnd.uniform(4, 60)
            put(m.node(spot, "stone"), math.cos(a) * d, math.sin(a) * d, s * .2)
        m = Mesh()
        m.tube([(0, .035), (2.5, .03)], hexcol("d5d9de", METAL), axis="z", sides=8)
        m.box(.62, 0, 2.05, 1.2, .025, .75, hexcol("ffd23c"))
        m.box(.62, 0, 2.05, .62, .04, .10, hexcol("16355f"))
        m.box(.70, 0, 2.05, .14, .04, .52, hexcol("16355f"))
        m.box(.38, 0, 2.05, .08, .04, .26, hexcol("16355f"))
        self.flag = m.node(spot, "flag")
        put(self.flag, 5.0, 1.6)
        self.flag.hide()
        self.friend, self.friend_arms = alien(spot, ALIENS.get(name, "7fd45a"))
        put(self.friend, 11.0, -3.0)
        self.friend_at, self.friend_up = self.friend.getPos(), (self.friend.getPos() - at) / r
        spot.showThrough(NO_SHADOW)

    def get_in(self):
        if not self.walk:
            return
        self.walk = None
        self.suit.root.hide()
        if self.rope:
            self.rope.removeNode()
            self.rope = None
        self.g.chase = None
        self.g.throttle = .2

    def stroll(self, dt):
        """Moves the astronaut: over the ground of a small planet, or floating next to the shuttle."""
        g, q = self.g, self.walk
        go = g.down("up", "w") - .6 * g.down("down", "s")
        turn = (g.down("left") - g.down("right")) * 110 * dt + g.look_h * dt * 3
        g.look_h *= max(0, 1 - dt * 3)
        spin = Quat()
        spin.setFromAxisAngle(turn, q["n"])
        q["f"] = spin.xform(q["f"])
        root = self.suit.root
        if q["world"]:
            name, at, r, *_ = q["world"]
            speed = go * 7.5
            m = q["n"] * r + q["f"] * speed * dt
            m.normalize()
            q["n"] = m
            q["f"] = q["f"] - m * q["f"].dot(m)
            q["f"].normalize()
            pull = 3.4
            stands = q["up"] < .45 and q["v"] < 2
            if stands and g.down("space"):
                q["v"] = 6.5
                g.play("pop", .4)
            elif q["up"] <= 0 and go and q["v"] <= 0:
                q["v"] = 1.5                    # everybody hops on the Moon
            q["v"] -= pull * dt
            q["up"] = max(0, q["up"] + q["v"] * dt)
            if q["up"] <= 0:
                q["v"] = max(0, q["v"])
                if self.flag.isHidden():
                    self.flag.show()
                    g.say("You landed!  Your flag is flying on %s" % ("the Moon" if name == "Moon" else name), 5)
                    g.play("win", .5)
                    g.radio("moon", True)
            q["at"] = at + m * (r + q["up"])
            q["phase"] += dt * 5 * abs(go)
            q["much"] += (abs(go) * .9 - q["much"]) * min(1, dt * 6)
            self.friend_moves(at, r)
        else:
            up = g.down("space") - g.down("x")
            step = (q["f"] * go + q["n"] * up) * 9 * dt
            p = q["at"] + step
            away = p - g.pos
            if away.length() > 90:                  # the rope is only so long
                p = g.pos + away * (90 / away.length())
            if away.length() < 7:
                p = g.pos + away * (7 / max(.1, away.length()))
            q["at"] = p
            q["phase"], q["much"] = g.t * 1.1, .35
            if self.rope:
                self.rope.removeNode()
            line = LineSegs("rope")
            line.setThickness(2.5)
            line.setColor(.95, .95, .9, 1)
            end = q["at"] + q["n"] * 1.0 - q["f"] * .25
            for k in range(17):
                u = k / 16
                w = math.sin(u * math.pi)
                line.drawTo(g.pos + (end - g.pos) * u + Vec3(math.sin(g.t + u * 7), math.cos(g.t * .8 + u * 5), math.sin(g.t * .7 + u * 9)) * w * .8) if k else line.moveTo(g.pos)
            self.rope = self.root.attachNewNode(line.create())
            self.rope.setShaderOff(5)
        root.setPos(q["at"])
        root.lookAt(self.root, Point3(q["at"] + q["f"]), q["n"])
        if not q["world"]:
            root.setP(root, -14 + 6 * math.sin(g.t * .7))
            root.setR(root, 9 * math.sin(g.t * .5))
        self.suit.step(q["phase"], q["much"])
        if not q["world"] or q["up"] > 2:
            for k, s in enumerate((-1, 1)):
                self.suit.arms[k].setR(s * -38 + 6 * math.sin(g.t + k))

    def friend_moves(self, at, r):
        g, q = self.g, self.walk
        hop = abs(math.sin(g.t * 3.1)) * .55
        self.friend.setPos(self.friend_at + self.friend_up * hop)
        v = q["at"] - self.friend_at
        v = v - self.friend_up * v.dot(self.friend_up)
        if v.length() > .3:
            self.friend.lookAt(self.root, Point3(self.friend.getPos() + v), self.friend_up)
        for k, a in enumerate(self.friend_arms):
            a.setR((-1, 1)[k] * (48 + 28 * math.sin(g.t * 8 + k * 2)))
        if (q["at"] - self.friend_at).length() < 5 and "friend " + q["world"][0] not in self.told:
            self.told.add("friend " + q["world"][0])
            g.say("A little alien!  It is happy to see you", 4)
            g.play("ring", .7)

    # ---------- every frame ----------

    def update(self, dt):
        """Flash, heat, exhaust and dust. Also runs on the ground, where most of it does nothing."""
        g = self.g
        if self.flash > 0:
            self.flash = max(0, self.flash - dt * .8)
            self.sheet.setColor(*self.tint, 1)
            self.sheet.setAlphaScale(min(1, self.flash * 1.5))
            self.sheet.show() if self.flash > 0 else self.sheet.hide()
        if self.heat > 0:
            self.heat = max(0 if g.pos.z < 1500 or g.state != "fly" else 1.5, self.heat - dt)     # glows until it is down in the air
            k = min(1, self.heat / 4)
            g.shake = max(g.shake, .22 * k)
            f = way(g.h, g.p)
            if self.flash <= 0:             # everything looks orange
                self.sheet.setColor(1, .38, .08, 1)
                self.sheet.setAlphaScale(k * (.20 + .05 * math.sin(g.t * 23) + .04 * math.sin(g.t * 37)))
                self.sheet.show() if self.heat > 0 else self.sheet.hide()
            self.due = min(6, self.due + dt * 130)
            while self.due >= 1:
                self.due -= 1
                nose = random.random() < .3
                at = g.render.getRelativePoint(g.plane.root, Point3(random.uniform(-2, 2), random.uniform(13, 17), -1) if nose else Point3(random.uniform(-9, 9), random.uniform(-13, 12), random.uniform(-3, -1.8)))
                g.puff(f * g.speed * (.93 if nose else .8), random.uniform(2.2, 4.4) * (.4 + .6 * k), (1, random.uniform(.45, .85), random.uniform(.12, .40), k), .30, 0, True, at=at)
        if not self.on:
            if self.boost > .15:
                for s in (-1.15, 0, 1.15):
                    at = g.render.getRelativePoint(g.plane.root, Point3(s, -16, .2))
                    g.puff(way(g.h, g.p) * g.speed * .6, 1.6, (1, .72, .35, .8), .30, 0, True, at=at)
            return
        t = g.t
        for k, b in enumerate(self.crew):
            b.step(t * .8 + k, .3)
            b.arms[1].setP(165)
            b.arms[1].setR(26 * math.sin(t * 6 + k))
            b.root.setHpr(140 + k * 60 + 10 * math.sin(t * .4 + k), 10 * math.sin(t * .5 + k), 8 * math.sin(t * .6 + 2 * k))
        self.due = min(3, self.due + dt * 32)
        if g.speed > 20 and g.speed < 900 and not self.walk and self.due >= 1:
            self.due -= 1
            done = len(self.visited) == len(WORLDS) - 1
            col = tuple(.55 + .45 * math.sin(t * 5 + k * 2.1) for k in range(3)) + (.9,) if done else (.55, .78, 1, .55)
            at = g.render.getRelativePoint(g.plane.root, Point3(0, -17, .3))
            g.puff(way(g.h, g.p) * g.speed * .35, 2.6 if done else 1.8, col, 1.3 if done else .4, 0, True, at=at)
        self.rush(dt)
        self.signs()

    def rush(self, dt):
        """Moves the specks past the shuttle; at warp speed they are long lines."""
        g = self.g
        if self.streaks:
            self.streaks.removeNode()
            self.streaks = None
        if self.walk or g.speed < 8:
            return
        f = way(g.h, g.p)
        side = Vec3(math.cos(math.radians(g.h)), math.sin(math.radians(g.h)), 0)
        up = side.cross(f)
        self.specks[:, 1] = (self.specks[:, 1] - min(.31, g.speed * dt / 700)) % 1.0
        long = 1.2 + g.speed * .05
        line = LineSegs("dust")
        line.setThickness(1.6 + self.warp)
        blue = self.warp
        for x, y, z in self.specks:
            wide = 42 + 130 * abs(x)
            p = g.pos + side * (x * 210 + (wide * .4 if x > 0 else -wide * .4)) + up * (z * 150) + f * (y * 700 - 180)
            a = min(1, y * 5, (1 - y) * 4) * (.22 + .6 * self.warp)
            line.setColor(.8 - .2 * blue, .9, 1, 0)
            line.moveTo(p + f * long)
            line.setColor(.8 - .2 * blue, .9, 1, a)
            line.drawTo(p)
        self.streaks = self.root.attachNewNode(line.create())
        self.streaks.setShaderOff(5)
        self.streaks.setTransparency(TransparencyAttrib.MAlpha)
        self.streaks.setDepthWrite(False)
        self.streaks.setBin("fixed", 14)

    def signs(self):
        """The names of the planets."""
        g = self.g
        lens, spot = g.camLens, Point2()
        eye = g.camera.getPos(g.render)
        for tag, (name, at, r, *_) in zip(self.tags, self.worlds):
            d = (at - eye).length()
            p = g.cam.getRelativePoint(g.render, Point3(at))
            tag.hide()
            if p.y < 1 or d < r * 3 or self.walk or not lens.project(p, spot):
                continue
            high = r / d / math.tan(math.radians(lens.getVfov() / 2))
            if any(o[0] != name and (o[1] - eye).length() < d and ((o[1] - eye).cross(at - eye)).length() / d < o[2] and (o[1] - eye).dot(at - eye) > 0 for o in self.worlds):
                continue            # behind another planet
            z = spot.y + high + .03
            if abs(spot.x) < .97 and z < .93:
                tag.setText(name)
                tag.setPos(spot.x * lens.getAspectRatio(), z)
                tag.setFg((.55, 1, .6, 1) if name in self.visited or name == "Earth" else (1, .86, .30, 1))
                tag.show()
        self.count.setText("Planets  %d of %d" % (len(self.visited), len(WORLDS) - 1))

    def light(self, now):
        """Sunlight without air: bright on one side, black on the other."""
        for k in ("skyLow", "skyMid", "skyTop", "skyGlow"):
            now[k] = np.zeros(3)
        now.update(sunCol=np.array((3.5, 3.35, 3.1)), ambCol=np.array((.34, .38, .48)), night=np.array(0.0), fog=np.array(0.0), hillOn=np.array(0.0))

    def camera(self, dt, name):
        """Places the camera outside the shuttle. Returns True when it did."""
        g, cam = self.g, self.g.camera
        q = self.walk
        if q:
            f, n, tip = q["f"], q["n"], g.look_p
            if cam.getParent() != g.render:
                cam.reparentTo(g.render)
            up = 2.7 - tip * .05
            spot = q["at"] - f * 6.8 + n * up
            if q["world"]:
                v = spot - q["world"][1]
                if v.length() < q["world"][2] + .8:
                    v.normalize()
                    spot = q["world"][1] + v * (q["world"][2] + .8)
            off = spot - q["at"]
            q["cam"] = off if q["cam"] is None else q["cam"] + (off - q["cam"]) * min(1, dt * 7)
            cam.setPos(q["at"] + q["cam"])
            cam.lookAt(g.render, Point3(q["at"] + n * (1.35 + tip * .03) + f * 1.5), n)
            return True
        if name != "Behind":
            return False
        if cam.getParent() != g.render:
            cam.reparentTo(g.render)
        f, far = way(g.h, g.p), g.plane.far * (1 - .12 * self.warp)
        side = Vec3(math.cos(math.radians(g.h)), math.sin(math.radians(g.h)), 0)
        up = side.cross(f)
        want = -f * far + up * far * .25
        g.chase = want if g.chase is None else g.chase + (want - g.chase) * min(1, dt * 3.4)
        cam.setPos(g.pos + g.chase + g.jolt())
        cam.lookAt(g.render, Point3(g.pos + f * far * .5 + up * far * .06), Vec3(0, 0, 1))
        return True

    def shown_speed(self, kmh):
        """The speed on the screen, in km/h."""
        g = self.g
        if self.on:
            return g.speed * 108
        if self.heat > 0:
            return max(kmh, 26000 * (self.heat / HOT) ** 1.5)
        k = max(0, min(1, (g.pos.z - 900) / (SPACE - 900))) if self.can() and self.heat <= 0 else 0
        return kmh + (28000 - kmh) * k ** 1.6 * min(1, max(0, g.speed - 60) / 250)
