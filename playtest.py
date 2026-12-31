"""Plays the game by itself, without a window or sound.
   python playtest.py planes 0,1,2   python playtest.py rules (or easy, alarms)   python playtest.py collect 1"""
import math
import sys

from panda3d.core import Point2, loadPrcFileData

import main  # noqa: E402

loadPrcFileData("", "window-type offscreen\naudio-library-name null\nsync-video 0")
g = main.Game()
seen = set()
real_say, real_play = g.say, g.play


def play(name, volume=.7):
    seen.add(name)
    real_play(name, volume)


g.play = play


def run(seconds, until=None, **keys):
    g.fake = keys
    for _ in range(int(seconds * 60)):
        g.step(1 / 60)
        if until and until():
            return True
    return False


def choose(i):
    g.state = "title"
    g.choose_plane(i)
    g.on_space()
    g.set_camera(0)


def air(x, y, z, h, speed=60, throttle=.7):
    g.reset()
    g.pos.x, g.pos.y, g.pos.z, g.h, g.ground = x, y, z, h, False
    g.speed, g.throttle, g.power, g.bounce = speed, throttle, throttle, 0


def planes(which):
    for i in which:
        choose(i)
        name = g.plane.name
        run(1)
        assert g.ground and not g.crashed, name + ": not parked quietly"
        assert run(22, lambda: not g.ground or g.crashed, space=True) and not g.crashed, name + ": no take-off"
        used = g.pos.y - main.START[1]
        assert not run(6, lambda: g.crashed, space=True), name + ": crashed after take-off"
        assert g.above > 25, name + ": did not climb: %.0f" % g.above
        h = g.h
        run(2, right=True)
        assert g.h < h and g.r > 10, name + ": right must turn right"
        z = g.pos.z
        run(2, up=True)
        assert g.pos.z > z, name + ": up must climb"
        assert not g.crashed and not g.stalled, name
        # land: slow down and hold DOWN all the way, as a child would
        air(0, -1500, 110, 0, 50, 0)
        seen.clear()
        assert run(70, lambda: g.ground or g.crashed, down=True) and not g.crashed, name + ": hard landing (%s)" % g.h_msg.getText()
        assert g.gear_down, name + ": landed without wheels"
        where = g.pos.y
        assert run(25, lambda: g.speed < .5, s=True), name + ": did not stop"
        assert "say_c10" in seen, name + ": no height call"
        print("%-30s take-off run %4.0f m, touched down at %5.0f, stopped at %5.0f" % (name, used, where, g.pos.y))


