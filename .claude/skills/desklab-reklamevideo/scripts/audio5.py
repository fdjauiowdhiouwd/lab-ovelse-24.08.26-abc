"""Score + sound design for GlowBar 'Change the Genre'. Three genres, each with its own music, cut hard at the genre switches."""
import json, os
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve, lfilter

D = os.path.dirname(os.path.abspath(__file__)); SR = 48000
import sys; VAR = sys.argv[1]; T = json.load(open(f'{D}/timings_{VAR}.json')); L = {l['id']: l for l in T['lines']}
DUR = T['duration']; N = int(DUR * SR) + SR
rng = np.random.default_rng(3)
mus = np.zeros((N, 2)); sfx = np.zeros((N, 2)); send = np.zeros((N, 2))
def tt(d): return np.arange(int(d * SR)) / SR
def place(buf, t0, sig, g=1.0, pan=0.0):
    i = int(t0 * SR)
    if sig.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4); sig = np.stack([sig * l, sig * r], 1) * np.sqrt(2)
    if i < 0: sig = sig[-i:]; i = 0
    j = min(N, i + len(sig)); buf[i:j] += sig[:j - i] * g
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x, axis=0)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x, axis=0)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x, axis=0)
def mtof(m): return 440 * 2 ** ((m - 69) / 12)
def noise(d): return rng.standard_normal(int(d * SR))
def env_ad(d, a, tau): t = tt(d); return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / tau)
def gate(sig, t0, t1, fade=.01):  # silence music outside [t0,t1]
    m = np.zeros(N); i0, i1 = int(t0 * SR), int(t1 * SR); m[i0:i1] = 1; f = int(fade * SR)
    if f: m[i0:i0 + f] = np.linspace(0, 1, f); m[max(i0, i1 - f):i1] = np.linspace(1, 0, min(f, i1 - i0))
    return sig * m[:, None]

# ---------- instruments ----------
def saw_pad(freqs, d, att=.4, rel=.5, cut=1800, det=8):
    t = tt(d + rel); s = np.zeros_like(t)
    for f in freqs:
        for c in (-det, 0, det):
            ff = f * 2 ** (c / 1200)
            for h in range(1, 9): s += np.sin(2 * np.pi * ff * h * t + h * 1.3) / h
    e = np.minimum(1, t / att) * np.where(t < d, 1, np.exp(-(t - d) / (rel / 3)))
    return lp(s * e, cut) / (len(freqs) * 6)
def epiano(f, d, a=.16):
    t = tt(d + .6); s = np.sin(2 * np.pi * f * t + .8 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t / .3))
    return s * np.exp(-t / .9) * np.minimum(1, t / .004) * np.where(t < d, 1, np.exp(-(t - d) / .15)) * a
def kick(a=.9):
    t = tt(.5); f = 42 + 95 * np.exp(-t / .03); ph = 2 * np.pi * np.cumsum(f) / SR
    return np.tanh(1.5 * np.sin(ph) * np.exp(-t / .2)) * a + noise(.5) * np.exp(-t / .003) * .2 * a
def clap(a=.35):
    t = tt(.4); e = np.exp(-t / .09)
    for k in (.008, .017, .026): e = e + .8 * np.exp(-np.abs(t - k) / .002)
    return bp(noise(.4) * e, 900, 4000) * a
def hat(a=.1, d=.03): t = tt(.2); return hp(noise(.2) * np.exp(-t / d), 7500) * a
def sub(f, d, a=.5): t = tt(d); return np.sin(2 * np.pi * f * t) * np.minimum(1, t / .01) * np.exp(-t / (d * .8)) * a
def boom(a=1., f0=55, tau=.6):
    t = tt(2.5); f = 26 + f0 * np.exp(-t / .2); ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t / tau) + lp(noise(2.5), 250) * np.exp(-t / .08) * .7) * a
def crash(a=.3, tau=.9): t = tt(3); return hp(noise(3) * np.exp(-t / tau), 4000) * a
def whoosh(d=.5, a=.3, f0=300, f1=3500):
    n = noise(d); y = np.zeros_like(n); s1 = s2 = 0.0
    for i in range(len(n)):
        x = i / len(n); fc = f0 + (f1 - f0) * np.sin(np.pi * x) ** 2; g = 2 * np.sin(np.pi * fc / SR)
        h = n[i] - s1 * .5 - s2; s1 += g * h; s2 += g * s1; y[i] = s1
    return y * np.sin(np.pi * np.linspace(0, 1, len(n))) ** 2 * a
def click(f=3200, a=.25, tau=.004): t = tt(.05); return (np.sin(2 * np.pi * f * t) * .6 + noise(.05) * .5) * np.exp(-t / tau) * a
def metal(f=1800, a=.3, tau=.25):
    t = tt(1.2); s = sum(np.sin(2 * np.pi * f * r * t) * np.exp(-t / (tau / (1 + k * .5))) / (1 + k) for k, r in enumerate([1, 2.76, 5.4, 8.9]))
    return s * a
def pop(f=900, a=.2):
    t = tt(.15); ph = 2 * np.pi * np.cumsum(f * (1 - .45 * np.minimum(1, t / .06))) / SR; return np.sin(ph) * np.exp(-t / .04) * a
def creak(d=.7, a=.25):
    t = tt(d); f = 140 + 60 * np.sin(2 * np.pi * 3 * t) + 40 * np.sin(2 * np.pi * 11 * t); ph = 2 * np.pi * np.cumsum(f) / SR
    pulses = (np.sin(ph) > .92).astype(float); return bp(pulses * noise(d) * 3 + np.sign(np.sin(ph)) * .2, 300, 2500) * np.sin(np.pi * t / d) * a


