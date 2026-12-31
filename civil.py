"""Airliners and parked planes can be shot down too. Everybody on board always gets out safely."""
import random

from panda3d.core import Vec3, Vec4

from raid import Enemy, Parachute


class Airliner(Enemy):
    enemy, raft, tough, own_words, still, whirl, bang = False, False, 14, True, False, 60, 15

    def __init__(self, game, other):
        self.g, self.o = game, other
        self.size, self.falling, self.v, self.gone = other.plane.length * .34, False, Vec3(0), 0.0
        self.pos, self.np, self.smoke, self.t = Vec3(other.pos), None, 0.0, 0.0

    def update(self, t, dt=0):
        o, g = self.o, self.g
        if self.falling:
            self.t += dt
            self.fall(dt)
            if self.done:
                self.clear()
            return
        if o.lost > 0:                  # a new one comes when nobody is looking
            o.lost -= dt
            if o.lost <= 0:
                if (o.pos - g.pos).length() < 900 and g.others:
                    o.lost = 3.0
                elif g.others:
                    o.plane.root.show()
        self.gone = 1.0 if o.lost > 0 or not g.others else 0.0
        if dt and self.gone <= 0:
            self.v = (o.pos - self.pos) / dt if (o.pos - self.pos).length() < 40 else Vec3(0)
        self.pos = Vec3(o.pos)

    def clear(self):
        if self.np:
            self.np.removeNode()
        self.np, self.falling = None, False

    def blow(self):
        g, o = self.g, self.o
        self.np = o.plane.root.copyTo(g.render)
        self.np.setShaderInput("frame", Vec4(0, 0, 0, 0))
        o.plane.root.hide()
        o.lost, self.gone = 40.0, 1.0
        g.radio("civil", True)
        if o.ground:
            self.np.removeNode()
            self.np = None
            g.arms.boom(Vec3(self.pos), "the ground", None, 14, .5, Vec3(0))
            g.say("You blew up an airliner!  Everybody ran away safely", 3)
            return
        self.h, self.p, self.r, self.speed = o.h, o.p, o.r, max(45, o.v)
        self.falling, self.done, self.t, self.smoke = True, False, 0.0, 0.0
        for k in range(7):
            q = Parachute(g.raid, self.pos + Vec3(random.uniform(-26, 26), random.uniform(-26, 26), random.uniform(-9, 9)))
            g.raid.chutes.append(q)
        g.say("Airliner down!  Everybody jumped out with parachutes", 3)


class Parked:
    """A plane that stands at the airport."""
    enemy, raft, tough, own_words, still = False, False, 10, True, True

    def __init__(self, game, np, x, y, z, length):
        self.g, self.np, self.pos, self.v, self.size, self.gone = game, np, Vec3(x, y, z), Vec3(0), length * .36, 0.0
        self.mended, self.smoke = game.world.mended, 0.0

    def update(self, t, dt):
        if self.gone > 0:
            if self.mended != self.g.world.mended:
                self.gone = 0.0
                self.np.clearColorScale()
                self.np.setR(0)
                return
            self.smoke -= dt
            if self.smoke <= 0 and (self.pos - self.g.pos).length() < 2500:
                self.smoke = .35
                k = random.uniform(.05, .15)
                self.g.puff(Vec3(1, 1, 5), 4, (k, k, k, .55), 4, -.4, at=self.pos + Vec3(0, 0, 3))
        self.mended = self.g.world.mended

    def blow(self):
        self.gone = 1e9
        self.np.setColorScale(.10, .09, .085, 1)
        self.np.setR(5)
        self.g.arms.scorch(Vec3(self.pos.x, self.pos.y, self.g.world.height(self.pos.x, self.pos.y)), self.size)
        self.g.say("You blew up a parked plane!  Nobody was in it", 2.5)
