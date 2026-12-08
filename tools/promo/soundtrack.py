"""Synthesize the promo's 64-second soundtrack (120 bpm, A minor) in pure Python and write a WAV.

    python tools/promo/soundtrack.py out.wav

Everything is cued to the scene timeline in promo.html: a quiet drone while the unread
counter climbs, a riser into the word-per-beat section, a landing for the logo, a groove
under the product demo, hits on the five quick cuts, and a held chord on the end card.
"""

from __future__ import annotations

import math
import random
import struct
import sys
import wave
from array import array

SR = 44100
DUR = 64.0
N = int(SR * DUR)
L = array("f", bytes(4 * N))
R = array("f", bytes(4 * N))
rnd = random.Random(7)
TAU = 2 * math.pi


def hz(note: str) -> float:
    names = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
    n = names[note[0]] + (1 if "#" in note else 0)
    octave = int(note[-1])
    return 440.0 * 2 ** ((n + (octave - 4) * 12) / 12)


def put(t: float, samples, gain=1.0, pan=0.0):
    i0 = int(t * SR)
    gl, gr = gain * math.cos((pan + 1) * math.pi / 4), gain * math.sin((pan + 1) * math.pi / 4)
    for k, v in enumerate(samples):
        i = i0 + k
        if 0 <= i < N:
            L[i] += v * gl
            R[i] += v * gr


def kick(t, g=1.0):
    n = int(.42 * SR); ph = 0.0; out = []
    for k in range(n):
        x = k / SR
        f = 45 + 110 * math.exp(-x * 28)
        ph += TAU * f / SR
        out.append(math.sin(ph) * math.exp(-x * 7.5) + (rnd.random() * 2 - 1) * .25 * math.exp(-x * 220))
    put(t, out, g * .9)


def noise_hit(t, dur, decay, g, hp=0.0, pan=0.0):
    n = int(dur * SR); out = []; prev = 0.0; lp = 0.0
    for k in range(n):
        w = rnd.random() * 2 - 1
        v = w - prev * hp; prev = w          # crude high-pass
        lp += .6 * (v - lp)
        out.append(lp * math.exp(-k / SR * decay))
    put(t, out, g, pan)


def hat(t, g=.16, pan=.25):
    noise_hit(t, .07, 70, g, hp=.98, pan=pan)


def clap(t, g=.38):
    for d in (0, .011, .023):
        noise_hit(t + d, .2, 26, g * (.7 if d else 1), hp=.6)


def tone(t, f, dur, g=.3, attack=.005, decay=4.0, shape="sine", pan=0.0, vib=0.0):
    n = int(dur * SR); out = []; ph = 0.0
    for k in range(n):
        x = k / SR
        ph += TAU * f * (1 + vib * math.sin(TAU * 5 * x)) / SR
        if shape == "sine":
            v = math.sin(ph)
        elif shape == "tri":
            v = 2 / math.pi * math.asin(math.sin(ph))
        else:  # soft saw: a few harmonics
            v = math.sin(ph) + .5 * math.sin(2 * ph) + .33 * math.sin(3 * ph) + .25 * math.sin(4 * ph)
            v *= .5
        env = min(1.0, x / attack) * math.exp(-x * decay)
        tail = min(1.0, (dur - x) / .03)
        out.append(v * env * tail)
    put(t, out, g, pan)


def pad(t, notes, dur, g=.07, attack=1.2, release=1.5):
    n = int(dur * SR)
    for j, nt in enumerate(notes):
        for det in (-.004, .004):
            f = hz(nt) * (1 + det); ph = rnd.random() * TAU; out = []; lp = 0.0
            for k in range(n):
                x = k / SR
                ph += TAU * f / SR
                v = math.sin(ph) + .35 * math.sin(2 * ph) + .15 * math.sin(3 * ph)
                lp += .2 * (v - lp)
                env = min(1.0, x / attack) * min(1.0, (dur - x) / release)
                out.append(lp * env)
            put(t, out, g, pan=(-.5 if det < 0 else .5) * (1 if j % 2 else -1))


def riser(t0, t1, g=.22):
    n = int((t1 - t0) * SR); out = []; lp = 0.0; ph = 0.0
    for k in range(n):
        p = k / n
        lp += (.02 + .5 * p * p) * ((rnd.random() * 2 - 1) - lp)
        ph += TAU * (200 + 1800 * p * p) / SR
        out.append((lp * 1.3 + .25 * math.sin(ph)) * p ** 2.2)
    put(t0, out, g)


def whoosh(t, dur=.55, g=.3):
    n = int(dur * SR); out = []; lp = 0.0; bp = 0.0
    for k in range(n):
        p = k / n
        c = .05 + .45 * math.sin(math.pi * p)
        lp += c * ((rnd.random() * 2 - 1) - lp)
        bp += .3 * (lp - bp)
        out.append((lp - bp) * 2.2 * math.sin(math.pi * p) ** 1.5)
    put(t - dur * .6, out, g)


def impact(t, g=.9):
    tone(t, 48, 1.8, g * .8, attack=.002, decay=2.2)
    tone(t, 96, .5, g * .25, attack=.002, decay=8)
    noise_hit(t, 1.2, 5.5, g * .35)


def ping(t, f, g=.14, pan=0.0):
    tone(t, f, 1.0, g, attack=.002, decay=6, shape="sine", pan=pan)
    tone(t, f * 2, .5, g * .3, attack=.002, decay=12, pan=-pan)


def tick(t, g=.12):
    noise_hit(t, .015, 300, g, hp=.95)


