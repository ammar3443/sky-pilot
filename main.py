"""Sky Pilot: a gentle flying game. Run with:  python main.py"""
import ctypes
import math
import os
import random
import sys

from panda3d.core import (AmbientLight, AntialiasAttrib, ClockObject, DirectionalLight, Filename,
                          KeyboardButton, MouseButton, Point3, TextNode, TransparencyAttrib, Vec3,
                          WindowProperties, loadPrcFileData)

HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
SMOKE = sys.argv[sys.argv.index("--smoke") + 1] if "--smoke" in sys.argv else None

if sys.platform == "win32":
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
loadPrcFileData("", """
window-title Sky Pilot
win-size 1280 720
sync-video 1
framebuffer-multisample 1
multisamples 4
load-display pandagl
audio-library-name p3openal_audio
notify-level-audio error
vfs-case-sensitive 0
""")

from direct.gui.OnscreenText import OnscreenText  # noqa: E402
from direct.showbase.ShowBase import ShowBase  # noqa: E402

from jets import HANGAR  # noqa: E402
from plane import PAINTS, make_shadow  # noqa: E402
from shapes import Mesh, hexcol  # noqa: E402
from world import GROUND, World  # noqa: E402

AIR_MIN, LIFTOFF = 26, 27
CEILING, EDGE = 520, 2050

# name and zoom angle; where each camera sits is set per plane (see `spots` in plane.py and jets.py)
CAMERAS = [("Behind", 62), ("Cockpit", 72), ("Wing", 62), ("Nose", 72), ("Tail", 66), ("Wheels", 72),
           ("Front", 58), ("Spin around", 58), ("Fly-by", 40)]
BALLOON_COLS = [hexcol(c) for c in ("ff4d4d", "ffc928", "3fa9ff", "ff7ac0", "9b5cff", "ff8a24")]


