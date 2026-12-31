"""More airports: one on an island in the sea in the south-east, one on the west beach."""
import math

import numpy as np
from panda3d.core import TextNode

from layout import CELLS, GROUND, HALF, PORTS
from people import Body
from shapes import GLASSY, MATT, METAL, Mesh, hexcol


def level(h):
    """Makes flat land for them, also in the middle of the sea."""
    c = np.linspace(-HALF, HALF, CELLS + 1)
    X, Y = np.meshgrid(c, c)
    for _, x, y in PORTS:
        far = np.hypot(np.maximum(abs(X - x - 45) - 130, 0), np.maximum(abs(Y - y) - 500, 0)) - 25       # a round shore with bays
        far += np.clip(far / 60, 0, 1) * (26 * np.sin(X / 61 + 1) * np.sin(Y / 83) + 18 * np.sin(Y / 37 + X / 90))
        k = np.clip(far / 150, 0, 1)
        k = k * k * (3 - 2 * k)
        h[:] = h * k + GROUND * (1 - k)


def clear(x, y):
    return any(abs(x - a - 45) < 175 and abs(y - b) < 580 for _, a, b in PORTS)


def build(world, plain, glass):
    """Terminal, tower, fuel, lamps and signs; the runways and the paving are made with the others."""
    z = GROUND
    white, steel, dark = hexcol("e3e6e8"), hexcol("9aa3ad", METAL), hexcol("2d4a5e", GLASSY)
    for k, (name, x, y) in enumerate(PORTS):
        glass.box(x + 140, y + 40, z + 4.5, 26, 110, 9, hexcol(("d8cbb0", "b9c9cf")[k], 254))
        for i in range(8):
            a, b = math.pi * i / 8, math.pi * (i + 1) / 8
            plain.quad((x + 140 - math.cos(a) * 16, y - 19, z + 9 + math.sin(a) * 4), (x + 140 - math.cos(b) * 16, y - 19, z + 9 + math.sin(b) * 4),
                       (x + 140 - math.cos(b) * 16, y + 99, z + 9 + math.sin(b) * 4), (x + 140 - math.cos(a) * 16, y + 99, z + 9 + math.sin(a) * 4), hexcol(("e8823a", "3f8fc0")[k]), (x + 140, y + 40, z))
        world.building(x + 140, y + 40, z, z + 13, 15, 57, "the terminal", (17, 60))
        plain.tube([(0, 3.6), (18, 2.6), (24, 3.2)], white, axis="z", at=(x + 134, y + 125, z), sides=14)
        plain.tube([(24, 4.2), (25, 5.2), (28.5, 6.0)], [white, dark], axis="z", at=(x + 134, y + 125, z), sides=10, smooth=False)
        plain.tube([(28.5, 6.4), (29.7, 6.4), (30.5, 1.5), (37, .12)], [white, white, hexcol("c0392b")], axis="z", at=(x + 134, y + 125, z), sides=10, smooth=False)
        world.building(x + 134, y + 125, z, z + 31, 4, 4, "the control tower", (6.6, 6.6))
        for i in range(2):
            plain.tube([(0, 6), (7, 6), (8.4, .1)], hexcol("e4e6e6"), axis="z", at=(x + 146, y + 160 + i * 17, z), sides=16, smooth=False)
            world.building(x + 146, y + 160 + i * 17, z, z + 8, 5.5, 5.5, "a fuel tank", (6.1, 6.1))
        for i in range(6):                  # palms
            px, py = x + 168, y - 130 + i * 52
            plain.tube([(0, .34), (4, .26), (8.2, .2)], hexcol("7b6142", MATT), axis="z", at=(px, py, z), sides=6)
            for j in range(8):
                a = j * math.tau / 8
                p, q = (px, py, z + 8.2), (px + math.cos(a) * 2.6, py + math.sin(a) * 2.6, z + 8.9)
                r = (px + math.cos(a) * 4.6, py + math.sin(a) * 4.6, z + 6.8)
                s = (-math.sin(a) * .55, math.cos(a) * .55)
                for u, v in ((p, q), (q, r)):
                    for up in (-9, 9):
                        plain.quad((u[0] - s[0], u[1] - s[1], u[2]), (u[0] + s[0], u[1] + s[1], u[2]), (v[0] + s[0] * .5, v[1] + s[1] * .5, v[2]), (v[0] - s[0] * .5, v[1] - s[1] * .5, v[2]),
                                   hexcol("4d7a34", MATT), ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2, z + 8 + up))
            world.solid(px, py, z, z + 8.5, .5, None, "a tree")


def people(game):
    """Names on the roofs, and some people who wave."""
    root, lot = game.render.attachNewNode("ports"), []
    for k, (name, x, y) in enumerate(PORTS):
        t = TextNode("name")
        if game.font:
            t.setFont(game.font)
        t.setText(name.upper())
        t.setAlign(TextNode.ACenter)
        t.setTextColor(1, 1, 1, 1)
        np_ = root.attachNewNode(t)
        np_.setPosHprScale(x + 123.5, y + 40, GROUND + 10.5, -90, 0, 0, 6, 6, 6)
        np_.setShaderOff(5)
        for i in range(5):
            one = Body(root, i + k * 5, "vest" if i == 0 else "")
            one.root.setPosHpr(x + 114, y + 15 + i * 7, GROUND + .08, 90, 0, 0)
            lot.append(one)
    return lot
