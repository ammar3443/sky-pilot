"""An air raid: red enemy fighters come in waves, chase the player and shoot. Everybody who is shot down floats home on a parachute."""
import math
import random

from panda3d.core import LineSegs, Point2, Point3, TextNode, Vec3

from clash import Fallen, husk
from fleet import HANGAR
from shapes import MATT, Mesh, hexcol
from weapons import Boom

WAVES = (2, 3, 3, 4, 5)
KINDS = ("MiG-21", "Sukhoi Su-27", "MiG-29")
HITS = 5                # so many bullets crack or break one part of the player's plane
STEPS = 6               # so many cracked or broken parts and the plane is lost


def turn_to(now, goal, step):
    return now + max(-step, min(step, (goal - now + 180) % 360 - 180))


class Enemy:
    raft, tough, enemy, whirl, bang = False, 6, True, 210, 9

    def __init__(self, raid, model, pos, h):
        self.raid, self.g = raid, raid.g
        self.np = model.copyTo(self.g.render)
        self.shape = husk(model.getPythonTag("plane"), self.np)
        self.pos, self.h, self.p, self.r, self.speed = Vec3(pos), h, 0.0, 0.0, 65.0
        self.v, self.size, self.gone = Vec3(0), 6.5, 0.0
        self.falling = self.done = False
        self.away, self.flee, self.burst, self.wait, self.gap, self.smoke, self.t = Vec3(0), 0.0, 0, random.uniform(1, 3), 0.0, 0.0, 0.0
        self.place()

    def place(self):
        self.np.setPos(self.pos)
        self.np.setHpr(self.h, self.p, self.r)

    def way(self):
        a, b = math.radians(self.h), math.radians(self.p)
        return Vec3(-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b))

    def blow(self):
        """Shot down: it burns, spins and falls."""
        self.gone, self.falling, self.t = 1e9, True, 0.0
        self.raid.shot_down(self)
        self.g.crashcam.follow(self)

    def struck(self):
        """Another plane flew into it. The pieces fly on by themselves."""
        self.gone, self.falling, self.done = 1e9, True, True
        self.np.hide()
        self.raid.shot_down(self)

    def update(self, dt):
        self.t += dt
        if self.falling:
            self.fall(dt)
            return
        g = self.g
        at, v, ok = self.prey()
        to = at - self.pos
        far = to.length()
        # come in from a distance, shoot, then turn away before it gets too close
        self.flee -= dt
        if self.flee <= 0 and far < 150:
            self.flee = random.uniform(4, 6.5)
            side = Vec3(to.y, -to.x, 0).normalized() * random.choice((-1, 1))
            self.away = side * 420 - Vec3(to.x, to.y, 0).normalized() * 180 + Vec3(0, 0, random.uniform(20, 110))
        goal = at + self.away if self.flee > 0 else at + v * min(1.2, far / 500)
        self.steer(goal, v.length() * (1.25 if far > 500 else .98), dt)
        if ok:
            self.shoot(dt, to, far, v)

    def prey(self):
        """Who is it after? Where, how fast, and may it shoot?"""
        g = self.g
        return g.pos, g.arms.ways() * g.speed, not g.crashed

    def steer(self, goal, fast, dt):
        """Flies towards a place, over everything that is in the way."""
        g = self.g
        for o in self.raid.enemies:         # keep apart from each other
            d = self.pos - o.pos
            if o is not self and not o.falling and d.length() < 70:
                goal += d.normalized() * 260
        want = goal - self.pos
        side = (math.degrees(math.atan2(-want.x, want.y)) - self.h + 180) % 360 - 180
        turn = max(-1, min(1, side / 22))
        self.r += (-turn * 58 - self.r) * min(1, dt * 2.6)
        self.h += -self.r / 58 * 38 * dt
        up = math.degrees(math.atan2(want.z, max(1, want.xy.length())))
        a = math.radians(self.h)
        floor = max(g.top_of(self.pos.x - math.sin(a) * d, self.pos.y + math.cos(a) * d) for d in (0, 60, 130, 220, 320)) + 45
        if self.pos.z < floor:
            up = 30
        elif self.pos.z < floor + 30:
            up = max(up, 2)
        self.p += (max(-24, min(30, up)) - self.p) * min(1, dt * 1.9)
        self.speed += (max(50, min(115, fast)) - self.speed) * min(1, dt * .8)
        self.v = self.way() * self.speed
        self.pos += self.v * dt
        self.pos.z = max(self.pos.z, g.top_of(self.pos.x, self.pos.y) + 8)
        self.place()

    def shoot(self, dt, to, far, v):
        g = self.g
        self.wait -= dt
        self.gap -= dt
        if self.burst <= 0:
            if self.wait <= 0 and far < 620 and to.dot(self.way()) > far * .985:
                self.burst, self.wait = 7, random.uniform(2.4, 4.2)
                self.raid.sound(self.pos)
            return
        if self.gap <= 0:
            self.gap = .085
            self.burst -= 1
            fwd = self.way()
            aim = to + v * (far / 400)
            aim.normalize()
            if aim.dot(fwd) > .95:
                aim += Vec3(*(random.gauss(0, .013) for _ in range(3)))
                self.raid.bullet(self.pos + fwd * 9, aim, not self.enemy)
                g.puff(self.v, .6, (1, .6, .3, .9), .07, 0, True, at=self.pos + fwd * 9)

    def wreck(self):
        """Now it is on the ground, in pieces."""
        self.wrecked = Fallen(self.g, self.shape, self.np, self.way() * self.speed)
        self.np.hide()

    def fall(self, dt):
        g = self.g
        if self.done:
            return
        self.p += (-52 - self.p) * min(1, dt * .7)
        self.r += self.whirl * dt
        self.speed = min(95, self.speed + 9 * dt)
        self.pos += self.way() * self.speed * dt
        self.place()
        self.smoke -= dt
        if self.smoke <= 0:
            self.smoke = .045
            k = random.uniform(.04, .16)
            g.puff(Vec3(random.gauss(0, 1), random.gauss(0, 1), 2), random.uniform(1.4, 2.4), (k, k, k, .7), 3.2, -.5, at=self.pos)
            g.puff(self.way() * self.speed * .7, random.uniform(1.2, 2.0), (1, random.uniform(.4, .7), .15, .9), .28, 0, True, at=self.pos)
        ground = g.world.ground(self.pos.x, self.pos.y)
        if self.pos.z < max(g.top_of(self.pos.x, self.pos.y), 0) or self.t > 14:
            self.done = True
            self.wreck()
            what = g.world.hit(self.pos.x, self.pos.y, self.pos.z)
            thing = g.world.last[7] if what else None
            g.arms.boom(Vec3(self.pos), "building" if thing else "the water" if ground < 0 else "the ground", thing, self.bang, .4, self.way() * 30)


