"""The fishing reel heard while the line is out (Fishing.lua): five short turns of a reel, made here from nothing, so
the addon ships no one else's recording.

    python tools/reel_sound.py          writes Sounds/reel1.mp3 ... reel5.mp3 (needs numpy and av)

A turn is four to seven clicks of the ratchet, slowing as the hand stops. A click is the pawl dropping off a tooth: a
millisecond of noise, the small metal parts ringing for a few more, and the dull knock of the reel's body under them.
Each click differs a little in strength and pitch, every other one softer, as a hand's are."""
import os
from fractions import Fraction

import av
import numpy as np

RATE = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Sounds")
PEAK = 0.22          # quiet next to the bobber's splash


def click(rng, strength):
    t = np.arange(int(RATE * 0.05)) / RATE
    tune = rng.uniform(0.96, 1.04)
    out = rng.normal(size=t.size) * np.exp(-t / 0.0008) * 0.35
    for hz, fade, loud in ((1850, 0.006, 0.5), (3100, 0.004, 0.45), (4700, 0.0025, 0.2), (520, 0.010, 0.45)):
        out += loud * np.sin(2 * np.pi * hz * tune * t + rng.uniform(0, 6.28)) * np.exp(-t / fade)
    out *= np.minimum(t / 0.0004, 1)             # no edge at its start
    return out * strength


def turn(seed, clicks):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(RATE * 1.0))
    at = 0.01
    for i in range(clicks):
        c = click(rng, rng.uniform(0.75, 1) * (1 if i % 2 == 0 else 0.7) * (0.6 if i == 0 else 1))
        p = int(at * RATE)
        out[p:p + c.size] += c
        at += (0.055 + 0.05 * (i / clicks) ** 2) * rng.uniform(0.9, 1.12)
    # the treble taken down a little: heard across a room, not at the ear
    spec = np.fft.rfft(out)
    hz = np.fft.rfftfreq(out.size, 1 / RATE)
    out = np.fft.irfft(spec / np.sqrt(1 + (hz / 4500) ** 4), out.size)
    out = out[:int((at + 0.06) * RATE)]
    return out * PEAK / np.abs(out).max()


def write(path, x):
    with av.open(path, "w", format="mp3") as f:
        s = f.add_stream("libmp3lame", rate=RATE, layout="mono")
        s.bit_rate, s.format = 96000, "fltp"
        for i in range(0, x.size, 1152):
            frame = av.AudioFrame.from_ndarray(x[None, i:i + 1152].astype(np.float32), format="fltp", layout="mono")
            frame.sample_rate, frame.pts, frame.time_base = RATE, i, Fraction(1, RATE)
            f.mux(s.encode(frame))
        f.mux(s.encode(None))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n, clicks in enumerate((5, 4, 6, 7, 5), 1):
        write(os.path.join(OUT, "reel%d.mp3" % n), turn(n, clicks))
