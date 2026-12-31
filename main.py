"""Sky Pilot: fly real-looking planes round an island. Run with:  python main.py"""
import ctypes
import math
import os
import random
import sys

import numpy as np
from panda3d.core import (AntialiasAttrib, BitMask32, CardMaker, ClockObject, Filename, FrameBufferProperties,
                          GraphicsOutput, GraphicsPipe, KeyboardButton, LColor, MouseButton, NodePath, OrthographicLens,
                          PerspectiveLens, Camera, Point2, Point3, SamplerState, TextNode, Texture,
                          TransparencyAttrib, Vec3, Vec4, WindowProperties, loadPrcFileData)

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
textures-power-2 none
""")

from direct.gui.OnscreenText import OnscreenText  # noqa: E402
from direct.showbase.ShowBase import ShowBase  # noqa: E402

import shaders  # noqa: E402
from cockpit import WORDS, Cockpit, make_room  # noqa: E402
from jets import HANGAR  # noqa: E402
from layout import GROUND, SUN  # noqa: E402
from shapes import Mesh, hexcol  # noqa: E402
from world import NO_SHADOW, World  # noqa: E402

CEILING, EDGE = 1500, 4300
START = (0, -690)
CAMERAS = [("Behind", 62), ("Cockpit", 84), ("Wing", 66), ("Nose", 72), ("Tail", 66), ("Wheels", 72),
           ("Front", 58), ("Spin around", 58), ("Fly-by", 40)]
BALLOONS = [hexcol(c) for c in ("e02f2f", "f2b01e", "2f86d8", "e85c9f", "7d46d6", "f07a1c")]


class Textures:
    """Loads pictures from the assets folder, once each."""
    def __init__(self, loader):
        self.loader, self.done = loader, {}
        with open(self.path("titles.txt")) as f:
            self.ratios = {k: float(v) for k, v in (line.split() for line in f)}

    @staticmethod
    def path(name):
        return os.path.join(HERE, "assets", name)

    def __call__(self, name, repeat=True, aniso=8):
        if name not in self.done:
            t = self.loader.loadTexture(Filename.fromOsSpecific(self.path(name)))
            wrap = SamplerState.WMRepeat if repeat else SamplerState.WMClamp
            t.setWrapU(wrap)
            t.setWrapV(wrap)
            t.setMinfilter(SamplerState.FTLinearMipmapLinear)
            t.setMagfilter(SamplerState.FTLinear)
            t.setAnisotropicDegree(aniso)
            self.done[name] = t
        return self.done[name]


class Game(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)
        self.disableMouse()
        self.setBackgroundColor(.70, .80, .92)
        self.render.setAntialias(AntialiasAttrib.MMultisample)
        self.fake = {}          # key presses made up by the test script
        self.big = not SMOKE and hasattr(self.win, "requestProperties")
        if self.big:
            self.set_fullscreen(True)
        self.font = self._font()
        self._loading()
        self.tex = Textures(self.loader)
        self._light()
        self.world = World(self.render, self.tex)
        self._room()
        self.plane, self.inside, self.plane_i, self.cam_i = None, None, 0, 0
        self.rounds, self.targets, self.bits = 0, [], []
        self.crashes = True
        self.t, self.spin, self.spin_up = 0.0, 0.0, 10.0
        self.look_h = self.look_p = 0.0
        self.drag = self.grab = self.flyby = self.chase = None
        self.slow = 0.0
        self._sounds()
        self._hud()
        self._park_planes()
        self.state = "title"
        self.choose_plane(1)
        self.place_targets()
        self.show_title(True)
        self.wait_text.removeNode()

        for key, fn in (("space", self.on_space), ("enter", self.on_space), ("escape", self.on_escape),
                        ("q", self.on_quit), ("c", self.next_camera), ("r", self.on_restart), ("m", self.on_mute),
                        ("f11", lambda: self.set_fullscreen(not self.big)), ("h", self.to_hangar), ("x", self.on_crashes),
                        ("z", lambda: self.set_quality(not self.high, True)),
                        ("g", lambda: self.press("gear")), ("f", lambda: self.press("flaps")), ("l", lambda: self.press("lights")),
                        ("e", lambda: self.press("engine")), ("b", lambda: self.press("brake")), ("p", lambda: self.press("pilot")), ("n", self.on_nose),
                        ("arrow_left", lambda: self.pick(-1)), ("arrow_right", lambda: self.pick(1)),
                        ("arrow_up", lambda: self.pick_colour(1)), ("arrow_down", lambda: self.pick_colour(-1)),
                        ("mouse1", self.on_click), ("mouse1-up", self.on_release)):
            self.accept(key, fn)
        for i in range(len(CAMERAS)):
            self.accept(str(i + 1), self.set_camera, [i])
        self.taskMgr.add(self.tick, "tick")

    # ---------- set-up ----------

    def set_fullscreen(self, on):
        if not hasattr(self.win, "requestProperties"):
            return
        p = WindowProperties()
        w, h = self.pipe.getDisplayWidth(), self.pipe.getDisplayHeight()
        p.setUndecorated(on)
        p.setOrigin(*((0, 0) if on else ((w - 1280) // 2, (h - 720) // 2)))
        p.setSize(*((w, h) if on else (1280, 720)))
        self.win.requestProperties(p)
        self.big = on

    def _font(self):
        path = os.path.realpath(os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts", "segoeuib.ttf"))
        try:
            font = self.loader.loadFont(Filename.fromOsSpecific(path).getFullpath())
            font.setPixelsPerUnit(90)
            return font
        except OSError:
            return None         # fall back to the built-in lettering

    def text(self, parent, x, y, size, align=TextNode.ACenter, col=(1, 1, 1, 1), words=""):
        return OnscreenText(text=words, parent=parent, pos=(x, y), scale=size, fg=col, align=align,
                            shadow=(.02, .06, .12, .8), mayChange=True, **({"font": self.font} if self.font else {}))

    def _loading(self):
        self.wait_text = self.text(self.aspect2d, 0, 0, .12, words="Getting the island ready...")
        for _ in range(3):
            self.graphicsEngine.renderFrame()

    def _light(self):
        r, tex = self.render, self.tex
        r.setShader(shaders.make(shaders.THING_V, shaders.THING_F))
        white = Texture("white")
        white.setup2dTexture(1, 1, Texture.TUnsignedByte, Texture.FRgba8)
        white.setClearColor(LColor(1, 1, 1, 1))
        white.makeRamImage()
        for name, value in (("look", (0, 0, 0, 0)), ("box", (0, 0, 1, 1)), ("belly", Vec3(1)), ("camPos", Vec3(0)), ("time", 0.0),
                            ("decalTex", white), ("noiseTex", tex("noise.png")), ("reliefTex", tex("relief.png", repeat=False)),
                            ("groundTex", tex("ground.jpg", repeat=False, aniso=16))):
            r.setShaderInput(name, value)
        # the shadow camera looks down from the sun at the area round the plane
        self.shadow_tex = Texture("shadow")
        self.shadow_tex.setFormat(Texture.FDepthComponent)
        self.shadow_tex.setMinfilter(SamplerState.FTShadow)
        self.shadow_tex.setMagfilter(SamplerState.FTShadow)
        for wrap in (self.shadow_tex.setWrapU, self.shadow_tex.setWrapV):
            wrap(SamplerState.WMClamp)
        fb = FrameBufferProperties()
        fb.setDepthBits(24)
        self.shadow_size = 2048
        self.shadow_buf = self.graphicsEngine.makeOutput(
            self.pipe, "shadow", -10, fb, WindowProperties.size(self.shadow_size, self.shadow_size),
            GraphicsPipe.BFRefuseWindow, self.win.getGsg(), self.win)
        self.shadow_buf.addRenderTexture(self.shadow_tex, GraphicsOutput.RTMBindOrCopy, GraphicsOutput.RTPDepth)
        self.sun_lens = OrthographicLens()
        self.sun_reach = 0
        node = Camera("sun", self.sun_lens)
        node.setScene(r)
        node.setCameraMask(NO_SHADOW)
        plain = NodePath("plain")
        plain.setShaderOff(100)
        plain.setTextureOff(100)
        node.setInitialState(plain.getState())
        node.setLodCenter(self.camera)
        self.sun_cam = r.attachNewNode(node)
        self.sun_cam.lookAt(Point3(-SUN[0], -SUN[1], -SUN[2]))
        self.shadow_buf.makeDisplayRegion().setCamera(self.sun_cam)
        self.cam.node().setCameraMask(BitMask32.bit(0))
        r.setShaderInput("shadowTex", self.shadow_tex)
        self.set_quality(True)

    def set_quality(self, high, say=False):
        self.high = high
        self.render.setShaderInput("shadowOn", 1.0 if high else 0.0)
        self.shadow_buf.setActive(high)
        if hasattr(self, "world"):
            self.cam.node().setLodScale(1.0 if high else 2.6)
        if say:
            self.say("Best graphics" if high else "Faster graphics", 1.6)

    def _aim_sun(self):
        reach = max(70, self.plane.far * 2.4)
        if reach != self.sun_reach:
            self.sun_reach = reach
            self.sun_lens.setFilmSize(reach * 2, reach * 2)
            self.sun_lens.setNearFar(10, 4600)
        cam, step = self.sun_cam, reach * 2 / self.shadow_size
        cam.setPos(0, 0, 0)
        p = cam.getRelativePoint(self.render, Point3(self.pos))     # move in whole pixels so shadows do not shimmer
        p = Point3(round(p.x / step) * step, p.y - 900, round(p.z / step) * step)
        cam.setPos(self.render.getRelativePoint(cam, p))
        self.render.setShaderInput("shadowMat", self.render.getMat(cam) * self.sun_lens.getProjectionMat())

    def _room(self):
        """The inside of the plane is drawn on top of the outside view, with its own camera."""
        self.room = make_room()
        for name in ("noise.png", "ground.jpg"):
            self.room.setShaderInput(name.split(".")[0] + "Tex", self.tex(name))
        self.room.setShaderInput("decalTex", self.tex("noise.png"))
        shore = Texture("shore")        # above half is land, for the map screens
        h = self.world.h
        shore.setup2dTexture(h.shape[1], h.shape[0], Texture.TUnsignedByte, Texture.FLuminance)
        shore.setRamImage(np.clip(h * 12 + 128, 0, 255).astype(np.uint8).tobytes())
        shore.setWrapU(SamplerState.WMClamp)
        shore.setWrapV(SamplerState.WMClamp)
        self.room.setShaderInput("shoreTex", shore)
        self.room.setAntialias(AntialiasAttrib.MMultisample)
        self.room_lens = PerspectiveLens()
        self.room_lens.setNearFar(.03, 12)
        self.room_cam = self.room.attachNewNode(Camera("room", self.room_lens))
        self.room_view = self.win.makeDisplayRegion()
        self.room_view.setSort(5)
        self.room_view.setClearDepthActive(True)
        self.room_view.setCamera(self.room_cam)
        self.room_view.setActive(False)

    def _park_planes(self):
        by = {c.__name__: c for c in HANGAR}
        rows = [("B787", 122, -230, -90, 0), ("B737", 122, -50, -90, 2), ("A380", 118, -140, -90, 1), ("Trainer", 98, 300, 200, 4),
                ("Fighter", -1200, -1480, 80, 6), ("Fighter", -1200, -1430, 80, 6), ("Bomber", -1212, -1330, 90, 7), ("Cargo", 100, 420, 90, 8)]
        for name, x, y, h, colour in rows:
            p = by[name](self.render, self.tex)
            p.set_paint(colour)
            for np, _ in p.glows:
                np.removeNode()
            for np in p.flames + [d for _, d in p.props if d]:
                np.removeNode()
            p.root.setPos(x, y, GROUND + p.wheel)
            p.root.setH(h)
            p.root.flattenStrong()
            across, along = (p.length / 2, p.span) if abs(math.sin(math.radians(h))) > .7 else (p.span, p.length / 2)
            self.world.solid(x, y, GROUND, GROUND + p.wheel * 1.7, across * .9, along * .9, "a parked plane")

    def _sounds(self):
        names = ("engine", "jet", "pop", "ring", "boing", "win", "crash", "splash", "click", "chime",
                 "say_pullup", "say_stall", "say_gear", "say_bank", "say_sink", "say_overspeed",
                 "say_c100", "say_c50", "say_c30", "say_c20", "say_c10")
        self.snd = {n: self.loader.loadSfx(Filename.fromOsSpecific(self.tex.path(n + ".wav"))) for n in names}
        self.muted = False
        for n in ("engine", "jet"):
            self.snd[n].setLoop(True)
            self.snd[n].setVolume(0)
            self.snd[n].play()

    def play(self, name, volume=.7):
        if not self.muted:
            self.snd[name].setVolume(volume)
            self.snd[name].play()

    def _hud(self):
        text, L, R = self.text, TextNode.ALeft, TextNode.ARight
        gold = (1, .86, .30, 1)
        self.hud_nodes = [self.a2dTopLeft, self.a2dTopRight, self.a2dBottomLeft, self.a2dBottomRight, self.a2dTopCenter]
        self.h_score = text(self.a2dTopLeft, .06, -.11, .065, L)
        self.h_rings = text(self.a2dTopLeft, .06, -.19, .05, L)
        self.h_cam = text(self.a2dTopRight, -.06, -.11, .055, R)
        self.h_hint = text(self.a2dTopRight, -.06, -.17, .036, R)
        self.h_speed = text(self.a2dBottomLeft, .06, .21, .062, L)
        self.h_height = text(self.a2dBottomLeft, .06, .135, .062, L)
        self.h_power = text(self.a2dBottomLeft, .06, .065, .045, L)
        self.h_keys = text(self.a2dBottomRight, -.06, .06, .036, R)
        self.h_msg = text(self.aspect2d, 0, .42, .11, col=gold)
        self.h_tip = text(self.aspect2d, 0, 0, .05, col=gold)
        self.h_warn = text(self.aspect2d, 0, .24, .10, col=(1, .16, .10, 1))
        self.msg_left = 0
        m = Mesh()
        for grow, col in ((.016, hexcol("0d2338")), (0, hexcol("ffd23f"))):
            m.tri((-.06 - grow * 1.6, 0, -grow), (.06 + grow * 1.6, 0, -grow), (0, 0, .085 + grow * 1.6), col)
            m.quad((-.024 - grow, 0, -.07 - grow), (.024 + grow, 0, -.07 - grow), (.024 + grow, 0, .01), (-.024 - grow, 0, .01), col)
        self.arrow = m.node(self.a2dTopCenter)
        self.arrow.setTwoSided(True)
        self.arrow.setPos(0, 0, -.14)
        self.h_arrow = text(self.a2dTopCenter, 0, -.28, .045)

        def band(parent, low, high, alpha):
            cm = CardMaker("band")
            cm.setFrame(-4, 4, low, high)
            np = parent.attachNewNode(cm.generate())
            np.setColor(.03, .08, .14, alpha)
            np.setTransparency(TransparencyAttrib.MAlpha)
        self.title = self.aspect2d.attachNewNode("title")
        band(self.title, -1, -.37, .74)
        text(self.title, 0, .72, .22, words="Sky Pilot")
        self.t_plane = text(self.title, 0, -.49, .095)
        self.t_group = text(self.title, 0, -.565, .046, col=(.75, .85, .95, 1))
        self.t_colour = text(self.title, 0, -.635, .05)
        self.t_go = text(self.title, 0, -.755, .085, col=gold)
        self.t_go.setText("Press SPACE to fly!")
        text(self.title, 0, -.845, .044, words="Arrow keys steer      W or SPACE faster      S slower      C changes camera      F flaps      G wheels")
        self.t_crash = text(self.title, 0, -.925, .044)
        self.pause = self.aspect2d.attachNewNode("pause")
        band(self.pause, -2, 2, .74)
        text(self.pause, 0, .42, .18, words="Paused")
        text(self.pause, 0, .20, .085, col=gold, words="SPACE: keep flying")
        for k, words in enumerate(("R: back to the runway", "H: pick another plane", "X: crashes on or off", "Z: better or faster graphics",
                                   "M: sound on or off", "F11: full screen or window", "Q: quit the game")):
            text(self.pause, 0, .07 - k * .095, .058, words=words)
        self.pause.hide()

    def show_title(self, on):
        self.title.show() if on else self.title.hide()
        for n in self.hud_nodes:
            n.hide() if on else n.show()
        p = self.plane
        self.t_plane.setText("<    %s    >" % p.name)
        self.t_group.setText("%s   %d of %d" % (p.group, self.plane_i + 1, len(HANGAR)))
        self.t_colour.setText("Left and right: pick a plane      Up and down: %s (%s)" % (
            "airline" if p.group == "Airliner" and p.paint_names()[0] == "Qantas" else "colour", p.paint_names()[self.paint]))
        self.t_crash.setText("Crashes are %s (press X to change)" % ("ON" if self.crashes else "OFF: you just bounce"))

    # ---------- keys and buttons ----------

    def on_space(self):
        if self.state == "title":
            self.state = "fly"
            self.show_title(False)
            self.nose = False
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

    def on_crashes(self):
        self.crashes = not self.crashes
        if self.state == "title":
            self.show_title(True)
        self.say("Crashes on" if self.crashes else "Crashes off", 1.5)

    def pick(self, step):
        if self.state == "title":
            self.choose_plane((self.plane_i + step) % len(HANGAR))
            self.show_title(True)

    def pick_colour(self, step):
        if self.state == "title":
            self.paint = (self.paint + step) % len(self.plane.paint_names())
            self.plane.set_paint(self.paint)
            self.show_title(True)

    def choose_plane(self, i):
        self.camera.reparentTo(self.render)     # it may be riding on the old plane
        if self.plane:
            self.plane.root.removeNode()
            self.inside.root.removeNode()
        self.plane_i = i
        self.plane = HANGAR[i](self.render, self.tex)
        self.inside = Cockpit(self.room, self.tex, self.font, self.plane.cockpit)
        self.paint = self.plane.first_paint()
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
        if self.state != "title":
            self.cam_i, self.flyby, self.chase = i, None, None
            self.spin_up, self.look_h, self.look_p = 10.0, 0.0, 0.0
            self.h_tip.setText("")

    def say(self, words, seconds=2.2):
        self.h_msg.setText(words)
        self.msg_left = seconds

    def press(self, what):
        """A control in the cockpit, by mouse or by key."""
        if self.state != "fly" or self.crashed:
            return
        self.play("click", .8)
        if what == "engine":
            self.engine = not self.engine
            self.say("Engine on" if self.engine else "Engine off: glide down and land!", 2)
        elif what == "lights":
            self.lights = not self.lights
            self.say("Lights on" if self.lights else "Lights off", 1.2)
        elif what == "brake":
            self.brake = not self.brake
            self.say("Brakes on" if self.brake else "Brakes off", 1.2)
        elif what == "pilot":
            self.autopilot = not self.autopilot
            self.say("Autopilot on: it flies to the next balloon" if self.autopilot else "Autopilot off", 2)
        elif what == "sign":
            self.sign = not self.sign
            self.play("chime", .6)
            self.say("Seat belts, please!" if self.sign else "You can unbuckle", 1.6)
        elif what == "flaps":
            self.flaps = (self.flaps + 1) % 4
            self.say("Flaps %d" % self.flaps if self.flaps else "Flaps up", 1.2)
        elif what == "gear":
            if not self.plane.folds:
                self.say("These wheels do not fold", 1.4)
            elif self.ground:
                self.say("Take off first!", 1.4)
            else:
                self.gear_down = not self.gear_down
                self.gear_mine = True
                self.say("Wheels down" if self.gear_down else "Wheels up", 1.2)

    def on_nose(self):
        if hasattr(self.plane, "nose") and self.state == "fly" and self.ground and self.speed < 1:
            self.nose = not self.nose
            self.say("Nose up: drive the tank in!" if self.nose else "Nose closed", 1.8)

    def pointed_at(self):
        """Which cockpit control is under the mouse?"""
        mw = self.mouseWatcherNode
        if self.state != "fly" or CAMERAS[self.cam_i][0] != "Cockpit" or not mw or not mw.hasMouse():
            return None
        mx, my, wide = mw.getMouseX(), mw.getMouseY(), self.camLens.getAspectRatio()
        best, found = 1.0, None
        for action, np, size in self.inside.controls:
            p = np.getPos(self.room_cam)
            spot = Point2()
            if p.y <= 0 or not self.room_lens.project(p, spot):
                continue
            reach = size / p.y / math.tan(math.radians(self.room_lens.getVfov() / 2))
            d = math.hypot((spot.x - mx) * wide, spot.y - my) / max(reach, .03)
            if d < best:
                best, found = d, action
        return found

    def on_click(self):
        found = self.pointed_at()
        if found == "throttle":
            self.grab = (self.mouseWatcherNode.getMouseY(), self.throttle)
            self.play("click", .5)
        elif found:
            self.press(found)
            self.grab = "button"

    def on_release(self):
        self.grab = None

    def mouse_moves(self, dt):
        """Dragging moves the throttle or turns your head."""
        mw = self.mouseWatcherNode
        if not mw or not mw.hasMouse():
            return
        m = (mw.getMouseX(), mw.getMouseY())
        name = CAMERAS[self.cam_i][0]
        held = mw.isButtonDown(MouseButton.one()) or mw.isButtonDown(MouseButton.three())
        if isinstance(self.grab, tuple):
            self.throttle = max(0, min(1, self.grab[1] + (m[1] - self.grab[0]) * 1.6))
        elif held and self.grab is None and self.drag:
            dx, dy = m[0] - self.drag[0], m[1] - self.drag[1]
            if name == "Spin around":
                self.spin -= dx * 160
                self.spin_up = max(-8, min(75, self.spin_up - dy * 70))
            else:
                self.look_h = max(-150, min(150, self.look_h + dx * 80))
                self.look_p = max(-55, min(75, self.look_p - dy * 55))
        self.drag = m if held else None
        if not held and name == "Cockpit" and (self.held("left", "right", "up", "down")):
            self.look_h *= max(0, 1 - dt * 2.5)     # look ahead again once you start steering
            self.look_p *= max(0, 1 - dt * 2.5)
        found = self.pointed_at() if not held else None
        self.h_tip.setText(WORDS[found] if found else "")
        if found:
            self.h_tip.setPos(m[0] * self.camLens.getAspectRatio(), m[1] + .06)

    # ---------- flying ----------

    def reset(self):
        self.pos = Vec3(START[0], START[1], GROUND + self.plane.wheel)
        self.h = self.p = self.r = 0.0
        self.speed = self.throttle = self.power = self.climb = self.above = 0.0
        self.rpm = .12
        self.ground, self.bounce, self.chase, self.flyby = True, 0.0, None, None
        self.steer = self.lift = 0.0
        self.engine = self.lights = self.gear_down = True
        self.brake = self.autopilot = self.sign = self.gear_mine = False
        self.flaps, self.crashed = 0, 0.0
        self.stalled, self.warning, self.quiet, self.called = False, "", 0.0, 200
        self.nose = self.state == "title"
        self.plane.root.show()
        self.plane.gear_up = 0.0

    def held(self, *names):
        for n in names:
            if self.fake.get(n):
                return True
            b = KeyboardButton.asciiKey(n) if len(n) == 1 else getattr(KeyboardButton, n)()
            if self.mouseWatcherNode and self.mouseWatcherNode.isButtonDown(b):
                return True
        return False

    def auto_steer(self):
        """The autopilot heads for the nearest balloon or ring and climbs over anything in the way."""
        if self.ground or not self.targets:
            return 0, 0
        t = min(self.targets, key=lambda q: (q["np"].getPos() - self.pos).length())
        v = t["np"].getPos() - self.pos
        side = (math.degrees(math.atan2(-v.x, v.y)) - self.h + 180) % 360 - 180
        circle = self.speed * 57.3 / self.plane.turn
        steer = 0 if v.xy.length() < circle * 2.1 and abs(side) > 50 else max(-1, min(1, -side / 14))
        a = math.radians(self.h)
        ahead = max(self.top_of(self.pos.x - math.sin(a) * d, self.pos.y + math.cos(a) * d) for d in (40, 100, 180, 280, 400, 540, 700))
        need = max(v.z if abs(side) < 40 or v.xy.length() > 500 else 0, ahead + 26 + self.plane.span * .5 - self.pos.z)
        return steer, max(-1, min(1, need / 14 - self.p / 40))

    def top_of(self, x, y):
        """Height of the ground or whatever stands on it."""
        top = self.world.height(x, y)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for s in self.world.solids.get((int(x // 50) + i, int(y // 50) + j), ()):
                    top = max(top, s[3])
        return top

    def fly(self, dt):
        if self.crashed:
            self.crashed -= dt
            if self.crashed <= 0:
                self.reset()
                self.say("Try again!  Hold SPACE to go", 3)
            return
        plane = self.plane
        steer = self.held("right") - self.held("left")
        lift = self.held("up") - self.held("down")
        if self.autopilot:
            if steer or lift:
                self.autopilot = False
                self.say("Autopilot off", 1.2)
            else:
                steer, lift = self.auto_steer()
                if not self.ground:
                    self.throttle += (.42 - self.throttle) * min(1, dt)
        if self.held("space", "w"):
            self.throttle = min(1, self.throttle + dt * .7)
        if self.held("s"):
            self.throttle = max(0, self.throttle - dt * .9)
        self.power += ((self.throttle if self.engine else 0) - self.power) * min(1, dt * 1.8)
        self.rpm += ((.12 + .88 * self.throttle if self.engine else 0) - self.rpm) * min(1, dt * 1.2)
        top = plane.top * (1 - .09 * self.flaps)

        out = math.hypot(self.pos.x, self.pos.y)
        if out > EDGE and not self.ground:      # turn the plane home at the edge of the world
            home = math.degrees(math.atan2(self.pos.x, -self.pos.y))
            diff = (home - self.h + 180) % 360 - 180
            if abs(diff) > 25:
                steer = -1 if diff > 0 else 1
                if self.msg_left <= 0:
                    self.say("Turning back to the island!", 2)
        self.steer += (steer - self.steer) * min(1, dt * 7)
        self.lift += (lift - self.lift) * min(1, dt * 7)
        ease = min(1, dt * 2.4)
        g = self.world.ground(self.pos.x, self.pos.y)
        self.above = self.pos.z - plane.wheel - max(g, 0)

        if self.ground:
            slowing = 34 if self.brake else 15 if self.held("s") else 9
            self.speed += max(-slowing * dt, min(plane.push * dt, (0 if self.brake else self.power * top) - self.speed))
            self.speed = max(0, self.speed)
            self.h -= self.steer * min(1, self.speed / 8) * 34 * dt
            self.r -= self.r * ease
            self.p -= self.p * ease
            a = math.radians(self.h)
            self.pos += Vec3(-math.sin(a), math.cos(a), 0) * self.speed * dt
            g = self.world.ground(self.pos.x, self.pos.y)
            self.climb = 0
            if g < .5:
                self.crash("the water", g)
            elif self.world.slope(self.pos.x, self.pos.y) > .45 and self.speed > 6:
                self.crash("a steep hill", g)
            else:
                self.pos.z = g + plane.wheel
                off = 31 - 3 * self.flaps       # flaps help you take off sooner
                if self.speed > off and self.throttle > .3 and (lift > 0 or self.speed > off + 17):
                    self.ground, self.p, self.bounce = False, max(self.p, 6), 1.1
                    self.say("Take off!", 2)
            self.bump(True)
            return

        slowest = 27 - 2 * self.flaps
        goal = max(slowest, slowest + self.power * (top - slowest))
        self.speed += (goal - math.sin(math.radians(self.p)) * 30 - self.speed) * min(1, dt * .55)
        self.speed = max(12, self.speed)
        # close to flat ground with little power, the plane helps you land softly
        flat = g > .5 and self.above < 70 and self.world.slope(self.pos.x, self.pos.y) < .12
        calm = flat and self.throttle < .55
        self.r += (self.steer * 46 * (min(1, .25 + self.above / 45) if calm else 1) - self.r) * ease
        self.h -= self.r / 46 * plane.turn * dt
        want = self.lift * 28
        if abs(self.lift) < .1 and self.power < .15:
            want = -6                       # with the engine idling, glide gently down
        elif abs(self.lift) < .1 and self.throttle > .85 and self.above < 70:
            want = 6                        # full power near the ground: climb away by itself
        if calm:
            want = max(want, -(3 + self.above * .38))
        # too slow: the wings stop holding the plane up and the nose drops until it is fast enough again
        if self.speed < slowest - 4 and not (calm and self.above < 35):
            self.stalled = True
        elif self.speed > slowest + 9:
            self.stalled = False
        if self.stalled:
            want = -26
            self.r += math.sin(self.t * 5) * 34 * dt
            self.pos.z -= 9 * dt
        if self.pos.z > CEILING:
            want = min(want, -4)
        if self.bounce > 0:
            self.bounce -= dt
            want = max(want, 11)
        self.p += (want - self.p) * ease
        a, b = math.radians(self.h), math.radians(self.p)
        self.climb = math.sin(b) * self.speed
        self.pos += Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)) * self.speed * dt
        if plane.folds and not self.gear_mine:
            self.gear_down = self.above < (60 if self.climb < 0 else 30)
        elif plane.folds and self.above < 20 and self.climb < 0 and self.throttle < .55 and not self.gear_down:
            self.gear_down = True           # never let anybody land without wheels
            self.say("Wheels down!", 1.5)

        g = self.world.ground(self.pos.x, self.pos.y)
        if self.bounce > 0:         # a bounce never goes into the hill in front
            self.pos.z = max(self.pos.z, max(g, 0) + plane.wheel)
        if self.pos.z <= max(g, 0) + plane.wheel and self.bounce <= 0:
            if g < .5:
                self.crash("the water", g)
            elif self.world.slope(self.pos.x, self.pos.y) > .28:
                self.crash("the mountain" if g > 120 else "a hill", g)
            elif self.p < -14 or self.speed > 88 or abs(self.r) > 24:
                self.crash("the ground too fast" if self.speed > 88 else "the ground too hard", g)
            else:
                self.ground, self.warning, self.stalled = True, "", False
                self.pos.z = g + plane.wheel
                if self.world.on_runway(self.pos.x, self.pos.y):
                    self.play("win", .5)
                    self.say("Great landing!  Hold S to stop", 3)
                else:
                    self.say("You landed on the grass!")
                return
        self.bump(False)
        if not self.crashed:
            self.watch(dt, calm, slowest, top)

    def watch(self, dt, calm, slowest, top):
        """The warning computer: says what is wrong before it goes wrong."""
        a = math.radians(self.h)
        dx, dy = -math.sin(a) * self.speed, math.cos(a) * self.speed
        landing = calm and self.p > -14
        danger = False
        if not landing and self.bounce <= 0:
            for s in (.6, 1.2, 1.8, 2.5, 3.2, 4.0):
                x, y, z = self.pos.x + dx * s, self.pos.y + dy * s, self.pos.z + self.climb * s
                if z - self.plane.wheel < (self.top_of(x, y) if self.above > 6 else self.world.height(x, y)) + (3 if self.climb > 4 else 7) and self.climb < 9:
                    danger = True
                    break
        low = self.climb < 0 and self.throttle < .55
        if danger:
            warning, voice = "PULL UP!", "pullup"
        elif self.stalled or (self.speed < slowest - 2 and not (calm and self.above < 35)):
            warning, voice = "STALL!", "stall"
        elif low and self.above < 50 and self.plane.folds and not self.gear_down:
            warning, voice = "TOO LOW: WHEELS", "gear"
        elif self.climb < -24 and self.above < 170:
            warning, voice = "SINK RATE", "sink"
        elif abs(self.r) > 38 and self.above < 60:
            warning, voice = "BANK ANGLE", "bank"
        elif self.speed > top * 1.06:
            warning, voice = "OVERSPEED", "overspeed"
        else:
            warning = voice = ""
        self.quiet -= dt
        if warning and (self.quiet <= 0 or warning != self.warning and voice in ("pullup", "stall")):
            for n in ("pullup", "stall", "gear", "bank", "sink", "overspeed"):
                self.snd["say_" + n].stop()
            self.play("say_" + voice, 1)
            self.quiet = self.snd["say_" + voice].length() + .5
        self.warning = warning
        # height read out on the way down, like in an airliner
        if low and calm and not warning:
            for mark in (100, 50, 30, 20, 10):
                if self.above <= mark < self.called:
                    self.called = mark
                    if self.above > mark - 6:
                        self.play("say_c%d" % mark, .8)
        elif self.above > 120:
            self.called = 200

    def bump(self, rolling):
        """Did any part of the plane touch something?"""
        if self.crashed or (rolling and self.speed < 2):
            return
        root = self.plane.root
        root.setPos(self.pos)
        root.setHpr(self.h, self.p, self.r)
        for i, q in enumerate(self.plane.hit_points()):
            p = self.render.getRelativePoint(root, Point3(*q))
            hit = self.world.hit(p.x, p.y, p.z)
            if not hit and not rolling and self.bounce <= 0:
                g = self.world.ground(p.x, p.y)
                if p.z < g - 1.0 and g > 0 and self.world.slope(p.x, p.y) > .2:
                    hit = "the mountain" if g > 120 else "a hill"
            if hit:
                self.crash(hit, self.world.ground(self.pos.x, self.pos.y))
                return

    def crash(self, what, g):
        wet = what == "the water"
        if not self.crashes:        # easy mode: bounce off instead
            if self.bounce <= 0:
                self.play("boing")
                self.say("Splash!  Boing!" if wet else "Boing!")
            self.ground = False
            self.pos.z = max(self.pos.z + (0 if wet else 3), max(g, 0) + self.plane.wheel + .3)
            self.p, self.bounce, self.speed = max(self.p, 26), 1.5, max(self.speed, 36)
            self.warning, self.stalled = "", False
            return
        self.crashed, self.warning, self.stalled = 3.4, "", False
        self.play("splash" if wet else "crash", 1)
        self.say("Splash!" if wet else "Crash!  You hit %s" % what, 3.2)
        self.speed = self.throttle = self.power = self.climb = 0
        self.autopilot = False
        self.plane.root.hide()
        self.h_tip.setText("")
        size = 2 + self.plane.length * .16
        for k in range(46):
            v = Vec3(random.gauss(0, 1), random.gauss(0, 1), abs(random.gauss(.6, 1)))
            if wet:
                self.puff(v * size * 2.4 + Vec3(0, 0, size * 2), size * random.uniform(.6, 1.3), (.95, .98, 1, .8), random.uniform(1, 2), 11)
            elif k < 20:
                self.puff(v * size * 1.6, size * random.uniform(.8, 1.6), (1, random.uniform(.45, .8), .15, .95), random.uniform(.5, 1.1), -2, True)
            else:
                shade = random.uniform(.08, .25)
                self.puff(v * size * .8 + Vec3(0, 0, size), size * random.uniform(1, 2), (shade, shade, shade, .75), random.uniform(1.8, 3.3), -3)
        if not wet:
            for _ in range(26):
                self.chip(self.pos, random.choice([hexcol("d5d9dd"), hexcol("50555b"), hexcol("a5231c")]), size * .14, size * 5, 2.6)

    # ---------- balloons, rings and bits that fly about ----------

    def puff(self, v, size, colour, life, fall, glow=False):
        cm = CardMaker("puff")
        cm.setFrame(-1, 1, -1, 1)
        k = random.randrange(4) * .25
        cm.setUvRange((k + .002, 0), (k + .248, 1))
        np = self.render.attachNewNode(cm.generate())
        np.setShaderOff(5)
        np.setTexture(self.tex("puffs.png", repeat=False))
        np.setBillboardPointEye()
        np.setTransparency(TransparencyAttrib.MAlpha)
        np.setDepthWrite(False)
        np.setBin("fixed", 15 if glow else 12)
        np.hide(NO_SHADOW)
        np.setPos(self.pos)
        np.setColorScale(*colour)
        self.bits.append([np, v, life, life, fall, size, colour])

    def chip(self, pos, col, size, push, life, extra=None):
        m = Mesh()
        m.box(0, 0, 0, size, size, size * .25, col)
        np = m.node(self.render)
        np.setPos(pos)
        v = Vec3(random.gauss(0, 1), random.gauss(0, 1), random.gauss(.4, 1))
        v.normalize()
        self.bits.append([np, v * random.uniform(.3, 1) * push + (extra or Vec3(0)), life, life, 14, 0, None])

    def move_bits(self, dt):
        for b in list(self.bits):
            np, v, left, life, fall, size, colour = b
            b[2] = left = left - dt
            v.z -= fall * dt
            if size:
                v *= max(0, 1 - dt * 1.4)
                np.setScale(size * (.5 + 1.6 * (1 - left / life)))
                np.setColorScale(colour[0], colour[1], colour[2], colour[3] * max(0, left / life))
            else:
                np.setHpr(np.getHpr() + Vec3(300, 420, 0) * dt)
            np.setPos(np.getPos() + v * dt)
            if left <= 0:
                np.removeNode()
                self.bits.remove(b)

    def place_targets(self):
        for t in self.targets:
            t["np"].removeNode()
        self.targets = []
        rnd = random.Random(self.rounds * 31 + 5)
        spots = [(0, 520, 58), (-40, 900, 90), (140, 1250, 120)]      # the first ones line up with the runway
        while len(spots) < 20:
            a, r = rnd.uniform(0, 6.283), rnd.uniform(500, 2300)
            x, y = math.cos(a) * r, math.sin(a) * r
            if all(math.hypot(x - q[0], y - q[1]) > 330 for q in spots) and self.world.height(x, y) < 260:
                spots.append((x, y, self.clear(x, y) + rnd.uniform(40, 110)))
        for i, (x, y, z) in enumerate(spots):
            m, col = Mesh(), BALLOONS[i % len(BALLOONS)]
            m.ball(0, 0, 0, 7.5, col, 20, 32, 1.18)
            m.tube([(-10.4, 1.4), (-9.6, .5), (-8.6, .3)], col, axis="z", sides=12)
            m.box(0, 0, -18, .16, .16, 15, hexcol("ffffff"))
            self._target(m, "balloon", x, y, z, col, i)
        for i in range(8):
            a = i * .785 + .5
            x, y = math.cos(a) * 1350, math.sin(a) * 1350
            m = Mesh()
            m.torus(25, 1.9, [hexcol("ffc21a"), hexcol("f2f2f2")], 64, 16)
            self._target(m, "ring", x, y, self.clear(x, y) + 62, hexcol("ffd23f"), i).setH(math.degrees(a))
        self.total = {"balloon": len(spots), "ring": 8}
        self.got = {"balloon": 0, "ring": 0}

    def clear(self, x, y):
        return max(self.top_of(x + i, y + j) for i in (-90, 0, 90) for j in (-90, 0, 90))

    def _target(self, mesh, kind, x, y, z, col, phase):
        np = mesh.node(self.render, kind)
        np.setPos(x, y, z)
        np.setShaderInput("look", (1, 500, 0, 0))
        self.targets.append({"kind": kind, "np": np, "z": z, "col": col, "phase": phase})
        return np

    def check_targets(self):
        near, near_d = None, 1e9
        for t in list(self.targets):
            np = t["np"]
            if t["kind"] == "balloon":
                np.setZ(t["z"] + math.sin(self.t * 1.3 + t["phase"]) * 1.6)
            d = (np.getPos() - self.pos).length()
            if d < (14 if t["kind"] == "balloon" else 24) + self.plane.reach and not self.crashed:      # generous on purpose
                self.targets.remove(t)
                self.got[t["kind"]] += 1
                a = math.radians(self.h)
                for _ in range(30):
                    self.chip(np.getPos(), random.choice([t["col"], hexcol("ffffff"), hexcol("ffd23f")]), 1.1, 26, 1.6,
                              Vec3(-math.sin(a), math.cos(a), 0) * self.speed * .8)
                np.removeNode()
                self.play(*(("pop", 1) if t["kind"] == "balloon" else ("ring", .7)))
                self.say("Pop!" if t["kind"] == "balloon" else "Through the ring!", 1.2)
                if not self.targets:
                    self.rounds += 1
                    self.play("win", 1)
                    self.place_targets()
                    self.say("You got them ALL!  Ace pilot!", 6)
                    return
            elif d < near_d:
                near, near_d = t, d
        if near:
            v = near["np"].getPos() - self.pos
            self.arrow.setR(math.degrees(math.atan2(v.x, v.y)) + self.h)
            tip = "Higher!" if v.z > 25 else "Lower!" if v.z < -25 else ""
            self.h_arrow.setText(tip if near_d < 700 and not self.ground else "")

    # ---------- cameras ----------

    def move_camera(self, dt):
        name, fov = CAMERAS[self.cam_i]
        plane, cam, far = self.plane, self.camera, self.plane.far
        if self.state == "title":
            name, fov = "Title", 46
        elif self.crashed:
            name, fov = "Spin around", 58
            far *= 1.5
        room = name == "Cockpit"
        plane.show_inside(room)
        self.room_view.setActive(room)
        fov *= .72
        self.camLens.setMinFov(fov)
        self.camLens.setNearFar(.35 if name in ("Cockpit", "Wing", "Nose", "Tail", "Wheels", "Front") else 1.2, 17000)
        a = math.radians(self.h)
        fwd = Vec3(-math.sin(a), math.cos(a), 0)
        at, look = plane.camera_spot(name)
        if room:
            if cam.getParent() != plane.root:
                cam.reparentTo(plane.root)
            cam.setPos(*plane.eye)
            cam.setHpr(self.look_h, -8 + self.look_p, 0)
            self.room_lens.setAspectRatio(self.camLens.getAspectRatio())
            self.room_lens.setMinFov(fov)
            self.room_cam.setHpr(self.look_h, -8 + self.look_p, 0)
            q = plane.root
            self.room.setShaderInput("sunL", q.getRelativeVector(self.render, Vec3(*SUN)).normalized())
            self.room.setShaderInput("upL", q.getRelativeVector(self.render, Vec3(0, 0, 1)).normalized())
            self.room.setShaderInput("att", Vec3(0, 0, math.radians(self.h)))
            self.room.setShaderInput("mapAt", Vec3(self.pos.x, self.pos.y, 1100))
            self.inside.update(dt, self)
            return
        if at:
            if cam.getParent() != plane.root:
                cam.reparentTo(plane.root)
            cam.setPos(*at)
            cam.lookAt(plane.root, Point3(*look), Vec3(0, 0, 1))
            cam.setHpr(cam, self.look_h, self.look_p, 0)
            return
        if cam.getParent() != self.render:
            cam.reparentTo(self.render)
        aim = Point3(self.pos)
        if name == "Behind":
            want = fwd * far - Vec3(0, 0, far * (.27 - self.p * .007))
            if self.chase is None:
                self.chase = want
            # Smooth the offset, not the position, so speed never leaves the camera behind.
            self.chase += (want - self.chase) * min(1, dt * 3.2)
            spot = self.pos - self.chase
            aim = self.pos + fwd * far * .5 + Vec3(0, 0, far * .06)
        elif name in ("Spin around", "Title"):
            if name == "Title" or not self.drag:
                self.spin += dt * (9 if name == "Title" else 14)
            s, u = math.radians(self.spin + 215), math.radians(self.spin_up)
            far *= 1.02 if name == "Title" else .85
            spot = self.pos + Vec3(math.sin(s) * math.cos(u), math.cos(s) * math.cos(u), math.sin(u)) * far
            if name == "Title":
                aim -= Vec3(0, 0, far * .11)
        else:
            if self.flyby is None or (self.flyby - self.pos).length() > 190 + far:
                side = Vec3(fwd.y, -fwd.x, 0)
                self.flyby = self.pos + fwd * (120 if self.speed > 5 else 25) + side * (16 + far * .55)
                self.flyby.z = max(self.world.height(self.flyby.x, self.flyby.y) + 2.5, self.pos.z - 12)
            spot = Vec3(self.flyby)
        spot.z = max(spot.z, self.world.height(spot.x, spot.y) + 1.2)
        cam.setPos(spot)
        cam.lookAt(self.render, aim, Vec3(0, 0, 1))

    # ---------- every frame ----------

    def tick(self, task):
        dt = ClockObject.getGlobalClock().getDt()
        self.step(min(.05, dt))
        # on a slow computer, switch to the faster graphics by itself
        if self.high and self.state == "fly" and self.t > 6:
            self.slow = max(0, self.slow + (dt if dt > 1 / 28 else -dt * 2))
            if self.slow > 5:
                self.set_quality(False)
        return task.cont

    def step(self, dt):
        if self.state != "pause":
            self.t += dt
            if self.state == "fly":
                self.mouse_moves(dt)
                self.fly(dt)
                self.check_targets()
            self.move_bits(dt)
            self.update_scene(dt)
        self.update_hud(dt)
        volume = 0 if self.muted or self.state != "fly" or not self.engine or self.crashed else .14 + .3 * self.power
        mine, other = ("jet", "engine") if self.plane.sound == "jet" else ("engine", "jet")
        if CAMERAS[self.cam_i][0] == "Cockpit":
            volume *= .6
        self.snd[mine].setVolume(volume)
        self.snd[other].setVolume(0)
        self.snd[mine].setPlayRate(.7 + self.power * .8 + self.speed / self.plane.top * .3)

    def update_scene(self, dt):
        root = self.plane.root
        root.setPos(self.pos)
        root.setHpr(self.h, self.p, self.r)
        self.plane.animate(self.t, dt, self)
        self.move_camera(dt)
        eye = self.camera.getPos(self.render)
        self.world.sky.setPos(eye)
        self.render.setShaderInput("camPos", eye)
        self.render.setShaderInput("time", self.t)
        if self.high:
            self._aim_sun()

    def update_hud(self, dt):
        if self.state == "title":
            self.t_go.setScale(.085 + .005 * math.sin(self.t * 4))
            return
        self.h_score.setText("Balloons  %d / %d" % (self.got["balloon"], self.total["balloon"]))
        self.h_rings.setText("Rings  %d / %d" % (self.got["ring"], self.total["ring"]))
        name = CAMERAS[self.cam_i][0]
        self.h_cam.setText("%d  %s" % (self.cam_i + 1, name))
        self.h_hint.setText({"Cockpit": "Click the controls. Drag to look around", "Spin around": "Drag the mouse to turn"}.get(name, "C or 1-9 changes camera"))
        self.h_speed.setText("Speed  %d" % round(self.speed * 1.944))
        self.h_height.setText("Height  %d" % round(max(0, self.above)))
        self.h_power.setText("Power %d%%    Flaps %d    Wheels %s%s" % (
            round(self.throttle * 100), self.flaps, "down" if self.gear_down else "up", "    Autopilot" if self.autopilot else ""))
        inside = name == "Cockpit" and not self.crashed
        for t in (self.h_speed, self.h_height, self.h_power, self.h_keys):
            t.hide() if inside else t.show()
        self.h_keys.setText("W faster   S slower   F flaps   G wheels   L lights   P autopilot   Esc pause")
        self.h_warn.setText(self.warning if self.t % .5 < .32 else "")
        self.msg_left -= dt
        if self.msg_left <= 0:
            self.h_msg.setText("")


def main():
    game = Game()
    if SMOKE:       # used to check the packaged game: fly for a moment, save pictures, close
        game.on_space()
        game.fake = {"space": True}
        copy = Texture()
        game.win.addRenderTexture(copy, GraphicsOutput.RTMCopyRam)
        for cam in (0, 1):
            game.set_camera(cam)
            for _ in range(240 if cam == 0 else 30):
                game.step(1 / 30)
            for _ in range(4):
                game.taskMgr.step()
            copy.write(Filename.fromOsSpecific(os.path.abspath(SMOKE.replace(".png", "-%d.png" % cam))))
        with open(SMOKE + ".txt", "w") as f:
            f.write("plane %s speed %.1f height %.1f airborne %s crashed %s sound %.2fs gpu %s\n" % (
                game.plane.name, game.speed, game.pos.z, not game.ground, bool(game.crashed), game.snd["jet"].length(),
                game.win.getGsg().getDriverRenderer()))
        return
    game.run()


if __name__ == "__main__":
    main()
