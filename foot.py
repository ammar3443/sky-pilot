"""The pilot gets up: walks through the cabin while the autopilot flies, or walks around outside when the plane stands still."""
import math

from panda3d.core import Point3, TextNode, Vec3

from people import Body

EYE = .34               # height of the eyes in the cabin (the seat camera is at 0)


class Foot:
    def __init__(self, game):
        self.g, self.mode = game, None      # None: in the pilot's seat, "cabin" or "outside"
        self.x = self.y = self.h = self.phase = self.much = 0.0
        self.pos = Vec3(0)
        self.body = Body(game.render, 0, "pilot")
        self.body.root.hide()
        self.tip = game.text(game.a2dBottomCenter, 0, .28, .050, TextNode.ACenter, (1, .86, .30, 1))
        self.keep = None

    def has_cabin(self):
        return hasattr(self.g.plane, "show_cabin")

    # ---------- getting up and sitting down ----------

    def switch(self):
        """The U key."""
        g = self.g
        if g.state != "fly" or g.crashed:
            return
        if g.space.on:
            g.space.step_out()
            return
        if self.mode == "outside":
            if g.afloat:
                if g.rescue.riding > 0:
                    pass
                elif g.rescue.ready():
                    g.rescue.ride()
                    g.say("Hold on!  They bring you back to the airport", 3)
                else:
                    g.say("Help is on the way.  Wave to them!", 2.5)
            elif self.near():
                self.sit()
                g.say("Welcome back, pilot!", 2)
            else:
                g.say("Walk back to your plane first", 2)
        elif self.mode:
            self.sit()
        elif self.has_cabin():
            self.get_up()
        elif g.ground and g.speed < 1:
            self.go_out()
        else:
            g.say("Land and stop first, then you can get out" if not g.ground else "Stop first, then you can get out", 2.5)

    def get_up(self):
        g = self.g
        self.keep = (g.cam_i, g.brake)
        self.mode = "cabin"
        if g.ground:
            g.brake, g.throttle = True, 0.0
        elif not g.autopilot:
            g.press("pilot")
        g.look_h = g.look_p = 0.0
        self.x, self.y, self.h = 1.5, g.cabin.front - .5, 180.0
        g.play("chime", .5)
        g.say("You are in the cabin.  The autopilot is flying" if not g.ground else "You are in the cabin", 3)

    def go_out(self):
        g = self.g
        if not self.mode:
            self.keep = (g.cam_i, g.brake)
        self.mode = "outside"
        g.brake, g.throttle = True, 0.0
        g.look_h = g.look_p = 0.0
        g.plane.show_inside(False)
        p = g.plane
        at = g.render.getRelativePoint(p.root, Point3(-(getattr(p, "R", 1.0) + 3.2), p.length * .30, 0))
        self.pos = Vec3(at.x, at.y, g.world.height(at.x, at.y))
        if g.afloat and g.rescue.rafts:
            self.pos = g.rescue.rafts[0].getPos()
        self.h = g.h + 90
        self.body.root.show()
        g.play("click", .8)
        g.say("You climbed into the life raft!" if g.afloat else "You got out of the plane!", 2.5)

    def sit(self, cockpit=False):
        """Back in the pilot's seat."""
        g = self.g
        if not self.mode:
            return
        self.mode = None
        self.body.root.hide()
        self.tip.setText("")
        cam, brake = self.keep
        g.brake = brake
        g.look_h = g.look_p = 0.0
        g.set_camera(1 if cockpit else cam)

    def drop(self):
        """After a crash or a new start."""
        self.mode = None
        self.body.root.hide()
        self.tip.setText("")

    def near(self):
        g = self.g
        return (self.pos - g.pos).xy.length() < g.plane.length * .5 + 7

    # ---------- every frame ----------

    def update(self, dt):
        g = self.g
        if not self.mode:
            return
        if g.crashed:
            self.drop()
            return
        self.h += (g.down("left") - g.down("right")) * 110 * dt
        self.h += g.look_h * dt * 3.5 if self.mode == "outside" else 0
        if self.mode == "outside":
            g.look_h *= max(0, 1 - dt * 3.5)
        go = g.down("up", "w") - g.down("down", "s") * .6
        side = g.down("d") - g.down("a")
        run = g.down("space")
        a = math.radians(self.h + (g.look_h if self.mode == "cabin" else 0))
        way = Vec3(-math.sin(a) * go + math.cos(a) * side, math.cos(a) * go + math.sin(a) * side, 0)
        moving = way.length() > .01
        if self.mode == "cabin":
            self.walk_inside(way * (2.6 if run else 1.5) * dt, moving, dt)
        else:
            self.walk_outside(way, moving, run, dt)

    def walk_inside(self, step, moving, dt):
        g, c = self.g, self.g.cabin
        x, y = self.x + step.x, self.y + step.y
        galley = y > c.rows_end + .1 or y < c.rows_begin - .1
        low, high = (-.10, 3.10) if galley else (1.36, 1.64)
        if not galley and not low <= self.x <= high:        # coming out of the galley you have to be in front of the aisle
            y = self.y
            low, high = -.10, 3.10
        self.x, self.y = max(low, min(high, x)), max(c.back + .35, min(c.front - .32, y))
        self.phase += dt * 7.5 if moving else 0
        if self.y > c.front - .36 and abs(self.x - 1.5) < .5 and math.cos(math.radians(self.h + g.look_h)) > .6 and moving:
            self.sit(True)
            g.say("You are in the cockpit", 2)
            return
        door = self.x < .12 and self.y > c.rows_end + .3
        if door and moving and math.sin(math.radians(self.h + g.look_h)) > .5:
            if g.ground and g.speed < 1:
                self.go_out()
                return
            if g.msg_left <= 0:
                g.say("We are %s!  You cannot get out now" % ("moving" if g.ground else "flying"), 2)
        self.tip.setText("Door: walk into it to get out" if door else "Cockpit door: walk through it to fly again" if self.y > c.front - 1.3 else "Arrow keys: walk and turn     Drag the mouse: look around     U: back to the pilot's seat")

    def walk_outside(self, way, moving, run, dt):
        g, w = self.g, self.g.world
        if g.afloat:                        # in the raft, or on the way home
            self.pos = g.rescue.seat() if g.rescue.riding > 0 else g.rescue.rafts[0].getPos()
            self.body.root.setPos(self.pos)
            self.body.root.setH(self.h)
            self.body.step(0, 0)
            if g.rescue.riding <= 0:
                self.body.arms[1].setP(160)
                self.body.arms[1].setR(20 * math.sin(g.t * 7))
            self.tip.setText("" if g.rescue.riding > 0 else "U: go with the rescue team" if g.rescue.ready() else "The rescue team is coming!     Drag the mouse: look around")
            return
        fast = 6.5 if run else 2.4
        self.much += ((1.6 if run else 1.0) * moving - self.much) * min(1, dt * 8)
        if moving:
            way.normalize()
            for step in (way, Vec3(way.x, 0, 0), Vec3(0, way.y, 0)):      # slide along walls
                q = self.pos + step * fast * dt
                front = q + step * .45
                ground = w.ground(q.x, q.y)
                if w.hit(front.x, front.y, ground + 1.0) or ground < .4 or ground - self.pos.z > 1.2:
                    continue
                self.pos = Vec3(q.x, q.y, ground)
                break
            self.phase += dt * (10.5 if run else 7.6)
        near = [z for x, y, wide, long, z in w.floors if abs(self.pos.x - x) < wide and abs(self.pos.y - y) < long]
        z = max([w.ground(self.pos.x, self.pos.y)] + near)
        self.pos.z = z
        self.body.root.setPos(self.pos)
        self.body.root.setH(self.h)
        self.body.step(self.phase, self.much)
        self.tip.setText(("U: get back in the plane     " if self.near() else "") + "Arrow keys: walk     SPACE: run     Drag the mouse: look around")

    # ---------- what you see ----------

    def camera(self, dt):
        """Places the camera. Returns True when it did."""
        g = self.g
        if self.mode != "outside":
            return False
        cam = g.camera
        if cam.getParent() != g.render:
            cam.reparentTo(g.render)
        a, tip = math.radians(self.h), g.look_p
        far, up = 12 if g.rescue.riding > 0 else 6.5 if g.afloat else 4.6, (4.0 if g.rescue.riding > 0 else 2.0) - tip * .05
        for _ in range(6):                  # not through a wall
            spot = self.pos + Vec3(math.sin(a) * far, -math.cos(a) * far, max(.5, up))
            if not g.world.hit(spot.x, spot.y, spot.z):
                break
            far *= .72
        spot.z = max(spot.z, g.world.height(spot.x, spot.y) + .4)
        cam.setPos(spot)
        cam.lookAt(g.render, Point3(self.pos + Vec3(0, 0, 1.45 + tip * .03)), Vec3(0, 0, 1))
        return True
