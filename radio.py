"""Turns the spoken lines from voices.ps1 into military radio calls:  python radio.py <folder with the lines>"""
import glob
import os
import sys
import wave

import numpy as np

RATE = 22050
rng = np.random.default_rng(3)


def band(x, low, high):
    f = np.fft.rfft(x)
    q = np.fft.rfftfreq(len(x), 1 / RATE)
    return np.fft.irfft(f / (1 + (low / np.maximum(q, 1)) ** 6) / (1 + (q / high) ** 8), len(x))


def even(x):
    """Makes quiet words as loud as loud ones, like a radio does."""
    n = int(RATE * .03)
    level = np.sqrt(np.convolve(x * x, np.ones(n) / n, "same")) + .02
    return x / level ** .65


for path in glob.glob(os.path.join(sys.argv[1], "*.wav")):
    who, name = os.path.basename(path)[:-4].split("-")
    with wave.open(path) as w:
        rate, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, ch)[:, 0] / 32768
    loud = np.nonzero(abs(x) > .01)[0]
    x = x[max(0, loud[0] - 200):loud[-1] + 900]
    deep = {"C": .90, "W": .92, "P": .95, "T": .93}[who]          # a bigger, deeper man
    x = np.interp(np.arange(0, len(x) - 1, rate / RATE * deep), np.arange(len(x)), x)
    chest = band(x, 90, 420)
    x = even(band(x, 260, 3300 if who != "W" else 5200))
    x = x / abs(x).max()
    x = np.tanh(x * (3.2 if who != "W" else 2.2)) + {"P": .3, "T": .75}.get(who, .9) * chest / max(1e-6, abs(chest).max())
    if who != "W":                                      # microphone click, hiss, and the "kssht" at the end
        hiss = band(rng.normal(0, 1, len(x) + int(RATE * .34)), 700, 3800)
        shape = np.full(len(hiss), .035)
        shape[:int(RATE * .05)] = .35
        end = len(x) + int(RATE * .09)
        shape[end:] = .42 * np.linspace(1, .5, len(hiss) - end)
        shape[-int(RATE * .02):] = 0
        full = np.zeros(len(hiss))
        full[int(RATE * .07):int(RATE * .07) + len(x)] = x
        x = band(full, 200, 3600) + hiss * shape * .8
    x = x / abs(x).max() * .92
    with wave.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "say_%s.wav" % name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())
