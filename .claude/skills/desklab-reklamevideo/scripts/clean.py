"""Remove TikTok watermarks + burned-in captions from the source clips by inpainting only the glyph pixels."""
import cv2, numpy as np, sys, subprocess
def regions(src, t):
    R = []
    if src == 1:
        R.append((196, 482, 186, 60))                      # "this is bad / good"
        if t < 4.95: R.append((2, 452, 166, 104))          # watermark left
        if t > 4.75: R.append((392, 620, 184, 196))        # watermark right
    else:
        if t < 7.15: R.append((96, 268, 382, 66))          # "Before Light Bar VS ..."
        if t < 4.95: R.append((2, 448, 160, 118))          # watermark left
        if t > 4.25: R.append((446, 728, 130, 162))        # watermark right
    return R
def glyph_mask(img, box):
    x, y, w, h = box; roi = img[y:y + h, x:x + w]; g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, k)                  # thin bright strokes (white text)
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, k)                # thin dark outlines/shadows
    col = ((hsv[..., 1] > 110) & (hsv[..., 2] > 120)).astype(np.uint8) * 255   # cyan/red TikTok logo
    m = ((th > 38) | (bh > 55)).astype(np.uint8) * 255 | col
    m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=2)
    full = np.zeros(img.shape[:2], np.uint8); full[y:y + h, x:x + w] = m; return full
def caption_mask(img, src):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); full = np.zeros(g.shape, np.uint8)
    if src == 1:   # thin white serif text on dark waves
        x, y, w, h = 196, 486, 186, 50; r = g[y:y + h, x:x + w]; med = cv2.medianBlur(r, 21)
        m = ((r > 150) & (r.astype(int) - med.astype(int) > 45)).astype(np.uint8) * 255
        m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=1)
    else:          # bold white text, black outline, on light wallpaper
        x, y, w, h = 96, 266, 384, 70; r = g[y:y + h, x:x + w]
        dark = (r < 95).astype(np.uint8) * 255; dark = cv2.dilate(dark, np.ones((3, 3), np.uint8), iterations=1)
        cl = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        ff = cl.copy(); hh, ww = ff.shape; mm = np.zeros((hh + 2, ww + 2), np.uint8); cv2.floodFill(ff, mm, (0, 0), 255); holes = cv2.bitwise_not(ff)
        m = cv2.dilate(cl | holes, np.ones((3, 3), np.uint8), iterations=1)
    full[y:y + h, x:x + w] = m; return full
def run(src, out):
    cap = cv2.VideoCapture(f'in/v{src}.mp4'); fps = cap.get(cv2.CAP_PROP_FPS); W = int(cap.get(3)); H = int(cap.get(4))
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', '10', '-preset', 'medium', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    i = 0
    while True:
        ok, f = cap.read()
        if not ok: break
        t = i / fps; m = np.zeros(f.shape[:2], np.uint8)
        for b in regions(src, t)[1:] if (src == 1 or t < 7.15) else regions(src, t): m |= glyph_mask(f, b)
        if m.any(): f = cv2.inpaint(f, m, 4, cv2.INPAINT_TELEA)
        if src == 1 or t < 7.15:
            cm = caption_mask(f, src)
            if cm.any():
                f = cv2.inpaint(f, cm, 3 if src == 1 else 7, cv2.INPAINT_TELEA)
                if src == 2:   # put back film-like texture so the filled area does not look smudged
                    rngn = np.random.default_rng(i); nz = rngn.normal(0, 7, f.shape[:2]).astype(np.float32); nz = cv2.GaussianBlur(nz, (0, 0), .8)
                    soft = cv2.GaussianBlur(cm.astype(np.float32) / 255, (0, 0), 3)[..., None]
                    f = np.clip(f.astype(np.float32) + nz[..., None] * soft, 0, 255).astype(np.uint8)
        ff.stdin.write(f.tobytes()); i += 1
    ff.stdin.close(); ff.wait(); print(out, i, 'frames')
if __name__ == '__main__':
    run(1, 'in/c1.mp4'); run(2, 'in/c2.mp4')
