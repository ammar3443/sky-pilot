"""The war: the player's own base and team against three enemy bases. Bomb theirs, defend ours."""
import math
import random

from panda3d.core import Point2, Point3, TextNode, Vec3

from raid import Enemy, Parachute, Raid, make_model
from weapons import GUN_SPEED  # noqa: F401

MOST = 6                # enemy planes in the air at once
TEAM = ("Viper Two", "Viper Three", "Viper Four")


class Foe(Enemy):
    """An enemy fighter. It goes after the nearest of us, or after our base."""
    def __init__(self, raid, model, pos, h):
        super().__init__(raid, model, pos, h)
        self.mate, self.think = None, 0.0

    def nearest(self):
        w, g = self.raid, self.g
        lot = [(q.pos - self.pos).length() for q in w.friends if not q.falling]
        me = 1e9 if g.crashed or g.ground else (g.pos - self.pos).length() * .7      # the player is the most interesting one
        if lot and min(lot) < me:
            return [q for q in w.friends if not q.falling][lot.index(min(lot))]
        return None

    def prey(self):
        g, w = self.g, self.raid
        self.think -= 1 / 60
        if self.think <= 0 or self.mate and self.mate.falling:
            self.think, self.mate = 4.0, self.nearest()
        if self.mate:
            return self.mate.pos, self.mate.v, True
        if g.crashed or g.ground:
            return Vec3(w.home.x, w.home.y, w.home.z + 190), Vec3(0, 60, 0), False
        return super().prey()


class Attacker(Enemy):
    """A slow bomber that wants to destroy our base."""
    tough, whirl, bang = 16, 45, 16

    def __init__(self, raid, model, pos, h):
        super().__init__(raid, model, pos, h)
        self.size, self.out, self.gap, self.aim = 13, 0.0, 0.0, None

    def update(self, dt):
        self.t += dt
        if self.falling:
            return self.fall(dt)
        w = self.raid
        if not self.aim or w.home.dead(self.aim):
            self.aim = random.choice(w.home.left() or w.home.parts)
        goal = Vec3(self.aim.x, self.aim.y, w.home.z + 170)
        near = (goal - self.pos).xy.length()
        self.out -= dt
        if near < 60 and self.out <= 0:         # flown over it: away, and then back for more
            self.out, self.far, self.aim = 17.0, self.pos + self.way() * 1500, None
        self.steer(self.far if self.out > 0 else goal, 62, dt)
        self.gap -= dt
        fall = math.sqrt(2 * max(1, self.pos.z - w.home.z) / 14)
        spot = self.pos + self.v * fall
        if self.gap <= 0 and self.out <= 0 and (spot - goal).xy.length() < 34:
            self.gap = .55
            w.drop(self, 5.5)