BEAT = .5
# Am F C G, one chord per bar (2 s)
PROG = [("A2", ["A3", "C4", "E4"]), ("F2", ["F3", "A3", "C4"]), ("C3", ["C4", "E4", "G4"]), ("G2", ["G3", "B3", "D4"])]
PENTA = [hz(n) for n in ("A4", "C5", "D5", "E5", "G5", "A5", "C6", "D6", "E6", "G6")]

# 0-6: the unread counter. drone, ticks, pings as bubbles pop
tone(0, hz("A1"), 6.2, .16, attack=1.5, decay=0, shape="saw")
tone(0, hz("E2"), 6.2, .07, attack=2.0, decay=0, shape="tri")
for i in range(12):
    tick(i * BEAT)
for i, tt in enumerate((.7, 1.2, 1.6, 2.1, 2.5, 2.9, 3.3, 3.6, 3.9, 4.2, 4.5, 4.75, 5.0, 5.2)):
    ping(tt, PENTA[i % len(PENTA)], .10 + .01 * (i % 3), pan=(-.6 if i % 2 else .6))
riser(3.9, 6.0)
impact(6.0)

# 6-12: one word per beat
for i in range(12):
    t = 6 + i * BEAT
    kick(t, .85)
    tone(t, hz(PROG[(i // 4) % 4][0]) * 2, .35, .16, attack=.003, decay=9, shape="saw")
    hat(t + .25, .1)
    if i % 2:
        noise_hit(t, .08, 60, .14, hp=.9, pan=.4)
riser(10.6, 12.0, .18)
impact(12.0, .8)

# 12-18: Telugu letter rain, the logo lands
pad(12.0, ["A3", "E4", "A4", "C5"], 6.0, .05, attack=1.5, release=1.2)
for i in range(16):
    ping(12.2 + i * .14, PENTA[(i * 3) % len(PENTA)] * (1 if i % 3 else .5), .06, pan=math.sin(i) * .7)
impact(14.6, .85)
tone(14.6, hz("A4"), 2.6, .08, attack=.01, decay=1.2, shape="tri")
tone(14.6, hz("E5"), 2.6, .05, attack=.01, decay=1.2, shape="tri")
riser(16.1, 17.45, .16)
whoosh(17.45, .8, .38)

# 18-54: the groove under the demo
for b in range(18 * 2, 54 * 2):
    t = b * BEAT
    beat_in_bar = b % 4
    if not (39.5 <= t < 40.0 or 45.5 <= t < 46.0):
        kick(t, .8)
    hat(t + .25, .12, pan=.3)
    if b % 2:
        hat(t + .125, .05, pan=-.3)
    if beat_in_bar in (1, 3):
        clap(t, .26)
for bar in range(9, 27):
    t = bar * 2.0
    root, chord = PROG[bar % 4]
    for k, off in enumerate((0, .75, 1.0, 1.5)):
        tone(t + off, hz(root), .45 if k != 1 else .22, .30, attack=.004, decay=3.5, shape="sine")
        tone(t + off, hz(root) * 2, .3, .05, attack=.004, decay=8, shape="saw")
    pad(t, chord, 2.05, .022, attack=.25, release=.4)
for tt in (21.25,):
    tick(tt, .45); ping(tt + .02, hz("E6"), .08)
for tt in (22.4, 22.9, 23.4, 24.0, 24.5, 25.0, 25.6, 26.2, 26.7):   # summary cards arriving
    ping(tt, PENTA[int(tt * 7) % len(PENTA)], .05, pan=.5)
for tt in (30.0, 40.0, 46.0):
    whoosh(tt, .6, .34)
    impact(tt, .4)
for tt in (32.2, 34.0, 35.8, 36.6, 38.0, 38.8):   # translate passes
    ping(tt, PENTA[int(tt * 3) % len(PENTA)], .05, pan=-.4)
for tt in (48.0, 48.6, 49.2):                    # stat rings
    tone(tt, hz("A5"), .7, .06, attack=.01, decay=4, shape="tri")
riser(52.6, 54.0, .18)

# 54-59: five quick cuts, one hit each
for i, t in enumerate((54, 55, 56, 57, 58)):
    impact(t, .55)
    kick(t, 1.0)
    root, chord = PROG[i % 4]
    for nt in chord:
        tone(t, hz(nt) * 2, .7, .05, attack=.003, decay=3.5, shape="saw")
    whoosh(t, .3, .22)
    hat(t + .5, .12); clap(t + .5, .2)
riser(58.2, 59.0, .2)

# 59-64: end card, held chord, fade
impact(59.0, 1.0)
pad(59.0, ["A2", "E3", "A3", "C4", "E4", "B4"], 5.0, .06, attack=.05, release=3.5)
for i, nt in enumerate(("A5", "C6", "E6", "B5")):
    ping(59.2 + i * .25, hz(nt), .07, pan=(-.5 + i * .33))
ping(61.0, hz("E6"), .06)
ping(61.55, hz("A6"), .05)

# master: soft clip, normalize, short fade in/out
peak = 0.0
for buf in (L, R):
    for i in range(N):
        buf[i] = math.tanh(buf[i] * 1.1)
        peak = max(peak, abs(buf[i]))
scale = .89 / (peak or 1)
fade_in, fade_out = int(.02 * SR), int(.9 * SR)
out = bytearray()
pack = struct.Struct("<hh").pack
for i in range(N):
    g = scale * min(1.0, i / fade_in) * min(1.0, (N - i) / fade_out)
    out += pack(int(L[i] * g * 32767), int(R[i] * g * 32767))
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "soundtrack.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(out))
print("soundtrack written")
