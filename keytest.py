"""Opens the real window and sends it real key presses and mouse clicks (only to this window)."""
import ctypes

from panda3d.core import MouseButton, Point2

import main

g = main.Game()
u = ctypes.windll.user32
u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
hwnd = g.win.getWindowHandle().getIntHandle()


def key(vk, down=True):
    lp = 1 | (u.MapVirtualKeyW(vk, 0) << 16) | ((1 << 24) if 0x25 <= vk <= 0x28 else 0)
    u.PostMessageW(hwnd, 0x100 if down else 0x101, vk, lp if down else lp | (3 << 30))


def frames(n):
    for _ in range(n):
        g.taskMgr.step()


def tap(vk):
    key(vk); frames(3); key(vk, False); frames(3)


class Pointer:
    """Stands in for the mouse, so that somebody using the real one cannot upset the test."""
    def __init__(self, real):
        self.real, self.x, self.y, self.down = real, 0, 0, False

    def hasMouse(self):
        return True

    def getMouseX(self):
        return self.x

    def getMouseY(self):
        return self.y

    def isButtonDown(self, b):
        return self.down if b == MouseButton.one() else self.real.isButtonDown(b)


def mouse(action, press=None):
    """Points at a cockpit control; press: click, hold (drag down) or None."""
    np = next(n for a, n, _ in g.inside.controls if a == action)
    spot, p = Point2(), g.mouseWatcherNode
    g.room_lens.project(np.getPos(g.room_cam), spot)
    p.x, p.y = spot.x, spot.y
    frames(3)
    if press:
        p.down = True
        g.messenger.send("mouse1")
        frames(3)
        if press == "hold":
            for _ in range(10):
                p.y -= .04
                frames(1)
        p.down = False
        g.messenger.send("mouse1-up")
        frames(3)


g.mouseWatcherNode = Pointer(g.mouseWatcherNode)
frames(20)
size = (g.win.getXSize(), g.win.getYSize())
assert size == (g.pipe.getDisplayWidth(), g.pipe.getDisplayHeight()), size
assert g.plane.name == "Boeing 737"
tap(0x27); assert g.plane.name == "Airbus A320", g.plane.name
was = g.paint
tap(0x26); assert g.paint != was
tap(0x25); assert g.plane_i == 1
tap(ord("X")); assert not g.crashes
tap(ord("X")); assert g.crashes
tap(0x20); assert g.state == "fly"
key(0x20); frames(90); assert g.throttle > .4 and g.speed > 3, (g.throttle, g.speed)
key(0x20, False); frames(3)
key(0x27); frames(20); assert g.steer > .5 and g.h < 0, (g.steer, g.h)
key(0x27, False); frames(150); assert abs(g.steer) < .05, g.steer
g.pos.z, g.ground, g.speed = 400, False, 60        # up in the air for the rest
tap(ord("F")); assert g.flaps == 1
tap(ord("L")); assert not g.lights
tap(ord("C")); assert g.cam_i == 1
frames(30)
mouse("flaps"); assert "Flaps" in g.h_tip.getText(), "no label: " + g.h_tip.getText()
mouse("flaps", "click"); assert g.flaps == 2, g.flaps
mouse("lights", "click"); assert g.lights
mouse("gear", "click"); assert g.gear_down and g.gear_mine
mouse("engine", "click"); assert not g.engine
mouse("engine", "click"); assert g.engine
mouse("sign", "click"); assert g.sign
was = g.throttle
mouse("throttle", "hold"); assert g.throttle < was - .2, (was, g.throttle)
mouse("pilot", "click"); assert g.autopilot
tap(ord("6")); assert g.cam_i == 5
tap(ord("0")); assert g.cam_i == 9
tap(ord("K")); assert g.brakes_up
tap(0x1B); assert g.state == "pause"
tap(0x28); assert g.row == 1, g.row
tap(0x27); assert g.menu()[1][1] == "Evening", g.menu()[1]
tap(ord("H")); assert g.state == "title"
tap(ord("T")); assert g.time_i == 3
tap(0x7A); frames(10); assert g.win.getXSize() == 1280, g.win.getXSize()
import time  # noqa: E402
t = time.time(); frames(120)
print("keys and mouse ok, full screen", size, "sound:", g.snd["say_pullup"].length(), "s", "%.0f fps with sync" % (120 / (time.time() - t)))
