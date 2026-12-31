"""Builds coloured 3D shapes in code (no model files needed).

The 4th number of a colour says what the surface is made of: 255 paint, 250 glass, 200 metal, 10 rubber or cloth.
"""
import math

import numpy as np
from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat, NodePath)

PAINT, GLASSY, METAL, MATT = 255, 250, 200, 10


def hexcol(h, kind=PAINT):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (kind,)


def _curve(xs, ys, q):
    """Smooth curve through points that never overshoots."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.zeros(len(xs))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    i = np.clip(np.searchsorted(xs, q, "right") - 1, 0, len(h) - 1)
    t = (q - xs[i]) / h[i]
    return (ys[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h[i] * t * (1 - t) ** 2
            + ys[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h[i] * t * t * (t - 1))


class Hull:
    """Round body along y with a changing radius. points = [(y, radius, lift)]"""
    def __init__(self, points, wide=1.0, tall=1.0):
        p = [(q + (0,))[:3] for q in points]
        self.y, self.r, self.l = zip(*p)
        self.wide, self.tall = wide, tall

    def at(self, y):
        y = min(max(y, self.y[0]), self.y[-1])
        r = math.sqrt(max(1e-6, float(_curve(self.y, [v * v for v in self.r], np.array(y)))))
        return r, float(_curve(self.y, self.l, np.array(y)))

    def point(self, y, deg, off=0.0):
        r, lift = self.at(y)
        a = math.radians(deg)
        return ((r * self.wide + off) * math.cos(a), y, (r * self.tall + off) * math.sin(a) + lift)

    def angle(self, y, z):
        """Angle on the right-hand side where the body has height z."""
        r, lift = self.at(y)
        return math.degrees(math.asin(max(-1, min(1, (z - lift) / (r * self.tall)))))


class Mesh:
    def __init__(self):
        self.v, self.c, self.count = [], [], 0

    def tri(self, a, b, c, col, center=None):
        """One triangle. `center` is a point inside the shape: it makes the face point outward."""
        if center is not None:
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            if ((uy * vz - uz * vy) * ((a[0] + b[0] + c[0]) / 3 - center[0])
                    + (uz * vx - ux * vz) * ((a[1] + b[1] + c[1]) / 3 - center[1])
                    + (ux * vy - uy * vx) * ((a[2] + b[2] + c[2]) / 3 - center[2])) < 0:
                b, c = c, b
        self.v += (a, b, c)
        self.c += (col, col, col)
        self.count += 3

    def quad(self, a, b, c, d, col, center=None):
        self.tri(a, b, c, col, center)
        self.tri(a, c, d, col, center)

    def hexa(self, bottom, top, col):
        """A solid with 4 bottom corners and 4 matching top corners."""
        pts = list(bottom) + list(top)
        mid = [sum(p[i] for p in pts) / 8 for i in range(3)]
        self.quad(*bottom, col, mid)
        self.quad(*top, col, mid)
        for i in range(4):
            j = (i + 1) % 4
            self.quad(bottom[i], bottom[j], top[j], top[i], col, mid)

    def box(self, x, y, z, w, d, h, col):
        def ring(zz):
            return [(x - w / 2, y - d / 2, zz), (x + w / 2, y - d / 2, zz),
                    (x + w / 2, y + d / 2, zz), (x - w / 2, y + d / 2, zz)]
        self.hexa(ring(z - h / 2), ring(z + h / 2), col)

    def bar(self, a, b, w, h, col):
        """Straight beam from a to b."""
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        side = np.cross(d, (0, 0, 1) if abs(d[2]) < .95 else (0, 1, 0))
        side /= np.linalg.norm(side)
        up = np.cross(side, d)
        k = [side * w / 2 + up * h / 2, -side * w / 2 + up * h / 2, -side * w / 2 - up * h / 2, side * w / 2 - up * h / 2]
        self.hexa([tuple(a + q) for q in k], [tuple(b + q) for q in k], col)

    def tube(self, profile, cols, axis="y", at=(0, 0, 0), sides=16, smooth=True, wide=1.0):
        """Round shape along an axis. profile = [(position, radius, lift)], cols = one colour or one per section."""
        profile = [(p + (0,))[:3] for p in profile]
        cols = cols if isinstance(cols, list) else [cols] * (len(profile) - 1)
        if smooth:
            sides = int(sides * 1.6)
        if smooth and len(profile) > 3 and all(b[0] - a[0] > 1e-4 for a, b in zip(profile, profile[1:])):
            hull = Hull(profile)
            fine, shades = [], []
            for a, b, col in zip(profile, profile[1:], cols):
                for k in range(4):
                    y = a[0] + (b[0] - a[0]) * k / 4
                    fine.append((y,) + hull.at(y))
                    shades.append(col)
            profile, cols = fine + [profile[-1]], shades
        turn = [(math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides)) for k in range(sides + 1)]
        ax, ay, az = at

        def ring(p):
            if axis == "y":
                return [(u * p[1] * wide + ax, p[0] + ay, v * p[1] + p[2] + az) for u, v in turn]
            if axis == "z":
                return [(u * p[1] + ax, v * p[1] + ay, p[0] + az) for u, v in turn]
            return [(p[0] + ax, u * p[1] + ay, v * p[1] + az) for u, v in turn]
        rings = [ring(p) for p in profile]
        whole = (profile[0][0] + profile[-1][0]) / 2
        for s, col in enumerate(cols):
            p, q = profile[s], profile[s + 1]
            mid = whole if abs(p[0] - q[0]) < 1e-6 else (p[0] + q[0]) / 2
            lift = (p[2] + q[2]) / 2
            c = {"y": (ax, mid + ay, lift + az), "z": (ax, ay, mid + az), "x": (mid + ax, ay, az)}[axis]
            a, b = rings[s], rings[s + 1]
            for k in range(sides):
                self.quad(a[k], a[k + 1], b[k + 1], b[k], col, c)

    def hull(self, hull, col, sides=40, step=None):
        ys = [a + (b - a) * k / 5 for a, b in zip(hull.y, hull.y[1:]) for k in range(5)] + [hull.y[-1]]
        rings = [[hull.point(y, 360 * k / sides) for k in range(sides + 1)] for y in ys]
        for y0, y1, a, b in zip(ys, ys[1:], rings, rings[1:]):
            c = (0, (y0 + y1) / 2, (hull.at(y0)[1] + hull.at(y1)[1]) / 2)
            for k in range(sides):
                self.quad(a[k], a[k + 1], b[k + 1], b[k], col, c)

    def patch(self, hull, y0, y1, a0, a1, col, off=.012, ny=1, na=1):
        """A window, door or sticker that follows the curve of a body."""
        for i in range(ny):
            p, q = y0 + (y1 - y0) * i / ny, y0 + (y1 - y0) * (i + 1) / ny
            c = (0, (p + q) / 2, hull.at((p + q) / 2)[1])
            for k in range(na):
                u, v = a0 + (a1 - a0) * k / na, a0 + (a1 - a0) * (k + 1) / na
                self.quad(hull.point(p, u, off), hull.point(p, v, off), hull.point(q, v, off), hull.point(q, u, off), col, c)

    def oval(self, hull, y, deg, long, high, col, off=.012, n=12):
        """An oval window on a round body; long and high are half sizes in metres."""
        r = hull.at(y)[0] * (hull.tall + hull.wide) / 2
        rim = [(y + math.cos(k * math.tau / n) * long, deg + math.degrees(math.sin(k * math.tau / n) * high / r)) for k in range(n)]
        c, mid = (0, y, hull.at(y)[1]), hull.point(y, deg, off)
        pts = [hull.point(q, a, off) for q, a in rim]
        for k in range(n):
            self.tri(mid, pts[k], pts[(k + 1) % n], col, c)

    def pane(self, hull, corners, col, off=.014, n=6, grow=0.0):
        """A window with four corners given as (y, angle); grow makes it larger all round."""
        cy, ca = sum(p[0] for p in corners) / 4, sum(p[1] for p in corners) / 4
        q = [(cy + (y - cy) * (1 + grow), ca + (a - ca) * (1 + grow)) for y, a in corners]

        def at(u, v):
            y = (q[0][0] * (1 - u) + q[1][0] * u) * (1 - v) + (q[3][0] * (1 - u) + q[2][0] * u) * v
            a = (q[0][1] * (1 - u) + q[1][1] * u) * (1 - v) + (q[3][1] * (1 - u) + q[2][1] * u) * v
            return hull.point(y, a, off)
        c = (0, cy, hull.at(cy)[1])
        for i in range(n):
            for j in range(n):
                self.quad(at(i / n, j / n), at((i + 1) / n, j / n), at((i + 1) / n, (j + 1) / n), at(i / n, (j + 1) / n), col, c)

    def ball(self, x, y, z, r, col, rings=10, sides=16, squash=1.0):
        def point(i, k):
            t, a = math.pi * i / rings, 2 * math.pi * k / sides
            return (x + math.sin(t) * math.cos(a) * r, y + math.sin(t) * math.sin(a) * r, z + math.cos(t) * r * squash)
        for i in range(rings):
            for k in range(sides):
                self.quad(point(i, k), point(i, k + 1), point(i + 1, k + 1), point(i + 1, k), col, (x, y, z))

    def torus(self, radius, thick, cols, sides=48, ring=12):
        """Ring standing upright, facing along y."""
        def point(i, k):
            a, t = 2 * math.pi * i / sides, 2 * math.pi * k / ring
            q = radius + math.cos(t) * thick
            return (math.cos(a) * q, math.sin(t) * thick, math.sin(a) * q)
        for i in range(sides):
            a = 2 * math.pi * (i + .5) / sides
            mid = (math.cos(a) * radius, 0, math.sin(a) * radius)
            for k in range(ring):
                self.quad(point(i, k), point(i + 1, k), point(i + 1, k + 1), point(i, k + 1), cols[i // 4 % len(cols)], mid)

    def foil(self, sections, col, up=(0, 0, 1), flat=.62, points=9):
        """Wing with a real aerofoil shape. sections = [(x, y, z of the front edge, depth, thickness)], root to tip."""
        ups = []
        for k in range(points + 1):
            t = (1 - math.cos(math.pi * k / points)) / 2
            ups.append((t, 5 * (.2969 * math.sqrt(t) - .126 * t - .3516 * t * t + .2843 * t ** 3 - .1036 * t ** 4)))
        sections = list(sections)
        (x, y, z, d, h), prev = sections[-1], sections[-2]
        n = np.array((x - prev[0], y - prev[1], z - prev[2]))
        n = n / np.linalg.norm(n) * h * .5        # rounded tip
        sections.append((x + n[0], y + n[1] - d * .06, z + n[2], d * .86, h * .45))

        def loop(s):
            x, y, z, d, h = s
            line = [(t, v * 2 * flat) for t, v in ups] + [(t, -v * 2 * (1 - flat)) for t, v in ups[-2:0:-1]]
            return [(x + up[0] * v * h, y - t * d + up[1] * v * h, z + up[2] * v * h) for t, v in line]
        loops = [loop(s) for s in sections]
        for (s, a), (q, b) in zip(zip(sections, loops), zip(sections[1:], loops[1:])):
            c = ((s[0] + q[0]) / 2, (s[1] + q[1]) / 2 - (s[3] + q[3]) * .2, (s[2] + q[2]) / 2)
            for k in range(len(a)):
                j = (k + 1) % len(a)
                self.quad(a[k], a[j], b[j], b[k], col, c)
        inside = tuple((np.array(sections[-1][:3]) + np.array(sections[-2][:3])) / 2)
        inside = (inside[0], inside[1] - sections[-1][3] * .4, inside[2])
        last = loops[-1]
        for k in range(1, len(last) - 1):
            self.tri(last[0], last[k], last[k + 1], col, inside)

    def arrays(self, crease=.5):
        """Corner positions, smooth normals and colours."""
        v = np.array(self.v, np.float32).reshape(-1, 3, 3)
        c = np.array(self.c, np.uint8)
        n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
        size = np.linalg.norm(n, axis=1)
        keep = size > 1e-9
        v, n, size, c = v[keep], n[keep], size[keep], c.reshape(-1, 3, 4)[keep].reshape(-1, 4)
        unit = np.repeat(n / size[:, None], 3, 0)
        heavy = np.repeat(n, 3, 0)
        p = v.reshape(-1, 3)
        _, g = np.unique(np.round(p * 2000).astype(np.int64), axis=0, return_inverse=True)
        g = g.ravel()
        order = np.argsort(g, kind="stable")
        counts = np.bincount(g)
        starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
        many = counts[g]
        i = np.repeat(np.arange(len(p)), many)
        j = order[np.repeat(starts[g], many) + np.arange(len(i)) - np.repeat(np.cumsum(many) - many, many)]
        w = (unit[i] * unit[j]).sum(1) > crease
        out = np.zeros_like(p)
        for q in range(3):
            out[:, q] = np.bincount(i, heavy[j, q] * w, len(p))
        out /= np.maximum(np.linalg.norm(out, axis=1), 1e-9)[:, None]
        return p, out, c

    def node(self, parent, name="shape", crease=.5):
        return from_arrays(*self.arrays(crease), parent, name)


def from_arrays(p, n, c, parent, name="shape", index=None):
    data = np.zeros(len(p), np.dtype([("p", "<f4", 3), ("n", "<f4", 3), ("c", "u1", 4)]))
    data["p"], data["n"], data["c"] = p, n, c
    vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
    vdata.uncleanSetNumRows(len(p))
    vdata.modifyArrayHandle(0).copyDataFrom(data.tobytes())
    prim = GeomTriangles(Geom.UHStatic)
    if index is None:
        prim.addNextVertices(len(p))
    else:
        prim.setIndexType(Geom.NTUint16 if len(p) < 65535 else Geom.NTUint32)
        ids = prim.modifyVertices()
        ids.uncleanSetNumRows(len(index))
        ids.modifyHandle().copyDataFrom(index.astype("<u2" if len(p) < 65535 else "<u4").tobytes())
    prim.closePrimitive()
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    gnode = GeomNode(name)
    gnode.addGeom(geom)
    np_ = NodePath(gnode)
    np_.reparentTo(parent)
    return np_
