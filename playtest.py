"""Plays the game by itself without a window: checks the flying and saves pictures.
   python playtest.py <folder for pictures>"""
import math
import os
import sys
import time

from panda3d.core import Filename, loadPrcFileData

loadPrcFileData("", "window-type offscreen\naudio-library-name null")
import main  # noqa: E402

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
start = time.time()
loadPrcFileData("", "window-type offscreen\naudio-library-name null\nsync-video 0")
g = main.Game()
print("loaded in %.1fs" % (time.time() - start))


def shot(name):
    g.graphicsEngine.renderFrame()
    g.graphicsEngine.renderFrame()
    g.win.saveScreenshot(Filename.fromOsSpecific(os.path.join(out, name + ".png")))


def run(seconds, **keys):
    g.fake = keys
    for _ in range(int(seconds * 60)):
        g.step(1 / 60)


run(.5)
shot("00-title")
g.on_space()
run(1)
shot("01-runway")
run(9, space=True)
assert not g.ground, "did not take off by itself with SPACE held"
print("took off; speed %.0f, height %.0f" % (g.speed, g.pos.z), "got", g.got)

before = g.h
run(1.5, right=True)
assert g.h < before and g.r > 0, "right arrow must turn right"
g.set_camera(0)
z = g.pos.z
run(1, up=True)
assert g.pos.z > z, "up arrow must climb"

# Land on the runway: line up, glide down, brake.
g.set_camera(0)
g.reset()
g.pos.z, g.ground, g.speed, g.pos.y = 25, False, 30, -330
run(14, s=True)
assert g.ground and g.speed < 1, "did not land and stop"
print("landed, stopped at y=%.0f" % g.pos.y)
shot("landed")

# Fly at a mountain, dive at the sea and head out past the edge: never stuck, never under ground.
for label, x, y, h, keys in (("mountain", -560, 400, 0, {}), ("dive", 0, -1700, 180, {"down": True}),
                             ("edge", 1900, 0, -90, {})):
    g.reset()
    g.pos.x, g.pos.y, g.pos.z, g.h, g.ground, g.speed, g.throttle = x, y, 90, h, False, 60, .8
    far = 0
    for _ in range(40 * 60):
        g.fake = keys
        g.step(1 / 60)
        far = max(far, math.hypot(g.pos.x, g.pos.y))
        assert g.pos.z >= g.world.height(g.pos.x, g.pos.y) + 1, label + ": under the ground"
    assert far < 2700, label + ": flew too far away"
    print(label, "ok; furthest %.0f" % far)

# Every plane: take off by itself, look through every camera, then land again.
for p, kind in enumerate(main.HANGAR):
    g.state = "title"
    g.set_camera(0)
    g.choose_plane(p)
    g.show_title(True)
    run(1)
    shot("p%d-title" % p)
    g.on_space()
    g.cam_i = 0
    run(8, space=True)
    assert not g.ground, kind.name + " did not take off"
    for i, cam in enumerate(main.CAMERAS):
        g.set_camera(i)
        run(.8, right=i % 2 == 0, left=i % 2 == 1, up=g.pos.z < 130)
        shot("p%d-cam%d" % (p, i + 1))
    g.set_camera(0)
    g.reset()
    g.pos.z, g.ground, g.speed, g.pos.y = 25, False, 30, -330
    run(14, s=True)
    assert g.ground and g.speed < 1, kind.name + " did not land and stop"
    print(kind.name, "ok")

# An easy autopilot collects everything, which proves every target can be reached.
g.choose_plane(2)      # the jumbo turns slowest
g.pos.z, g.ground, g.throttle, g.speed = 60, False, .5, 50
for n in range(60 * 60 * 15):
    if g.best:
        break
    t = min(g.targets, key=lambda q: (q["np"].getPos() - g.pos).length())
    v = t["np"].getPos() - g.pos
    side = (math.degrees(math.atan2(-v.x, v.y)) - g.h + 180) % 360 - 180
    close = v.length() < 160 and abs(side) > 60
    g.fake = {} if close else {"left": side > 4, "right": side < -4, "up": v.z > 4, "down": v.z < -4}
    g.step(1 / 60)
assert g.best == 1, "could not collect everything: %d left" % len(g.targets)
print("collected everything in %.1f minutes" % (n / 3600))

g.set_camera(0)
frames, start = 200, time.time()
for _ in range(frames):
    g.step(1 / 60)
    g.graphicsEngine.renderFrame()
print("%.0f frames per second" % (frames / (time.time() - start)))
print("ALL GOOD")