class Friend(Enemy):
    """One of our team: flies next to the player, fights, and bombs enemy bases."""
    enemy, tough = False, 14

    def __init__(self, raid, model, pos, h, number):
        super().__init__(raid, model, pos, h)
        self.number, self.think, self.mate, self.goal, self.gap = number, 0.0, None, None, 0.0

    def choose(self):
        w, g = self.raid, self.g
        self.mate = self.goal = None
        lot = sorted(((e.pos - self.pos).length() - 500 * isinstance(e, Attacker), id(e), e) for e in w.enemies if not e.falling)
        if lot and lot[0][0] < 2600:
            self.mate = lot[min(len(lot) - 1, self.number % 2)][2]
            return
        for b in w.theirs:
            left = b.left()
            if left and math.hypot(b.x - g.pos.x, b.y - g.pos.y) < 1700:
                self.goal = left[(self.number * 5) % len(left)]
                return

    def prey(self):
        return self.mate.pos, self.mate.v, True

    def update(self, dt):
        g, w = self.g, self.raid
        if self.falling or self.mate and (self.mate.falling or self.mate not in w.enemies):
            if not self.falling:
                self.think, self.mate = 0.0, None
            else:
                return super().update(dt)
        self.think -= dt
        if self.think <= 0:
            self.think = 3.0
            self.choose()
        if self.mate:
            return super().update(dt)
        self.t += dt
        self.gap -= dt
        self.flee -= dt
        if self.goal:                           # a bombing run
            b = self.goal
            to = Vec3(b.x, b.y, b.z + 130) - self.pos
            if self.flee <= 0 and to.xy.length() < 40:
                self.flee, self.away = 7.0, self.pos + self.way() * 900 + Vec3(0, 0, 60)
            self.steer(self.away if self.flee > 0 else self.pos + to, 85, dt)
            spot = self.pos + self.v * math.sqrt(2 * max(1, self.pos.z - b.z) / 14)
            if self.gap <= 0 and (spot - Vec3(b.x, b.y, spot.z)).length() < 22:
                self.gap = 3.2
                w.drop(self, 5)
            return
        way = g.arms.ways()                     # next to the player
        side = Vec3(way.y, -way.x, 0)
        side.normalize()
        k = (-1, 1, 2)[self.number]
        place = g.pos + side * k * 34 - way * abs(k) * 24
        place.z = max(place.z, g.world.height(place.x, place.y) + 70)
        if g.ground or g.crashed:               # wait in a circle over the base
            a = g.t * .16 + self.number * 2.1
            place = Vec3(w.home.x + math.cos(a) * 420, w.home.y + math.sin(a) * 420, w.home.z + 230 + self.number * 25)
            self.steer(place, 72, dt)
            return
        behind = (place - self.pos).dot(way)
        self.steer(place + way * 140, g.speed + max(-14, min(34, behind * .16)), dt)


class Aim:
    """A building of an enemy base that a missile can lock on to."""
    raft, enemy = False, False

    def __init__(self, base, b):
        self.base, self.b, self.v = base, b, Vec3(0)
        self.pos = Vec3(b.x, b.y, (b.z + b.top) / 2)

    @property
    def gone(self):
        return 1.0 if self.base.dead(self.b) else 0.0


