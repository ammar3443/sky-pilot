"""Plays the game by itself, without a window or sound.
   python playtest.py planes 0,1,2 (or 2/8: the second of eight parts; also pieces and weapons)
   python playtest.py rules (or easy, alarms, airport, gate, walk, crowd, screen, planecrash, menus, damage, collapse, weather, rescue, hangar, cargo, ports, chutes)   python playtest.py tour 737
   python playtest.py raid rules (or raid F-15: a robot pilot fights all the waves)
   python playtest.py war rules (or defend, fight, civil)"""
import math
import sys

from panda3d.core import Point2, RenderState, TransformState, loadPrcFileData

import main  # noqa: E402

loadPrcFileData("", "window-type offscreen\naudio-library-name null\nsync-video 0")
g = main.Game()
g.others = False
seen = set()
real_step, count = g.step, [0]


def step(dt):
    real_step(dt)
    count[0] += 1
    if count[0] % 20 == 0:          # the real game tidies up after every frame
        TransformState.garbageCollect()
        RenderState.garbageCollect()


g.step = step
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


def who(words):
    return next(i for i, c in enumerate(main.HANGAR) if words in c.name)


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
    choose(who("Boeing 737"))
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
        run(26, lambda: not g.crashed)
        assert not g.crashed and g.ground and g.pos.y == main.START[1], label + ": did not start again"
        print("%-16s %s" % (label, said))
    trees = [s for v in w.solids.values() for s in v if s[6] == "a tree" and s[2] < 40]
    trees = [s for s in trees if s[3] - s[2] > 11 and max(abs(w.ground(s[0], s[1] - d) - s[2] - 2) for d in (20, 40, 60)) < 1.5]     # big, on flat land
    t = trees[len(trees) // 2]
    air(t[0], t[1] - 60, t[2] + 8, 0)
    run(3)
    assert g.crashed or any(g.plane.hurt.values()), "flew through a tree"
    print("tree             ", g.h_msg.getText())
    # taxiing into a building gives a bump and damage, and then the plane can back up
    g.reset()
    g.pos.x, g.pos.y, g.h, g.speed, g.throttle, g.power = 120, 240, -90, 13, .1, .1
    assert run(8, lambda: any(g.plane.hurt.values())) and not g.crashed, "taxied through a hangar"
    print("taxiing          ", g.h_msg.getText())
    run(.5)
    run(1)
    x = g.pos.x
    run(3, s=True)
    assert g.pos.x < x - 3 and not g.crashed, "cannot back up: %.1f" % (x - g.pos.x)
    print("backed up %.0f m" % (x - g.pos.x))


def planecrash():
    """Flying into other planes: each breaks where it was hit, on the ground and in the air."""
    from raid import Enemy
    def meet(kind, t, side, up, h, speed, ahead):
        """Puts the player in front of a target so that a chosen part touches it."""
        choose(who(kind))
        t = t() if callable(t) else t
        ahead = t.shape.length * ahead
        a = math.radians(h)
        n = g.plane
        at = t.shape.root.getMat(g.render).xformPoint(main.Point3(side, ahead, up))
        g.pos = main.Vec3(at) - main.Vec3(-math.sin(a), math.cos(a), 0) * (n.length * .5 + 9)
        g.h, g.p, g.r, g.ground, g.speed, g.throttle, g.power = h, 0, 0, False, speed, .8, .8
        g.above = 300
        return t
    def dummy(k=0):
        for e in g.raid.enemies:
            e.np.removeNode()
        g.raid.clear()
        e = Enemy(g.raid, g.raid.models[k], main.Vec3(0, 900, 420), 0)
        e.steer = lambda *a: None
        e.update = lambda dt: None
        e.v = main.Vec3(0)
        g.raid.enemies.append(e)
        g.arms.targets.append(e)
        return e
    g.others = False
    # my right wing against its nose: I come from the front, a little to the side
    for kind in ("Boeing 737", "F-15"):
        choose(who(kind))
        wing = g.plane.span * .8
        e2 = meet(kind, dummy, wing, 0, 180, 60, .5)
        assert run(3, lambda: g.smashed or g.crashed), kind + ": flew through a fighter"
        b = g.smashed[0]
        print(kind, "hit its", b.zone, "| my damage", {k: v for k, v in g.plane.hurt.items() if v}, "| crashed", bool(g.crashed), "|", len(b.pieces), "pieces")
        assert b.zone == "nose" and len(b.pieces) >= 2 and not g.crashed and g.plane.hurt["right"] == 2 and e2.done
        run(14)
        assert not g.crashed and b.landed, "the rest of the other plane never comes down, or I crashed"
    # parked airliner on the ground: its wing, with my nose
    p = max((t for t in g.arms.targets if type(t).__name__ == "Parked"), key=lambda t: t.shape.length)
    for part, side, ahead in (("left", -p.shape.span * .6, 0), ("tail", 0, -.4)):
        meet("Cessna", p, side, 1, p.np.getH() + 90, 45, ahead)
        g.pos.z = p.pos.z + .6
        assert run(4, lambda: g.crashed or g.smashed) and g.smashed, "no hit with a parked plane"
        print("parked plane hit at the", g.smashed[0].zone, "crashed", bool(g.crashed))
        assert p.np.isHidden() and g.smashed[0].zone == part
        run(6)
        assert g.smashed and g.smashed[0].body.getZ() > 10, "it fell through the ground"
        g.world.mend()
        run(.2)
        assert not p.np.isHidden() and p.gone <= 0 and not any(p.shape.hurt.values()), "the parked plane does not come back"
    # a flying airliner
    g.others = True
    choose(who("F-15"))
    o = g.airport.others[-1]
    run(.2)
    k = 0
    while (o.ground or o.pos.z < 120) and k < 60 * 400:
        g.airport.update(k / 30, 1 / 30)
        k += 1
    t = next(t for t in g.arms.targets if getattr(t, "o", None) is o)
    choose(who("F-15"))
    a = math.radians(o.h)
    side = main.Vec3(math.cos(a), math.sin(a), 0)
    g.pos, g.h, g.ground, g.speed, g.throttle, g.power, g.above = o.pos + side * 38, o.h + 90, False, 90, .8, .8, 200
    g.airport.update, keep = lambda t, dt: None, g.airport.update
    t.v, t.pos = main.Vec3(0), main.Vec3(o.pos)
    assert run(4, lambda: g.smashed or g.crashed) and g.smashed, "flew through an airliner"
    g.airport.update = keep
    run(5)
    assert o.lost > 0 and g.smashed, "the airliner did not break"
    print("airliner hit at the", g.smashed[0].zone, g.h_msg.getText())
    g.crashes = False
    meet("F-15", dummy, 0, 0, 180, 60, .5)
    run(3)
    assert not g.smashed and not g.crashed, "easy mode must only bounce"
    g.crashes = True
    g.raid.clear()


def damage():
    """Parts crack, then break off; the plane still flies, and is whole again after a restart."""
    for i in map(who, ("Boeing 737", "F-15", "An-225", "Wright", "B-17", "B-2", "F-14", "Space Shuttle")):
        for zone in ("nose", "left", "right", "tail"):
            choose(i)
            air(0, 0, 500, 0)
            whole = g.plane.hit_points()[2 if zone == "right" else 3][0]
            g.break_part(zone, 1, g.pos)
            assert g.plane.hurt[zone] == 1 and not g.loose
            run(1)
            g.break_part(zone, 2, g.pos)
            assert g.plane.hurt[zone] == 2 and len(g.loose) == 1
            if zone in ("left", "right"):
                assert abs(g.plane.hit_points()[2 if zone == "right" else 3][0]) < abs(whole) * .6 and g.loose[0].pieces, g.plane.name
            run(4)
            assert not g.crashed and not g.stalled and g.pos.z > 200, (g.plane.name, zone)
        g.reset()
        assert not any(g.plane.hurt.values()) and not g.loose
        print("breaks bit by bit:", g.plane.name)
    # the wheels turn on the ground
    for i in map(who, ("Boeing 737", "Cessna", "F-15", "DC-3")):
        choose(i)
        np, r = g.plane.rollers[0]
        was, turned = np.getP(), 0
        for _ in range(120):
            g.fake = {"space": True}
            g.step(1 / 60)
            now = np.getP()
            turned += abs((now - was + 180) % 360 - 180)
            was = now
        assert turned > 90, "%s: wheels turned only %.0f degrees" % (g.plane.name, turned)
        print("wheels turn:", g.plane.name, "%.0f times" % (turned / 360))


def collapse():
    """Buildings of every kind break, fall, stop getting in the way, and can be repaired."""
    w = g.world
    before = sorted(s[:7] for v in w.solids.values() for s in v)
    kinds = {}
    for v in w.solids.values():
        for s in v:
            if s[7]:
                kinds.setdefault(s[6], s[7])
    choose(who("Boeing 737"))
    for name, b in kinds.items():
        air(0, 3000, 900, 0)
        w.smash(g, b, main.Vec3(b.x, b.y, (b.z + b.top) / 2), main.Vec3(0, 60, 0), .02)
        small = b.ruin.hurt
        run(1)
        w.smash(g, b, main.Vec3(b.x, b.y, (b.z + b.top) / 2), main.Vec3(0, 60, 0), 3)
        assert b.ruin.hurt > small
        if name == "a hangar":          # loses only a part first
            run(5)
            assert .3 < b.ruin.stand.mean() < 1, b.ruin.stand.mean()
            w.smash(g, b, main.Vec3(b.x, b.y, (b.z + b.top) / 2), main.Vec3(0, 60, 0), 3)
        g.pos.z = 900
        run(9)
        left = float(b.ruin.stand.mean())
        assert left < (.97 if b.l > 60 else .1), (name, left)
        for f in b.ruin.falling:
            assert f[2].z > w.ground(f[2].x, f[2].y) - 3, name
        print("%-18s %.0f%% still standing" % (name, left * 100))
    w.mend()
    assert before == sorted(s[:7] for v in w.solids.values() for s in v), "repair left something behind"
    assert not w.ruins and all(b.ruin is None for b in kinds.values())
    print("all repaired")


def weapons(which):
    """Every armed plane fires everything it has; bombs and missiles hit what they are aimed at."""
    A, n = g.arms, 0
    for i in which:
        choose(i)
        p = g.plane
        air(0, -3000, 400, 180)
        run(1.2, a=True, d=True, v=True)
        assert bool(A.shots) == bool(p.guns), p.name + ": guns"
        assert bool(A.flying) == bool(p.missile_at or p.bomb_at), p.name + ": missiles or bombs"
        n += bool(p.guns or p.missile_at or p.bomb_at)
        run(3)
        assert not g.crashed and not any(p.hurt.values()), p.name + " hit itself"
        q = A.targets[0]
        q.gone = 0
        if p.missile_at:
            g.reset()
            d = q.v.normalized()
            g.pos, g.h, g.ground, g.speed = q.pos - d * 500, math.degrees(math.atan2(-d.x, d.y)), False, 70
            run(.1)
            assert A.lock is q, p.name + ": no lock"
            run(.2, d=True)
            assert run(9, lambda: q.gone > 0), p.name + ": the missile missed"
    print(n, "armed planes ok, score", A.score)
    if 0 in which:
        choose(who("B-52"))
        air(1450, -1500, 200, 0, 75, .6)
        run(9, v=True)
        assert g.world.ruins, "bombs did nothing"
        print("bombs broke", len(g.world.ruins), "houses")
        g.reset()
        assert not A.flying and not A.shots
        g.world.mend()


def fight(seconds, until, shoot=True):
    """A simple robot pilot: turns to the nearest enemy and shoots when it is in front."""
    R, t = g.raid, 0
    while t < seconds and not until():
        alive = [e for e in R.enemies if not e.falling]
        keys = {"space": g.speed < 75}
        if alive and not g.crashed:
            e = min(alive, key=lambda e: (e.pos - g.pos).length())
            d = e.pos - g.pos
            side = (math.degrees(math.atan2(-d.x, d.y)) - g.h + 180) % 360 - 180
            up = math.degrees(math.atan2(d.z, max(1, d.xy.length())))
            keys.update(left=side > 4, right=side < -4, up=g.p < up - 2 or g.above < 70, down=g.p > up + 2 and g.above > 110)
            keys.update(d=shoot and g.arms.lock is e, a=shoot and abs(side) < 5)
        run(.1, **keys)
        t += .1
    return t


def raid(part):
    from panda3d.core import Vec3
    R = g.raid
    if part == "rules":
        choose(who("Boeing 737"))
        air(0, 0, 400, 0)
        g.on_raid()
        assert not R.on, "a raid without weapons"
        choose(who("F-15"))
        g.on_raid()
        run(5)
        assert R.on and not R.enemies and "say_raid" in seen, "they came while the player was parked"
        air(0, -500, 400, 0)
        assert run(6, lambda: R.enemies) and len(R.enemies) == 2
        # stopping takes everything away again
        run(4)
        g.on_raid()
        run(.2)
        assert not R.on and not R.enemies and not R.bullets and not [q for q in g.arms.targets if getattr(q, "enemy", False)]
        # they are dangerous, but slowly: a player who only flies straight has time
        g.on_raid()
        air(0, -500, 400, 0)
        assert R.on, "a restart must keep the raid"
        t, first = 0, 0
        while t < 170 and not g.crashed:
            run(1, left=True, up=g.p < 0)
            g.pos.z = max(g.pos.z, 300)
            t += 1
            first = first or (t if any(g.plane.hurt.values()) else 0)
        print("turning without shooting: first damage after", first, "s, lost after", t if g.crashed else "more than %d" % t, "s")
        assert first >= 8 and (not g.crashed or t > 25), "too hard"
        g.reset()
        assert R.on and not R.enemies and not R.bullets and not any(g.plane.hurt.values())
        # enough hits bring the plane down; the same wave comes back
        air(0, -500, 400, 0)
        run(4)
        for _ in range(100):
            if not g.crashed:
                R.hurt(Vec3(g.pos))
                run(.05)
        assert g.crashed, "cannot lose"
        run(3)
        g.reset()
        assert R.on and not g.crashed
        # with crashes off the plane only gets cracks
        g.crashes = False
        air(0, -500, 400, 0)
        run(4)
        for _ in range(150):
            R.hurt(Vec3(g.pos))
            run(.03)
        assert not g.crashed and max(g.plane.hurt.values()) == 1, "easy mode is not easy"
        g.crashes = True
        g.on_raid()
        # enemies never fly into the ground or a building by themselves
        choose(who("F-15"))
        g.on_raid()
        air(700, -200, 260, 0)
        low = 1e9
        for _ in range(500):
            run(.1, left=True)
            g.pos.x, g.pos.y, g.pos.z, g.p = 700, -200, 260, 0
            g.plane.mend()
            R.steps = 0
            for e in R.enemies:
                if not e.falling:
                    low = min(low, e.pos.z - g.top_of(e.pos.x, e.pos.y))
        print("lowest enemy over the city: %.0f m" % low)
        assert low > 8.5, "an enemy touched a building"
        return
    # the robot pilot fights all five waves
    choose(who(part))
    g.on_raid()
    air(0, -2500, 500, 0, 75)
    lost, t = 0, 0
    while R.on and t < 700:
        t += fight(700 - t, lambda: g.crashed or not R.on)
        if g.crashed:
            lost += 1
            air(0, -2500, 500, 0, 75)
    print(part, "won" if not R.on else "not finished", "in", round(t), "s, shot down", R.score, "lost planes", lost, "wave", R.wave)
    assert not R.on and "win" in seen and R.score >= 17
    for _ in range(60):
        g.pos.z, g.p = max(g.pos.z, 400), 0
        run(1)
    assert not R.enemies and not R.chutes and not R.bullets, (R.enemies, R.chutes)


def flatten(base, leave=0):
    from panda3d.core import Vec3
    for b in base.left()[leave:]:
        while not base.dead(b):
            g.world.smash(g, b, Vec3(b.x, b.y, b.z + 3), Vec3(20, 0, 0), 1.5)


def war(part):
    from panda3d.core import Vec3
    W = g.war
    if part == "rules":
        choose(who("Boeing 737"))
        g.on_war()
        assert not W.on, "a war without weapons"
        for name in ("F-15", "B-52", "Corsair"):            # everybody can take off from our base
            choose(who(name))
            if W.on:
                g.on_war()
            g.on_war()
            assert W.on and abs(g.pos.x + 1300) < 2
            assert run(30, lambda: g.above > 45 or g.crashed, space=True, up=g.speed > 40) and not g.crashed, name + " cannot take off from the base"
        choose(who("F-15"))
        assert W.on, "another warplane keeps the war going"
        # the team comes, and stays close
        air(-1300, -1200, 300, 90, 75)
        run(3)
        assert len(W.friends) == 3 and not g.crashed
        run(25, left=True)
        far = [(f.pos - g.pos).length() for f in W.friends]
        print("team mates are", [round(q) for q in far], "m away")
        assert min(far) < 400 and not g.crashed
        g.brake = False
        # landing at home repairs the plane
        g.plane.set_harm("nose", 1)
        g.reset()
        g.plane.set_harm("left", 1)
        run(1)
        assert not any(g.plane.hurt.values()) and "say_repair" in seen, "no repair"
        # losing
        flatten(W.home, 3)
        run(1)
        assert not W.on and not W.friends and not W.enemies, "should have lost"
        g.world.mend()
        assert len(W.home.left()) == len(W.home.parts)
        # winning
        g.on_war()
        air(-1300, -1200, 300, 90, 75)
        for k, b in enumerate(W.theirs):
            flatten(b)
            run(1)
            assert W.on == (k < 2), k
        assert "say_win" in seen and "say_enemybase" in seen
        g.world.mend()
        assert not g.world.ruins and all(len(b.left()) == len(b.parts) for b in W.theirs)
        print("team, repair, losing and winning ok")
    elif part == "defend":
        # nobody helps: the bombers reach our base and damage it, but it takes a while
        choose(who("F-15"))
        g.on_war()
        W.team = lambda dt: None
        W.next = 1
        hit = 0
        for t in range(230):
            g.pos, g.ground, g.speed, g.p, g.r = Vec3(3000, 3000, 900), False, 70, 0, 0
            run(1)
            if not hit and len(W.home.left()) < len(W.home.parts):
                hit = t
            if not W.on:
                break
        print("first building lost after", hit, "s;", len(W.home.left()), "of", len(W.home.parts), "left after", t, "s")
        assert hit > 20, "the bombers never hit anything, or much too soon"
        assert t > 100, "lost too soon"
    elif part == "fight":
        choose(who("F-15"))
        g.on_war()
        for b in W.theirs[1:]:
            flatten(b)
        b, t, lost, runs = W.theirs[0], 0, 0, 0
        air(b.x - 1900, b.y - 1000, 320, -60, 75)
        away = 0
        while W.on and t < 330:
            if g.crashed:
                lost += 1
                air(b.x - 1900, b.y - 1000, 320, -60, 75)
            left = b.left()
            if not left:
                run(.2)
                continue
            q = min(left, key=lambda q: math.hypot(q.x - g.pos.x, q.y - g.pos.y))
            d = Vec3(q.x, q.y, b.z + 60) - g.pos
            flat = d.xy.length()
            away -= .1
            if flat < 330 and away <= 0:
                away, runs = 9, runs + 1
            side = (math.degrees(math.atan2(-d.x, d.y)) - g.h + 180) % 360 - 180
            keys = {"space": g.speed < 80}
            if away > 0:
                keys.update(up=g.p < 12 and g.above < 300, v=away > 7)
            else:
                up = math.degrees(math.atan2(d.z, max(1, flat)))
                keys.update(left=side > 4, right=side < -4, up=g.p < up - 2 or g.above < 60, down=g.p > up + 2 and g.above > 90, d=abs(side) < 9 and flat < 1300)
            run(.1, **keys)
            t += .1
        print("one base:", "destroyed" if not W.on else "%d left" % len(b.left()), "in", round(t), "s, runs", runs, "lost planes", lost, "shot down", W.score)
        assert not W.on and "say_win" in seen
    else:       # civilian planes
        g.others = True
        choose(who("F-15"))
        run(1)
        o = g.airport.others[-1]
        c = next(q for q in g.arms.targets if getattr(q, "o", None) is o)
        o.passed, o.wait, o.s, o.v = {"push", "hold"}, 0, o.off + 1500, 60
        run(1)
        assert not o.ground
        air(0, -3000, 500, 180)
        c.blow()
        assert o.lost > 0 and c.np and len(g.raid.chutes) == 7
        ok = run(30, lambda: not c.np)
        assert ok, "it never came down"
        o.ground = True
        assert run(60, lambda: o.lost <= 0) and c.gone <= 0 or run(5, lambda: c.gone <= 0), "no new airliner"
        # a missile finds one that flies
        n = 0
        while o.ground and n < 200:
            run(1)
            g.pos, g.p, g.r = Vec3(0, -3000, 700), 0, 0
            n += 1
        g.reset()
        g.pos, g.h, g.ground, g.speed = o.pos + Vec3(0, -500, 0), 0, False, 70
        run(.2)
        p = next(q for q in g.arms.targets if getattr(q, "still", False))
        p.blow()
        assert p.gone > 0
        g.world.mend()
        run(.2)
        assert p.gone <= 0
        run(.2, d=True)
        print("airliner in the air after", n, "s, locked:", g.arms.lock is c)
        assert "say_civil" in seen
        # bombs next to a parked plane
        g.reset()
        g.arms.boom(Vec3(p.pos.x + 12, p.pos.y, 14), "the ground", None, 9, 1.3, Vec3(0))
        assert p.gone > 0, "a bomb next to a parked plane did nothing"


def weather():
    choose(who("Boeing 737"))
    for k, name in enumerate(main.WEATHER):
        g.weather = k
        air(0, 0, 500, 0)
        run(4)                      # thunder from the storm before this may still roll
        seen.clear()
        run(18)
        assert not g.crashed and not g.stalled, name
        assert abs(g.rain - name[2]) < .05 and ("thunder" in seen) == bool(name[4]), (name, g.rain, seen)
        # and landing in it
        air(0, -1500, 110, 0, 50, 0)
        assert run(70, lambda: g.ground or g.crashed, down=True) and not g.crashed, name
        print("weather ok:", name[0])


def easy():
    w = g.world
    choose(who("Boeing 737"))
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
    choose(who("Boeing 737"))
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
    assert not [s for s in seen if s.startswith("say_") and s[4:] not in main.RADIO], seen
    # the edge of the world
    for i in (who("Boeing 737"), who("SR-71")):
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
        choose(who("Boeing 737"))
        g.flaps = flaps
        run(25, lambda: not g.ground, space=True, up=True)
        runs.append(g.pos.y - main.START[1])
    assert runs[1] < runs[0], runs
    print("take-off run: no flaps %.0f m, full flaps %.0f m" % tuple(runs))
    # each cockpit: every control can be seen, and works when it is pointed at
    for i in map(who, ("Cessna", "Boeing 737", "F-22", "Spitfire", "Stunt", "B-17", "Piper", "Eurofighter", "Space Shuttle")):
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


def pieces(which):
    """Every plane breaks into parts, on land and in the sea, and its wheels fold and unfold."""
    for i in which:
        kind = main.HANGAR[i]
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
            if start[1] == -200:        # coming back by itself is the same everywhere: once for each plane is enough
                continue
            run(26, lambda: not g.crashed)
            run(.1)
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
    choose(who("A380"))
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
    assert run(3, lambda: g.crashed or g.smashed), "flew through another plane"
    print(g.h_msg.getText())
    del g.airport.update


def screen():
    """Every plane can be reached with the mouse, the picture and the plane belong together, and the button flies it."""
    g.state = "title"
    g.to_hangar()
    s, wide, got = g.shelf, g.camLens.getAspectRatio(), set()
    assert s.open, "the plane screen does not open"
    click = lambda box, side=0: s.click((sum(box[:2]) / 2 + side - wide) / wide, sum(box[2:]) / 2)     # noqa: E731
    for k in range(len(s.tabs)):
        click(s.tabs[k][2])
        assert s.kind == k, "tab %d" % k
        lot = s.kinds[k][1]
        while True:
            for c, cell in enumerate(s.cells):
                i = s.top * 4 + c
                if i < len(lot) and lot[i] not in got:
                    top = s.top
                    click(cell[3])
                    assert s.now() == lot[i] and s.top == top, "clicked %s, got %s" % (main.HANGAR[lot[i]].name, main.HANGAR[s.now()].name)
                    got.add(lot[i])
            top = s.top
            s.scroll(4)
            if s.top == top:
                break
    assert len(got) == len(main.HANGAR), "only %d planes" % len(got)
    s.tab(4)
    for key in (lambda: g.pick(1), lambda: g.pick_colour(-1), lambda: g.pick(-1), lambda: g.pick_colour(1)):
        old = s.now()
        key()
        assert s.now() != old, "arrow key does nothing"
    want = s.now()
    click((-.46, .46, -.86, -.71), wide + .98)
    assert g.state == "fly" and g.plane_i == want and not s.open, "the button does not fly the chosen plane"
    g.state = "title"
    g.greet = True
    g.on_space()
    assert s.open and g.state == "title", "SPACE at the title does not open the plane screen"
    print("plane screen ok:", len(got), "planes")


def gate(kinds):
    """A robot drives from the runway to gate 1 with the keys, in small and big planes."""
    P = g.airport.parking
    for words in kinds:
        choose(who(words))
        t, near = 0, False
        for _ in range(180 * 10):
            near = near or math.hypot(g.pos.x - 62, g.pos.y - P.y) < 26
            goal = (300, P.y) if near else (62, P.y)
            want = math.degrees(math.atan2(-(goal[0] - g.pos.x), goal[1] - g.pos.y))
            off = (want - g.h + 180) % 360 - 180
            run(.1, space=g.speed < 6, s=g.speed > 9, left=off > 4, right=off < -4)
            t += .1
            assert not g.crashed, "%s crashed on the way to the gate at %s" % (words, g.pos)
            if P.parked:
                break
        assert P.parked, "%s not parked: at %s, heading %.0f" % (words, g.pos, g.h)
        run(12)
        a = g.airport
        if g.plane.airline:
            assert a.gates[0].shift < .05 and not a.riders[0].root.isHidden(), words + ": the walkway does not come"
        print("%s parked after %.0f s, %.1f m from the line" % (words, t, abs(g.pos.y - P.y)))
        run(1)
        assert run(45, lambda: g.pos.x < 90, s=True), words + " cannot back out of the gate"
        assert not P.parked and not g.crashed


def walk():
    """Walking in the cabin during a flight, and outside."""
    choose(who("Boeing 737"))
    air(0, 500, 300, 0)
    F, c = g.foot, g.cabin
    F.switch()
    assert F.mode == "cabin" and g.autopilot
    low = 1e9
    for part in ({"up": True}, {"left": True}, {"up": True, "space": True}):
        for _ in range(130 if "up" in part else 16):
            run(.1, lambda: not F.mode, **part)
            low = min(low, g.above)
            assert c.back < F.y < c.front and -.2 < F.x < 3.2 or not F.mode, "walked through a wall"
            if part == {"up": True} and F.y < c.back + .5:
                break
        if part == {"up": True}:
            print("walked to y %.1f of %.1f" % (F.y, c.back))
            assert F.y < c.rows_begin, "cannot reach the back"
            F.x, F.h = 1.5, 180
        if part == {"left": True}:
            F.h = 0
    assert not F.mode and main.CAMERAS[g.cam_i][0] == "Cockpit", "the cockpit door does not work"
    assert not g.crashed and low > 40, "the autopilot flew too low: %.0f" % low
    choose(who("F-15"))
    air(0, 500, 300, 0)
    F.switch()
    assert not F.mode, "got out of a flying fighter"
    choose(who("F-15"))
    run(.2)
    F.switch()
    assert F.mode == "outside"
    g.arms.clear()
    old, at = g.pos + main.Vec3(0), F.pos + main.Vec3(0)
    run(4, up=True, space=True, a=True)
    assert (F.pos - at).length() > 8 and (g.pos - old).length() < .1, "the plane moved, or the pilot did not"
    F.pos, F.h = main.Vec3(150, -100, 14), -90      # into the wall of the terminal
    run(8, up=True, space=True)
    assert not g.world.hit(F.pos.x, F.pos.y, F.pos.z + 1), "walked through a wall outside"
    F.switch()
    assert F.mode == "outside", "got in from far away"
    F.pos = g.pos + main.Vec3(4, 0, 0)
    F.switch()
    assert not F.mode
    assert run(30, lambda: not g.ground, space=True, up=True) and not g.crashed, "cannot take off after the walk"
    choose(who("Boeing 737"))           # the door of an airliner
    F.switch()
    F.x, F.y, F.h = .3, c.front - 1.2 if g.cabin is c else g.cabin.front - 1.2, 90
    run(2, lambda: F.mode == "outside", up=True)
    assert F.mode == "outside", "the door does not work"
    choose(who("Cessna"))
    assert not F.mode and F.body.root.isHidden()


def crowd():
    """People in the city: outside the buildings, only near the camera, and not too many."""
    C, (cx, cy, _) = g.crowd, main.CITY if hasattr(main, "CITY") else __import__("layout").CITY
    choose(who("F-15"))
    g.foot.go_out()
    for dx, dy in ((0, 0), (170, 60), (-160, -170)):
        g.foot.pos = main.Vec3(cx + dx - 47, cy + dy, 14)
        run(3)
        on = [w for w in C.lot if w.on]
        bad = 0
        for _ in range(20):
            run(.5)
            bad += sum(1 for w in on if w.on and g.world.hit(w.root.getX(), w.root.getY(), w.root.getZ() + 1))
        eye = g.camera.getPos(g.render)
        far = max((w.root.getPos() - eye).length() for w in C.lot if w.on)
        print("%d people, farthest %.0f m, inside walls %d" % (len(on), far, bad))
        assert len(on) > 20 and far < 330 and not bad
    choose(who("F-15"))
    air(cx, cy, 500, 0)
    run(1)
    assert not any(w.on for w in C.lot), "people are drawn although nobody can see them"


def menus():
    choose(who("Boeing 737"))
    for i in range(len(main.CAMERAS)):
        g.set_camera(i)
        run(.3)
        assert g.cam_i == i
    choose(who("F-22"))
    g.set_camera(9)
    assert g.cam_i != 9
    choose(who("Boeing 737"))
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


def rescue():
    """A soft landing on water: the plane floats and a boat brings the pilot home. After a crash the fire trucks come."""
    for kind in ("Boeing 737", "Cessna", "F-15"):
        choose(who(kind))
        air(0, -3400, 60, 90)
        g.speed, g.throttle = 50, .05
        assert run(40, lambda: g.afloat or g.crashed) and not g.crashed, kind + ": no water landing"
        assert run(20, lambda: g.speed < 1) and not g.gear_down
        g.foot.switch()
        if g.foot.mode == "cabin":
            g.foot.go_out()
        assert g.foot.mode == "outside"
        run(.5, up=True)
        assert run(30, g.rescue.ready), kind + ": nobody came"
        assert g.rescue.units[0].kind == "boat" and g.world.ground(g.pos.x, g.pos.y) < 0
        g.foot.switch()
        assert run(15, lambda: not g.afloat) and g.pos.y == main.START[1] and not g.foot.mode and not g.rescue.units, kind
        print(kind, "|", g.h_msg.getText())
    # the same without getting out, and in the river, where a boat may not fit
    air(1420, 1400, 32, 88, 45, .05)
    k = 0
    while k < 60 * 40 and not (g.afloat or g.crashed):
        g.step(1 / 60)
        k += 1
    assert g.afloat, "no landing in the lake: %s" % g.h_msg.getText()
    assert run(40, g.rescue.ready)
    print("lake:", [u.kind for u in g.rescue.units]); print("river:", "afloat" if g.afloat else "crashed", g.h_msg.getText())
    # too fast and steep is still a crash
    air(0, -3400, 300, 90)
    assert run(30, lambda: g.crashed or g.afloat, down=True, space=True) and g.crashed, "a dive into the sea must be a crash"
    assert run(20, lambda: g.rescue.ready())
    print("crash in the sea:", [u.kind for u in g.rescue.units])
    # on land: fire trucks and an ambulance put the fire out
    for spot in ((300, -300), (1650, 700), (-1700, 1500)):
        choose(who("Boeing 737"))
        air(*spot, g.world.height(*spot) + 200, 0)
        g.crash("a test", g.world.ground(*spot))
        n = len(g.raid.chutes)
        assert n == 9 and g.wreck.fires, n
        now = [[tuple(q[1]) for q in f[2]] for f in g.wreck.fires]
        assert run(20, g.rescue.ready), "nobody came"
        assert [[tuple(q[1]) for q in f[2]] for f in g.wreck.fires][:len(now)] == now, "flames moved away from their place"
        kinds = [u.kind for u in g.rescue.units]
        run(5)
        print("crash at", spot, kinds, "fire left %.0f%%" % (100 * g.rescue.fire_left()))
        assert kinds == ["helicopter"] or "fire" in kinds and g.rescue.fire_left() < 1
        assert run(26, lambda: not g.crashed)
    assert g.crashes


def hangar():
    """Rolling in, repairing, leaving a broken plane there and coming back for it. Then somebody crashes into the hangar."""
    H = g.hangars.lot[0]
    def roll_in(kind):
        choose(who(kind))
        g.reset()
        g.pos.x, g.pos.y, g.h = 85 - g.plane.length * .3, H.y + 5, -90
        for zone in ("left", "nose"):
            g.break_part(zone, 2, g.pos)
        g.throttle = g.power = .25
        assert run(40, lambda: g.speed == 0 and H.inside(g.pos)), "%s does not get into the hangar: %s %s" % (kind, g.pos, g.h_msg.getText())
        run(.2)
        assert H.patient() is g.plane and not g.crashed and g.plane.hurt["right"] == g.plane.hurt["tail"] == 0
    for kind in ("Boeing 737", "A380", "F-15", "Cessna"):
        roll_in(kind)
        g.hangars.key()
        run(7)
        assert not any(g.plane.hurt.values()), kind + " is not repaired"
        x = g.pos.x
        run(1)
        assert run(30, lambda: g.pos.x < 140 - g.plane.length / 2, s=True) and not any(g.plane.hurt.values()), "%s cannot get out: %.0f to %.0f" % (kind, x, g.pos.x)
        print(kind, "in, repaired and out")
    roll_in("F-15")
    g.on_escape()
    g.to_hangar()
    assert H.stored, "the plane was not kept"
    g.shelf.show(False)
    choose(who("Cessna"))
    run(3)
    assert H.stored and H.open == 0 and H.blocked
    g.foot.go_out()
    g.foot.pos = main.Vec3(H.x - 40, H.y, main.GROUND)
    run(3)
    assert H.open == 1, "the door stays shut"
    g.foot.h = -90
    run(6, lambda: H.inside(g.foot.pos), up=True)
    run(3, up=True)
    assert H.inside(g.foot.pos), "cannot walk into the hangar: %s" % g.foot.pos
    g.hangars.key()
    run(7)
    assert not any(H.stored["body"].hurt.values())
    g.hangars.key()
    assert "F-15" in g.plane.name and not H.stored and H.inside(g.pos) and not g.foot.mode, "did not get the plane back"
    print("stored, walked in, repaired and flown again")
    # crashing into hangars: they come down only a bit, and they are not black
    for b in (H.b, next(s[7] for v in g.world.solids.values() for s in v if s[6] == "a hangar" and s[1] == 240)):
        choose(who("F-15"))
        air(60, b.y + 14, 26, -90)
        g.speed = 60
        assert run(8, lambda: g.crashed), "flew through a hangar"
        run(8)
        left = b.ruin.stand.mean()
        print("hangar at %d: %.0f%% still stands, windows %s" % (b.y, left * 100, b.ruin.windows))
        assert .4 < left < .99 and not b.ruin.windows
    g.world.mend()
    run(1)
    assert H.whole and not H.b.ruin and not H.root.isHidden()


def cargo():
    """The cargo panel: doors, loading, unloading, a full plane, and dropping cargo from the air."""
    F = g.freight
    choose(who("Boeing 737"))
    F.switch()
    assert not F.on, "an airliner has no cargo panel"
    for i, kind in enumerate(main.HANGAR):
        if kind.group not in ("Army transport", "Giant"):
            continue
        choose(i)
        F.switch()
        assert F.on
        if F.have["Tank"]:
            F.change(0, -1)
            run(9, lambda: not F.moving)
        else:
            F.doors()
        run(2.2)
        assert F.door == 1 and (not F.front or g.plane.nose_open > .8)
        n = 0
        while F.used() < F.room():
            F.change(n % 4 if F.used() + main_kinds[n % 4] <= F.room() else 3, 1)
            assert run(9, lambda: not F.moving) or not F.moving
            n += 1
        F.change(3, 1)
        assert F.used() == F.room() and not F.moving, "more than fits"
        F.doors()
        run(2.2)
        assert F.door == 0
        x = g.pos.y
        run(16, lambda: not g.ground, space=True)
        assert not g.ground and not F.on, kind.name + " does not take off with cargo"
        g.pos.z = 300
        run(.1)
        before = sum(F.have.values())
        F.doors()
        assert sum(F.have.values()) == before - 1 and len(F.drops) == 1
        print(kind.name, "loaded", n, "| take-off run %.0f m" % (g.pos.y - x))
    k = 0
    while F.drops and F.drops[0][1] and k < 60 * 60 and F.drops[0][0].getZ() > g.world.height(*F.drops[0][0].getPos().xy) + .1:
        g.step(1 / 60)
        k += 1
    print("the cargo came down after %.0f s" % (k / 60))
    assert k < 60 * 60


def ports():
    """Every airport: take off from it, and land on it; the tower talks."""
    import layout
    talk = []
    keep = g.radio
    g.radio = lambda name, now=False: talk.append(name)
    for k, (name, x, y) in enumerate(layout.STARTS):
        g.port = k
        choose(who("Boeing 737"))
        assert (g.pos.x, g.pos.y) == (x, y) and abs(g.world.ground(x, y) - main.GROUND) < .2, name
        talk.clear()
        assert run(25, lambda: not g.ground, space=True) and g.world.on_runway(g.pos.x, g.pos.y), name + ": the runway is too short"
        run(8, lambda: g.above > 60, up=True)
        run(1)
        assert "airborne" in talk and not g.crashed
        rx, ry, w, l = min(layout.ALL_RUNWAYS, key=lambda q: abs(q[0] - x) + abs(q[1] - y))
        g.port = 0
        air(rx, ry - l - 1500, 230, 0)
        g.throttle = g.power = .1
        g.speed = 40
        run(1)
        g.pos.y, g.pos.z = ry - l - 420, 70
        g.tower.high = True
        assert run(60, lambda: g.ground or g.crashed or g.afloat) and g.ground and not g.crashed and not g.afloat, "%s: %s" % (name, g.h_msg.getText())
        assert g.world.on_runway(g.pos.x, g.pos.y), "%s: landed at %s" % (name, g.pos)
        run(1)
        print(name, talk)
        assert "final" in talk and ("welcome" if rx == 0 else "landed") in talk
    g.radio = keep
    for n in main.RADIO:
        assert "say_" + n in g.snd
    # the airliners at the gates are all different, and the A380 is one of those that fly
    names = [o.plane.name for o in g.airport.others]
    print(names)
    assert len(set(names)) == 4 and "Airbus A380" in names


def chutes():
    """Parachutes of enemy pilots can be shot; the spare one opens and everybody lands."""
    from raid import Parachute
    choose(who("F-15"))
    air(0, 0, 400, 0)
    q = Parachute(g.raid, main.Vec3(0, 160, 398))
    g.raid.chutes.append(q)
    g.arms.targets.append(q)
    g.throttle = g.power = .2
    assert run(5, lambda: g.raid.chutes_hit, a=True), "bullets go through the parachute"
    assert q.top.isHidden()
    run(1.5)
    assert not q.top.isHidden() and q.gone == 0
    # a plane that is shot down comes down, breaks into pieces and burns, and the small window shows it
    from raid import Enemy
    e = Enemy(g.raid, g.raid.models[0], g.pos + main.Vec3(80, 300, 60), 0)
    g.raid.enemies.append(e)
    g.arms.targets.append(e)
    g.smashed = []
    e.blow()
    run(.2)
    assert g.crashcam.target is e and g.crashcam.view.isActive(), "no crash camera"
    assert run(20, lambda: e.done, up=True) and g.smashed and len(g.smashed[-1].pieces) >= 4 and g.smashed[-1].fires, "no wreck"
    run(9, up=True)
    assert not g.crashcam.view.isActive() and not g.crashcam.target
    o = next(t for t in g.arms.targets if type(t).__name__ == "Parked")
    o.blow()
    run(1)
    assert o.np.isHidden() and len(g.smashed) == 2
    g.world.mend()
    run(.2)
    assert not o.np.isHidden() and o.gone == 0
    t = next(t for t in g.arms.targets if type(t).__name__ == "Airliner")
    g.others, t.o.lost, t.gone = True, 0, 0
    for high in (True, False):              # an airliner in the air, and one on the ground
        g.smashed = []
        t.o.ground, t.o.v = not high, 60 if high else 0
        t.o.pos = main.Vec3(-600, -900, g.world.ground(-600, -900) + (120 if high else 5))
        t.pos = main.Vec3(t.o.pos)
        t.blow()
        assert t.o.plane.root.isHidden()
        assert run(20, lambda: not t.falling, up=True) and g.smashed and len(g.smashed[-1].pieces) >= 6 and g.smashed[-1].fires, "airliner left no wreck"
        assert t.o.plane.root.isHidden(), "the airliner came back at once"
    print("shot down planes really crash")
    q.left = .1
    run(.3)
    assert q not in g.arms.targets and q not in g.raid.chutes
    print("parachute hit, spare opened, landed")


main_kinds = [w for _, w in __import__("freight").KINDS]

def space_climb():
    """Only the shuttle gets out of the sky."""
    for q in ("F-15", "SR-71", "Boeing 737"):
        choose(who(q))
        air(0, -2500, 1300, 0, g.plane.top, 1)
        high = 0
        for _ in range(60 * 14):
            g.fake = {"up": g.p < 25}
            g.step(1 / 60)
            high = max(high, g.pos.z)
        assert high < main.CEILING + 400 and not g.space.on, (q, high)
        print("%s stays below %.0f m" % (q, high))
    choose(who("Space Shuttle"))
    assert run(70, lambda: g.pos.z > 60 and not g.ground, space=True, up=g.speed > 60) or run(60, lambda: g.pos.z > 60, space=True, up=True), "shuttle does not take off"
    t = g.t
    assert run(100, lambda: g.space.on, space=True, up=True), "no space, %.0f m" % g.pos.z
    print("in space %.0f s after take-off" % (g.t - t))
    before = len([q for q in g.render.getChildren() if not q.isHidden()])
    assert before < 9, before
    for k in range(10):
        g.set_camera(k)
        run(.4)
    for key in "tniyqjcl":
        g.messenger.send(key)
        run(.2)
    for what in ("gear", "flaps", "lights", "engine", "engine", "spoilers", "brake"):
        g.press(what)
        run(.2)
    g.on_raid()
    g.on_war()
    assert not g.crashed
    g.reset()
    run(1)
    assert not g.space.on and g.ground and not g.world.nowhere and g.world.sky and len([q for q in g.render.getChildren() if not q.isHidden()]) > before
    g.space.prepare()
    g.space.enter()
    run(1)
    choose(who("F-15"))
    run(1)
    assert not g.space.on and g.pos.z < 200
    print("leaving space is clean")


def space_tour():
    """The autopilot finds every planet; then home through the air."""
    choose(who("Space Shuttle"))
    s = g.space
    s.enter()
    run(3)
    t, n = g.t, len(main_worlds) - 1
    while len(s.visited) < n and g.t - t < 420:
        if not g.autopilot:
            print("%d planets %.0f s" % (len(s.visited), g.t - t), sorted(s.visited))
            g.press("pilot")
        run(1)
    assert len(s.visited) == n, (s.visited, g.pos)
    assert not g.crashed
    g.autopilot = False
    # home
    g.pos = main.Vec3(0, -3200, 200)
    g.h, g.p, g.speed, g.throttle = 0, -3, 200, .8
    assert run(40, lambda: not s.on), "Earth does not take us home"
    assert not g.ground and g.pos.z > 1000 and not g.world.nowhere and g.time_i == s.keep[0]
    run(4)
    assert not g.crashed and not s.on
    print("home again, %.0f m" % g.pos.z)
    g.throttle = .3
    assert run(60, lambda: g.pos.z < 1500) and s.heat < 3, (g.pos, s.heat)
    print("down in the air at", g.pos, "heading %.0f" % g.h)
    assert g.pos.y < -1200 and not g.crashed and not s.on, "comes down too late for the runway"
    run(3)
    assert s.heat == 0 and s.sheet.isHidden()


def space_walk():
    """Bounces, landing on every solid planet, floating, and coming back."""
    choose(who("Space Shuttle"))
    s = g.space
    s.enter()
    run(3)
    for name, at, r, kind, *_ in s.worlds[1:]:
        side = main.Vec3(-.8, -.5, .32)
        side.normalize()
        g.pos = at + side * (r + 160)
        d = at - g.pos
        g.h, g.p, g.speed, g.throttle, s.warp = math.degrees(math.atan2(-d.x, d.y)), math.degrees(math.asin(d.z / d.length())), 120, .8, 0
        seen.clear()
        assert run(8, lambda: "boing" in seen), "no bounce at " + name
        run(1.5)
        assert not g.crashed and (g.pos - at).length() > r + 15
        g.foot.switch()
        assert s.walk
        if kind == "rock":
            assert run(9, lambda: s.walk["up"] <= 0 and not s.flag.isHidden()), "no landing on " + name
            a = main.Vec3(s.walk["at"])
            run(3, up=True)
            assert 5 < (s.walk["at"] - a).length() < 40, (s.walk["at"] - a).length()
            top = 0
            for _ in range(180):
                g.fake = {"space": _ < 5, "left": True}
                g.step(1 / 60)
                top = max(top, s.walk["up"])
            assert 4 < top < 9 and (s.walk["at"] - at).length() > r - .1, top
        else:
            run(2, up=True, space=True)
        g.foot.switch()
        assert not s.walk
        run(.5)
        print(name, "ok")
    g.pos = s.worlds[0][1] + main.Vec3(0, 0, 4000)
    g.foot.switch()
    run(20, space=True)
    assert 60 < (s.walk["at"] - g.pos).length() <= 91
    g.reset()
    run(1)
    assert not s.on and not s.walk and g.ground
    s.enter()
    g.pos = main.Vec3(-61000 + 12000, -4000, 21000)
    g.h, g.p = 90, 0
    g.throttle = 1
    seen.clear()
    assert run(20, lambda: "boing" in seen, space=True), "the Sun does not push back"
    run(3)
    assert not g.crashed
    print("Sun ok")


main_worlds = __import__("space").WORLDS

job = sys.argv[1]


def some():
    """Plane numbers: a list with commas, or 2/8 for the second of eight equal parts."""
    if "/" in sys.argv[2]:
        k, n = map(int, sys.argv[2].split("/"))
        return list(range(k - 1, len(main.HANGAR), n))
    return [int(k) for k in sys.argv[2].split(",")]


if job in ("planes", "pieces", "weapons"):
    {"planes": planes, "pieces": pieces, "weapons": weapons}[job](some())
elif job == "gate":
    gate(sys.argv[2:] or ("Boeing 737", "A380", "F-15", "Cessna", "C-130"))
elif job in ("raid", "war"):
    {"raid": raid, "war": war}[job](sys.argv[2])
elif job != "tour":
    {"space_climb": space_climb, "space_tour": space_tour, "space_walk": space_walk, "rules": rules, "easy": easy, "alarms": alarms, "airport": airport, "menus": menus, "screen": screen, "planecrash": planecrash, "walk": walk, "crowd": crowd, "damage": damage, "collapse": collapse, "rescue": rescue, "hangar": hangar, "cargo": cargo, "ports": ports, "chutes": chutes, "weather": weather}[job]()
else:
    tour(who(sys.argv[2]))
print("ALL GOOD:", *sys.argv[1:])