class Parachute:
    """A pilot who jumped out. When the parachute is shot it flies off, and a spare one opens."""
    enemy, raft, still, own_words, tough, shape = True, False, True, True, 1, None

    def __init__(self, raid, pos):
        self.g, self.raid, self.pos, self.t = raid.g, raid, Vec3(pos) + Vec3(0, 0, 4), random.uniform(0, 5)
        self.left, self.v, self.size, self.gone, self.popped = 50.0, Vec3(0), 5.5, 0.0, 0.0
        self.np = raid.chute.copyTo(self.g.render)
        self.top = self.np.find("**/canopy")
        self.np.setPos(self.pos)

    def update(self, dt):
        self.t += dt
        self.left -= dt         # from very high up it is gone before it lands, far behind the player
        self.v = Vec3(math.sin(self.t * .3) * 2, 1.2, -15 if self.popped else -5.5)
        self.pos += self.v * dt
        self.np.setPos(self.pos)
        turn = 260 if self.popped else 14
        self.np.setHpr(self.np.getH() + turn * dt, math.sin(self.t * 1.3) * 9, math.cos(self.t * 1.1) * 9)
        self.reopen(dt)
        return self.left > 0 and self.pos.z > max(self.g.world.height(self.pos.x, self.pos.y), 0) + 3.4

    def reopen(self, dt):
        if self.popped:
            self.popped -= dt
            if self.popped <= 0:
                self.popped, self.gone = 0.0, 0.0
                self.top.show()
                self.top.setScale(.82)
                self.g.play("pop", .4)

    def blow(self):
        """Shot: scraps of cloth fly, the pilot falls a little, then the spare parachute opens."""
        g = self.g
        self.popped, self.gone = 1.1, 1e9
        self.top.hide()
        for _ in range(14):
            g.chip(self.pos + Vec3(0, 0, 5), random.choice([hexcol("e8452c"), hexcol("f4f4f0")]), random.uniform(.3, .9), 8, 2.5)
        g.play("pop", .8)
        g.raid.chutes_hit += 1
        g.say("You hit the parachute!  %d so far.  The spare one opens" % g.raid.chutes_hit, 2.2)


