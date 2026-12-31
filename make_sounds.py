"""Makes the game's sound effects (run once; writes into assets/)."""
import math
import os
import random
import struct
import wave

RATE = 22050
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def save(name, samples):
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1, min(1, s)) * 32000)) for s in samples))


def tone(freqs, length, decay):
    n = int(RATE * length)
    return [sum(math.sin(2 * math.pi * f * i / RATE) for f in freqs) / len(freqs)
            * math.exp(-decay * i / RATE) * min(1, i / 80) * 0.6 for i in range(n)]


def join(parts):
    return [s for part in parts for s in part]


# One second of whole-number frequencies, so the engine loops without a click.
save("engine.wav", [
    0.30 * math.sin(2 * math.pi * 55 * i / RATE)
    + 0.22 * math.sin(2 * math.pi * 110 * i / RATE + 1)
    + 0.12 * math.sin(2 * math.pi * 165 * i / RATE + 2)
    + 0.06 * math.sin(2 * math.pi * 330 * i / RATE)
    for i in range(RATE)])

rnd = random.Random(4)
# Jet engines: a rush of many whole-number tones, which also loops cleanly.
rush = [(rnd.randint(90, 1500), rnd.uniform(0, 6.28)) for _ in range(90)]
save("jet.wav", [
    sum(math.sin(2 * math.pi * f * i / RATE + p) * (200 / (f + 200)) for f, p in rush) * .055
    + .05 * math.sin(2 * math.pi * 900 * i / RATE) for i in range(RATE)])
save("pop.wav", [
    (rnd.uniform(-1, 1) * math.exp(-45 * i / RATE)
     + 0.6 * math.sin(2 * math.pi * (700 - 1800 * i / RATE) * i / RATE) * math.exp(-22 * i / RATE)) * 0.7
    for i in range(int(RATE * 0.25))])
save("ring.wav", join([tone([784, 1568], 0.09, 6), tone([1047, 2094], 0.5, 6)]))
save("boing.wav", [
    0.6 * math.sin(2 * math.pi * (150 * i / RATE + 6 * math.sin(2 * math.pi * 7 * i / RATE) / 7))
    * math.exp(-5 * i / RATE) for i in range(int(RATE * 0.6))])
save("win.wav", join([tone([f, f * 1.5], 0.14, 4) for f in (523, 659, 784)]
                     + [tone([1047, 1319, 1568], 1.0, 3)]))
low = 0.0
boom = []
for i in range(int(RATE * 1.6)):       # deep rumble with a crackle on top
    low += (rnd.uniform(-1, 1) - low) * .06
    t = i / RATE
    boom.append(low * 3.2 * math.exp(-2.6 * t) + rnd.uniform(-1, 1) * .35 * math.exp(-9 * t))
save("crash.wav", boom)
wash, splash = 0.0, []
for i in range(int(RATE * 1.2)):
    wash += (rnd.uniform(-1, 1) - wash) * .35
    splash.append(wash * 1.1 * min(1, i / 900) * math.exp(-3.2 * i / RATE))
save("splash.wav", splash)
save("click.wav", [rnd.uniform(-1, 1) * math.exp(-420 * i / RATE) * .8 for i in range(int(RATE * .05))])
save("chime.wav", join([tone([740, 1480], .35, 5), tone([587, 1174], .8, 4)]))
squeal = []
for i in range(int(RATE * .5)):
    t = i / RATE
    squeal.append((math.sin(6.283 * (1150 - 500 * t) * t + 2 * math.sin(90 * t)) * .35 + rnd.uniform(-1, 1) * .3) * math.exp(-7 * t) * min(1, i / 200))
save("tyres.wav", squeal)
deep, wall = 0.0, []
hits = [(rnd.uniform(0, 4.6), rnd.uniform(.3, 1)) for _ in range(46)]
for i in range(int(RATE * 6)):         # a building that comes down
    t = i / RATE
    deep += (rnd.uniform(-1, 1) - deep) * .045
    near = sum(a * math.exp(-26 * (t - h)) for h, a in hits if 0 <= t - h < .25)
    wall.append((deep * 3.4 * min(1, .4 + t) + rnd.uniform(-1, 1) * .28 * near) * min(1, (6 - t) / 2.2))
save("collapse.wav", wall)
save("crumble.wav", [s * math.exp(-1.4 * i / RATE) for i, s in enumerate(wall[:int(RATE * 1.8)])])
bend = []
for i in range(int(RATE * .9)):        # metal that bends and tears
    t = i / RATE
    bend.append((sum(math.sin(6.283 * f * (1 - .12 * t) * t + 3 * math.sin(31 * t)) for f in (212, 347, 581, 913)) * .16 + rnd.uniform(-1, 1) * .5 * math.exp(-14 * t)) * math.exp(-4.2 * t))
save("crunch.wav", bend)
print("sounds written")
