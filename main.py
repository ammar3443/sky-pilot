"""Sky Pilot: fly real-looking planes round an island. Run with:  python main.py"""
import ctypes
import math
import os
import random
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # else numpy sets aside 400 MB that a game never needs
import numpy as np  # noqa: E402
from panda3d.core import (DynamicTextFont, AntialiasAttrib, BitMask32, CardMaker, ClockObject, Filename, FrameBufferProperties,
                          GraphicsOutput, GraphicsPipe, KeyboardButton, LineSegs, LColor, LMatrix4f, MouseButton, NodePath, OrthographicLens,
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
from crash import Loose, Wreck  # noqa: E402
from airport import Airport  # noqa: E402
from cockpit import WORDS, Cabin, Cockpit, make_room  # noqa: E402
from fleet import FIRST, GROUPS, HANGAR  # noqa: E402
from layout import GROUND  # noqa: E402
from lens import Lens  # noqa: E402
from raid import Raid  # noqa: E402
from civil import Airliner, Parked  # noqa: E402
from shapes import Mesh, hexcol  # noqa: E402
from town import Town  # noqa: E402
from weapons import Arms  # noqa: E402
import clash  # noqa: E402
import layout  # noqa: E402
import speeds  # noqa: E402
import ports  # noqa: E402
from crashcam import CrashCam  # noqa: E402
from space import SPACE, Space  # noqa: E402
from freight import Freight  # noqa: E402
from hangar import Hangars  # noqa: E402
from rescue import Rescue, bail_out  # noqa: E402
from tower import Tower  # noqa: E402
from cargo import Loading  # noqa: E402
from crowd import Crowd  # noqa: E402
from foot import EYE, Foot  # noqa: E402
from shelf import Shelf  # noqa: E402
from war import War  # noqa: E402
from world import NO_SHADOW, World  # noqa: E402

CEILING, EDGE = 1500, 5000
START = (0, -690)
RADIO = ("war", "bandits", "kill1", "kill2", "kill3", "kill4", "fox", "bombs", "guns", "hit", "base", "enemybase", "win", "lose", "wing", "lostwing", "flak", "lock", "civil", "clear", "repair",
         "airborne", "approach", "final", "welcome", "landed", "broken", "help", "boat", "fixed", "gate", "push",
         "dark", "space", "moon", "planet1", "planet2", "ufo", "hot", "alldone", "reentry", "station")
CAMERAS = [("Behind", 62), ("Cockpit", 84), ("Wing", 66), ("Nose", 72), ("Tail", 66), ("Wheels", 72),
           ("Front", 58), ("Spin around", 58), ("Fly-by", 40), ("Passenger", 84)]
# where the light comes from and its colours: sun, brightness in the shade, sky near the ground, middle, top, glow round the sun
TIMES = [
    ("Morning", dict(sunDir=(.80, -.42, .27), sunCol=(3.1, 2.15, 1.40), ambCol=(.74, .74, .84), skyLow=(.95, .76, .66), skyMid=(.47, .58, .82),
                     skyTop=(.09, .20, .47), skyGlow=(1.5, .95, .55), night=0, hillOn=0, fog=1.5)),
    ("Day", dict(sunDir=(-.60, -.38, .58), sunCol=(3.3, 2.95, 2.45), ambCol=(1, 1, 1), skyLow=(.70, .80, .92), skyMid=(.36, .56, .86),
                 skyTop=(.075, .20, .50), skyGlow=(1, .78, .5), night=0, hillOn=1, fog=1)),
    ("Evening", dict(sunDir=(-.86, .30, .16), sunCol=(3.2, 1.40, .55), ambCol=(.55, .50, .62), skyLow=(.88, .47, .30), skyMid=(.42, .35, .52),
                     skyTop=(.07, .11, .30), skyGlow=(2.4, 1.0, .35), night=.35, hillOn=0, fog=1.2)),
    ("Night", dict(sunDir=(.45, .55, .62), sunCol=(.26, .33, .50), ambCol=(.085, .105, .17), skyLow=(.030, .042, .080), skyMid=(.014, .024, .056),
                   skyTop=(.005, .009, .026), skyGlow=(.10, .12, .17), night=1, hillOn=0, fog=1)),
]
# name, haze, rain or snow, is it snow, storm
WEATHER = [("Clear", 1.0, 0, 0, 0), ("Hazy", 3.2, 0, 0, 0), ("Thick fog", 11.0, 0, 0, 0), ("Rain", 3.0, .7, 0, 0), ("Thunderstorm", 3.6, 1.0, 0, 1),
           ("Snow", 3.6, .8, 1, 0)]
# the autopilot's sightseeing tour of the island: x, y, height
TOUR = [(0, 1500, 260), (900, 1500, 300), (1500, 1150, 330), (1150, 300, 330), (1250, -500, 260), (900, -1400, 230), (0, -1900, 230),
        (-900, -2000, 240), (-1300, -900, 260), (-900, 300, 330), (-500, 900, 300)]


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
        self.font, self.loud = self._font(), self._font(1.6)
        self._loading()
        self.tex = Textures(self.loader)
        self.space, self.day = None, TIMES[1][1]
        self._light()
        self.world = World(self.render, self.tex)
        self._room()
        self.plane, self.inside, self.plane_i, self.cam_i = None, None, 0, 0
        self.bits, self.tour, self.wreck = [], 0, None
        self.smashed = []           # other planes that the player flew into
        self.loose, self.shake, self.scene_at, self.watch_from = [], 0.0, None, None
        self.light_up(0)
        self.crashes, self.others, self.old_mouse, self.came_from = True, True, 0, "title"
        self.port, self.afloat = 0, 0.0
        self.t, self.spin, self.spin_up = 0.0, 0.0, 10.0
        self.look_h = self.look_p = 0.0
        self.drag = self.grab = self.flyby = self.chase = None
        self.slow = 0.0
        self.talk, self.talk_next, self.hush = None, [], {}
        self._sounds()
        self._hud()
        self._park_planes()
        self.airport = Airport(self)
        self.cabin = Cabin(self.room, self.font)
        self.town = Town(self)
        self.crowd = Crowd(self)
        self.cargo = []             # filled when the parked planes are ready
        self.foot = Foot(self)
        self.arms = Arms(self)
        self.raid = Raid(self)
        self.war = War(self)
        self.rescue, self.hangars, self.freight, self.tower = Rescue(self), Hangars(self), Freight(self), Tower(self)
        self.port_people = ports.people(self)
        self.crashcam = CrashCam(self)
        self.space = Space(self)
        giant = Parked(self, *next(q for q in self.parked if q[5].name.startswith("C-5")))
        self.parked = [q for q in self.parked if q[5] is not giant.shape and not q[5].name.startswith("C-5")]
        army = self.airport.others[-1]
        self.arms.targets.append(giant)
        self.cargo.append(Loading(self, giant.pos.x + 16.2, giant.pos.y, GROUND + .08, -90, 2.95, 2.3, lambda: giant.gone <= 0))
        at = army.trip.at(0)
        self.cargo.append(Loading(self, at[0] - 6.2, at[1], self.world.height(at[0], at[1]) + .08, 90, 1.45, 1.55,
                                  lambda: self.others and army.lost <= 0 and army.s < .5 and army.wait > 7))
        self.arms.targets += [Airliner(self, o) for o in self.airport.others] + [Parked(self, *q) for q in self.parked]
        self.lens = Lens(self)
        self._glass()
        self.state = "title"
        self.choose_plane(FIRST)
        self.show_title(True)
        self.shelf = Shelf(self)
        self.greet = False          # the real game starts with the title and its logo
        self.wait_text.removeNode()

        for key, fn in (("space", self.on_space), ("enter", self.on_space), ("escape", self.on_escape),
                        ("o", lambda: self.open_menu() if self.state != "pause" else None), ("t", lambda: self.set_time(self.time_i + 1)), ("c", self.next_camera), ("r", self.on_restart), ("m", self.on_mute),
                        ("f11", lambda: self.set_fullscreen(not self.big)), ("h", self.to_hangar), ("x", self.on_crashes),
                        ("z", lambda: self.set_quality(not self.high, True)),
                        ("g", lambda: self.press("gear")), ("f", lambda: self.press("flaps")), ("l", lambda: self.press("lights")),
                        ("e", lambda: self.press("engine")), ("b", lambda: self.press("brake")), ("p", lambda: self.press("pilot")), ("n", lambda: self.space.on or self.freight.doors()), ("i", lambda: self.space.on or self.freight.switch()), ("y", lambda: self.space.on or self.hangars.key()), ("k", lambda: self.press("spoilers")),
                        ("arrow_left", lambda: self.pick(-1)), ("arrow_right", lambda: self.pick(1)),
                        ("tab", self.pick_group), ("q", self.on_raid), ("j", self.on_war), ("u", self.foot.switch), ("wheel_up", lambda: self.shelf.scroll(-1)), ("wheel_down", lambda: self.shelf.scroll(1)), ("arrow_up", lambda: self.pick_colour(1)), ("arrow_down", lambda: self.pick_colour(-1)),
                        ("mouse1", self.on_click), ("mouse1-up", self.on_release)):
            self.accept(key, fn)
        for i in range(len(CAMERAS)):
            self.accept(str((i + 1) % 10), self.set_camera, [i])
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

    def _font(self, edge=0.0, sharp=90):
        """The game's own letters (see make_font.py); with an edge they get a dark outline, for words over the picture."""
        path = os.path.join(HERE, "assets", "skypilot.ttf")
        font = DynamicTextFont(Filename.fromOsSpecific(path))
        if not font.isValid():
            return None         # fall back to the built-in lettering
        font.setPixelsPerUnit(sharp)
        if edge:
            font.setPageSize(1024, 1024)
            font.setTextureMargin(6)
            font.setOutline((.02, .06, .13, 1), edge, .25)
        return font

    def text(self, parent, x, y, size, align=TextNode.ACenter, col=(1, 1, 1, 1), words=""):
        return OnscreenText(text=words, parent=parent, pos=(x, y), scale=size, fg=col, align=align,
                            shadow=(.02, .06, .12, .55 if size >= .055 else .85), mayChange=True, **({"font": self.loud if size >= .055 or parent in (self.a2dBottomLeft, self.a2dBottomRight, self.a2dTopLeft, self.a2dTopRight) else self.font} if self.font else {}))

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
        self.now, self.time_i = {k: np.array(v, float) for k, v in TIMES[1][1].items()}, 1
        self.weather, self.fogged = 0, 1.0
        self.rain = self.wet = self.white = self.flash = self.gust = 0.0
        self.snowing, self.next_bolt, self.bolt, self.load = False, 5.0, None, 0.0
        self.head, self.mist, self.ribbons, self.tips, self.tips_at = Vec3(0), 0.0, [], {}, Vec3(0)
        for name, value in (("lampPos", Vec3(0)), ("lampDir", Vec3(0, 1, 0)), ("lampOn", 0.0), ("fire", Vec4(0, 0, 0, 0))):
            r.setShaderInput(name, value)
        for name, value in (("look", (0, 0, 0, 0)), ("box", (0, 0, 1, 1)), ("belly", Vec3(1)), ("camPos", Vec3(0)), ("time", 0.0), ("space", 0.0),
                            ("decalTex", white), ("harm", (0, 0, 0, 0)), ("cuts", (1e4, 1e4, 1e4, 1e4)), ("frame", (0, 1, 1, 0)), ("flex", 0.0),
                            ("bodyMat", LMatrix4f.identMat()), ("wound0", Vec4(0)), ("wound1", Vec4(0)), ("wound2", Vec4(0)), ("burn", Vec4(0)), ("noiseTex", tex("noise.png")), ("reliefTex", tex("relief.png", repeat=False)),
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
        plain.setShader(shaders.make(shaders.SHADE_V, shaders.SHADE_F), 100)
        plain.setTextureOff(100)
        node.setInitialState(plain.getState())
        node.setLodCenter(self.camera)
        self.sun_cam = r.attachNewNode(node)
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

    def light_up(self, dt):
        """Slides the light towards the chosen time of day."""
        goal, ease = TIMES[self.time_i][1], min(1, dt * 1.6) if dt else 1
        for k, v in self.now.items():
            self.now[k] = v + (np.array(goal[k], float) - v) * ease
        _, fog, fall, snow, storm = WEATHER[self.weather]
        self.fogged += (fog - self.fogged) * ease
        self.snowing = bool(snow) if fall else self.snowing
        self.rain += (fall - self.rain) * ease
        self.rain = 0 if self.rain < .01 and not fall else self.rain
        self.wet += ((fall if not snow else 0) - self.wet) * (min(1, dt * .5) if dt else 1)       # the ground dries slowly
        self.white += (float(fall and snow) - self.white) * (min(1, dt * .3) if dt else 1)
        self.gust += (storm - self.gust) * ease
        self.flash = max(0, self.flash - (dt or 1) * 3.2)
        grey = min(1, self.rain * 1.1) * (.80 + .2 * self.gust)
        now = dict(self.now)
        dull = np.array((.42, .47, .54)) * (.75 - .3 * self.gust) * (1 - .93 * self.now["night"])
        now["sunCol"] = now["sunCol"] * (1 - .82 * grey)
        now["ambCol"] = now["ambCol"] * (1 - .30 * grey) + np.array((.5, .55, .7)) * self.flash
        now["skyGlow"] = now["skyGlow"] * (1 - .95 * grey)
        for k in ("skyLow", "skyMid", "skyTop"):
            now[k] = now[k] * (1 - grey) + dull * grey * (1 if k != "skyTop" else .7) + np.array((.13, .15, .19)) * self.flash
        self.sun = Vec3(*self.now["sunDir"])
        self.sun.z = max(self.sun.z, .1)
        self.sun.normalize()
        dark = self.space.dark() if self.space else 0.0
        if dark:
            for k in ("skyLow", "skyMid", "skyTop", "skyGlow"):
                now[k] = now[k] * (1 - .985 * dark)
            now["fog"] = now["fog"] * (1 - .9 * dark)
            if self.space.on:
                self.space.light(now)
                self.sun = self.space.sun()
        self.render.setShaderInput("space", dark)
        for scene in (self.render, self.room):
            scene.setShaderInput("wet", float(self.wet))
            scene.setShaderInput("snow", float(self.white))
            for k, v in now.items():
                if k == "sunDir":
                    v = self.sun
                elif k == "fog":
                    v = float(v * self.fogged)
                else:
                    v = Vec3(*v) if v.ndim else float(v)
                scene.setShaderInput(k, v)

    def set_time(self, i):
        if self.space and self.space.on:        # the Sun always shines out there
            return
        self.time_i = i % len(TIMES)
        if self.state == "fly":
            self.say(TIMES[self.time_i][0], 1.6)

    def _aim_sun(self):
        self.sun_cam.setPos(0, 0, 0)
        self.sun_cam.lookAt(Point3(-self.sun))
        reach = max(70, self.plane.far * 2.4)
        if reach != self.sun_reach:
            self.sun_reach = reach
            self.sun_lens.setFilmSize(reach * 2, reach * 2)
            self.sun_lens.setNearFar(10, 4600)
        cam, step = self.sun_cam, reach * 2 / self.shadow_size
        cam.setPos(0, 0, 0)
        p = cam.getRelativePoint(self.render, Point3(self.space.walk["at"] if self.space.walk else self.foot.pos if self.foot.mode == "outside" else self.pos))     # move in whole pixels so shadows do not shimmer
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
        self.room_lens.setNearFar(.03, 24)
        self.room_cam = self.room.attachNewNode(Camera("room", self.room_lens))
        self.room_view = self.win.makeDisplayRegion()
        self.room_view.setSort(5)
        self.room_view.setClearDepthActive(True)
        self.room_view.setCamera(self.room_cam)
        self.room_view.setActive(False)

    def _park_planes(self):
        by = {c.__name__: c for c in HANGAR}
        rows = [("Legacy", 100, 150, 180, 12), ("Falcon", -1206, -1290, 80, 6), ("Trainer", 98, 225, 200, 4),
                ("Fighter", -1200, -1480, 80, 6), ("Fighter", -1200, -1430, 80, 6), ("Bomber", -1212, -1330, 90, 7), ("Galaxy", 108, 455, -90, 6)]
        rows += [(name, x + 97, y + 40, -90, colour) for (_, x, y), name, colour in zip(layout.PORTS, ("A320", "B777"), (9, 8))]
        self.parked = []
        for name, x, y, h, colour in rows:
            p = by[name](self.render, self.tex)
            p.set_paint(colour)
            for np, _ in p.glows:
                np.removeNode()
            for np in p.flames + [d for _, d in p.props if d]:
                np.removeNode()
            if name == "Galaxy":            # its nose is open: cargo goes in
                p.nose.setP(78)
            p.root.flattenStrong()
            p.root.setPos(x, y, GROUND + p.wheel)
            p.root.setH(h)
            across, along = (p.length / 2, p.span) if abs(math.sin(math.radians(h))) > .7 else (p.span, p.length / 2)
            box = self.world.solid(x, y, GROUND, GROUND + p.wheel * 1.7, across * .9, along * .9, "a parked plane")
            self.parked.append((p.root, x, y, GROUND + p.wheel, p.length, p, box))

    def _sounds(self):
        names = ("engine", "jet", "pop", "ring", "boing", "win", "crash", "splash", "click", "chime",
                 "say_pullup", "say_stall", "say_gear", "say_bank", "say_sink", "say_overspeed",
                 "tyres", "truck", "rain", "wind", "thunder", "gun", "missile", "boom", "siren", "say_raid", "collapse", "crumble", "crunch", "say_mayday", "say_traffic", "say_cleared", "say_c100", "say_c50", "say_c30", "say_c20", "say_c10")
        names += tuple("say_" + n for n in RADIO)
        self.snd = {n: self.loader.loadSfx(Filename.fromOsSpecific(self.tex.path(n + ".wav"))) for n in names}
        self.muted = False
        for n in ("engine", "jet", "rain", "wind"):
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
        self.h_cam = text(self.a2dTopRight, -.06, -.11, .055, R)
        self.h_hint = text(self.a2dTopRight, -.06, -.17, .036, R)
        self.h_speed = text(self.a2dBottomLeft, .06, .21, .062, L)
        self.h_height = text(self.a2dBottomLeft, .06, .135, .062, L)
        self.h_power = text(self.a2dBottomLeft, .06, .065, .045, L)
        self.h_keys = text(self.a2dBottomRight, -.06, .06, .036, R)
        self.h_harm = text(self.a2dTopLeft, .06, -.11, .05, L, col=(1, .55, .22, 1))
        self.h_msg = text(self.aspect2d, 0, .42, .11, col=gold)
        self.h_tip = text(self.aspect2d, 0, 0, .05, col=gold)
        self.h_warn = text(self.aspect2d, 0, .24, .10, col=(1, .16, .10, 1))
        self.msg_left = 0
        def band(parent, low, high, alpha):
            cm = CardMaker("band")
            cm.setFrame(-4, 4, low, high)
            np = parent.attachNewNode(cm.generate())
            np.setColor(.03, .08, .14, alpha)
            np.setTransparency(TransparencyAttrib.MAlpha)
        self.title = self.aspect2d.attachNewNode("title")
        band(self.title, -1, -.37, .74)
        name = text(self.title, 0, .69, .30, words="Sky Pilot", col=(1, .86, .30, 1))
        if self.loud:
            name.setFont(self._font(2.6, 160))
        name.textNode.setSlant(.16)
        self.t_plane = text(self.title, 0, -.49, .095)
        self.t_group = text(self.title, 0, -.565, .046, col=(.75, .85, .95, 1))
        self.t_colour = text(self.title, 0, -.635, .05)
        self.t_go = text(self.title, 0, -.755, .085, col=gold)
        self.t_go.setText("Press SPACE to fly!")
        text(self.title, 0, -.845, .044, words="Arrow keys steer      W or SPACE faster      S slower      C changes camera      F flaps      G wheels      T time of day      O settings")
        self.t_crash = text(self.title, 0, -.925, .044)
        self.pause = self.aspect2d.attachNewNode("pause")
        band(self.pause, -2, 2, .74)
        self.t_menu = text(self.pause, 0, .74, .15)
        self.rows, self.row = [], 0
        for k in range(len(self.menu())):
            self.rows.append(text(self.pause, 0, .60 - k * .102, .060))
        text(self.pause, 0, -.93, .042, col=(.75, .85, .95, 1), words="Up and down: choose      Left and right, or a click: change      ESC: back")
        self.pause.hide()

    # ---------- settings ----------

    def menu(self):
        """Name, value and what a change does, for each line of the settings screen."""
        def flip(name):
            return lambda s: setattr(self, name, not getattr(self, name))
        return [("Keep going", None, lambda s: self.on_escape()),
                ("Time of day", TIMES[self.time_i][0], lambda s: self.set_time(self.time_i + s)),
                ("Weather", WEATHER[self.weather][0], lambda s: setattr(self, "weather", (self.weather + s) % len(WEATHER))),
                ("Crashes", "On" if self.crashes else "Off, just bounce", flip("crashes")),
                ("Other planes", "On" if self.others else "Off", flip("others")),
                ("Enemy raid", "On" if hasattr(self, "raid") and self.raid.on else "Off", lambda s: self.raid.stop() if self.raid.on else self.raid.switch() if self.came_from == "fly" else None),
                ("War with the enemy bases", "On" if hasattr(self, "war") and self.war.on else "Off", lambda s: self.war.stop() if self.war.on else self.war.switch() if self.came_from == "fly" else None),
                ("Graphics", "Best" if self.high else "Faster", lambda s: self.set_quality(not self.high)),
                ("Sound", "Off" if self.muted else "On", flip("muted")),
                ("Screen", "Full" if self.big else "Window", lambda s: self.set_fullscreen(not self.big)),
                ("Start at", layout.STARTS[self.port][0], self.set_port),
                ("Repair all buildings", None, lambda s: (self.world.mend(), self.t_menu.setText("Good as new!"))),
                ("Back to the runway", None, lambda s: self.on_restart()),
                ("Pick another plane", None, lambda s: self.to_hangar()),
                ("Quit the game", None, lambda s: self.userExit())]

    def set_port(self, step):
        """Which airport the flights begin at."""
        self.port = (self.port + step) % len(layout.STARTS)

    def show_menu(self):
        self.t_menu.setText("Settings")
        for k, (name, value, _) in enumerate(self.menu()):
            line = self.rows[k]
            words = name if value is None else "%s:   <  %s  >" % (name, value)
            if line.getText() != words:
                line.setText(words)
            line.setFg((1, .86, .30, 1) if k == self.row else (1, 1, 1, 1))

    def menu_key(self, up, side):
        self.play("click", .5)
        if up:
            self.row = (self.row - up) % len(self.rows)
        elif side or up is None:
            self.menu()[self.row][2](side or 1)
        if self.state == "pause":
            self.show_menu()

    def open_menu(self):
        if self.shelf.open:
            self.shelf.show(False)
        self.came_from, self.state = self.state, "pause"
        self.title.hide()
        self.pause.show()
        self.row = 0 if self.came_from == "fly" else 1
        self.show_menu()

    def menu_mouse(self, click=False):
        mw = self.mouseWatcherNode
        if not mw or not mw.hasMouse():
            return
        k = round((.62 - mw.getMouseY()) / .102)
        if 0 <= k < len(self.rows) and abs(mw.getMouseX()) < .6 and (click or mw.getMouseY() != self.old_mouse):
            self.old_mouse, self.row = mw.getMouseY(), k
            if click:
                self.menu_key(None, 1)
            else:
                self.show_menu()

    def show_title(self, on):
        self.title.show() if on and not (hasattr(self, "shelf") and self.shelf.open) else self.title.hide()
        for n in self.hud_nodes:
            n.hide() if on else n.show()
        p = self.plane
        self.t_plane.setText("<    %s    >" % p.name)
        self.t_group.setText("%s   %d of %d" % (p.group, self.plane_i + 1, len(HANGAR)))
        self.t_colour.setText("H or click: all planes      Left and right: next plane      Up and down: %s (%s)" % (
            "airline" if p.airline else "colour", p.paint_names()[self.paint]))
        self.t_crash.setText("Crashes are %s (press X to change)" % ("ON" if self.crashes else "OFF: you just bounce"))

    # ---------- keys and buttons ----------

    def on_space(self):
        if self.state == "title" and self.greet:
            self.greet = False
            self.shelf.show(True)
        elif self.state == "title":
            if self.shelf.open:
                self.shelf.show(False)
            self.state = "fly"
            if self.war.on and not (self.plane.guns or self.plane.missile_at or self.plane.bomb_at):
                self.war.stop()             # you cannot fight a war in an airliner
                self.reset()
            self.show_title(False)
            self.nose = False
            self.play("say_cleared", .9)
            self.say("Hold SPACE to go!", 4)
        elif self.state == "pause":
            self.menu_key(None, 0)

    def on_escape(self):
        if self.state == "fly":
            self.open_menu()
        elif self.state == "pause":
            self.pause.hide()
            self.state = self.came_from
            if self.state == "title":
                self.show_title(True)
        elif self.shelf.open:
            self.greet = True
            self.shelf.show(False)
        else:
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
        if self.state == "pause":
            self.menu_key(0, step)
        if self.state == "fly" and self.freight.on:
            self.freight.press(0, step)
        if self.state == "title" and self.shelf.open:
            self.shelf.move(step)
        elif self.state == "title":
            self.choose_plane((self.plane_i + step) % len(HANGAR))
            self.show_title(True)

    def pick_group(self):
        """TAB jumps to the next kind of plane."""
        if self.state == "title" and self.shelf.open:
            self.shelf.tab()
        elif self.state == "title":
            here = [i for i in GROUPS if i <= self.plane_i][-1]
            self.choose_plane(GROUPS[(GROUPS.index(here) + 1) % len(GROUPS)])
            self.show_title(True)

    def pick_colour(self, step):
        if self.state == "pause":
            self.menu_key(step, 0)
        if self.state == "fly" and self.freight.on:
            self.freight.press(step, 0)
        if self.state == "title" and self.shelf.open:
            self.shelf.move(-step * 4)
        elif self.state == "title":
            self.paint = (self.paint + step) % len(self.plane.paint_names())
            self.plane.set_paint(self.paint)
            self.show_title(True)

    def choose_plane(self, i):
        self.cam_i = 0 if CAMERAS[self.cam_i][0] == "Passenger" else self.cam_i
        self.camera.reparentTo(self.render)     # it may be riding on the old plane
        if self.plane:
            self.plane.root.removeNode()
            self.inside.root.removeNode()
        self.plane_i = i
        self.plane = HANGAR[i](self.render, self.tex)
        self.inside = Cockpit(self.room, self.tex, self.font, self.plane.cockpit)
        self.paint = self.plane.first_paint()
        self.reset()
        self.freight.fresh()

    def to_hangar(self):
        if self.state == "pause":
            self.pause.hide()
            if self.came_from == "fly" and not self.space.on and self.hangars.keep():
                self.say("Your plane stays in the hangar", 3)
            self.state = "title"
            self.reset()
            self.show_title(True)
            self.shelf.show(True)
        elif self.state == "title":
            self.shelf.show(not self.shelf.open)

    def next_camera(self):
        i = (self.cam_i + 1) % len(CAMERAS)
        self.set_camera(0 if CAMERAS[i][0] == "Passenger" and not self.plane.airline else i)

    def set_camera(self, i):
        if self.foot.mode:
            return
        if CAMERAS[i][0] == "Passenger" and not self.plane.airline:
            self.say("Only airliners carry passengers", 1.8)
        elif self.state != "title":
            if CAMERAS[i][0] == "Passenger" and self.cam_i != i:
                self.play("chime", .4)
            self.cam_i, self.flyby, self.chase = i, None, None
            self.spin_up, self.look_h, self.look_p = 10.0, 0.0, 0.0
            self.h_tip.setText("")

    def say(self, words, seconds=2.2):
        self.h_msg.setText(words)
        self.msg_left = seconds

    def press(self, what):
        """A control in the cockpit, by mouse or by key."""
        if self.state != "fly" or self.crashed or self.foot.mode and what != "pilot":
            return
        self.play("click", .8)
        if self.space.on and what in ("brake", "spoilers", "flaps", "gear"):
            self.say("You do not need that in space", 1.6)
            return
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
            self.tour = min(range(len(TOUR)), key=lambda k: (Vec3(*TOUR[k]) - self.pos).length())
            self.say("Autopilot on: to the next planet!" if self.autopilot and self.space.on else "Autopilot on: enjoy the tour!" if self.autopilot else "Autopilot off", 2)
        elif what == "sign":
            self.sign = not self.sign
            self.play("chime", .6)
            self.say("Seat belts, please!" if self.sign else "You can unbuckle", 1.6)
        elif what == "spoilers":
            self.brakes_up = not self.brakes_up
            self.say("Air brakes up: slowing down" if self.brakes_up else "Air brakes away", 1.4)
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

    def on_raid(self):
        if self.space.on:
            return
        if self.state == "fly" and not self.crashed:
            self.raid.switch()

    def on_war(self):
        if self.space.on:
            return
        if self.state == "fly" and not self.crashed:
            self.war.switch()

    def radio(self, name, now=False):
        """Somebody talks on the radio. Only one voice at a time; now: this one is important."""
        if self.muted:
            return
        busy = self.talk and self.snd[self.talk].status() == self.snd[self.talk].PLAYING
        if busy:
            if now and len(self.talk_next) < 2:
                self.talk_next.append(name)
            return
        if not now and self.t < self.hush.get(name, 0):
            return
        self.hush[name] = self.t + {"guns": 14, "fox": 7, "bombs": 9, "lock": 12}.get(name, 5)
        self.talk = "say_" + name
        self.play(self.talk, .95)

    def pointed_at(self):
        """Which cockpit control is under the mouse?"""
        mw = self.mouseWatcherNode
        if self.state != "fly" or self.foot.mode or CAMERAS[self.cam_i][0] != "Cockpit" or not mw or not mw.hasMouse():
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
        if self.state == "pause":
            self.menu_mouse(True)
            return
        if self.state == "title" and self.mouseWatcherNode and self.mouseWatcherNode.hasMouse():
            if self.shelf.open:
                self.shelf.click(self.mouseWatcherNode.getMouseX(), self.mouseWatcherNode.getMouseY())
            else:
                self.greet = False
                self.shelf.show(True)
            return
        mw = self.mouseWatcherNode
        if mw and mw.hasMouse() and self.freight.click(mw.getMouseX(), mw.getMouseY()):
            self.grab = "button"
            return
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
        name = "On foot" if self.foot.mode else CAMERAS[self.cam_i][0]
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
        if self.wreck:
            self.wreck.remove()
            self.wreck = None
            self.render.setShaderInput("fire", Vec4(0, 0, 0, 0))
        for q in self.loose + self.smashed:
            q.remove()
        self.smashed = []
        self.loose, self.shake, self.scene_at, self.watch_from = [], 0.0, None, None
        if self.space:
            self.space.leave()
        self.plane.mend()
        if hasattr(self, "arms"):
            self.arms.clear()
            self.raid.again()
            self.war.again()
            self.foot.drop()
            self.rescue.clear()
            self.crashcam.stop()
            self.freight.close()
            self.freight.want_open, self.freight.door = False, 0.0
            self.tower.again()
        self.sore, self.leak, self.roll_speed, self.may_back = {}, 0.0, 0.0, False
        x, y = self.war.start if hasattr(self, "war") and self.war.on else layout.STARTS[self.port][1:]
        self.pos = Vec3(x, y, GROUND + self.plane.wheel)
        self.h = self.p = self.r = 0.0
        self.speed = self.throttle = self.power = self.climb = self.above = 0.0
        self.rpm = .12
        self.ground, self.bounce, self.chase, self.flyby = True, 0.0, None, None
        self.steer = self.lift = 0.0
        self.engine = self.lights = self.gear_down = True
        self.brake = self.autopilot = self.sign = self.gear_mine = False
        self.flaps, self.crashed, self.afloat = 0, 0.0, 0.0
        self.spoil, self.trail, self.brakes_up = 0.0, 0.0, False
        self.stalled, self.warning, self.quiet, self.called = False, "", 0.0, 200
        self.nose = self.state == "title"
        self.plane.root.show()
        self.plane.gear_up = 0.0

    def held(self, *names):
        """Is one of these keys down? Nobody touches the controls while the pilot walks around."""
        return not self.foot.mode and self.down(*names)

    def down(self, *names):
        for n in names:
            if self.fake.get(n):
                return True
            b = KeyboardButton.asciiKey(n) if len(n) == 1 else getattr(KeyboardButton, n)()
            if self.mouseWatcherNode and self.mouseWatcherNode.isButtonDown(b):
                return True
        return False

    def auto_steer(self):
        """The autopilot flies a tour round the island and climbs over anything in the way."""
        if self.ground:
            return 0, 0
        v = Vec3(*TOUR[self.tour]) - self.pos
        if v.xy.length() < 260:
            self.tour = (self.tour + 1) % len(TOUR)
        side = (math.degrees(math.atan2(-v.x, v.y)) - self.h + 180) % 360 - 180
        a = math.radians(self.h)
        ahead = max(self.top_of(self.pos.x - math.sin(a) * d, self.pos.y + math.cos(a) * d) for d in (40, 100, 180, 280, 400, 540, 700))
        need = max(v.z, ahead + 26 + self.plane.span * .5 - self.pos.z)
        return max(-1, min(1, -side / 14)), max(-1, min(1, need / 14 - self.p / 40))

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
            self.wreck.update(dt)
            self.render.setShaderInput("fire", self.wreck.light)
            if self.crashed < self.crash_long - 3.4 and self.msg_left <= 0:
                self.say("Everybody got out safely!  Press SPACE", 9)
            if self.crashed <= 0 or (self.crashed < self.crash_long - 2 and self.held("space")):
                self.reset()
                self.say("Try again!  Hold SPACE to go", 3)
            return
        if self.space.on:
            self.space.fly(dt)
            return
        self.arms.fire(dt)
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
        harm = plane.hurt
        lost = (harm["right"] > 1) - (harm["left"] > 1)         # which way a broken wing pulls the plane
        broken = sum(v > 1 for v in harm.values())
        heavy = self.freight.heavy()
        top = plane.top * (1 - .06 * heavy) * (1 - .09 * self.flaps) * (1 - .07 * broken) * (self.space.climb(dt) if not self.ground else 1)
        if self.space.on:
            return
        for k in list(self.sore):
            self.sore[k] -= dt
            if self.sore[k] <= 0:
                del self.sore[k]
        if broken:
            self.leaks(dt)

        out = math.hypot(self.pos.x, self.pos.y)
        if out > EDGE and not self.ground and self.pos.z < CEILING + 300:      # turn the plane home at the edge of the world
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

        if self.afloat:
            self.drift(dt)
            return
        if self.ground:
            slowing = 34 if self.brake else 15 if self.held("s") else 9
            if plane.sound == "jet" and self.held("s") and self.speed > 14:     # the engines push backwards
                slowing = 24
                self.rpm = max(self.rpm, .8)
                if self.msg_left <= 0:
                    self.say("Reverse thrust!", 1)
            self.speed += max(-slowing * dt, min(plane.push * dt, (0 if self.brake else self.power * top) - self.speed))
            self.speed = max(0, self.speed)
            if self.speed > .5 or not self.held("s"):
                self.may_back = self.speed <= .5        # let go of S first, then S backs the plane up
                back = 0
            else:
                back = -4 if self.may_back and not self.brake and self.engine else 0
            self.roll_speed = self.speed if self.speed > .5 else self.roll_speed + (back - self.roll_speed) * min(1, dt * 2)
            if back:
                self.speed = 0
                self.h += self.steer * 14 * dt * min(1, -self.roll_speed / 4)
                a = math.radians(self.h)
                step = Vec3(math.sin(a), -math.cos(a), 0) * -self.roll_speed * dt
                tail = self.pos + Vec3(math.sin(a), -math.cos(a), 0) * plane.length * .5 + step
                if self.world.hit(tail.x, tail.y, self.pos.z) or self.world.ground(tail.x, tail.y) < .5:
                    self.roll_speed = 0
                else:
                    self.pos += step
            self.h -= self.steer * min(1, self.speed / 8) * 34 * dt
            self.r -= self.r * ease
            self.p -= self.p * ease
            a = math.radians(self.h)
            self.pos += Vec3(-math.sin(a), math.cos(a), 0) * self.speed * dt
            g = self.world.ground(self.pos.x, self.pos.y)
            self.climb, self.load = 0, self.load * max(0, 1 - dt * 3) + min(1, dt * 3) * min(.8, (self.speed / 45) ** 2)
            self.shake = max(self.shake, min(.10, self.speed * .0018))      # the runway rumbles under the wheels
            if g < .5:
                self.crash("the water", g)
            elif self.world.slope(self.pos.x, self.pos.y) > .45 and self.speed > 6:
                self.crash("a steep hill", g)
            else:
                self.pos.z = g + plane.wheel
                off = 31 + 5 * heavy - 3 * self.flaps       # flaps help you take off sooner
                if self.speed > off and self.throttle > .3 and (lift > 0 or self.speed > off + 17):
                    self.ground, self.p, self.bounce = False, max(self.p, 6), 1.1
                    self.say("Take off!", 2)
            self.bump(True)
            return

        slowest = 27 - 2 * self.flaps + (harm["left"] > 1) + (harm["right"] > 1)
        goal = max(slowest, slowest + self.power * (top - slowest))
        self.speed += (goal - math.sin(math.radians(self.p)) * 30 - self.speed) * min(1, dt * .55)
        if self.brakes_up:
            self.speed = max(slowest + 1, self.speed - 20 * dt)
        self.speed = max(12, self.speed)
        # close to flat ground with little power, the plane helps you land softly
        flat = g > .5 and self.above < 70 and self.world.slope(self.pos.x, self.pos.y) < (.2 if self.above < 25 else .12)
        # the same over the sea in front of a runway on the coast: there the runway counts, not the water
        coast = g < 8 and any(abs(self.pos.x - x) < 120 and l < abs(self.pos.y - y) < l + 900 and (self.pos.y - y) * math.cos(math.radians(self.h)) < 0 for x, y, w, l in layout.ALL_RUNWAYS[2:])
        height = self.pos.z - plane.wheel - GROUND if coast else self.above
        flat = flat or coast and 0 < height < 70
        calm = flat and self.throttle < .55
        self.r += (self.steer * 46 * (min(1, .25 + self.above / 45) if calm else 1) + lost * (5 if calm else 13) - self.r) * ease
        self.h -= self.r / 46 * plane.turn * dt
        want = self.lift * (28 if not self.space.can() or self.pos.z < 700 else 52)
        if abs(self.lift) < .1 and self.power < .15:
            want = -6                       # with the engine idling, glide gently down
        elif abs(self.lift) < .1 and self.throttle > .85 and self.above < 70:
            want = 6                        # full power near the ground: climb away by itself
        if calm:
            want = max(want, 1.0 if coast and height < 5 else -(3 + height * .38))
        # too slow: the wings stop holding the plane up and the nose drops until it is fast enough again
        if self.speed < slowest - 4 and not (calm and self.above < 35):
            self.stalled = True
        elif self.speed > slowest + 9:
            self.stalled = False
        if self.stalled:
            want = -26
            self.r += math.sin(self.t * 5) * 34 * dt
            self.pos.z -= 9 * dt
        if self.pos.z > CEILING and (not self.space.can() or self.space.heat > 0):
            want = min(want, -4 if self.space.heat <= 0 else -24)
        if self.bounce > 0:
            self.bounce -= dt
            want = max(want, 11)
        self.p += (want - self.p) * ease
        a, b = math.radians(self.h), math.radians(self.p)
        self.climb = math.sin(b) * self.speed
        # how hard the wings work: more in turns and pull-ups, and it shakes in rough air
        self.load += ((1 / max(.5, math.cos(math.radians(self.r))) + (want - self.p) * .03) * min(1, self.speed / 50) - self.load) * min(1, dt * 4)
        rough = self.gust * .9 + .10 * self.rain + .05
        rough *= min(1, self.above / 60) if calm else 1       # kinder air close to the runway
        self.r += math.sin(self.t * 2.3) * math.sin(self.t * 3.7 + 1) * rough * 14 * dt
        self.p += math.sin(self.t * 3.1 + 2) * math.sin(self.t * 1.9) * rough * 9 * dt
        if self.gust > .5:
            self.shake = max(self.shake, .10 + .10 * math.sin(self.t * .9))
        self.pos += Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)) * self.speed * dt
        if plane.folds and not self.gear_mine:
            self.gear_down = self.above < (60 if self.climb < 0 else 30) and (g > .5 or self.climb > 0)
        elif plane.folds and self.above < 20 and self.climb < 0 and self.throttle < .55 and not self.gear_down:
            self.gear_down = True           # never let anybody land without wheels
            self.say("Wheels down!", 1.5)

        g = self.world.ground(self.pos.x, self.pos.y)
        if self.bounce > 0:         # a bounce never goes into the hill in front
            self.pos.z = max(self.pos.z, g + plane.wheel, getattr(plane, "R", 1.0))
        if g < .5 and self.pos.z <= getattr(plane, "R", 1.0) and self.bounce <= 0 or g >= .5 and self.pos.z <= g + plane.wheel and self.bounce <= 0:
            if g < .5 and self.p > -14 and self.speed < 85 and abs(self.r) < 24:
                self.ditch()
                return
            elif g < .5:
                self.crash("the water", g)
            elif self.world.slope(self.pos.x, self.pos.y) > .28:
                self.crash("the mountain" if g > 120 else "a hill", g)
            elif max((-14 - self.p) / 9, (self.speed - 88) / 14, (abs(self.r) - 24) / 14) > (1 if self.crashes else 0):
                self.crash("the ground too fast" if self.speed > 88 else "the ground too hard", g)
            else:
                hard = self.p < -14 or self.speed > 88 or abs(self.r) > 24
                if hard:                # something gives way, but the plane stays in one piece
                    zone = ("right" if self.r > 0 else "left") if abs(self.r) > 24 else "nose" if self.p < -14 else "tail"
                    self.break_part(zone, 2 if abs(self.r) > 30 or self.p < -19 or self.speed > 95 else 1, self.pos)
                self.ground, self.warning, self.stalled = True, "", False
                self.shake = max(self.shake, min(.7, -self.climb * .06))
                self.pos.z = g + plane.wheel
                self.play("tyres", .7)
                for k in range(10):             # smoke from the tyres
                    self.puff(Vec3(random.gauss(0, 1.5), random.gauss(0, 1.5), 1), 1.3, (.85, .85, .87, .5), 1.4, 0,
                              at=self.pos + Vec3(random.uniform(-3, 3), random.uniform(-3, 1), .5 - plane.wheel))
                if hard:
                    self.say("Ouch!  That was a hard landing", 3)
                elif self.world.on_runway(self.pos.x, self.pos.y):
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
        landing = calm and self.p > -17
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
        elif any((o.pos - self.pos).length() < 260 and not o.ground and o.lost <= 0 for o in self.airport.others) and self.others:
            warning, voice = "TRAFFIC!", "traffic"
        elif self.speed > top * 1.06:
            warning, voice = "OVERSPEED", "overspeed"
        else:
            warning = voice = ""
        self.quiet -= dt
        if warning and (self.quiet <= 0 or warning != self.warning and voice in ("pullup", "stall")):
            for n in ("pullup", "stall", "gear", "bank", "sink", "overspeed", "traffic"):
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

    def ditch(self):
        """A soft belly landing on the water: the plane swims, and help comes."""
        self.afloat, self.ground, self.wet_wait = .01, True, 1.0
        self.throttle = self.power = 0.0
        self.engine = self.gear_down = self.autopilot = self.stalled = self.brake = False
        self.gear_mine, self.warning = True, ""
        self.h_warn.setText("")
        self.shake = max(self.shake, .5)
        self.play("splash", 1)
        self.say("Great water landing!  The plane floats", 3)
        for _ in range(26):
            self.puff(Vec3(random.gauss(0, 7), random.gauss(0, 7), random.uniform(4, 14)) + self.arms.ways() * self.speed * .4, 1.2 + self.plane.length * .05,
                      (.95, .98, 1, .75), random.uniform(.9, 1.7), 11)

    def drift(self, dt):
        """Swimming: slowing down, rocking on the waves, waiting for the boat."""
        self.afloat += dt
        plane, a = self.plane, math.radians(self.h)
        self.speed = max(0, self.speed - (4 + self.speed * .38) * dt)
        fwd = Vec3(-math.sin(a), math.cos(a), 0)
        p = self.pos + fwd * self.speed * dt
        nose = p + fwd * plane.length * .5
        if self.world.ground(nose.x, nose.y) > -.3 and self.world.ground(nose.x, nose.y) > self.world.ground(p.x, p.y) or self.world.hit(nose.x, nose.y, 2):
            self.speed = 0
        else:
            self.pos.x, self.pos.y = p.x, p.y
        ease = min(1, dt * 2)
        self.pos.z += (getattr(plane, "R", 1.0) * .35 + .14 * math.sin(self.t * 1.1) - self.pos.z) * ease
        self.r += (2.2 * math.sin(self.t * .9) - self.r) * ease
        self.p += (1.4 * math.sin(self.t * .7 + 1) + self.speed * .12 - self.p) * ease
        self.power -= self.power * ease
        self.rpm -= self.rpm * ease
        self.climb = self.load = self.above = self.roll_speed = 0.0
        self.throttle, self.engine = 0.0, False
        if self.speed > 4 and random.random() < dt * 40:
            for s in (-1, 1):
                self.puff(Vec3(math.cos(a), math.sin(a), 0) * s * 5 + Vec3(0, 0, 4), 1 + plane.length * .03, (.95, .98, 1, .6), 1.1, 9, at=self.pos + fwd * random.uniform(-.3, .3) * plane.length)
        if self.speed < 1 and not self.rescue.units:
            plane.root.setPos(self.pos)
            plane.root.setHpr(self.h, 0, 0)
            self.rescue.call(self.pos, plane.length, None, .5)
            self.rescue.float_rafts(plane)
        elif self.rescue.units and not self.foot.mode and self.msg_left <= 0:
            self.say("The rescue team is here!  Press U to go with them" if self.rescue.ready() else "Help is coming!  Press U to get out", 1.2)

    def bump(self, rolling):
        """Did any part of the plane touch something?"""
        if self.crashed or (rolling and self.speed < 2):
            return
        root = self.plane.root
        root.setPos(self.pos)
        root.setHpr(self.h, self.p, self.r)
        meet = clash.touch(self, 1 / 60)
        if meet:
            clash.crash(self, meet, rolling)
            return
        for i, q in enumerate(self.plane.hit_points()):
            p = self.render.getRelativePoint(root, Point3(*q))
            hit = self.world.hit(p.x, p.y, p.z)
            if hit == "a parked plane" and any(getattr(t, "box", None) is self.world.last and t.gone <= 0 for t in self.arms.targets):
                hit = None                  # its real shape counts, not the box round it
            if not hit and not rolling and self.bounce <= 0:
                g = self.world.ground(p.x, p.y)
                if p.z < g - 1.0 and g > 0 and self.world.slope(p.x, p.y) > .2:
                    hit = "the mountain" if g > 120 else "a hill"
            else:
                if hit and hit not in ("the mountain", "a hill"):
                    thing = self.world.last
                    self.strike(hit, i, p, thing, rolling)
                    if self.crashed or rolling:
                        return
                    continue
            if hit:
                self.crash(hit, self.world.ground(self.pos.x, self.pos.y))
                return

    def strike(self, what, i, p, thing, rolling):
        """Part of the plane touched something. A light knock cracks it, a harder one breaks it off, a big one is a crash."""
        zone = ("nose", "tail", "right", "left", "right", "left", "nose", "tail", "tail")[i]
        if zone in self.sore:
            return
        ground = self.world.ground(self.pos.x, self.pos.y)
        if not self.crashes:
            self.crash(what, ground)
            return
        force = self.speed * {"a tree": .5, "a lamp post": .5, "a truck": .8, "a walkway": .8, "a fuel tank": 3}.get(what, 1)
        level, wing = self.plane.hurt[zone], zone in ("left", "right")
        if force > (60 if wing else 26) and what == "a tree" or what != "a tree" and force > 20 and (i in (4, 5) or level > 1) or not wing and force > (12 if level > 1 else 26):
            self.crash(what, ground, p, thing)
            return
        self.break_part(zone, max(level + 1, 1 if force < 9 else 2), p)
        a = math.radians(self.h)
        fwd = Vec3(-math.sin(a), math.cos(a), 0)
        if thing[7]:
            size = self.plane.length / 28
            self.world.smash(self, thing[7], p, fwd * self.speed, size * size * (self.speed / 60) ** 2 * (.3 if wing else 1))
        if rolling:
            self.pos -= fwd * 1.4
            self.speed = self.throttle = self.power = 0
            self.say("Bump!  Let go of S, then hold S to back up", 3.5)

    def break_part(self, zone, level, spot):
        """level 1: cracked. level 2: the outer half breaks off and falls."""
        plane, was = self.plane, self.plane.hurt[zone]
        level = min(2, max(level, was))
        self.sore[zone] = .8
        self.play("crunch", .9)
        self.shake = max(self.shake, .35 * level)
        for _ in range(14 * level):         # sparks and scraps
            self.chip(Vec3(spot), random.choice([hexcol("ffd27a"), hexcol("d5d9dd"), hexcol("50555b")]), random.uniform(.06, .3), 14, 1.6)
        if level == was:
            return
        plane.set_harm(zone, level)
        words = {"nose": "nose", "left": "left wing", "right": "right wing", "tail": "tail"}[zone]
        if level > 1:
            self.loose.append(Loose(self, zone))
            if plane.airline and not self.ground:       # some passengers are blown out: they float down
                bail_out(self, spot, 3, self.arms.ways() * self.speed * .5, 5)
            if not self.ground:
                self.play("say_mayday", 1)
                self.say("Half the %s broke off!  Land carefully" % words if zone in ("left", "right") else "The %s is broken!  Land carefully" % words, 3.5)
        elif not self.ground:
            self.say("The %s is cracked!" % words, 2.5)

    def leaks(self, dt):
        """Smoke from the places where something broke off."""
        self.leak -= dt
        if self.leak > 0 or self.crashed:
            return
        self.leak = .07 if self.speed > 20 else .25
        plane = self.plane
        n, w = plane.length / 2, plane.span * .55
        for zone, at in (("nose", (0, n * .85, 0)), ("left", (-w, n * .1 - plane.sweep * .55, 0)), ("right", (w, n * .1 - plane.sweep * .55, 0)), ("tail", (0, -n * .9, n * .2))):
            if plane.hurt[zone] > 1:
                k = random.uniform(.10, .26)
                self.puff(Vec3(0, 0, 1.2), .5 + plane.length * .022, (k, k, k, .5), 1.9, 0, at=self.render.getRelativePoint(plane.root, Point3(*at)))

    def crash(self, what, g, spot=None, thing=None):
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
        house = thing[7] if thing else None
        self.crash_long = self.crashed = 24.0 if house else 21.0
        self.warning, self.stalled = "", False
        self.shake = 1.0
        self.hit_speed = self.speed
        self.play("splash" if wet else "crash", 1)
        self.say("Splash!" if wet else "Crash!  You hit %s" % what, 3.2)
        self.speed = self.throttle = self.power = self.climb = 0
        self.autopilot = False
        self.h_tip.setText("")
        for q in self.loose:
            q.remove()
        self.loose = []
        self.wreck = Wreck(self, wet, bool(house), 1.7 if what == "a fuel tank" else 1.0)
        self.scene_at = self.watch_from = None
        self.rescue.call(self.pos, self.plane.length, self.wreck)
        if not wet or g < -3:
            bail_out(self, self.pos, 9 if self.plane.airline else 1, None, 17 if self.pos.z < max(0, g) + 25 else 8)
        if house:
            a, b, size = math.radians(self.h), math.radians(self.p), self.plane.length / 28
            go = Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)) * self.hit_speed
            self.world.smash(self, house, spot, go, size * size * (self.hit_speed / 60) ** 2 * (4 if what == "a fuel tank" else 1))
            self.find_view(house)
        self.plane.root.hide()
        size = 2 + self.plane.length * .16
        if wet:
            for k in range(46):
                v = Vec3(random.gauss(0, 1), random.gauss(0, 1), abs(random.gauss(.6, 1)))
                self.puff(v * size * 2.4 + Vec3(0, 0, size * 2), size * random.uniform(.6, 1.3), (.95, .98, 1, .8), random.uniform(1, 2), 11)
        for _ in range(40):
            self.chip(self.pos, random.choice([hexcol("d5d9dd"), hexcol("50555b"), hexcol("2a2c2e")]), size * random.uniform(.04, .12), size * 5, 3)

    def find_view(self, b):
        """A place for the camera where the falling building can be seen, with nothing in between."""
        high, wide = b.top - b.z, max(b.w, min(b.l, 60))
        self.scene_at = Point3(b.x, b.y if b.l < 80 else self.pos.y, b.z + high * .42)
        far, best = 34 + high * 1.25 + wide * 1.5, None
        for up in (16, 26, 38, 52):
            for k in range(24):
                a, u = k * math.tau / 24, math.radians(up)
                spot = self.scene_at + Vec3(math.sin(a) * math.cos(u), math.cos(a) * math.cos(u), math.sin(u)) * far
                bad = 0.0
                for q in range(1, 13):
                    p = self.scene_at + (spot - self.scene_at) * (q / 12)
                    if abs(p.x - b.x) > b.w + 3 or abs(p.y - b.y) > b.l + 3:
                        for s in self.world.solids.get((int(p.x // 50), int(p.y // 50)), ()):
                            if s[7] is not b and s[3] + 4 > p.z and abs(s[0] - p.x) < s[4] + 5 and abs(s[1] - p.y) < (s[5] or s[4]) + 5:
                                bad += 1
                        bad += 3 * (self.world.height(p.x, p.y) + 3 > p.z)
                side = Vec3(self.pos - self.scene_at)
                bad += up * .022 - .5 * (spot - self.scene_at).normalized().dot(side.normalized())
                if best is None or bad < best:
                    best, self.watch_from = bad, spot

    # ---------- bits that fly about ----------

    def puff(self, v, size, colour, life, fall, glow=False, at=None):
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
        np.setPos(at or self.pos)
        if not glow:        # smoke and spray are darker at night
            k = .12 + .88 * min(1, float(self.now["ambCol"].mean()) * .75 + float(self.now["sunCol"].mean()) * .1)
            colour = (colour[0] * k, colour[1] * k, colour[2] * k, colour[3])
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

    # ---------- cameras ----------

    def move_camera(self, dt):
        name, fov = CAMERAS[self.cam_i]
        plane, cam, far = self.plane, self.camera, self.plane.far
        if self.state == "title":
            name, fov = "Title", 46
        elif self.crashed:
            name, fov = "Spin around", 58
            far = max(34, far * 1.75)
            self.spin_up = max(self.spin_up, 13)
        stroll = self.foot.mode == "cabin" and self.state != "title"
        if self.space.walk:
            name, fov = "On foot", 60
        if stroll:
            name, fov = "Passenger", 62
        elif self.foot.mode:
            name, fov = "On foot", 56
        seat = name == "Passenger"
        plane.show_inside(name == "Cockpit")
        if hasattr(plane, "show_cabin") and name != "Cockpit":
            plane.show_cabin(seat)
        self.cabin.root.show() if seat else self.cabin.root.hide()
        self.inside.root.hide() if seat else self.inside.root.show()
        room = name == "Cockpit" or seat
        self.room_view.setActive(room)
        fov *= .72
        self.camLens.setMinFov(fov)
        self.camLens.setNearFar(.35 if name in ("Cockpit", "Passenger", "Wing", "Nose", "Tail", "Wheels", "Front") else 1.2, 17000 if not self.space.on else 150000)
        a = math.radians(self.h)
        fwd = Vec3(-math.sin(a), math.cos(a), 0)
        if self.space.on and self.space.camera(dt, name) or self.foot.camera(dt):
            return
        at, look = plane.camera_spot(name)
        if room:
            if cam.getParent() != plane.root:
                cam.reparentTo(plane.root)
            turn, tip = (100 + self.look_h, -10 + self.look_p) if seat else (self.look_h, -8 + self.look_p)
            cam.setPos((Vec3(*(-plane.R * .72, plane.chord * .30 + plane.L * .02, plane.R * .30)) if seat else Vec3(*plane.eye) + self.head))
            self.room_cam.setPos(0, 0, 0)
            if stroll:                      # walking through the cabin
                f, seat_y = self.foot, plane.chord * .30 + plane.L * .02
                bob = abs(math.sin(f.phase)) * .025
                fit = min(1, (plane.L / 2 - 2.5 - seat_y) / max(1, self.cabin.front))
                self.room_cam.setPos(f.x, f.y, EYE + bob)
                cam.setPos(max(-plane.R * .8, min(plane.R * .8, -plane.R * .72 + f.x)), seat_y + f.y * fit, plane.R * .30 + .34 + bob)
                turn, tip = f.h + self.look_h, -4 + self.look_p
            tip += math.sin(self.t * 67) * self.shake * 1.6
            turn += math.sin(self.t * 53) * self.shake
            cam.setHpr(turn, tip, 0)
            self.room_lens.setAspectRatio(self.camLens.getAspectRatio())
            self.room_lens.setMinFov(fov)
            self.room_cam.setHpr(turn, tip, 0)
            q = plane.root
            self.room.setShaderInput("sunL", q.getRelativeVector(self.render, self.sun).normalized())
            self.room.setShaderInput("upL", q.getRelativeVector(self.render, Vec3(0, 0, 1)).normalized())
            self.room.setShaderInput("att", Vec3(0, 0, math.radians(self.h)))
            self.room.setShaderInput("mapAt", Vec3(self.pos.x, self.pos.y, 1100))
            self.cabin.update(self) if seat else self.inside.update(dt, self)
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
        aim = Point3(self.wreck.middle) if self.wreck else Point3(self.pos)
        if self.crashed and self.watch_from:
            t = self.crash_long - self.crashed
            spin = math.sin(t * .16) * .22
            v = self.watch_from - self.scene_at
            v = Vec3(v.x * math.cos(spin) - v.y * math.sin(spin), v.x * math.sin(spin) + v.y * math.cos(spin), v.z)
            cam.setPos(self.scene_at + v * (1 - .12 * min(1, t / 8)) + self.jolt())
            cam.lookAt(self.render, self.scene_at - Vec3(0, 0, self.scene_at.z - GROUND) * .35 * min(1, t / 6), Vec3(0, 0, 1))
            return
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
            spot = aim + Vec3(math.sin(s) * math.cos(u), math.cos(s) * math.cos(u), math.sin(u)) * far
            if name == "Title":
                aim -= Vec3(0, 0, far * .11)
                if self.shelf.open:         # the plane stands in the right half, next to the list
                    v = aim - spot
                    side = Vec3(-v.y, v.x, 0)
                    side.normalize()
                    spot -= v * .70
                    move = side * v.length() * 1.70 * math.tan(math.radians(self.camLens.getHfov() / 2)) * .53 + Vec3(0, 0, -far * .22)
                    aim, spot = aim + move, spot + move
        else:
            if self.flyby is None or (self.flyby - self.pos).length() > 190 + far:
                side = Vec3(fwd.y, -fwd.x, 0)
                self.flyby = self.pos + fwd * (120 if self.speed > 5 else 25) + side * (16 + far * .55)
                self.flyby.z = max(self.world.height(self.flyby.x, self.flyby.y) + 2.5, self.pos.z - 12)
            spot = Vec3(self.flyby)
        spot.z = max(spot.z, self.world.height(spot.x, spot.y) + 1.2)
        cam.setPos(spot + self.jolt())
        cam.lookAt(self.render, aim, Vec3(0, 0, 1))

    def jolt(self):
        k = self.shake * .5
        return Vec3(math.sin(self.t * 61) * k, math.sin(self.t * 53 + 1) * k, math.sin(self.t * 71 + 2) * k)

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
        self.light_up(dt)
        if self.state == "pause":
            self.menu_mouse()
        else:
            self.t += dt
            if self.state == "fly":
                self.mouse_moves(dt)
                self.fly(dt)
                if not self.space.on:
                    self.foot.update(dt)
                    self.rescue.update(dt)
                    self.tower.update(dt)
            else:
                self.shelf.update(dt)
            for q in (self.hangars, self.freight, self.arms, self.raid, self.war) if not self.space.on else ():
                q.update(dt)
            if self.talk_next and self.snd[self.talk].status() != self.snd[self.talk].PLAYING:
                self.radio(self.talk_next.pop(0), True)
            self.move_bits(dt)
            self.shake *= max(0, 1 - dt * 2.2)
            for q in self.loose:
                q.update(dt)
            for q in list(self.smashed):
                q.update(dt)
                if q.t > 45:
                    q.remove()
                    self.smashed.remove(q)
            for q in self.world.ruins:
                q.update(dt)
            self.update_scene(dt)
        self.update_hud(dt)
        volume = 0 if self.muted or self.state != "fly" or not self.engine or self.crashed else .14 + .3 * self.power
        mine, other = ("jet", "engine") if self.plane.sound == "jet" else ("engine", "jet")
        if CAMERAS[self.cam_i][0] == "Cockpit":
            volume *= .6
        self.snd[mine].setVolume(volume)
        self.snd[other].setVolume(0)
        rush = min(1, self.speed / max(60, self.plane.top)) ** 2
        self.snd["wind"].setVolume(0 if self.muted or self.state != "fly" or self.crashed else rush * (.30 if CAMERAS[self.cam_i][0] in ("Cockpit", "Passenger") else .16) + .10 * self.spoil * rush)
        self.snd["wind"].setPlayRate(.75 + .5 * rush)
        self.snd["rain"].setVolume(0 if self.muted or self.snowing else self.rain * .28)
        self.snd[mine].setPlayRate(.7 + self.power * .8 + self.speed / self.plane.top * .3)

    def vapour(self, dt):
        """In a hard turn the air at the wingtips goes white, and the pilot's head is pushed about."""
        want = Vec3(-self.r * .0007, 0, -(self.load - 1) * .022)
        want.x, want.z = max(-.05, min(.05, want.x)), max(-.05, min(.03, want.z))
        self.head += (want - self.head) * min(1, dt * 3)
        for np in self.ribbons:
            np.removeNode()
        self.ribbons, plane = [], self.plane
        flying = self.state == "fly" and not self.crashed and not self.ground and self.speed > 45
        hard = max(0, self.load - 1.15) + max(0, abs(self.r) - 30) / 40 + self.wet * .3 if flying else 0
        self.mist += (min(1, hard * 1.6) - self.mist) * min(1, dt * 4)
        if not flying or (self.pos - self.tips_at).length() > 60:     # a new flight
            self.tips = {}
        self.tips_at = Vec3(self.pos)
        lamps = [q.getPos(plane.root) for q, _ in plane.glows] if flying else []
        for zone, tip in (("left", min(lamps, key=lambda q: q.x)), ("right", max(lamps, key=lambda q: q.x))) if lamps else ():
            path = self.tips.setdefault(zone, [])
            if abs(tip.x) < .6 or plane.hurt[zone] > 1:
                continue
            path.insert(0, (Vec3(self.render.getRelativePoint(plane.root, tip)), self.mist if self.mist > .06 else 0, self.t))
            while path and self.t - path[-1][2] > .75:
                path.pop()
            if len(path) < 2 or not any(q[1] for q in path):
                continue
            line = LineSegs("vapour")
            line.setThickness(3.5)
            for k, (spot, thick, when) in enumerate(path):
                line.setColor(1, 1, 1, .62 * thick * (1 - (self.t - when) / .75) * min(1, k / 2))
                line.drawTo(spot) if k else line.moveTo(spot)
            np = self.render.attachNewNode(line.create())
            np.setShaderOff(5)
            np.setLightOff()
            np.setTransparency(TransparencyAttrib.MAlpha)
            np.setDepthWrite(False)
            np.setBin("fixed", 13)
            np.hide(NO_SHADOW)
            k = .15 + .85 * min(1, float(self.now["ambCol"].mean()) * .8)
            np.setColorScale(k, k, k, 1)
            self.ribbons.append(np)

    def extras(self, dt):
        self.vapour(dt)
        self.render.setShaderInput("cloudy", Vec3(self.t * 5, self.t * 2, .62 * (1 - self.wet) * (1 - min(1, float(self.now["night"])))))
        """Landing lights on the ground at night, white trails high up, and the spoilers on the wings."""
        a, b, plane = math.radians(self.h), math.radians(self.p - 7), self.plane
        fwd = Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b))
        on = self.lights and not self.crashed and plane.gear_up < .5
        for name, v in (("lampPos", self.pos + fwd * 2), ("lampDir", fwd), ("lampOn", float(self.now["night"]) if on else 0.0)):
            self.render.setShaderInput(name, v)
        slow = self.brakes_up or (self.ground and self.speed > 14 and self.throttle < .1)
        self.spoil += max(-dt * 3, min(dt * 3, float(slow) - self.spoil))
        self.trail -= dt
        if self.state == "fly" and not self.crashed and self.trail <= 0 and plane.sound == "jet" and self.pos.z > 420 and self.power > .2:
            self.trail = .11
            pods = [q for q in plane.pod_list if abs(q[0]) > 1][:4] or [(0, -plane.length / 2, 0, .5, 0)]
            for x, y, z, r, long in pods:
                self.puff(Vec3(0, 0, 0), r * 1.7, (1, 1, 1, .42), 4.5, 0, at=self.render.getRelativePoint(plane.root, Point3(x, y - long - 2, z)))

    def _glass(self):
        """Cracks in the windscreen, for when the nose has been hit."""
        line, rnd = LineSegs("cracks"), random.Random(5)
        for cx, cz in ((-.35, .38), (.55, .55)):
            rays = []
            for k in range(11):
                a, r, pts = k * math.tau / 11 + rnd.uniform(-.2, .2), 0, [(cx, cz)]
                for _ in range(rnd.randint(4, 9)):
                    r += rnd.uniform(.03, .10)
                    a += rnd.uniform(-.13, .13)
                    pts.append((cx + math.cos(a) * r, cz + math.sin(a) * r))
                rays.append(pts)
            for k, pts in enumerate(rays):
                other = rays[(k + 1) % len(rays)]
                for i, (p, q) in enumerate(zip(pts, pts[1:])):
                    line.setThickness(max(1, 2.6 - i * .3))
                    line.setColor(.92, .97, 1, max(.12, .75 - i * .08))
                    line.moveTo(p[0], 0, p[1])
                    line.drawTo(q[0], 0, q[1])
                    if i < len(other) - 1 and rnd.random() < .6:
                        line.setThickness(1)
                        line.drawTo(other[i + 1][0], 0, other[i + 1][1])
        self.cracked = self.aspect2d.attachNewNode(line.create())
        self.cracked.setTransparency(TransparencyAttrib.MAlpha)
        self.cracked.setBin("background", 0)
        self.cracked.hide()

    def storm(self, dt):
        """Lightning now and then, with the thunder a moment later."""
        if self.bolt:
            self.bolt[1] -= dt
            if self.bolt[0] and self.bolt[1] < 1.1:
                self.bolt[0].removeNode()
                self.bolt[0] = None
            if self.bolt[1] <= 0:
                self.play("thunder", .9)
                self.bolt = None
        if self.gust < .5 or self.bolt:
            return
        self.next_bolt -= dt
        if self.next_bolt > 0:
            return
        self.next_bolt, self.flash = random.uniform(5, 13), 1.0
        a, r = math.radians(self.h) + random.gauss(0, .6), random.uniform(900, 2400)
        x, y = self.pos.x - math.sin(a) * r, self.pos.y + math.cos(a) * r
        line, z = LineSegs("lightning"), 720.0
        line.setThickness(3)
        line.setColor(.93, .95, 1, 1)
        line.moveTo(x, y, z)
        while z > self.world.height(x, y):
            x, y, z = x + random.gauss(0, 17), y + random.gauss(0, 17), z - random.uniform(16, 42)
            line.drawTo(x, y, z)
            if random.random() < .22:
                bx, by, bz = x, y, z
                for _ in range(4):
                    bx, by, bz = bx + random.gauss(0, 26), by + random.gauss(0, 26), bz - random.uniform(12, 30)
                    line.drawTo(bx, by, bz)
                line.moveTo(x, y, z)
        np_ = self.render.attachNewNode(line.create())
        np_.setShaderOff(5)
        np_.hide(NO_SHADOW)
        self.bolt = [np_, 1.35]

    def update_scene(self, dt):
        root = self.plane.root
        root.setPos(self.pos)
        root.setHpr(self.h, self.p, self.r)
        self.plane.animate(self.t, dt, self)
        self.space.update(dt)
        if not self.space.on:
            self.airport.update(self.t, dt)
            self.town.update(self.t, dt)
            self.crowd.update(self.t, dt)
            for q in self.cargo:
                q.update(dt)
            self.storm(dt)
            self.extras(dt)
        self.move_camera(dt)
        inside = (self.foot.mode == "cabin" or not self.foot.mode and CAMERAS[self.cam_i][0] in ("Cockpit", "Passenger")) and self.state != "title" and not self.crashed
        self.lens.update(inside)
        self.crashcam.update(dt)
        self.cracked.show() if inside and self.plane.hurt["nose"] and CAMERAS[self.cam_i][0] == "Cockpit" else self.cracked.hide()
        eye = self.camera.getPos(self.render)
        self.world.sky.setPos(eye)
        self.render.setShaderInput("camPos", eye)
        self.render.setShaderInput("time", self.t)
        if self.high:
            self._aim_sun()

    def shown_speed(self):
        """The real speed in km/h."""
        v = self.space.shown_speed(speeds.kmh(self.plane, self.speed))
        return round(v) if v < 3000 else round(v / 100) * 100

    def update_hud(self, dt):
        if self.state == "title":
            self.t_go.setScale(.085 + .005 * math.sin(self.t * 4))
            return
        name = CAMERAS[self.cam_i][0]
        away = self.foot.mode or self.space.walk
        if away:
            name = "On foot" if self.foot.mode else "Astronaut"
        self.h_cam.setText("%d  %s" % (self.cam_i + 1, name) if not away else name)
        self.h_hint.setText({"Cockpit": "Click the controls. Drag to look around", "Passenger": "Drag to look around the cabin", "Spin around": "Drag the mouse to turn"}.get(name, "" if away else "C or 1-9 and 0 change camera"))
        self.h_speed.setText("Speed  %s km/h" % format(self.shown_speed(), ","))
        self.h_height.setText("Height  %s m" % format(round(max(0, self.above)), ","))
        self.h_power.setText("Power %d%%    Flaps %d    Wheels %s%s" % (
            round(self.throttle * 100), self.flaps, "down" if self.gear_down else "up", "    Autopilot" if self.autopilot else ""))
        inside = name in ("Cockpit", "Passenger", "On foot") and not self.crashed
        words = {"nose": "Nose", "left": "Left wing", "right": "Right wing", "tail": "Tail"}
        self.h_harm.setText("" if self.crashed else "\n".join("%s %s" % (words[k], "broken" if v > 1 else "cracked") for k, v in self.plane.hurt.items() if v))
        for t in (self.h_speed, self.h_height, self.h_power, self.h_keys):
            t.hide() if inside else t.show()
        self.h_keys.setText("W faster   S slower   F flaps   G wheels   L lights   K air brakes   P autopilot   T time   U get up and walk%s   Esc settings" % ("   I cargo   N door" if self.freight.fits() else ""))
        if self.space.on:
            self.h_height.setText("WARP SPEED!" if self.space.warp > .5 else "In space")
            self.h_power.setText("Power %d%%%s" % (round(self.throttle * 100), "    Autopilot" if self.autopilot else ""))
            self.h_keys.setText("Arrow keys walk   SPACE jump   U back to the shuttle" if self.space.walk else "Hold SPACE warp speed   W faster   S slower   P autopilot to the next planet   U get out   Esc settings")
            self.h_keys.show()
        self.arms.signs(name if not self.crashed and not self.space.on else "")
        self.raid.signs(name)
        self.war.signs(name)
        self.h_warn.setText(self.warning if self.t % .5 < .32 else "")
        self.msg_left -= dt
        if self.msg_left <= 0:
            self.h_msg.setText("")


def main():
    game = Game()
    if SMOKE:       # used to check the packaged game: fly for a moment, save pictures, close
        game.on_space()
        game.fake = {"space": True}
        for cam in (0, 1):
            game.set_camera(cam)
            for _ in range(240 if cam == 0 else 30):
                game.step(1 / 30)
            for _ in range(4):
                game.taskMgr.step()
            game.win.saveScreenshot(Filename.fromOsSpecific(os.path.abspath(SMOKE.replace(".png", "-%d.png" % cam))))
        with open(SMOKE + ".txt", "w") as f:
            f.write("plane %s speed %.1f height %.1f airborne %s crashed %s sound %.2fs gpu %s\n" % (
                game.plane.name, game.speed, game.pos.z, not game.ground, bool(game.crashed), game.snd["jet"].length(),
                game.win.getGsg().getDriverRenderer()))
        return
    game.greet = True
    game.show_title(True)
    game.run()


if __name__ == "__main__":
    main()
