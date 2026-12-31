"""People on the pavements of the city and the towns. Only those near the camera exist, so it costs almost nothing."""
import math
import random

from layout import CITY, CITY_BLOCK, GROUND, TOWN_BLOCK, TOWNS
from people import Walker

MANY, FAR = 44, 300.0


class Crowd:
    def __init__(self, game):
        self.g, self.wait, self.rnd = game, 0.0, random.Random(8)
        self.root = game.render.attachNewNode("crowd")
        self.blocks = []            # middle of every block, and how far from it people walk
        for (cx, cy, rad), size, edge in [(CITY, CITY_BLOCK, 47.0)] + [(t, TOWN_BLOCK, 36.0) for t in TOWNS]:
            n = int(rad // size) + 1
            for i in range(-n, n):
                for j in range(-n, n):
                    x, y = cx + (i + .5) * size, cy + (j + .5) * size
                    if math.hypot(x - cx, y - cy) < rad - 40:
                        self.blocks.append((x, y, edge))
        self.lot = []
        for k in range(MANY):
            w = Walker(self.root, [(0, 0, -50), (1, 0, -50)], k, speed=self.rnd.uniform(1.1, 1.65), bag=k % 9 == 4)
            w.root.hide()
            w.on = False
            self.lot.append(w)

    def place(self, w, near):
        x, y, e = self.rnd.choice(near)
        e += self.rnd.uniform(-1.2, 1.2)
        path = [(x - e, y - e, GROUND), (x + e, y - e, GROUND), (x + e, y + e, GROUND), (x - e, y + e, GROUND)]
        w.set_path(path[::self.rnd.choice((-1, 1))])
        w.at = self.rnd.uniform(0, sum(w.long))
        w.root.show()
        w.on = True

    def update(self, t, dt):
        eye = self.g.camera.getPos(self.g.render)
        self.wait -= dt
        if self.wait <= 0:
            self.wait = .4
            near = [q for q in self.blocks if math.hypot(q[0] - eye.x, q[1] - eye.y) < FAR * .8] if eye.z < 190 else []
            many = MANY if self.g.high else MANY // 3
            for k, w in enumerate(self.lot):
                p = w.root.getPos()
                if w.on and (not near or k >= many or math.hypot(p.x - eye.x, p.y - eye.y) > FAR):
                    w.root.hide()
                    w.on = False
                if not w.on and near and k < many:
                    self.place(w, near)
        for w in self.lot:
            if w.on:
                w.update(t, dt)