def rules():
    w = g.world
    choose(1)
    # every kind of crash, and the pull up warning before it
    tall = max((s for v in w.solids.values() for s in v if "building" in s[6]), key=lambda s: s[3])
    print("aiming at", [round(k) if isinstance(k, (int, float)) else k for k in tall])
    for label, start, keys in (("mountain", (-1750, 300, 250, 0), {}), ("city", (tall[0], tall[1] - 260, tall[3] - 25, 0), {}),
                               ("sea", (0, -3600, 200, 180), {"down": True}), ("dive into field", (700, -200, 300, 0), {"down": True, "space": True}),
                               ("terminal", (194, -900, 22, 0), {})):
        air(*start)
        seen.clear()
        assert run(40, lambda: g.crashed, **keys), label + ": no crash"
        said = g.h_msg.getText()
        assert "say_pullup" in seen, label + ": no PULL UP warning"
        run(5)
        assert not g.crashed and g.ground and g.pos.y == main.START[1], label + ": did not start again"
        print("%-16s %s" % (label, said))
    trees = [s for v in w.solids.values() for s in v if s[6] == "a tree" and s[2] < 40]
    t = trees[len(trees) // 2]
    air(t[0], t[1] - 60, t[2] + 5, 0)
    assert run(3, lambda: g.crashed), "flew through a tree"
    print("tree             ", g.h_msg.getText())
    # taxiing into a building
    g.reset()
    g.pos.x, g.pos.y, g.h, g.speed, g.throttle, g.power = 120, 240, -90, 15, .3, .3
    assert run(8, lambda: g.crashed), "taxied through a hangar"
    print("taxiing          ", g.h_msg.getText())


def easy():
    w = g.world
    choose(1)
    # crashes off: bounce for ever, never stuck under the ground
    g.on_crashes()
    for start in ((-1750, 300, 250, 0), (1650, -300, 60, 0), (0, -3600, 200, 180)):
        air(*start)
        for _ in range(60 * 45):
            g.fake = {"down": True}
            g.step(1 / 60)
            assert not g.crashed
            assert g.pos.z >= w.height(g.pos.x, g.pos.y) - 2, "under the ground"
    g.on_crashes()
    print("crashes off: only bounces")


def alarms():
    choose(1)
    # stall and recovery
    air(0, -2500, 700, 0, 50, 0)
    seen.clear()
    assert run(30, lambda: g.stalled, up=True), "never stalls"
    assert "say_stall" in seen
    z = g.pos.z
    assert run(12, lambda: not g.stalled, space=True), "never recovers from a stall"
    print("stall: lost %.0f m, recovered" % (z - g.pos.z))
    run(4)
    assert not g.stalled and not g.warning, g.warning
    # ordinary flying must be free of alarms
    air(0, 0, 300, 90, 60, .6)
    seen.clear()
    run(12)
    assert not [s for s in seen if s.startswith("say_")], seen
    # the edge of the world
    for i in (1, 9):
        choose(i)
        air(4000, 0, 500, -90, g.plane.top, 1)
        far = 0
        for _ in range(60 * 60):
            g.fake = {}
            g.step(1 / 60)
            far = max(far, math.hypot(g.pos.x, g.pos.y))
        assert far < 5600 and not g.crashed, far
    print("edge of the world ok")
    # flaps shorten the take-off
    runs = []
    for flaps in (0, 3):
        choose(1)
        g.flaps = flaps
        run(25, lambda: not g.ground, space=True, up=True)
        runs.append(g.pos.y - main.START[1])
    assert runs[1] < runs[0], runs
    print("take-off run: no flaps %.0f m, full flaps %.0f m" % tuple(runs))
    # each cockpit: every control can be seen, and works when it is pointed at
    for i in (0, 1, 6, 12, 13):
        choose(i)
        air(0, 0, 500, 0)
        g.set_camera(1)
        run(1.5)
        for action, np, size in g.inside.controls:
            spot = Point2()
            p = np.getPos(g.room_cam)
            seen_it = p.y > 0 and g.room_lens.project(p, spot)
            if np.getParent().getName() == "overhead":
                continue
            assert seen_it and abs(spot.x) < .97 and abs(spot.y) < .97, "%s: %s is out of view %s" % (g.plane.name, action, spot)
        for action, get in (("engine", lambda: g.engine), ("lights", lambda: g.lights), ("brake", lambda: g.brake), ("sign", lambda: g.sign),
                            ("pilot", lambda: g.autopilot), ("flaps", lambda: g.flaps), ("gear", lambda: g.gear_down)):
            was = get()
            g.press(action)
            if action == "gear" and not g.plane.folds:
                continue
            assert get() != was, action
        print("cockpit controls ok:", g.plane.name)


def collect(i):
    choose(i)
    g.press("pilot")
    run(25, lambda: not g.ground, space=True)
    g.fake, crashes = {}, 0
    for n in range(60 * 60 * 14):
        g.step(1 / 60)
        if g.crashed:
            crashes += 1
            print("autopilot crashed:", g.h_msg.getText(), "at %.0f %.0f %.0f" % tuple(g.pos))
            run(5)
            g.press("pilot")
            run(25, lambda: not g.ground, space=True)
            g.fake = {}
        if not g.autopilot and not g.ground:
            g.press("pilot")
        if g.rounds:
            break
    assert g.rounds, "left over: %s" % g.got
    assert crashes == 0, "%d crashes" % crashes
    print(g.plane.name, "autopilot collected everything in %.1f minutes" % (n / 3600))


job = sys.argv[1]
if job == "planes":
    planes(int(k) for k in sys.argv[2].split(","))
elif job in ("rules", "easy", "alarms"):
    {"rules": rules, "easy": easy, "alarms": alarms}[job]()
else:
    collect(int(sys.argv[2]))
print("ALL GOOD:", *sys.argv[1:])
