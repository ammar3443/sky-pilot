"""A small window that shows how a plane that was shot down comes down and crashes, while the player flies on."""
import math

from panda3d.core import BitMask32, Camera, CardMaker, NodePath, PerspectiveLens, TextNode, Vec3

BOX = (.012, .300, .370, .690)          # left, right, bottom, top of the window (parts of the screen)
AFTER = 6.0                             # so long it stays after the crash


class CrashCam:
    def __init__(self, game):
        self.g, self.target, self.left, self.t, self.spot, self.last = game, None, 0.0, 0.0, Vec3(0), Vec3(0)
        self.lens = PerspectiveLens()
        self.lens.setNearFar(2, 14000)
        self.lens.setMinFov(36)
        self.cam = game.render.attachNewNode(Camera("crash camera", self.lens))
        self.cam.node().setCameraMask(game.cam.node().getCameraMask())
        self.view = game.win.makeDisplayRegion(*BOX)
        self.view.setSort(7)
        self.view.setClearDepthActive(True)
        self.view.setCamera(self.cam)
        self.view.setActive(False)
        self.np = game.render2d.attachNewNode("crash window")
        x0, x1, z0, z1 = (v * 2 - 1 for v in BOX)
        for a, b, c, d in ((x0, x1, z0 - .008, z0), (x0, x1, z1, z1 + .008), (x0 - .005, x0, z0 - .008, z1 + .008), (x1, x1 + .005, z0 - .008, z1 + .008)):
            cm = CardMaker("edge")
            cm.setFrame(a, b, c, d)
            self.np.attachNewNode(cm.generate()).setColor(1, .82, .22, 1)
        self.words = game.text(game.a2dTopLeft, .06, -.685, .045, TextNode.ALeft, (1, .82, .22, 1), "CRASH CAMERA")
        self.stop()

    def follow(self, target):
        """target has pos and done (True when it hit the ground). A crash that is already on show is not cut short."""
        if self.target is None and not self.g.crashed:
            self.target, self.left, self.t = target, AFTER, 0.0
            v = self.g.pos - target.pos
            self.side = math.atan2(v.y, v.x) + .6

    def stop(self):
        self.target = None
        self.view.setActive(False)
        self.np.hide()
        self.words.hide()

    def update(self, dt):
        g, q = self.g, self.target
        if q is None:
            return
        self.t += dt
        if g.state != "fly" or g.crashed or self.left <= 0 or self.t > 30:
            self.stop()
            return
        if q.done:
            self.left -= dt
            wreck = getattr(q, "wrecked", None)
            if wreck and wreck.pieces and not wreck.root.isEmpty():     # the pieces roll on, and the camera with them
                mid = sum((p[0].getPos(g.render) for p in wreck.pieces), Vec3(0)) / len(wreck.pieces)
                self.spot += (mid - self.spot) * min(1, dt * 2.5)
        elif q.falling:
            self.spot = Vec3(q.pos)
        long = q.shape.length if q.shape else 18
        far = 16 + long if not q.done else 26 + long * 1.25 + (AFTER - self.left) * 2
        a = self.side + self.t * .10
        ground = max(0, g.world.height(self.spot.x, self.spot.y))
        eye = self.spot + Vec3(math.cos(a) * far, math.sin(a) * far, 8 if not q.done else far * .42)
        for _ in range(6):                  # not inside a building or a hill
            low = max(g.top_of(eye.x, eye.y), 0) + 4
            if eye.z >= low or low - ground > 70:
                break
            eye.z = low
        eye.z = max(eye.z, g.world.height(eye.x, eye.y) + 4)
        self.cam.setPos(eye)
        self.cam.lookAt(g.render, self.spot + Vec3(0, 0, 2 if q.done else 0), Vec3(0, 0, 1))
        self.lens.setAspectRatio(g.camLens.getAspectRatio() * (BOX[1] - BOX[0]) / (BOX[3] - BOX[2]))
        look = NodePath("look")             # shine and haze have to be worked out from here
        look.setShaderInput("camPos", eye, 1000)
        self.cam.node().setInitialState(look.getState())
        self.view.setActive(True)
        self.np.show()
        self.words.show()
