"""The control tower talks to the player on the radio."""
import math

import layout


class Tower:
    def __init__(self, game):
        self.g = game
        self.again()

    def again(self):
        self.said, self.wait, self.high, self.was_ground = set(), 0.0, False, True

    def say(self, name, once=True):
        if once and name in self.said:
            return
        self.said.add(name)
        self.g.radio(name, True)

    def near(self):
        """The closest runway: (distance along, distance to the side, half length, middle)."""
        p = self.g.pos
        return min(((abs(p.x - x), abs(p.y - y) - l, x, y, l) for x, y, w, l in layout.ALL_RUNWAYS), key=lambda q: math.hypot(q[0], max(0, q[1])))

    def update(self, dt):
        g = self.g
        if g.state != "fly" or g.crashed or g.war.on or g.raid.on or g.foot.mode:
            return
        self.wait -= dt
        if self.wait > 0:
            return
        self.wait = .5
        side, past, x, y, l = self.near()
        if g.ground:
            if not self.was_ground:
                self.was_ground = True
                self.high = False
                self.said -= {"final", "approach", "airborne", "broken"}
                if side < 40 and past < 30:
                    self.say("welcome" if x == 0 else "landed", False)
            return
        if self.was_ground and g.above > 45:
            self.was_ground = False
            self.say("airborne")
        if g.above > 170:
            self.high = True
        if any(v > 1 for v in g.plane.hurt.values()):
            self.say("broken")
        if not self.high:
            return
        way = (math.degrees(math.atan2(-(x - g.pos.x), y - g.pos.y)) - g.h + 180) % 360 - 180
        straight = min(abs((g.h + 180) % 360 - 180), abs((g.h) % 360 - 180))
        if 0 < past < 1900 and side < 320 and straight < 40 and abs(way) < 60:
            if past < 850 and side < 90 and g.climb < 1:
                self.say("final")
            else:
                self.say("approach")
        elif past > 3200:
            self.said -= {"final", "approach"}