# ---- GlowBar song ad: version A (user's song) and version B (original, license-safe) ----
DUR = 18.5; N = int(DUR * SR) + SR
Bt = lambda k: .23 + .3945 * k
def shimmer(buf, t0, a=.05):
    for k, m in enumerate([84, 88, 91, 96]): place(buf, t0 + k * .05, metal(mtof(m) / 2.76, a, .5), pan=-.4 + k * .27)
def sfx_track():
    s = np.zeros((N, 2)); r = np.random.default_rng(2)
    def p(t0, sig, g=1., pan=0.): place_into(s, t0, sig, g, pan)
    for c, pn in ((0.83, -.5), (4.17, 0), (5.35, .3), (7.91, -.5), (8.50, 0), (10.47, .5), (11.66, 0)): p(c - .16, whoosh(.34, .28, 500, 6000), pan=pn)
    p(13.45, whoosh(.5, .18, 300, 3000))
    for c in (2.40, 9.88):
        p(c, click(2600, .55, .006)); p(c, boom(.45, 70, .3)); shimmer(s, c + .03, .055)
    t = tt(.2); z = np.sign(np.sin(2 * np.pi * 180 * t)) * (np.sin(2 * np.pi * 37 * t) > 0) * np.exp(-t / .08) * .25; p(7.30, hp(z + r.standard_normal(len(t)) * .15 * np.exp(-t / .05), 500))
    t = tt(.35); f = 420 * np.exp(-t / .1) + 70; ph = 2 * np.pi * np.cumsum(f) / SR; p(9.20, lp(np.sin(ph) * np.exp(-t / .15) * .4, 1500)); p(9.27, click(900, .35, .01))
    for tp, fq in ((13.68, 820), (14.28, 900), (14.86, 980), (15.7, 1060)): p(tp, pop(fq, .24))
    return s
def place_into(buf, t0, sig, g=1., pan=0.):
    global mus
    i = int(t0 * SR)
    if sig.ndim == 1:
        l, rr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4); sig = np.stack([sig * l, sig * rr], 1) * np.sqrt(2)
    j = min(len(buf), i + len(sig)); buf[i:j] += sig[:j - i] * g
S = sfx_track()
fade = np.ones(N); i0 = int((DUR - .7) * SR); fade[i0:] = np.linspace(1, 0, N - i0) ** 1.5; fade[int(DUR * SR):] = 0
# version A: user's song from 0:00
song, ssr = sf.read(f'{D}/song.wav'); song = song[:N]; song = np.pad(song, ((0, N - len(song)), (0, 0)))
A = song * .9 + S * .35
A = A * fade[:, None]; A = np.tanh(A[:int(DUR * SR)] * 1.05) / 1.05
sf.write(f'{D}/mix_A_song.wav', A.astype(np.float32), SR)
# version B: original synth-pop at the same tempo, drop at 2.40
M = np.zeros((N, 2))
prog = [[54, 57, 61], [50, 54, 57], [57, 61, 64], [52, 56, 59]]  # F#m D A E
k = 0; t = 0.23
while t < 2.40:  # moody intro arp
    ch = prog[(k // 8) % 4]; m = ch[k % 3] + 12; place_into(M, t, lp(epiano(mtof(m), .25, .07), 2500), pan=(-.3 if k % 2 else .3)); t += .3945 / 2; k += 1
place_into(M, 0, saw_pad([mtof(42), mtof(49)], 2.45, att=.4, cut=600) * 1.4)
tr = tt(1.3); place_into(M, 1.1, bp(noise(1.3), 1200, 8000) * (tr / 1.3) ** 3 * .3)
place_into(M, 2.40, boom(.8, 60, .4)); place_into(M, 2.40, crash(.3))
bk = 6
while Bt(bk) < DUR - .2:
    tb = Bt(bk); bar = (bk - 6) // 4; ch = prog[bar % 4]
    place_into(M, tb, kick(.8)); place_into(M, tb + .3945 / 2, hat(.08), pan=.3)
    if (bk - 6) % 2 == 1: place_into(M, tb, clap(.26))
    place_into(M, tb, lp(sub(mtof(ch[0] - 24), .36, .45), 260)); place_into(M, tb + .3945 / 2, lp(sub(mtof(ch[0] - 12), .17, .25), 400))
    if (bk - 6) % 4 == 0: place_into(M, tb, saw_pad([mtof(m) for m in ch], 1.5, att=.02, cut=3200) * 1.3)
    for e in range(2): place_into(M, tb + e * .197, epiano(mtof(ch[(bk * 2 + e) % 3] + 24), .18, .045), pan=(-.35 if e else .35))
    bk += 1
place_into(M, 18.0, boom(.5, 50, .5))
irt = tt(1.4); ir = np.stack([rng.standard_normal(len(irt)), rng.standard_normal(len(irt))], 1) * np.exp(-irt / .35)[:, None]; ir = lp(ir, 5000) * .04
M = M + np.stack([fftconvolve(M[:, c], ir[:, c])[:N] for c in range(2)], 1) * .5
M = M / (np.abs(M).max() + 1e-9) * .8
Bm = (M + S * .35) * fade[:, None]; Bm = np.tanh(Bm[:int(DUR * SR)] * 1.05) / 1.05
sf.write(f'{D}/mix_B_original.wav', Bm.astype(np.float32), SR); print('ok')
