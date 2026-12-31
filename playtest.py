"""Plays the game by itself, without a window or sound.
   python playtest.py planes 0,1,2   python playtest.py rules (or easy, alarms, pieces, airport, menus)   python playtest.py tour 1"""
import math
import sys

from panda3d.core import Point2, loadPrcFileData

import main  # noqa: E402

loadPrcFileData("", "window-type offscreen\naudio-library-name null\nsync-video 0")
g = main.Game()
g.others = False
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
        run(11)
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
    for i in (1, 15):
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
    for i in (0, 1, 10, 18, 19):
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


def tour(i):
    """The autopilot flies two whole tours of the island by itself."""
    choose(i)
    assert run(25, lambda: not g.ground, space=True)
    run(3)
    g.press("pilot")
    g.fake, been, last = {}, 0, g.tour
    for n in range(60 * 60 * 12):
        g.step(1 / 60)
        assert not g.crashed, "autopilot crashed: %s at %.0f %.0f %.0f" % ((g.h_msg.getText(),) + tuple(g.pos))
        if g.tour != last:
            been, last = been + 1, g.tour
        if been >= 2 * len(main.TOUR):
            break
    assert been >= 2 * len(main.TOUR), been
    print(g.plane.name, "flew the tour twice in %.1f minutes" % (n / 3600))


def pieces():
    """Every plane breaks into parts, on land and in the sea, and its wheels fold and unfold."""
    for i, kind in enumerate(main.HANGAR):
        choose(i)
        for start in ((700, -200, 60, 0), (0, -3600, 60, 180)):
            air(*start)
            assert run(20, lambda: g.crashed, down=True, space=True), kind.name
            n = len(g.wreck.pieces)
            assert n >= 5, "%s broke into only %d parts" % (kind.name, n)
            run(6)
            for p in g.wreck.pieces:
                q = p[0].getPos()
                assert q.z > g.world.ground(q.x, q.y) - 1 and (q - g.pos).length() < 600, kind.name
            run(5)
            assert not g.crashed and g.wreck is None and not g.plane.root.isHidden(), kind.name
        if g.plane.folds:
            air(0, 0, 400, 0)
            run(6)
            assert g.plane.gear_up == 1 and g.plane.gear.isHidden() and len(g.plane.doors) >= 3, "%s: wheels" % kind.name
            g.press("gear")
            run(6)
            assert g.plane.gear_up == 0 and not g.plane.gear.isHidden(), kind.name
        print("%-32s %2d parts, %2d wheel doors" % (kind.name, n, len(g.plane.doors)))


def airport():
    """Other planes wait while the runway is busy, never touch each other, and can be crashed into."""
    g.others = True
    choose(7)
    A, off = g.airport, 0
    fake_steps = 30 * 60 * 5

    def look():
        for a in range(3):
            o = A.others[a]
            for b in range(a):
                assert (o.pos - A.others[b].pos).length() > 27, "two planes touched"
            if g.ground and not g.crashed:
                d = (o.pos - g.pos).length()
                assert d > (38 if o.ground else 28), "%s came %.0f m from the player: at %.0f %.0f %.0f, route %.0f (hold %.0f, final %.0f, down %.0f), up %.0f" % (
                    o.plane.name, d, *o.pos, o.s, o.hold, o.final, o.down, o.up)
    for k in range(fake_steps):         # the player just stands on the runway
        g.t += 1 / 30
        A.update(g.t, 1 / 30)
        look()
    assert all(o.s <= o.hold for o in A.others[:2]), "took off over the player"
    print("runway busy: the others wait")
    g.pos.x, g.pos.z, g.ground, g.above = 3000, 900, False, 880
    seen = [set(), set(), set()]
    for k in range(30 * 60 * 14):
        A.update(k / 30, 1 / 30)
        for o, what in zip(A.others, seen):
            what.add("air" if not o.ground else "gate" if o.s < 1 else "taxi")
        if k == 30 * 60 * 5:            # the player comes back and blocks the runway while they are flying
            g.reset()
        if k == 30 * 60 * 7:            # and leaves again
            g.pos.x, g.pos.z, g.ground, g.above = 3000, 900, False, 880
        look()
    assert all(w == {"air", "gate", "taxi"} for w in seen), seen
    print("three planes taxied, flew and came back")
    o = A.others[0]
    g.reset()
    a = math.radians(o.h)
    g.pos = o.pos + main.Vec3(-math.sin(a), math.cos(a), 0) * 60
    g.h, g.ground, g.speed = o.h + 180, False, 60
    g.airport.update = lambda t, dt: None
    assert run(3, lambda: g.crashed), "flew through another plane"
    print(g.h_msg.getText())
    del g.airport.update


def menus():
    choose(1)
    for i in range(len(main.CAMERAS)):
        g.set_camera(i)
        run(.3)
        assert g.cam_i == i
    choose(10)
    g.set_camera(9)
    assert g.cam_i != 9
    choose(1)
    g.set_camera(9)
    run(.2)
    g.on_escape()
    assert g.state == "pause"
    names = [q[0] for q in g.menu()]
    for name in ("Time of day", "Weather", "Crashes", "Other planes", "Graphics", "Sound"):
        g.row, was = names.index(name), g.menu()[names.index(name)][1]
        g.pick(1)
        now = g.menu()[g.row][1]
        assert now != was, name
        for _ in range(4):
            g.step(1 / 60)
        while g.menu()[g.row][1] != was:
            g.pick(1)
    for t in range(4):
        g.set_time(t)
        for _ in range(400):
            g.step(1 / 60)
        assert abs(float(g.now["night"]) - main.TIMES[t][1]["night"]) < .01
    g.on_escape()
    assert g.state == "fly"
    g.press("spoilers")
    air(0, 0, 500, 0)
    g.brakes_up = True
    v = g.speed
    run(3)
    assert g.speed < v - 8 and not g.stalled and g.spoil == 1, (v, g.speed)
    print("cameras, settings, times of day and air brakes ok")


job = sys.argv[1]
if job == "planes":
    planes(int(k) for k in sys.argv[2].split(","))
elif job != "tour":
    {"rules": rules, "easy": easy, "alarms": alarms, "pieces": pieces, "airport": airport, "menus": menus}[job]()
else:
    tour(int(sys.argv[2]))
print("ALL GOOD:", *sys.argv[1:])
