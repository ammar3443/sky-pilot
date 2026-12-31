"""The screen with all the planes: small pictures on the left, the real plane on the right, and a button to fly it."""
from panda3d.core import CardMaker, SamplerState, TextNode, TextureStage, TransparencyAttrib

import speeds
from fleet import GROUPS, HANGAR

COLS, ROWS, AW, AH = 4, 4, 10, 9        # small pictures on the screen, and in planes.jpg
GOLD, SOFT, WHITE = (1, .86, .30, 1), (.72, .82, .92, 1), (1, 1, 1, 1)


class Shelf:
    def __init__(self, game):
        self.g, self.open, self.kind, self.top, self.wish, self.wait = game, False, 0, 0, None, 0.0
        self.root = game.aspect2d.attachNewNode("shelf")
        self.kinds = [("All planes", list(range(len(HANGAR))))]
        for a, b in zip(GROUPS, GROUPS[1:] + [len(HANGAR)]):
            self.kinds.append((HANGAR[a].group, list(range(a, b))))
        ts = TextureStage.getDefault()
        sheet = game.tex("planes.jpg", repeat=False)
        sheet.setMinfilter(SamplerState.FTLinearMipmapLinear)
        self._card(self.root, 0, 1.96, -1, 1, (.03, .07, .12, .90))
        self.side = self.root.attachNewNode("side")
        text = game.text
        text(self.root, .08, .86, .095, TextNode.ALeft, WHITE, "Pick a plane")
        self.count = text(self.root, 1.88, .87, .045, TextNode.ARight, SOFT)
        self.tabs = []
        for k, (name, _) in enumerate(self.kinds):
            x, z = .08 + (k % 5) * .366, .745 - (k // 5) * .095
            card = self._card(self.root, x, x + .35, z - .032, z + .052, (1, 1, 1, 1))
            self.tabs.append((card, text(self.root, x + .175, z - .006, .040, TextNode.ACenter, WHITE, name), (x, x + .35, z - .032, z + .052)))
        self.cells = []
        for k in range(COLS * ROWS):
            x, z = .08 + (k % COLS) * .458, .555 - (k // COLS) * .372
            back = self._card(self.root, x - .010, x + .450, z - .335, z + .010, (1, 1, 1, 1))
            pic = self._card(self.root, x, x + .44, z - .2475, z, (1, 1, 1, 1))
            pic.setTexture(sheet)
            pic.setTexScale(ts, 1 / AW, 1 / AH)
            self.cells.append((back, pic, text(self.root, x + .22, z - .305, .036, TextNode.ACenter, WHITE), (x - .01, x + .45, z - .335, z + .01)))
        self.bar = self._card(self.root, 1.915, 1.935, 0, 1, (1, 1, 1, .5))
        text(self.root, .08, -.965, .034, TextNode.ALeft, SOFT, "Click a plane, or use the arrow keys.   Mouse wheel: more planes.   TAB: next kind")
        s = self.side
        self.name = text(s, 0, -.44, .085, TextNode.ACenter, WHITE)
        self.facts = text(s, 0, -.525, .044, TextNode.ACenter, SOFT)
        self._card(s, -.62, .62, -.66, -.585, (.03, .07, .12, .75))
        self.colour = text(s, 0, -.637, .046, TextNode.ACenter, WHITE)
        self._card(s, -.46, .46, -.86, -.71, (.10, .62, .28, .96))
        text(s, 0, -.808, .078, TextNode.ACenter, WHITE, "FLY THIS PLANE")
        text(s, 0, -.925, .036, TextNode.ACenter, SOFT, "or press SPACE")
        self._card(s, -.80, .80, -.98, -.36, (.03, .07, .12, .55)).setBin("background", 0)
        self.root.hide()

    def _card(self, parent, x0, x1, z0, z1, col):
        cm = CardMaker("card")
        cm.setFrame(x0, x1, z0, z1)
        np = parent.attachNewNode(cm.generate())
        np.setColorScale(*col)
        np.setTransparency(TransparencyAttrib.MAlpha)
        return np

    # ---------- what you can do ----------

    def show(self, on):
        self.open = on
        if on:
            self.see(self.g.plane_i)
            self.draw()
            self.root.show()
        else:
            self.settle()
            self.root.hide()
        self.g.show_title(self.g.state == "title")

    def now(self):
        return self.g.plane_i if self.wish is None else self.wish

    def see(self, i):
        """Scrolls so that this plane is on the screen."""
        lot = self.kinds[self.kind][1]
        if i not in lot:
            self.kind, lot = 0, self.kinds[0][1]
        row = lot.index(i) // COLS
        self.top = max(min(self.top, row), row - ROWS + 1)

    def choose(self, i):
        if i != self.now():
            self.wish, self.wait = i, .14
            self.g.play("click", .5)
        self.see(i)
        self.draw()

    def move(self, step):
        lot = self.kinds[self.kind][1]
        k = lot.index(self.now()) if self.now() in lot else 0
        self.choose(lot[max(0, min(len(lot) - 1, k + step))])

    def tab(self, k=None):
        self.kind = (self.kind + 1) % len(self.kinds) if k is None else k
        self.top = 0
        lot = self.kinds[self.kind][1]
        if self.kind:
            self.choose(lot[0])
        else:
            self.see(self.now())
        self.draw()

    def scroll(self, step):
        rows = (len(self.kinds[self.kind][1]) + COLS - 1) // COLS
        self.top = max(0, min(max(0, rows - ROWS), self.top + step))
        self.draw()

    def paint(self, step):
        self.settle()
        g = self.g
        g.paint = (g.paint + step) % len(g.plane.paint_names())
        g.plane.set_paint(g.paint)
        g.play("click", .5)
        self.draw()

    def settle(self):
        """Puts the chosen plane on the runway now."""
        if self.wish is not None:
            i, self.wish = self.wish, None
            if i != self.g.plane_i:
                self.g.choose_plane(i)
            self.draw()

    def update(self, dt):
        """Loads the plane a moment after the last click, so that going through the list stays quick."""
        wide = self.g.camLens.getAspectRatio()
        self.root.setX(-wide)
        self.side.setX(wide + .98)
        if self.wish is not None:
            self.wait -= dt
            if self.wait <= 0:
                self.settle()

    def click(self, mx, my):
        wide = self.g.camLens.getAspectRatio()
        x = mx * wide + wide
        inside = lambda q, u=x: q[0] <= u <= q[1] and q[2] <= my <= q[3]     # noqa: E731
        for k, (_, _, box) in enumerate(self.tabs):
            if inside(box):
                return self.tab(k)
        lot = self.kinds[self.kind][1]
        for k, (_, _, _, box) in enumerate(self.cells):
            i = self.top * COLS + k
            if inside(box) and i < len(lot):
                return self.choose(lot[i])
        u = x - wide - .98
        if inside((-.46, .46, -.86, -.71), u):
            return self.g.on_space()
        if inside((-.62, .62, -.67, -.575), u):
            return self.paint(-1 if u < 0 else 1)

    # ---------- drawing ----------

    def draw(self):
        g, ts = self.g, TextureStage.getDefault()
        lot, now = self.kinds[self.kind][1], self.now()
        for k, (card, words, _) in enumerate(self.tabs):
            card.setColorScale(*((.16, .45, .80, 1) if k == self.kind else (.13, .20, .28, 1)))
        for k, (back, pic, words, _) in enumerate(self.cells):
            i = self.top * COLS + k
            if i >= len(lot):
                for np in (back, pic):
                    np.hide()
                words.setText("")
                continue
            i = lot[i]
            back.show()
            pic.show()
            back.setColorScale(*((1, .80, .22, 1) if i == now else (.11, .17, .24, 1)))
            pic.setTexOffset(ts, (i % AW) / AW, 1 - (i // AW + 1) / AH)
            name = HANGAR[i].name
            words.setText(name if len(name) < 25 else name[:23] + "...")
            words.setFg((.05, .06, .08, 1) if i == now else WHITE)
        rows = max(ROWS, (len(lot) + COLS - 1) // COLS)
        high = 1.45 * ROWS / rows
        self.bar.setSz(high)
        self.bar.setZ(.565 - high - 1.45 * self.top / rows)
        self.count.setText("%d planes" % len(lot))
        c = HANGAR[now]
        self.name.setText(c.name)
        arms = [w for w, on in (("guns", c.guns), ("missiles", c.missile_at), ("bombs", c.bomb_at)) if on]
        self.facts.setText("%s     Top speed %s km/h     %s" % (c.group, format(speeds.ORBIT if c.name == "Space Shuttle" else c.fast, ","), ", ".join(arms) or "no weapons"))
        ready = self.wish is None
        self.colour.setText("<     %s: %s     >" % ("Airline" if g.plane.airline else "Colour", g.plane.paint_names()[g.paint]) if ready else "...")
