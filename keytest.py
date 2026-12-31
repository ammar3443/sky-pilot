"""Opens the real window and sends it real key presses (only to this window)."""
import ctypes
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


frames(20)
size = (g.win.getXSize(), g.win.getYSize())
assert size == (g.pipe.getDisplayWidth(), g.pipe.getDisplayHeight()), size
tap(0x27); assert g.plane.name == "Passenger jet", g.plane.name
tap(0x26); assert g.paint == 2, g.paint
tap(0x25); assert g.plane_i == 0
tap(0x20); assert g.state == "fly"
key(0x20); frames(90); assert g.throttle > .4 and g.speed > 3, (g.throttle, g.speed)
key(0x20, False); frames(3)
key(0x27); frames(20); assert g.steer == 1 and g.h < 0; key(0x27, False); frames(3); assert g.steer == 0
tap(ord("C")); assert g.cam_i == 1
tap(ord("6")); assert g.cam_i == 5
tap(0x1B); assert g.state == "pause"
tap(ord("H")); assert g.state == "title"
tap(ord("F")); frames(10); assert g.win.getXSize() == 1280, g.win.getXSize()
print("keys ok, full screen", size, "engine sound playing:", g.snd["engine"].status() == 2, g.win.getGsg().getDriverRenderer())