class Game(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)
        self.disableMouse()
        self.setBackgroundColor(.80, .93, .99)
        self.render.setAntialias(AntialiasAttrib.MMultisample)
        self.fake = {}          # key presses made up by the test script
        self.big = not SMOKE and hasattr(self.win, "requestProperties")
        if self.big:
            self.set_fullscreen(True)

        sun = DirectionalLight("sun")
        sun.setColor((1.0, .96, .86, 1))
        sun_np = self.render.attachNewNode(sun)
        sun_np.setHpr(-40, -52, 0)
        sky = AmbientLight("sky")
        sky.setColor((.46, .50, .58, 1))
        self.render.setLight(sun_np)
        self.render.setLight(self.render.attachNewNode(sky))

        self.world = World(self.render)
        self.plane, self.plane_i, self.cam_i = None, 0, 0
        self.best = 0
        self.targets, self.bits = [], []
        self._load_sounds()
        self._make_hud()
        self.t, self.spin, self.spin_up = 0.0, 0.0, 12.0
        self.drag = None
        self.flyby = None
        self.state = "title"
        self.choose_plane(0)
        self.place_targets()
        self.show_title(True)

        for key, fn in (("space", self.on_space), ("enter", self.on_space), ("escape", self.on_escape),
                        ("q", self.on_quit), ("c", self.next_camera), ("r", self.on_restart),
                        ("m", self.on_mute), ("f", self.on_full), ("h", self.to_hangar),
                        ("arrow_left", lambda: self.pick(-1)), ("arrow_right", lambda: self.pick(1)),
                        ("arrow_up", lambda: self.pick_colour(1)),
                        ("arrow_down", lambda: self.pick_colour(-1))):
            self.accept(key, fn)
        for i in range(len(CAMERAS)):
            self.accept(str(i + 1), self.set_camera, [i])
        self.taskMgr.add(self.tick, "tick")

    # ---------- set-up ----------

    def set_fullscreen(self, on):
        p = WindowProperties()
        w, h = self.pipe.getDisplayWidth(), self.pipe.getDisplayHeight()
        p.setUndecorated(on)
        if on:
            p.setOrigin(0, 0)
            p.setSize(w, h)
        else:
            p.setSize(1280, 720)
            p.setOrigin((w - 1280) // 2, (h - 720) // 2)
        self.win.requestProperties(p)
        self.big = on

    def _load_sounds(self):
        def load(name):
            return self.loader.loadSfx(Filename.fromOsSpecific(os.path.join(HERE, "assets", name)))
        self.snd = {n: load(n + ".wav") for n in ("engine", "jet", "pop", "ring", "boing", "win")}
        self.muted = False
        for n in ("engine", "jet"):
            self.snd[n].setLoop(True)
            self.snd[n].setVolume(0)
            self.snd[n].play()

    def play(self, name, volume=.7):
        if not self.muted:
            self.snd[name].setVolume(volume)
            self.snd[name].play()

    def _make_hud(self):
        font = None
        path = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts", "segoeuib.ttf")
        if os.path.exists(path):
            try:
                font = self.loader.loadFont(Filename.fromOsSpecific(os.path.realpath(path)).getFullpath())
                font.setPixelsPerUnit(90)
            except OSError:
                font = None     # fall back to the built-in lettering

        def text(parent, x, y, size, align=TextNode.ACenter, col=(1, 1, 1, 1)):
            return OnscreenText(text="", parent=parent, pos=(x, y), scale=size, fg=col, align=align,
                                shadow=(.04, .16, .32, .75), mayChange=True, **({"font": font} if font else {}))
        L, R = TextNode.ALeft, TextNode.ARight
        self.hud_nodes = [self.a2dTopLeft, self.a2dTopRight, self.a2dBottomLeft, self.a2dBottomRight]
        self.h_score = text(self.a2dTopLeft, .06, -.13, .085, L)
        self.h_rings = text(self.a2dTopLeft, .06, -.23, .06, L)
        self.h_cam = text(self.a2dTopRight, -.06, -.12, .065, R)
        self.h_camhint = text(self.a2dTopRight, -.06, -.19, .042, R)
        self.h_speed = text(self.a2dBottomLeft, .06, .15, .07, L)
        self.h_height = text(self.a2dBottomLeft, .06, .06, .07, L)
        self.h_keys = text(self.a2dBottomRight, -.06, .06, .042, R)
        self.h_msg = text(self.aspect2d, 0, .42, .12, col=(1, .87, .25, 1))
        self.msg_left = 0
        m = Mesh()
        gold, edge = hexcol("ffd23f"), hexcol("123a63")
        for grow, col in ((.018, edge), (0, gold)):
            m.tri((-.07 - grow * 1.6, 0, 0 - grow), (.07 + grow * 1.6, 0, 0 - grow), (0, 0, .1 + grow * 1.6), col)
            m.quad((-.028 - grow, 0, -.08 - grow), (.028 + grow, 0, -.08 - grow), (.028 + grow, 0, .01),
                   (-.028 - grow, 0, .01), col)
        self.arrow = m.node(self.a2dTopCenter)
        self.arrow.setTwoSided(True)
        self.arrow.setPos(0, 0, -.16)
        self.h_arrow = text(self.a2dTopCenter, 0, -.33, .05)

        self.title = self.aspect2d.attachNewNode("title")
        band = Mesh()
        band.quad((-4, 0, -1), (4, 0, -1), (4, 0, -.36), (-4, 0, -.36), (14, 52, 96, 255))
        b = band.node(self.title)
        b.setTwoSided(True)
        b.setTransparency(TransparencyAttrib.MAlpha)
        b.setAlphaScale(.82)
        text(self.title, 0, .68, .26).setText("Sky Pilot")
        self.t_plane = text(self.title, 0, -.49, .1)
        self.t_go = text(self.title, 0, -.73, .09, col=(1, .87, .25, 1))
        self.t_go.setText("Press SPACE to fly!")
        self.t_col = text(self.title, 0, -.59, .052)
        text(self.title, 0, -.84, .048).setText(
            "Arrow keys steer      W or SPACE faster      S slower      C changes camera")
        text(self.title, 0, -.93, .048).setText("Pop the balloons and fly through the rings")

        self.pause = self.aspect2d.attachNewNode("pause")
        k = Mesh()
        k.quad((-4, 0, -2), (4, 0, -2), (4, 0, 2), (-4, 0, 2), (14, 52, 96, 255))
        kn = k.node(self.pause)
        kn.setTwoSided(True)
        kn.setTransparency(TransparencyAttrib.MAlpha)
        kn.setAlphaScale(.72)
        text(self.pause, 0, .3, .2).setText("Paused")
        text(self.pause, 0, .02, .09, col=(1, .87, .25, 1)).setText("SPACE: keep flying")
        text(self.pause, 0, -.14, .07).setText("R: back to the runway")
        text(self.pause, 0, -.26, .07).setText("H: pick another plane")
        text(self.pause, 0, -.38, .07).setText("Q: quit the game")
        self.pause.hide()

    def show_title(self, on):
        self.title.show() if on else self.title.hide()
        for n in self.hud_nodes + [self.a2dTopCenter]:
            n.hide() if on else n.show()
        self.t_plane.setText("<   %s   >" % self.plane.name)
        self.t_col.setText("Left and right: pick a plane      Up and down: colour (%s)" % PAINTS[self.paint][0])

    # ---------- buttons ----------

    def on_space(self):
        if self.state == "title":
            self.state = "fly"
            self.show_title(False)
            self.say("Hold SPACE to go!", 4)
        elif self.state == "pause":
            self.state = "fly"
            self.pause.hide()

    def on_escape(self):
        if self.state == "fly":
            self.state = "pause"
            self.pause.show()
        elif self.state == "pause":
            self.on_space()
        else:
            self.userExit()

    def on_quit(self):
        if self.state == "pause":
            self.userExit()

    def on_restart(self):
        if self.state != "title":
            self.reset()
            self.state = "fly"
            self.pause.hide()
            self.say("Hold SPACE to go!", 3)

    def on_mute(self):
        self.muted = not self.muted
        self.say("Sound off" if self.muted else "Sound on", 1.2)

    def on_full(self):
        self.set_fullscreen(not self.big)

    def pick(self, step):
        if self.state == "title":
            self.choose_plane((self.plane_i + step) % len(HANGAR))
            self.show_title(True)

    def pick_colour(self, step):
        if self.state == "title":
            self.paint = (self.paint + step) % len(PAINTS)
            self.plane.set_paint(self.paint)
            self.show_title(True)

    def choose_plane(self, i):
        self.camera.reparentTo(self.render)     # it may be riding on the old plane
        if self.plane:
            self.plane.root.removeNode()
            self.shadow.removeNode()
        self.plane_i = i
        self.plane = HANGAR[i](self.render)
        self.shadow = make_shadow(self.render, self.plane)
        self.paint = self.plane.colour
        self.plane.set_paint(self.paint)
        self.reset()

    def to_hangar(self):
        if self.state == "pause":
            self.pause.hide()
            self.state = "title"
            self.reset()
            self.show_title(True)

    def next_camera(self):
        self.set_camera((self.cam_i + 1) % len(CAMERAS))

    def set_camera(self, i):
        if self.state == "title":
            return
        self.cam_i, self.flyby, self.chase = i, None, None
        self.spin_up = 12.0

    def say(self, words, seconds=2.2):
        self.h_msg.setText(words)
        self.msg_left = seconds

    # ---------- flying ----------

    def reset(self):
        self.pos = Vec3(0, -270, GROUND + self.plane.wheel)
        self.h = self.p = self.r = 0.0
        self.speed = self.throttle = 0.0
        self.ground, self.bounce, self.chase, self.flyby = True, 0.0, None, None
        self.steer = self.lift = 0.0

    def held(self, *names):
        for n in names:
            if self.fake.get(n):
                return True
            b = KeyboardButton.asciiKey(n) if len(n) == 1 else getattr(KeyboardButton, n)()
            if self.mouseWatcherNode and self.mouseWatcherNode.isButtonDown(b):
                return True
        return False

    def fly(self, dt):
        steer = self.held("right") - self.held("left")
        lift = self.held("up") - self.held("down")
        if self.held("space", "w"):
            self.throttle = min(1, self.throttle + dt * .7)
        if self.held("s"):
            self.throttle = max(0, self.throttle - dt * .9)

        out = math.hypot(self.pos.x, self.pos.y)
        if out > EDGE and not self.ground:      # turn the plane home at the edge of the world
            home = math.degrees(math.atan2(self.pos.x, -self.pos.y))
            diff = (home - self.h + 180) % 360 - 180
            if abs(diff) > 25:
                steer = -1 if diff > 0 else 1
                if self.msg_left <= 0:
                    self.say("Turning back to the island!", 2)
        self.steer, self.lift = steer, lift
        ease = min(1, dt * 2.6)

        if self.ground:
            goal = self.throttle * self.plane.top
            self.speed += max(-16 * dt, min(self.plane.push * dt, goal - self.speed))
            self.h -= steer * min(1, self.speed / 8) * 38 * dt
            self.r += (0 - self.r) * ease
            self.p += (0 - self.p) * ease
            a = math.radians(self.h)
            self.pos += Vec3(-math.sin(a), math.cos(a), 0) * self.speed * dt
            g = self.world.height(self.pos.x, self.pos.y)
            if g < 1 or self.world.slope(self.pos.x, self.pos.y) > .4:
                self.hop(g)
            else:
                self.pos.z = g + self.plane.wheel
                if self.speed > LIFTOFF and self.throttle > .3 and (lift > 0 or self.speed > 46):
                    self.ground = False
                    self.p = max(self.p, 5)
                    self.bounce = .9
                    self.say("Take off!", 2)
            return

        goal = AIR_MIN + self.throttle * (self.plane.top - AIR_MIN)
        self.speed += (goal - self.speed) * min(1, dt * .7)
        self.speed = max(22, self.speed)
        self.r += (steer * 48 - self.r) * ease
        self.h -= self.r / 48 * self.plane.turn * dt
        want = lift * 30
        if lift == 0 and self.throttle < .15:
            want = -6                       # with the engine idling, glide gently down
        if self.pos.z > CEILING:
            want = min(want, -4)
        if self.bounce > 0:
            self.bounce -= dt
            want = max(want, 16)
        self.p += (want - self.p) * ease
        a, b = math.radians(self.h), math.radians(self.p)
        self.pos += Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)) * self.speed * dt

        g = self.world.height(self.pos.x, self.pos.y)
        if self.pos.z <= g + self.plane.wheel:
            flat = g > 1 and self.world.slope(self.pos.x, self.pos.y) < .3
            if flat and self.p < 6:
                self.ground = True
                self.pos.z = g + self.plane.wheel
                if self.p < -16:
                    self.play("boing")
                    self.say("Bumpy landing!")
                elif self.world.on_runway(self.pos.x, self.pos.y):
                    self.play("win", .5)
                    self.say("Great landing!  Hold S to stop", 3)
                else:
                    self.say("You landed on the grass!")
                self.bounce = 0
            else:
                self.hop(g)

    def hop(self, g):
        """Nobody crashes here: the plane bounces off water and mountains."""
        if self.bounce <= 0:
            self.play("boing")
            self.say("Splash!  Boing!" if g < 1 else "Boing!")
        self.ground = False
        self.pos.z = g + self.plane.wheel + .3
        self.p, self.bounce = max(self.p, 24), 1.3
        self.speed = max(self.speed, 30)

    # ---------- balloons and rings ----------

    def place_targets(self):
        for t in self.targets:
            t["np"].removeNode()
        self.targets = []
        rnd = random.Random(self.best * 31 + 5)
        spots = [(0, 330, 42), (-40, 520, 62), (110, 640, 80)]     # the first ones line up with the runway
        while len(spots) < 20:
            a, r = rnd.uniform(0, 6.283), rnd.uniform(350, 1350)
            x, y = math.cos(a) * r, math.sin(a) * r
            if all(math.hypot(x - q[0], y - q[1]) > 190 for q in spots):
                spots.append((x, y, self.world.height(x, y) + rnd.uniform(40, 100)))
        for i, (x, y, z) in enumerate(spots):
            m = Mesh()
            col = BALLOON_COLS[i % len(BALLOON_COLS)]
            m.ball(0, 0, 0, 7.5, col, 12, 18, 1.18)
            m.tube([(-10.4, 1.5), (-8.4, .2)], col, axis="z", sides=8)
            m.box(0, 0, -17, .22, .22, 14, hexcol("ffffff"))
            np = m.node(self.render)
            np.setPos(x, y, z)
            self.targets.append({"kind": "balloon", "np": np, "z": z, "col": col, "phase": i})
        for i in range(8):
            a, r = i * .785 + .5, 760
            x, y = math.cos(a) * r, math.sin(a) * r
            z = max(self.world.height(x + dx, y + dy) for dx in (-60, 0, 60) for dy in (-60, 0, 60)) + 45
            m = Mesh()
            m.torus(17, 1.7, [hexcol("ffd23f"), hexcol("ff7a1a")])
            np = m.node(self.render)
            np.setPos(x, y, z)
            np.setH(math.degrees(a))
            self.targets.append({"kind": "ring", "np": np, "z": z, "col": hexcol("ffd23f"), "phase": i})
        self.total = {"balloon": len(spots), "ring": 8}
        self.got = {"balloon": 0, "ring": 0}

    def check_targets(self, dt):
        near, near_d = None, 1e9
        for t in list(self.targets):
            np = t["np"]
            if t["kind"] == "balloon":
                np.setZ(t["z"] + math.sin(self.t * 1.3 + t["phase"]) * 1.6)
            d = (np.getPos() - self.pos).length()
            if d < (13.5 if t["kind"] == "balloon" else 17) + self.plane.reach:    # generous on purpose
                self.targets.remove(t)
                self.got[t["kind"]] += 1
                self.burst(np.getPos(), t["col"])
                np.removeNode()
                if t["kind"] == "balloon":
                    self.play("pop", 1)
                    self.say("Pop!", 1)
                else:
                    self.play("ring")
                    self.say("Through the ring!", 1.4)
                if not self.targets:
                    self.best += 1
                    self.play("win", 1)
                    self.place_targets()
                    self.say("You got them ALL!  Ace pilot!", 6)
                    return
            elif d < near_d:
                near, near_d = t, d
        if near:
            v = near["np"].getPos() - self.pos
            self.arrow.setR(math.degrees(math.atan2(v.x, v.y)) + self.h)
            tip = "Higher!" if v.z > 22 else "Lower!" if v.z < -22 else ""
            self.h_arrow.setText(tip if near_d < 500 else "")

    def burst(self, pos, col):
        for _ in range(26):
            m = Mesh()
            m.box(0, 0, 0, 1.1, 1.1, .25, random.choice([col, hexcol("ffffff"), hexcol("ffd23f")]))
            np = m.node(self.render)
            np.setPos(pos)
            v = Vec3(random.gauss(0, 1), random.gauss(0, 1), random.gauss(.3, 1))
            v.normalize()
            a = math.radians(self.h)
            v = v * random.uniform(8, 26) + Vec3(-math.sin(a), math.cos(a), 0) * self.speed * .8
            self.bits.append([np, v, 1.6])

    def move_bits(self, dt):
        for b in list(self.bits):
            b[2] -= dt
            b[1].z -= 14 * dt
            b[0].setPos(b[0].getPos() + b[1] * dt)
            b[0].setHpr(b[0].getHpr() + Vec3(300, 420, 0) * dt)
            if b[2] <= 0:
                b[0].removeNode()
                self.bits.remove(b)

    # ---------- cameras ----------

    def move_camera(self, dt):
        name, fov = CAMERAS[self.cam_i]
        if self.state == "title":
            name, fov = "Title", 50
        at, look = self.plane.camera_spot(name)
        far = self.plane.far
        self.plane.show_inside(name == "Cockpit")
        self.camLens.setMinFov(fov * .72)
        self.camLens.setNearFar(.1 if name == "Cockpit" else .5, 7500)
        a = math.radians(self.h)
        fwd = Vec3(-math.sin(a), math.cos(a), 0)
        if at:
            if self.camera.getParent() != self.plane.root:
                self.camera.reparentTo(self.plane.root)
            self.camera.setPos(*at)
            self.camera.lookAt(self.plane.root, Point3(*look), Vec3(0, 0, 1))
            return
        if self.camera.getParent() != self.render:
            self.camera.reparentTo(self.render)
        aim = Point3(self.pos)
        if name == "Behind":
            want = self.pos - fwd * far + Vec3(0, 0, far * (.3 - self.p * .007))
            if self.chase is None:
                self.chase = self.pos - want
            # Smooth the offset, not the position, so speed never leaves the camera behind.
            self.chase += ((self.pos - want) - self.chase) * min(1, dt * 3.2)
            cam = self.pos - self.chase
            aim = self.pos + fwd * 8 + Vec3(0, 0, 1.6)
        elif name in ("Spin around", "Title"):
            mw = self.mouseWatcherNode
            if name != "Title" and mw and mw.hasMouse() and mw.isButtonDown(MouseButton.one()):
                m = (mw.getMouseX(), mw.getMouseY())
                if self.drag:
                    self.spin -= (m[0] - self.drag[0]) * 160
                    self.spin_up = max(-8, min(70, self.spin_up - (m[1] - self.drag[1]) * 70))
                self.drag = m
            else:
                self.drag = None
                self.spin += dt * (14 if name == "Title" else 24)
            s, u = math.radians(self.spin + 205), math.radians(self.spin_up)
            far *= .92 if name == "Title" else .85
            cam = self.pos + Vec3(math.sin(s) * math.cos(u), math.cos(s) * math.cos(u), math.sin(u)) * far
        else:
            if self.flyby is None or (self.flyby - self.pos).length() > 170:
                side = Vec3(fwd.y, -fwd.x, 0)
                self.flyby = self.pos + fwd * (110 if self.speed > 5 else 25) + side * (18 + far * .6)
                self.flyby.z = max(self.world.height(self.flyby.x, self.flyby.y) + 3, self.pos.z - 12)
            cam = Vec3(self.flyby)
        cam.z = max(cam.z, self.world.height(cam.x, cam.y) + 1.2)
        self.camera.setPos(cam)
        self.camera.lookAt(self.render, aim, Vec3(0, 0, 1))

    # ---------- every frame ----------

    def tick(self, task):
        dt = min(.05, ClockObject.getGlobalClock().getDt())
        self.step(dt)
        return task.cont

    def step(self, dt):
        if self.state != "pause":
            self.t += dt
            if self.state == "fly":
                self.fly(dt)
                self.check_targets(dt)
            self.move_bits(dt)
            self.update_scene(dt)
        self.update_hud(dt)
        volume = 0 if self.muted or self.state != "fly" else .16 + .3 * self.throttle
        mine, other = ("jet", "engine") if self.plane.jet_sound else ("engine", "jet")
        self.snd[mine].setVolume(volume)
        self.snd[other].setVolume(0)
        self.snd[mine].setPlayRate(.7 + self.throttle * .8 + (self.speed / self.plane.top) * .3)

    def update_scene(self, dt):
        root, g = self.plane.root, self.world.height(self.pos.x, self.pos.y)
        root.setPos(self.pos)
        root.setHpr(self.h, self.p, self.r)
        up = self.pos.z - g - self.plane.wheel
        self.plane.animate(self.t, dt, self.steer, self.lift, max(.15, self.throttle),
                           self.speed, max(0, up), -self.h)
        self.shadow.setPos(self.pos.x, self.pos.y, g + .3)
        self.shadow.setH(self.h)
        self.shadow.setAlphaScale(max(.12, .42 - up / 400))
        self.move_camera(dt)
        self.world.sky.setPos(self.camera.getPos(self.render))

    def update_hud(self, dt):
        if self.state == "title":
            self.t_go.setScale(.1 + .006 * math.sin(self.t * 4))
            return
        up = max(0, self.pos.z - self.world.height(self.pos.x, self.pos.y) - self.plane.wheel)
        self.h_score.setText("Balloons  %d / %d" % (self.got["balloon"], self.total["balloon"]))
        self.h_rings.setText("Rings  %d / %d" % (self.got["ring"], self.total["ring"]))
        self.h_cam.setText("%d  %s" % (self.cam_i + 1, CAMERAS[self.cam_i][0]))
        self.h_camhint.setText("Drag the mouse to look" if self.cam_i == 7 else "C or 1-9 changes camera")
        self.h_speed.setText("Speed  %d" % round(self.speed * 2))
        self.h_height.setText("Height  %d" % round(up))
        self.h_keys.setText("Arrows steer    W faster    S slower    R runway    Esc pause")
        self.msg_left -= dt
        if self.msg_left <= 0:
            self.h_msg.setText("")


def main():
    game = Game()
    if SMOKE:       # used to check the packaged game: fly for a moment, save a picture, close
        game.on_space()
        game.fake = {"space": True}
        for _ in range(240):
            game.step(1 / 30)
        for _ in range(4):
            game.taskMgr.step()
        game.win.saveScreenshot(Filename.fromOsSpecific(SMOKE))
        sound = game.snd["engine"].length()
        with open(SMOKE + ".txt", "w") as f:
            f.write("speed %.1f height %.1f airborne %s engine sound %.2fs gpu %s\n" % (
                game.speed, game.pos.z, not game.ground, sound, game.win.getGsg().getDriverRenderer()))
        return
    game.run()


if __name__ == "__main__":
    main()
