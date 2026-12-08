"""Real-footage GlowBar edit: cleaned clips, beat-synced cuts, cinematic transitions and effects, end card."""
import cv2, numpy as np, subprocess, glob
W, H, FPS, DUR = 1080, 1920, 30, 18.5; NF = int(DUR * FPS)
B = lambda k: .23 + .3945 * k
def load(p):
    cap = cv2.VideoCapture(p); out = []
    while True:
        ok, f = cap.read()
        if not ok: break
        out.append(f)
    return out
CLIP = {1: load('in/c1.mp4'), 2: load('in/c2.mp4')}
END = [cv2.imread(f) for f in sorted(glob.glob('endf/e_*.jpg'))]
SEG = [(0.00, 0.83, 1, 0.00), (0.83, 2.40, 1, 1.50), (2.40, 4.17, 1, 5.00), (4.17, 5.35, 2, 2.95), (5.35, 7.33, 2, 5.00), (7.33, 7.91, 2, 8.00),
       (7.91, 8.50, 1, 7.00), (8.50, 9.29, 2, 7.00), (9.29, 9.88, 1, 3.50), (9.88, 10.47, 1, 9.00), (10.47, 11.66, 2, 9.60), (11.66, 13.62, 1, 8.00)]
TR = {0.83: 'whipL', 2.40: 'flash', 4.17: 'zoom', 5.35: 'whipU', 7.33: 'glitch', 7.91: 'whipL', 8.50: 'zoom', 9.29: 'dip', 9.88: 'flash', 10.47: 'whipR', 11.66: 'zoom', 13.62: 'end'}
clamp = lambda x, a=0., b=1.: min(b, max(a, x))
eIn = lambda x: x * x * x; eOut = lambda x: 1 - (1 - x) ** 3
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - .38 * np.clip(np.sqrt(((xx - W / 2) / (W * .75)) ** 2 + ((yy - H * .47) / (H * .72)) ** 2), 0, 1) ** 2)[..., None]
LEAK = np.exp(-(((xx - W * 1.05) / (W * .6)) ** 2 + ((yy - H * .15) / (H * .35)) ** 2))[..., None] * np.array([60, 140, 255], np.float32)  # warm (BGR)
LEAK2 = np.exp(-(((xx + W * .1) / (W * .5)) ** 2 + ((yy - H * .8) / (H * .3)) ** 2))[..., None] * np.array([180, 90, 255], np.float32)  # pink
def beat_pulse(t):
    k = np.floor((t - .23) / .3945); b = B(k); return .014 * np.exp(-(t - b) / .12) if t >= b else 0
def src_frame(si, t):
    o0, o1, src, s0 = SEG[si]; fr = CLIP[src]; idx = int(round((s0 + (t - o0)) * FPS)); return fr[max(0, min(len(fr) - 1, idx))]
def place(si, t, zoom=1., dx=0., dy=0.):
    """source frame -> 1080x1920 with Ken Burns, beat pulse and extra transform, in one warp."""
    o0, o1 = SEG[si][:2]; u = clamp((t - o0) / (o1 - o0)); f = src_frame(si, t)
    z = (1.0 + .05 * u + beat_pulse(t)) * zoom; s = 1.875 * z
    M = np.float32([[s, 0, W / 2 - s * f.shape[1] / 2 + dx], [0, s, H / 2 - s * f.shape[0] / 2 + dy]])
    return cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
