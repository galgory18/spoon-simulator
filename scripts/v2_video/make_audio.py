#!/usr/bin/env python3
"""Synthesize a warm minimal ambient/piano bed (70s) + soft UI ticks at click moments."""
import json
import os

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SR = 48000
DUR = 70.0
N = int(SR * DUR)


def midi(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


# chord progression (MIDI notes) — 4 s per chord, 18 chords = 72 s (cut at 70 s)
PROG = [
    [53, 57, 60, 64],          # Fmaj7
    [52, 55, 59, 64],          # Cmaj7/E
    [50, 53, 57, 60, 64],      # Dm9
    [46, 50, 53, 57],          # Bbmaj7
    [41, 48, 53, 57, 60, 64],  # Fmaj9
    [45, 52, 57, 60],          # Am7
    [50, 53, 57, 60, 64],      # Dm9
    [43, 50, 55, 59, 62],      # G6/9
]
BAR = 4.0
N_BARS = 18

t_all = np.arange(N) / SR
mix = np.zeros((N, 2), dtype=np.float64)


def add(buf, start_s, sig_l, sig_r=None):
    i0 = int(round(start_s * SR))
    if sig_r is None:
        sig_r = sig_l
    n = len(sig_l)
    i1 = min(N, i0 + n)
    if i1 <= i0 or i0 < 0:
        return
    seg = i1 - i0
    buf[i0:i1, 0] += sig_l[:seg]
    buf[i0:i1, 1] += sig_r[:seg]


# ---------------- pads ----------------
for b in range(N_BARS):
    chord = PROG[b % len(PROG)]
    t0 = b * BAR - 0.35
    length = BAR + 1.5
    tt = np.arange(int(length * SR)) / SR
    env = np.ones_like(tt)
    att = int(0.9 * SR)
    rel = int(1.8 * SR)
    env[:att] = 0.5 - 0.5 * np.cos(np.pi * np.arange(att) / att)
    env[-rel:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(rel) / rel)
    L = np.zeros_like(tt)
    R = np.zeros_like(tt)
    for m in chord:
        f = midi(m)
        for side, det in ((0, 1.0006), (1, 0.9994)):
            vib = 1.0 + 0.0012 * np.sin(2 * np.pi * 0.17 * tt + m)
            ph = 2 * np.pi * f * det * tt * vib
            sig = np.zeros_like(tt)
            for k, a in ((1, 1.0), (2, 0.30), (3, 0.10), (4, 0.04)):
                sig += a * np.sin(k * ph + 0.3 * k + m)
            # slow swell
            sig *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.08 * tt + m * 0.7)
            if side == 0:
                L += sig
            else:
                R += sig
    amp = 0.030
    add(mix, t0, L * env * amp, R * env * amp)

# ---------------- soft piano arpeggio ----------------
rng = np.random.default_rng(7)
beat = 60.0 / 72.0
eighth = beat / 2.0
n_steps = int(DUR / eighth)
patterns = [
    [0, 2, 1, 3, 2, 4, 1, 3],
    [0, 1, 2, 3, 2, 1, 3, 2],
    [0, 2, 3, 1, 2, 3, 1, 2],
]
for s in range(n_steps):
    b = int(s * eighth / BAR)
    chord = PROG[b % len(PROG)]
    pat = patterns[b % len(patterns)]
    idx = pat[s % 8]
    note = chord[min(idx, len(chord) - 1)] + 12
    if s % 16 == 15:
        note += 12
    t = s * eighth + rng.uniform(-0.008, 0.008)
    if t < 0.0 or t > DUR - 0.4:
        continue
    f = midi(note)
    length = 1.6
    tt = np.arange(int(length * SR)) / SR
    a1 = 0.70 + 0.18 * np.sin(s * 0.9) + rng.uniform(-0.06, 0.06)
    sig = (np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.42)
           + 0.34 * np.sin(2 * np.pi * 2 * f * tt + 0.2) * np.exp(-tt / 0.22)
           + 0.11 * np.sin(2 * np.pi * 3 * f * tt + 0.5) * np.exp(-tt / 0.12)
           + 0.05 * np.sin(2 * np.pi * 4.02 * f * tt) * np.exp(-tt / 0.07))
    # tiny attack click-free
    att = int(0.006 * SR)
    sig[:att] *= np.linspace(0, 1, att)
    pan = 0.5 + 0.22 * np.sin(s * 0.7)
    amp = 0.085 * a1
    add(mix, t, sig * amp * (1 - pan) * 1.4, sig * amp * pan * 1.4)

