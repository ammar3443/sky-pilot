"""Small helper for building coloured 3D shapes in code (no model files needed)."""
import math
import struct

from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData,
                          GeomVertexFormat, NodePath, Vec3)


def hexcol(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


class Mesh:
    def __init__(self):
        self.data = bytearray()
        self.count = 0

    def tri(self, a, b, c, col, center=None, normals=None):
        """One triangle. `center` is a point inside the shape: it makes the face point outward."""
        a, b, c = Vec3(*a), Vec3(*b), Vec3(*c)
        n = (b - a).cross(c - a)
        if n.lengthSquared() < 1e-12:
            return
        n.normalize()
        if center is not None and n.dot((a + b + c) / 3 - Vec3(*center)) < 0:
            b, c, n = c, b, -n
            if normals:
                normals = (normals[0], normals[2], normals[1])
        for i, v in enumerate((a, b, c)):
            m = normals[i] if normals else n
            self.data += struct.pack("<6f4B", v[0], v[1], v[2], m[0], m[1], m[2], *col)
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
        """Box centred on x, y, z."""
        def ring(zz):
            return [(x - w / 2, y - d / 2, zz), (x + w / 2, y - d / 2, zz),
                    (x + w / 2, y + d / 2, zz), (x - w / 2, y + d / 2, zz)]
        self.hexa(ring(z - h / 2), ring(z + h / 2), col)

    def tube(self, profile, cols, axis="y", at=(0, 0, 0), sides=16, smooth=True, wide=1.0):
        """Round shape along an axis. profile = [(position, radius, lift)], cols = one colour or one per section."""
        def point(p, k):
            a = 2 * math.pi * k / sides
            u, v = math.cos(a) * p[1], math.sin(a) * p[1]
            lift = p[2] if len(p) > 2 else 0
            if axis == "y":
                q, n = (u * wide, p[0], v + lift), (math.cos(a), 0, math.sin(a))
            elif axis == "z":
                q, n = (u, v, p[0]), (math.cos(a), math.sin(a), 0)
            else:
                q, n = (p[0], u, v), (0, math.cos(a), math.sin(a))
            return tuple(q[i] + at[i] for i in range(3)), Vec3(*n)

        for s in range(len(profile) - 1):
            p, q = profile[s], profile[s + 1]
            col = cols[s] if isinstance(cols, list) else cols
            mid = (p[0] + q[0]) / 2
            lift = ((p[2] if len(p) > 2 else 0) + (q[2] if len(q) > 2 else 0)) / 2
            c = {"y": (0, mid, lift), "z": (0, 0, mid), "x": (mid, 0, 0)}[axis]
            c = tuple(c[i] + at[i] for i in range(3))
            # Flat discs (both ends at one position) must face away from the shape's middle.
            flat = abs(p[0] - q[0]) < 1e-6
            if flat:
                whole = (profile[0][0] + profile[-1][0]) / 2
                c = {"y": (0, whole, lift), "z": (0, 0, whole), "x": (whole, 0, 0)}[axis]
                c = tuple(c[i] + at[i] for i in range(3))
            for k in range(sides):
                (a, na), (b, nb) = point(p, k), point(p, k + 1)
                (d, nd), (e, ne) = point(q, k), point(q, k + 1)
                soft = smooth and not flat
                self.tri(a, b, e, col, c, (na, nb, ne) if soft else None)
                self.tri(a, e, d, col, c, (na, ne, nd) if soft else None)

    def ball(self, x, y, z, r, col, rings=8, sides=12, squash=1.0):
        def point(i, k):
            t, a = math.pi * i / rings, 2 * math.pi * k / sides
            n = Vec3(math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t))
            return (x + n[0] * r, y + n[1] * r, z + n[2] * r * squash), n
        for i in range(rings):
            for k in range(sides):
                (a, na), (b, nb) = point(i, k), point(i, k + 1)
                (c, nc), (d, nd) = point(i + 1, k), point(i + 1, k + 1)
                self.tri(a, b, d, col, (x, y, z), (na, nb, nd))
                self.tri(a, d, c, col, (x, y, z), (na, nd, nc))

    def torus(self, radius, thick, cols, sides=32, ring=8):
        """Ring standing upright, facing along y."""
        def point(i, k):
            a, t = 2 * math.pi * i / sides, 2 * math.pi * k / ring
            n = Vec3(math.cos(a) * math.cos(t), math.sin(t), math.sin(a) * math.cos(t))
            return (math.cos(a) * radius + n[0] * thick, n[1] * thick,
                    math.sin(a) * radius + n[2] * thick), n
        for i in range(sides):
            a = 2 * math.pi * (i + .5) / sides
            mid = (math.cos(a) * radius, 0, math.sin(a) * radius)
            col = cols[i // 4 % len(cols)]
            for k in range(ring):
                (p, np), (q, nq) = point(i, k), point(i + 1, k)
                (r, nr), (s, ns) = point(i, k + 1), point(i + 1, k + 1)
                self.tri(p, q, s, col, mid, (np, nq, ns))
                self.tri(p, s, r, col, mid, (np, ns, nr))

    def node(self, parent, name="shape"):
        vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
        vdata.uncleanSetNumRows(self.count)
        vdata.modifyArrayHandle(0).copyDataFrom(bytes(self.data))
        prim = GeomTriangles(Geom.UHStatic)
        prim.addNextVertices(self.count)
        prim.closePrimitive()
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        gnode = GeomNode(name)
        gnode.addGeom(geom)
        np = NodePath(gnode)
        np.reparentTo(parent)
        return np