def mblur(img, L, vertical=False):
    L = int(L) | 1
    if L < 3: return img
    k = np.zeros((L, L), np.float32); (k.__setitem__((slice(None), L // 2), 1) if vertical else k.__setitem__((L // 2, slice(None)), 1)); k /= L
    return cv2.filter2D(img, -1, k)
def zblur(img, amt, n=7):
    if amt < .01: return img
    acc = np.zeros(img.shape, np.float32)
    for i in range(n):
        s = 1 + amt * i / (n - 1); M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s); acc += cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REPLICATE)
    return (acc / n).astype(np.uint8)
def chroma(img, d):
    d = int(round(d))
    if d == 0: return img
    b, g, r = cv2.split(img); r = np.roll(r, d, axis=1); b = np.roll(b, -d, axis=1); return cv2.merge([b, g, r])
def bloom(img, strength, thr=170):
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
    br = np.clip(small - thr, 0, 255); br = cv2.GaussianBlur(br, (0, 0), 9) + cv2.GaussianBlur(br, (0, 0), 22)
    br = cv2.resize(br, (W, H), interpolation=cv2.INTER_LINEAR); return np.clip(img.astype(np.float32) + br * strength, 0, 255)
def finish(img, t, bl=.35, leak=0., ca=0., white=0., dark=0.):
    img = chroma(img, ca); f = bloom(img, bl)
    if leak > 0: f = f + LEAK * leak + LEAK2 * leak * .5
    f = f * VIG
    if white > 0: f = f * (1 - white) + 255 * white
    if dark > 0: f = f * (1 - dark)
    rng = np.random.default_rng(int(t * 1000)); f = f + rng.normal(0, 4.5, (H // 2, W // 2, 1)).repeat(2, 0).repeat(2, 1)
    return np.clip(f, 0, 255).astype(np.uint8)
def seg_at(t): return next(i for i, s in enumerate(SEG) if s[0] <= t < s[1]) if t < 13.62 else None
def frame(t):
    # nearest cut within its transition window
    for c, typ in TR.items():
        w = {'whipL': .1, 'whipR': .1, 'whipU': .1, 'zoom': .12, 'glitch': .1, 'flash': .0, 'dip': .1, 'end': .25}[typ]
        if c - w <= t < c + w and typ not in ('flash',):
            p = (t - (c - w)) / (2 * w); pi = seg_at(c - .001); ni = seg_at(c) if typ != 'end' else None
            if typ in ('whipL', 'whipR', 'whipU'):
                sgn = -1 if typ in ('whipL', 'whipU') else 1; vert = typ == 'whipU'
                if t < c: q = eIn(p * 2); off = sgn * q * (H if vert else W) * .85; img = place(pi, t, 1 + .08 * q, 0 if vert else off, off if vert else 0); img = mblur(img, 4 + 150 * q, vert)
                else: q = 1 - eOut((p - .5) * 2); off = -sgn * q * (H if vert else W) * .85; img = place(ni, t, 1 + .08 * q, 0 if vert else off, off if vert else 0); img = mblur(img, 4 + 150 * q, vert)
                return finish(img, t, ca=6 * (1 - abs(p - .5) * 2))
            if typ == 'zoom':
                if t < c: q = eIn(p * 2); img = zblur(place(pi, t, 1 + .7 * q), .35 * q)
                else: q = 1 - eOut((p - .5) * 2); img = zblur(place(ni, t, 1 + .7 * q), .35 * q)
                return finish(img, t, ca=8 * (1 - abs(p - .5) * 2), white=.25 * (1 - abs(p - .5) * 2))
            if typ == 'glitch':
                fi = int(t * FPS); use = pi if (t < c - .03 or (fi % 2 == 0 and t < c + .04)) else ni; img = place(use, t)
                rng = np.random.default_rng(fi); out = img.copy()
                for _ in range(9):
                    y0 = rng.integers(0, H - 80); hh = rng.integers(20, 160); sh = int(rng.integers(-90, 90)); out[y0:y0 + hh] = np.roll(img[y0:y0 + hh], sh, axis=1)
                return finish(out, t, ca=18, bl=.5)
            if typ == 'dip':
                if t < c: img = place(pi, t); return finish(img, t, dark=eIn(p * 2) * .95)
                q = (p - .5) * 2; fl = [.9, .3, .85, .2, .5, .1][min(5, int(q * 6))]; img = place(ni, t); return finish(img, t, dark=fl)
            if typ == 'end':
                e = END[0]
                if t < c: q = p * 2; img = cv2.GaussianBlur(zblur(place(pi, t, 1 + .3 * q), .25 * q), (0, 0), 1 + 22 * q); return finish(img, t, white=.15 * q)
                q = (p - .5) * 2; ei = END[min(len(END) - 1, int(round((t - 13.62) * FPS)))]; prev = cv2.GaussianBlur(place(seg_at(13.6), 13.6, 1.3), (0, 0), 23)
                return (ei.astype(np.float32) * q + prev.astype(np.float32) * (1 - q)).astype(np.uint8)
    if t >= 13.62: return END[min(len(END) - 1, int(round((t - 13.62) * FPS)))]
    si = seg_at(t); o0 = SEG[si][0]
    # light switches on: flash, bloom burst, chromatic punch, warm light leak, zoom punch
    if o0 in (2.40, 9.88):
        a = t - o0; k = np.exp(-a / .22); img = place(si, t, 1 + .14 * eIn(max(0, 1 - a / .35)))
        return finish(img, t, bl=.35 + 1.4 * k, leak=1.0 * np.exp(-a / .5), ca=14 * k, white=.85 * np.exp(-a / .07))
    if 2.40 - .25 <= t < 2.40:  # tension right before the switch: slow push + darken
        q = (t - 2.15) / .25; img = place(si, t, 1 + .06 * q); return finish(img, t, dark=.35 * q)
    return finish(place(si, t), t)
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p', 'fx_video.mp4'], stdin=subprocess.PIPE)
for i in range(NF):
    ff.stdin.write(frame(i / FPS).tobytes())
    if i % 90 == 0: print('frame', i, flush=True)
ff.stdin.close(); ff.wait(); print('done')
