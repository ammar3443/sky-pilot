"""Saves pictures without opening a window.  python look.py <folder> <plane numbers, commas> [cameras, commas]"""
import os
import sys
import time

from panda3d.core import Filename, loadPrcFileData

import main  # noqa: E402

loadPrcFileData("", "window-type offscreen\naudio-library-name null\nsync-video 0")
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
t = time.time()
g = main.Game()
print("loaded in %.1fs" % (time.time() - t))


def shot(name):
    for _ in range(2):
        g.graphicsEngine.renderFrame()
    g.win.saveScreenshot(Filename.fromOsSpecific(os.path.join(out, name + ".png")))


def run(seconds, **keys):
    g.fake = keys
    for _ in range(int(seconds * 60)):
        g.step(1 / 60)


cams = [int(c) for c in sys.argv[3].split(",")] if len(sys.argv) > 3 else range(1, 10)
for i in (int(p) for p in sys.argv[2].split(",")):
    g.state = "title"
    g.set_quality(True)
    g.choose_plane(i)
    g.show_title(True)
    g.spin = 0
    run(2.6)
    g.msg_left = 0
    shot("p%02d-0" % i)
    g.on_space()
    g.cam_i = 0
    g.reset()
    g.msg_left = 0
    g.pos.z, g.pos.y, g.ground, g.speed, g.throttle, g.power = 90, -200, False, 60, .7, .7
    for c in cams:
        g.set_camera(c - 1)
        run(.8, right=c % 2 == 0, left=c % 2 == 1, up=c < 5)
        shot("p%02d-%d" % (i, c))
    n, t = 120, time.time()
    for _ in range(n):
        g.step(1 / 60)
        g.graphicsEngine.renderFrame()
    print(g.plane.name, "%.0f frames per second" % (n / (time.time() - t)), "crashed" if g.crashed else "")
