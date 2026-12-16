"""The fishing reel heard while the line is out (Fishing.lua): six short turns cut from two recordings of a Hardy Angel
fly reel wound in slowly, by paulprit on Freesound, both CC0 (public domain):

    https://freesound.org/people/paulprit/sounds/507077/    Angel Fly Fish Reel Slow Wind_2
    https://freesound.org/people/paulprit/sounds/507078/    Angel Fly Fish Reel Slow Wind_1

    python tools/reel_sound.py <folder>     the folder holds 507077.mp3 and 507078.mp3 (Freesound's high-quality
                                            previews); writes Sounds/flyreel1.mp3 ... flyreel6.mp3 (needs numpy and av)

The game keeps a sound it has played in memory by its name until it is closed: changed sounds need new names.

A turn is six or seven clicks, cut just before its first and just before the click after its last. Two are the reel
starting, two the reel coming to rest, two from the middle of a wind."""
import os
import sys
from fractions import Fraction

import av
import numpy as np

RATE = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Sounds")
PEAK = 0.25          # quiet next to the bobber's splash
# the recording, its first click and where it ends, in milliseconds
TURNS = [("507077", 614, 926), ("507077", 4224, 4850), ("507078", 534, 868),
         ("507078", 6124, 6600), ("507077", 1400, 1672), ("507078", 4164, 4442)]


def read(path):
    with av.open(path) as f:
        mono = av.AudioResampler(format="fltp", layout="mono", rate=RATE)
        return np.concatenate([o.to_ndarray()[0] for frame in f.decode(audio=0) for o in mono.resample(frame)])


def turn(x, start, end):
    x = x[int((start - 8) * RATE / 1000):int(end * RATE / 1000)].astype(float)
    # the recorder was at the reel: the highest treble down a little, as it is heard from the rod's other end
    hz = np.fft.rfftfreq(x.size, 1 / RATE)
    x = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (hz / 9000) ** 2), x.size)
    up, down = int(RATE * 0.003), int(RATE * 0.015)
    x[:up] *= np.linspace(0, 1, up)
    x[-down:] *= np.linspace(1, 0, down)
    return x * PEAK / np.abs(x).max()


def write(path, x):
    with av.open(path, "w", format="mp3") as f:
        s = f.add_stream("libmp3lame", rate=RATE, layout="mono")
        s.bit_rate, s.format = 128000, "fltp"
        for i in range(0, x.size, 1152):
            frame = av.AudioFrame.from_ndarray(x[None, i:i + 1152].astype(np.float32), format="fltp", layout="mono")
            frame.sample_rate, frame.pts, frame.time_base = RATE, i, Fraction(1, RATE)
            f.mux(s.encode(frame))
        f.mux(s.encode(None))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n, (name, start, end) in enumerate(TURNS, 1):
        write(os.path.join(OUT, "flyreel%d.mp3" % n), turn(read(os.path.join(sys.argv[1], name + ".mp3")), start, end))
