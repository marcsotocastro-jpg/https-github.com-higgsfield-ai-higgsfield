"""Procedural ASMR soundtrack for Episode 1 (mini planet cut), synced to 30 fps.

Usage: python3 asmr_sound.py out.wav
"""
import sys
import wave
import numpy as np

SR = 48000
DUR = 10.0
FPS = 30
rng = np.random.default_rng(7)
n = int(SR * DUR)
t = np.arange(n) / SR


def sec(frame):
    return frame / FPS


def bandpass(x, lo, hi):
    """FFT brick-ish band-pass with soft edges (fast, offline)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x))


def env(points):
    """Piecewise-linear envelope from (seconds, gain) pairs."""
    xs, ys = zip(*points)
    return np.interp(t, xs, ys)


L = np.zeros(n)
Rch = np.zeros(n)


def add(sig, pan=0.0, gain=1.0):
    """pan -1 (left) .. +1 (right)"""
    global L, Rch
    L += sig * gain * np.sqrt((1 - pan) / 2)
    Rch += sig * gain * np.sqrt((1 + pan) / 2)


# 1. room tone: very quiet warm noise
room = bandpass(rng.standard_normal(n), 60, 900)
add(room / np.abs(room).max(), 0, 0.012)

# 2. blade whooshes (in and out)
wh = bandpass(rng.standard_normal(n), 300, 3000)
wh /= np.abs(wh).max()
add(wh * env([(0, 0), (sec(28), 0), (sec(45), 0.10), (sec(60), 0.02), (sec(62), 0),
              (sec(158), 0), (sec(168), 0.08), (sec(182), 0)]), -0.2)

# 3. the cut: dense crisp crackle grains + soft crunch body
cut_a, cut_b = sec(61), sec(150)
grains = np.zeros(n)
for _ in range(2600):
    # density rises then eases as the blade goes deeper
    ts = cut_a + (cut_b - cut_a) * rng.beta(1.3, 1.1)
    i = int(ts * SR)
    ln = int(rng.uniform(0.0008, 0.004) * SR)
    if i + ln >= n:
        continue
    burst = rng.standard_normal(ln) * np.exp(-np.linspace(0, 6, ln))
    grains[i:i + ln] += burst * rng.uniform(0.3, 1.0)
crisp = bandpass(grains, 1800, 9000)
crisp /= np.abs(crisp).max()
body = bandpass(rng.standard_normal(n), 150, 1200)
body /= np.abs(body).max()
cut_env = env([(0, 0), (cut_a, 0), (cut_a + 0.15, 1), (cut_b - 0.4, 0.85), (cut_b, 0.3),
               (cut_b + 0.05, 0)])
add(crisp * cut_env, 0.15, 0.55)
add(body * cut_env, 0.0, 0.10)

# 4. molten sizzle that starts as the blade nears the core and stays for the reveal
siz = bandpass(rng.standard_normal(n), 2500, 11000)
siz *= 1 + 0.6 * np.sin(2 * np.pi * 7.3 * t) * np.sin(2 * np.pi * 0.37 * t)
siz /= np.abs(siz).max()
add(siz * env([(0, 0), (sec(100), 0), (sec(140), 0.05), (sec(170), 0.03), (sec(200), 0.07),
               (sec(230), 0.10), (sec(260), 0.06), (sec(285), 0.09), (DUR, 0.06)]), 0.1)


# 5. one-shots
def thud(at, f0, decay, gain, pan, click=0.0):
    i = int(at * SR)
    ln = int(0.6 * SR)
    tt = np.arange(ln) / SR
    s = np.sin(2 * np.pi * (f0 * tt - 8 * tt ** 2)) * np.exp(-tt * decay)
    if click:
        c = rng.standard_normal(ln) * np.exp(-tt * 300)
        s += click * bandpass(np.pad(c, (0, 0)), 1500, 8000)
    sig = np.zeros(n)
    end = min(n, i + ln)
    sig[i:end] = s[:end - i]
    add(sig, pan, gain)


thud(sec(150), 620, 45, 0.30, 0.1, click=1.2)    # ceramic tip touches the slate
thud(sec(197), 95, 14, 0.55, -0.1, click=0.4)    # front half lands
thud(sec(205), 110, 20, 0.18, -0.1, click=0.2)   # small settle
thud(sec(191), 120, 18, 0.20, 0.2, click=0.2)    # back half leans and rests

# 6. magma pops during the reveal
for _ in range(38):
    at = rng.uniform(sec(200), DUR - 0.1)
    thud(at, rng.uniform(900, 2400), rng.uniform(120, 260), rng.uniform(0.03, 0.09),
         rng.uniform(-0.5, 0.5), click=0.5)

# master: gentle fades, normalise to -1 dBFS
fade = env([(0, 0), (0.3, 1), (DUR - 0.4, 1), (DUR, 0)])
stereo = np.stack([L * fade, Rch * fade], axis=1)
stereo /= np.abs(stereo).max() / 0.89
pcm = (stereo * 32767).astype(np.int16)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "asmr.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("ok")