# ---------------- soft bass ----------------
for b in range(N_BARS):
    chord = PROG[b % len(PROG)]
    root = min(chord) - 24
    if root < 33:
        root += 12
    f = midi(root)
    length = BAR + 0.6
    tt = np.arange(int(length * SR)) / SR
    env = np.ones_like(tt)
    att = int(0.35 * SR)
    rel = int(1.1 * SR)
    env[:att] = np.linspace(0, 1, att)
    env[-rel:] *= np.linspace(1, 0, rel)
    sig = np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt)
    add(mix, b * BAR, sig * env * 0.055, sig * env * 0.055)

# ---------------- reverb ----------------
ir_len = int(2.4 * SR)
ti = np.arange(ir_len) / SR
b_, a_ = signal.butter(2, 4200 / (SR / 2), "low")
warm = np.random.default_rng(11).standard_normal(ir_len)
warm = signal.lfilter(b_, a_, warm)
ir_l = warm * np.exp(-ti / 0.55)
ir_r = np.roll(warm, 37) * np.exp(-ti / 0.55)
ir_l /= np.sqrt(np.sum(ir_l ** 2))
ir_r /= np.sqrt(np.sum(ir_r ** 2))
wet_l = signal.fftconvolve(mix[:, 0], ir_l)[:N]
wet_r = signal.fftconvolve(mix[:, 1], ir_r)[:N]
mix[:, 0] = mix[:, 0] * 0.85 + wet_l * 0.24
mix[:, 1] = mix[:, 1] * 0.85 + wet_r * 0.24

# ---------------- UI ticks at click moments ----------------
rec = json.load(open(os.path.join(ROOT, "desktop", "record.json"), encoding="utf-8"))
click_names = {"click_strategy_div", "click_strategy_ai", "click_scenario_up", "click_scenario_down",
               "click_scenario_flat", "click_compare_pure", "click_compare_strategy"}
tick_times = [e["t"] for e in rec["events"] if e["name"] in click_names]
print("tick times:", tick_times)
for ct in tick_times:
    tt = np.arange(int(0.12 * SR)) / SR
    tick = (0.6 * np.sin(2 * np.pi * 1320 * tt) * np.exp(-tt / 0.022)
            + 0.35 * np.sin(2 * np.pi * 660 * tt) * np.exp(-tt / 0.035)
            + 0.25 * np.sin(2 * np.pi * 180 * tt) * np.exp(-tt / 0.05))
    att = int(0.0015 * SR)
    tick[:att] *= np.linspace(0, 1, att)
    add(mix, ct, tick * 0.14, tick * 0.14)

# ---------------- master ----------------
b_hp, a_hp = signal.butter(2, 32 / (SR / 2), "high")
mix[:, 0] = signal.lfilter(b_hp, a_hp, mix[:, 0])
mix[:, 1] = signal.lfilter(b_hp, a_hp, mix[:, 1])
# fades
fi = int(0.8 * SR)
fo = int(2.4 * SR)
mix[:fi] *= np.linspace(0, 1, fi)[:, None] ** 1.5
mix[-fo:] *= (0.5 + 0.5 * np.cos(np.pi * np.linspace(0, 1, fo)))[:, None]
peak = np.max(np.abs(mix))
mix = mix / peak * 0.62
print("raw peak", round(float(peak), 4), "rms dBFS", round(float(20 * np.log10(np.sqrt(np.mean(mix ** 2)))), 2))
wavfile.write(os.path.join(ROOT, "bgm_raw.wav"), SR, (mix * 32767).astype(np.int16))
print("wrote bgm_raw.wav")