def make_model(game, name, paint, stripe):
    """A plane for the computer to fly, as one light piece that can be copied."""
    p = next(c for c in HANGAR if c.name == name)(game.render, game.tex)
    p.set_paint(p.paint_names().index(paint))
    p.gear_up = 1.0
    p.move_gear()
    p.gear.removeNode()
    for np, _ in p.glows:
        np.removeNode()
    for f in p.flames:
        f.setSy(.55)
    R = getattr(p, "R", 1.0)
    m = Mesh()                              # a stripe, so that you can see who is who
    m.tube([(-p.length * .22, R * 1.06), (-p.length * .17, R * 1.06)], hexcol(stripe), sides=24, wide=getattr(p, "wide", 1))
    m.node(p.shell)
    p.root.flattenStrong()
    p.root.detachNode()
    p.root.setPythonTag("plane", p)
    return p.root


class Raid:
    def __init__(self, game):
        self.g = game
        self.on, self.wave, self.wait, self.score, self.hits, self.steps = False, 0, 0.0, 0, 0, 0
        self.chutes_hit = 0
        self.enemies, self.bullets, self.chutes, self.started = [], [], [], False
        self.models = [make_model(game, name, paint, "ffc81e") for name, paint in zip(KINDS, ("Red", "Stealth black", "Red"))]
        m, red, white = Mesh(), hexcol("e8452c", MATT), hexcol("f4f4f0", MATT)
        n = 16
        for k in range(n):
            a, b = k * math.tau / n, (k + 1) * math.tau / n
            for r0, z0, r1, z1 in ((0, 6.4, 2.0, 5.9), (2.0, 5.9, 3.2, 4.5)):
                m.quad((math.cos(a) * r0, math.sin(a) * r0, z0), (math.cos(b) * r0, math.sin(b) * r0, z0),
                       (math.cos(b) * r1, math.sin(b) * r1, z1), (math.cos(a) * r1, math.sin(a) * r1, z1), red if k % 4 < 2 else white, (0, 0, 2))
            if k % 2 == 0:
                m.bar((math.cos(a) * 3.2, math.sin(a) * 3.2, 4.5), (0, 0, 0), .03, .03, white)
        suit, man = hexcol("4a5238", MATT), Mesh()
        man.box(0, 0, -.5, .5, .35, .9, suit)
        man.ball(0, 0, .15, .22, white, 8, 12)
        for s in (-1, 1):
            man.bar((s * .15, 0, -.9), (s * .2, .15, -1.8), .2, .2, suit)
            man.bar((s * .25, 0, -.2), (s * .5, 0, .6), .14, .14, suit)
        self.chute = game.render.attachNewNode("chute")
        man.node(self.chute, "man")
        self.canopy = m.node(self.chute, "canopy")
        self.chute.setTwoSided(True)
        self.chute.detachNode()
        self.boxes, self.arrows = [self._mark(False) for _ in range(6)], [self._mark(True) for _ in range(6)]
        self.words = game.text(game.a2dTopCenter, 0, -.12, .06, TextNode.ACenter, (1, .38, .26, 1))

    def _mark(self, arrow):
        s = LineSegs("mark")
        s.setThickness(3 if arrow else 2)
        s.setColor(1, .22, .14, .95)
        for k, p in enumerate(((-.03, -.02), (0, .035), (.03, -.02), (-.03, -.02)) if arrow else ((-.03, 0), (0, .03), (.03, 0), (0, -.03), (-.03, 0))):
            s.drawTo(p[0], 0, p[1]) if k else s.moveTo(p[0], 0, p[1])
        np = self.g.aspect2d.attachNewNode(s.create())
        np.hide()
        return np

    # ---------- starting and stopping ----------

    def switch(self):
        """The Q key: start a raid, or call it off."""
        g = self.g
        if self.on:
            self.stop()
            g.say("The raid is over", 2)
        elif not (g.plane.guns or g.plane.missile_at):
            g.say("Pick a fighter jet with guns first!", 2.5)
        else:
            if g.war.on:
                g.war.stop()
            self.on, self.wave, self.score = True, 0, 0
            self.begin()

    def begin(self):
        """Gets the wave ready; it comes once the player is in the air."""
        self.wait, self.hits, self.steps, self.started = 2.5, 0, 0, False
        self.g.play("siren", .7)
        self.g.radio("raid", True)
        self.g.say("Enemy fighters are coming!" if not self.g.ground else "Enemy fighters are coming!  Take off!", 3)

    def stop(self):
        self.on = False
        self.clear()

    def clear(self):
        """Takes everything out of the sky."""
        for q in self.enemies + self.chutes:
            q.np.removeNode()
        for q in self.bullets:
            q[0].removeNode()
        self.g.arms.targets = [q for q in self.g.arms.targets if not getattr(q, "enemy", False)]
        self.enemies, self.bullets, self.chutes, self.started = [], [], [], False
        self.words.setText("")
        for np in self.boxes + self.arrows:
            np.hide()

    def again(self):
        """After a crash or a restart the same wave comes back, if this plane can fight."""
        self.clear()
        if self.on and (self.g.state == "title" or not (self.g.plane.guns or self.g.plane.missile_at)):
            self.on = False
        if self.on:
            self.wait, self.hits, self.steps = 3.0, 0, 0

    def send(self):
        g = self.g
        self.started = True
        fwd = g.arms.ways()
        a0 = math.atan2(-fwd.x, fwd.y)
        n = WAVES[self.wave]
        for k in range(n):
            a = a0 + (k - (n - 1) / 2) * .16 + random.uniform(-.1, .1)
            p = g.pos + Vec3(-math.sin(a), math.cos(a), 0) * random.uniform(1150, 1350)
            p.z = max(g.pos.z + random.uniform(10, 70), g.top_of(p.x, p.y) + 90)
            e = Enemy(self, self.models[(self.wave + k) % len(self.models)], p, math.degrees(a) + 180)
            self.enemies.append(e)
            g.arms.targets.append(e)
        g.say("Wave %d of %d:  %d enemy fighters!" % (self.wave + 1, len(WAVES), n), 2.5)

    # ---------- shooting ----------

    def sound(self, pos):
        near = max(0, 1 - (pos - self.g.pos).length() / 900)
        self.g.play("gun", .12 + .35 * near)

    def bullet(self, pos, aim, ours=False):
        np = self.g.render.attachNewNode("enemy shot")
        self.g.arms.tracer.instanceTo(np)
        np.setColorScale(1, .35, .30, 1)
        np.setPos(pos)
        np.lookAt(pos + aim)
        if ours:
            np.setColorScale(.55, .8, 1, 1)
        self.bullets.append([np, aim * 400, 2.0, ours])

    def hurt(self, spot):
        """A bullet hit the player."""
        g = self.g
        g.shake = max(g.shake, .22)
        g.chip(Vec3(spot), hexcol("ffd27a"), .15, 12, .6)
        self.hits += 1
        if self.hits == 1:
            g.radio("hit")
        if self.hits < HITS:
            return
        self.hits = 0
        zone = random.choice([k for k in ("nose", "left", "right", "tail") if g.plane.hurt[k] < (2 if g.crashes else 1)] or ["nose"])
        if g.crashes:
            self.steps += 1
            if self.steps >= STEPS:
                g.crash("the enemy", g.world.ground(g.pos.x, g.pos.y))
                g.say("They got you!  Try again", 3.2)
                return
        elif g.plane.hurt[zone]:
            return
        g.break_part(zone, g.plane.hurt[zone] + 1, Vec3(spot))

    def shot_down(self, enemy):
        g = self.g
        self.score += 1
        self.drop(enemy.pos)
        g.radio("kill%d" % random.randint(1, 4))
        left = sum(not e.falling for e in self.enemies)
        g.say("You got one!  %s" % ("%d left" % left if left else "The sky is clear!"), 2.4)
        g.play("pop", .6)

    def drop(self, pos):
        """A pilot jumps out."""
        q = Parachute(self, pos)
        self.chutes.append(q)
        self.g.arms.targets.append(q)

    # ---------- every frame ----------

    def update(self, dt):
        g = self.g
        for q in list(self.chutes):
            if not q.update(dt):
                if q in g.arms.targets:
                    g.arms.targets.remove(q)
                q.np.removeNode()
                self.chutes.remove(q)
        for e in list(self.enemies):
            e.update(dt)
            if e.done:
                e.np.removeNode()
                self.enemies.remove(e)
                g.arms.targets.remove(e)
        big = min(7.5, 3 + g.plane.span * .35)
        for s in list(self.bullets):
            np, v, left, _ = s
            a = np.getPos()
            b = a + v * dt
            s[2] = left - dt
            np.setPos(b)
            t = max(0, min(1, (g.pos - a).dot(b - a) / max(1e-6, (b - a).lengthSquared())))
            hit = not g.crashed and (a + (b - a) * t - g.pos).length() < big
            if hit:
                self.hurt(a + (b - a) * t)
            if hit or s[2] <= 0 or b.z < g.world.height(b.x, b.y):
                np.removeNode()
                self.bullets.remove(s)
        if not self.on or g.crashed or g.state != "fly":
            return
        if not self.started:
            if not g.ground and g.above > 60:
                self.wait -= dt
                if self.wait <= 0:
                    self.send()
        elif not any(not e.falling for e in self.enemies):
            self.wave += 1
            if self.wave >= len(WAVES):
                self.on = self.started = False
                g.play("win", .9)
                g.radio("clear", True)
                g.say("You won!  %d enemy fighters down!" % self.score, 6)
            else:
                self.started, self.wait = False, 6.0

    def signs(self, view):
        """Red marks on the enemies, and arrows to those you cannot see."""
        g = self.g
        for np in self.boxes + self.arrows:
            np.hide()
        if not self.on or g.crashed or g.state != "fly":
            self.words.setText("")
            return
        alive = [e for e in self.enemies if not e.falling]
        self.words.setText("Wave %d of %d     Enemies left: %d     Shot down: %d" % (min(self.wave + 1, len(WAVES)), len(WAVES), len(alive), self.score) if self.started
                           else "Take off!  Enemy fighters are coming" if g.ground else "Get ready!  Wave %d is coming" % (self.wave + 1))
        if view not in ("Behind", "Cockpit", "Nose"):
            return
        self._point(alive, self.boxes, self.arrows, g.camLens.getAspectRatio())

    def _point(self, alive, boxes, arrows, wide):
        g = self.g
        for e, box, arrow in zip(alive, boxes, arrows):
            q, at = g.cam.getRelativePoint(g.render, Point3(e.pos)), Point2()
            if q.y > 1 and g.camLens.project(q, at) and abs(at.x) < .95 and abs(at.y) < .92:
                box.setPos(at.x * wide, 0, at.y)
                box.setScale(max(.8, min(2.6, 260 / q.y)))
                box.show()
            else:
                n = max(1e-3, math.hypot(q.x, q.z))
                x, y = q.x / n, q.z / n
                arrow.setPos(x * wide * .84, 0, y * .72)
                arrow.setR(math.degrees(math.atan2(x, y)))
                arrow.show()