class War(Raid):
    def __init__(self, game):
        self.g = game
        self.on, self.started, self.wave, self.score, self.hits, self.steps = False, False, 0, 0, 0, 0
        self.enemies, self.friends, self.bullets, self.chutes = [], [], [], []
        self.home, self.theirs = game.world.bases[0], game.world.bases[1:]
        self.start = (-1300, -1945)
        self.models, self.chute = game.raid.models, game.raid.chute
        self.heavy = make_model(game, "B-52 style giant bomber", "Red", "ffc81e")
        self.blue = [make_model(game, name, paint, "3a8cff") for name, paint in (("F-16 style fighter", "Grey"), ("F-15 Eagle", "Grey"))]
        self.boxes, self.arrows = [self._mark(False) for _ in range(MOST)], [self._mark(True) for _ in range(MOST)]
        self.ours = [self._mark(False) for _ in TEAM]
        for np in self.ours:
            np.setColorScale(.2, 1.6, 6, 1)
        self.words = game.text(game.a2dTopCenter, 0, -.12, .052, TextNode.ACenter, (1, .86, .30, 1))
        self.names = [game.text(game.aspect2d, 0, 0, .046, TextNode.ACenter, (.55, .82, 1, 1) if b.ours else (1, .42, .30, 1)) for b in game.world.bases]
        self.aims = [Aim(b, q) for b in self.theirs for q in b.parts]
        self.known, self.back = {}, [0.0] * len(TEAM)
        self.alarm = self.next = 0.0
        for np in self.names:
            np.setText("")

    # ---------- starting and stopping ----------

    def switch(self):
        g, p = self.g, self.g.plane
        if self.on:
            self.stop()
            g.say("The war is over", 2)
        elif not (p.guns or p.missile_at or p.bomb_at):
            g.say("Pick a warplane first: a fighter or a bomber!", 2.8)
        else:
            if g.raid.on:
                g.raid.stop()
            g.world.mend()
            self.on, self.score, self.wave, self.known = True, 0, 0, {}
            g.reset()                           # to the runway of our own base
            self.next = 40.0
            g.radio("war", True)
            g.say("This is your base!  Destroy the 3 enemy bases", 5)

    def stop(self):
        self.on = False
        self.clear()

    def clear(self):
        for q in self.friends:
            q.np.removeNode()
        self.friends = []
        super().clear()
        for np in self.ours:
            np.hide()
        for t in self.names:
            t.setText("")

    def again(self):
        """After a crash the player starts at the base again. What was destroyed stays destroyed."""
        p = self.g.plane
        self.clear()
        if self.on and self.g.state != "title" and not (p.guns or p.missile_at or p.bomb_at):
            self.on = False
        self.hits = self.steps = 0
        self.next, self.back = max(self.next, 25.0), [0.0] * len(TEAM)
        self.known = {}

    # ---------- planes ----------

    def add(self, kind, model, x, y, z, h):
        if sum(not e.falling for e in self.enemies) >= MOST:
            return
        e = kind(self, model, Vec3(x, y, max(z, self.g.top_of(x, y) + 90)), h)
        self.enemies.append(e)
        self.g.arms.targets.append(e)

    def attack(self):
        """Enemy planes take off to bomb our base."""
        live = [b for b in self.theirs if b.left()]
        if not live:
            return
        self.wave += 1
        b = random.choice(live)
        h = math.degrees(math.atan2(-(self.home.x - b.x), self.home.y - b.y))
        for k in range(1 + (self.wave > 2)):
            self.add(Attacker, self.heavy, b.x + k * 70, b.y - k * 50, b.z + 230, h)
        for k in range(1 + (self.wave > 1)):
            self.add(Foe, self.models[(self.wave + k) % len(self.models)], b.x - 60 - k * 50, b.y + k * 40, b.z + 270, h)
        self.g.play("siren", .5)
        self.g.radio("bandits", True)
        self.g.say("Enemy bombers are going to our base!  Stop them", 3.5)

    def scramble(self, base):
        """Somebody comes close to an enemy base: its fighters come up."""
        g = self.g
        for k in range(2):
            self.add(Foe, self.models[k], base.x + (k - .5) * 120, base.y, base.z + 170, math.degrees(math.atan2(-(g.pos.x - base.x), g.pos.y - base.y)))
        g.radio("flak", True)
        g.say("%s!  Watch out for the guns" % base.name, 3)

    def shot_down(self, q):
        g = self.g
        self.chutes.append(Parachute(self, q.pos))
        if q in self.friends:
            self.back[q.number] = 35.0
            g.radio("lostwing", True)
            g.say("%s is down!  The pilot is safe" % TEAM[q.number], 2.5)
            return
        self.score += 1
        g.radio("kill%d" % random.randint(1, 4))
        g.say("Bomber down!  Our base is safer" if isinstance(q, Attacker) else "Enemy fighter down!", 2.2)
        g.play("pop", .6)

    def drop(self, q, size):
        """A bomb from a plane that the computer flies."""
        g = self.g
        np = g.render.attachNewNode("weapon")
        g.arms.bomb.node(np)
        np.setScale(1.5)
        np.setPos(q.pos - Vec3(0, 0, q.size + 2))
        g.arms.flying.append([np, Vec3(q.v), 0.0, None, False, 0.0])

    def aim(self, fwd):
        """The enemy building straight ahead, for a missile."""
        best, found = math.cos(math.radians(11)), None
        if self.on:
            for a in self.aims:
                v = a.pos - self.g.pos
                d = v.length()
                if d < 1500 and v.dot(fwd) / d > best and not a.gone:
                    best, found = v.dot(fwd) / d, a
        return found

    # ---------- guns on the ground ----------

    def flak(self, dt):
        g = self.g
        for base in [self.home] + self.theirs:
            lot = [e for e in self.enemies if not e.falling] if base.ours else [f for f in self.friends if not f.falling]
            prey = [(q.pos, q.v) for q in lot]
            if not base.ours and not g.crashed and not g.ground and g.above > 12:
                prey.insert(0, (g.pos, g.arms.ways() * g.speed))
            prey = [q for q in prey if abs(q[0].x - base.x) < 1000 and abs(q[0].y - base.y) < 1000]
            if not prey:
                continue
            for b, gun in base.guns:
                if base.dead(b):
                    continue
                at = Vec3(*gun[:3])
                gun[3] -= dt
                if gun[3] <= 0:
                    gun[3], gun[4] = random.uniform(2.2, 4.0), 6
                gun[5] -= dt
                if gun[4] and gun[5] <= 0:
                    gun[4], gun[5] = gun[4] - 1, .11
                    pos, v = min(prey, key=lambda q: (q[0] - at).length())
                    to = pos - at
                    d = to.length()
                    if d > 850 or to.z < d * .04:
                        continue
                    aim = to + v * (d / 400)
                    aim.normalize()
                    aim += Vec3(*(random.gauss(0, .045 if base.ours else .024) for _ in range(3)))
                    self.bullet(at, aim, base.ours)
                    g.puff(aim * 12, 1.1, (1, .65, .3, .9), .08, 0, True, at=at)
                    if gun[4] == 5:
                        self.sound(at)

    # ---------- every frame ----------

    def update(self, dt):
        g = self.g
        for b in g.world.bases:
            b.update(g.t)
        for q in list(self.chutes):
            if not q.update(dt):
                q.np.removeNode()
                self.chutes.remove(q)
        if not self.on or g.state != "fly":
            return
        for e in list(self.enemies):
            e.update(dt)
            if e.done:
                e.np.removeNode()
                self.enemies.remove(e)
                g.arms.targets.remove(e)
            elif not e.falling and not g.crashed and (e.pos - g.pos).length() < e.size + 2:
                e.blow()
                g.break_part(random.choice(("left", "right", "nose")), 2, Vec3(g.pos))
        for f in list(self.friends):
            f.update(dt)
            if f.done:
                f.np.removeNode()
                self.friends.remove(f)
        self.fly_bullets(dt)
        self.flak(dt)
        if not g.crashed:
            self.team(dt)
            self.next -= dt
            if self.next <= 0:
                self.next = 80.0
                self.attack()
            for b in self.theirs:
                if b.name not in self.known and b.left() and math.hypot(b.x - g.pos.x, b.y - g.pos.y) < 1500:
                    self.known[b.name] = True
                    self.scramble(b)
        self.repair()
        self.score_bases(dt)

    def team(self, dt):
        """New team mates take off from our base."""
        g = self.g
        if g.ground or g.above < 40:
            return
        for k in range(len(TEAM)):
            if any(f.number == k for f in self.friends):
                continue
            self.back[k] -= dt
            if self.back[k] <= 0:
                far = (g.pos - Vec3(self.home.x, self.home.y, 0)).xy.length()
                at = Vec3(self.home.x + 140 + k * 30, self.home.y - 500 - k * 60, self.home.z + 120) if far > 900 else g.pos - g.arms.ways() * (120 + 40 * k) + Vec3((k - 1) * 50, 0, 50)
                at.z = max(at.z, g.top_of(at.x, at.y) + 60)
                self.friends.append(Friend(self, self.blue[k % 2], at, g.h, k))
                if k == 0:
                    g.radio("wing", True)

    def fly_bullets(self, dt):
        g = self.g
        big = min(7.5, 3 + g.plane.span * .35)
        for s in list(self.bullets):
            np, v, left, ours = s
            a = np.getPos()
            b = a + v * dt
            s[2] = left - dt
            np.setPos(b)
            step, hit = b - a, False

            def near(p, r):
                t = max(0, min(1, (p - a).dot(step) / max(1e-6, step.lengthSquared())))
                return (a + step * t - p).lengthSquared() < r * r
            if not ours and not g.crashed and not g.ground and near(g.pos, big):
                hit = True
                self.hurt(Vec3(b))
            for q in self.enemies if ours else self.friends:
                if not hit and not q.falling and near(q.pos, q.size):
                    hit = True
                    g.arms.holes[q] = g.arms.holes.get(q, 0) + 1
                    if g.arms.holes[q] >= q.tough:
                        g.arms.boom(Vec3(q.pos), "target", q, 4, 0, v)
            if hit or s[2] <= 0 or b.z < g.world.height(b.x, b.y):
                np.removeNode()
                self.bullets.remove(s)

    def repair(self):
        """Stand still at our own base and the crew mends the plane."""
        g = self.g
        if g.ground and g.speed < 2 and any(g.plane.hurt.values()) and abs(g.pos.x - self.home.x) < 300 and abs(g.pos.y - self.home.y) < 700:
            g.plane.mend()
            for q in g.loose:
                q.remove()
            g.loose, self.hits, self.steps = [], 0, 0
            g.play("chime", .8)
            g.radio("repair", True)
            g.say("The crew has repaired your plane!", 3)

    def score_bases(self, dt):
        g = self.g
        self.alarm -= dt
        for b in g.world.bases:
            n = len(b.left())
            was = getattr(b, "count", n)
            b.count = n
            if n >= was:
                continue
            if b.ours:
                if self.alarm <= 0:
                    self.alarm = 25.0
                    g.play("siren", .6)
                    g.radio("base", True)
                    g.say("Our base is under attack!  Come and help", 3)
                if n <= 3:
                    self.stop()
                    g.radio("lose", True)
                    g.say("Our base is destroyed!  Press J to try again", 6)
                    return
            elif n == 0:
                g.play("win", .7)
                left = sum(bool(q.left()) for q in self.theirs)
                if left:
                    g.radio("enemybase", True)
                    g.say("%s destroyed!  %d to go" % (b.name, left), 5)
                else:
                    self.stop()
                    g.radio("win", True)
                    g.say("You won the war!  All enemy bases are destroyed", 8)
                    return

    def signs(self, view):
        g = self.g
        for np in self.boxes + self.arrows + self.ours:
            np.hide()
        on = self.on and not g.crashed and g.state == "fly" and view in ("Behind", "Cockpit", "Nose")
        alive = [e for e in self.enemies if not e.falling]
        if self.on and g.state == "fly" and not g.crashed:
            live = sum(bool(b.left()) for b in self.theirs)
            self.words.setText("Enemy bases: %d     Our base: %d%%     Enemy planes: %d     Shot down: %d" % (live, 100 * len(self.home.left()) / len(self.home.parts), len(alive), self.score))
        else:
            self.words.setText("")
        wide = g.camLens.getAspectRatio()
        for t, b in zip(self.names, g.world.bases):
            left = len(b.left())
            if not on or not left:
                t.setText("")
                continue
            q, at = g.cam.getRelativePoint(g.render, Point3(b.x, b.y, b.z + 45)), Point2()
            seen = q.y > 1 and g.camLens.project(q, at) and abs(at.x) < .88 and abs(at.y) < .85
            far = (g.pos - Vec3(b.x, b.y, b.z)).length() / 1000
            words = "%s\n%.1f km   %d left" % (b.name, far, left)
            if seen:
                t.setPos(at.x * wide, at.y + .03)
            else:                               # to the left or to the right of what we see
                side = 1 if q.x > 0 else -1
                t.setPos(side * (wide - .24), .34 - .13 * g.world.bases.index(b))
                words = "<  " + words if side < 0 else words.replace("\n", "  >\n", 1)
            t.setText(words)
        if not on:
            return
        self._point(alive, self.boxes, self.arrows, wide)
        for f, np in zip([f for f in self.friends if not f.falling], self.ours):
            q, at = g.cam.getRelativePoint(g.render, Point3(f.pos)), Point2()
            if q.y > 1 and g.camLens.project(q, at):
                np.setPos(at.x * wide, 0, at.y)
                np.setScale(.7)
                np.show()
