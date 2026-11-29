"""Silent, seamless website hero loops for Brightday and Pearl (16:9 and 9:16).

bd-hero-loop     the on-set portraits of Andrew, slow push-ins with long dissolves; the last dissolves
                 back into the first so the loop has no seam. A soft navy fall-off on the left (top on
                 9:16) keeps a headline over it readable.
pearl-hero-loop  the three rings of the Pearl mark, large and off to one side, breathing slowly while a
                 sheen travels round them once per loop. Periodic, so the loop has no seam.

Run from the repo root:  python3 spots/bd-pearl-assets/tools/hero.py
Writes spots/bd-pearl-assets/out/hero/<name>-<aspect>.mp4 (25 fps, yuv420p, no audio track).
"""
import os, subprocess, shutil
import numpy as np, cv2

A = 'spots/bd-pearl-assets'
FF = shutil.which('ffmpeg'); FPS = 25
OD = f'{A}/out/hero'; os.makedirs(OD, exist_ok=True)
SIZE = {'16x9': (1920, 1080), '9x16': (1080, 1920)}

def writer(path, W, H):
    return subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                             '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', path], stdin=subprocess.PIPE)

def push(im, W, H, cx, cy, z):
    sh, sw = im.shape[:2]
    sc = max(W / sw, H / sh) * z
    x0 = min(max(cx * sw - W / sc / 2, 0), sw - W / sc); y0 = min(max(cy * sh - H / sc / 2, 0), sh - H / sc)
    return cv2.warpAffine(im, np.float32([[sc, 0, -x0 * sc], [0, sc, -y0 * sc]]), (W, H), flags=cv2.INTER_AREA).astype(np.float32)

def bd(aspect):
    W, H = SIZE[aspect]
    shots = [('pearl/DSC05356.JPG', .52, .42), ('pearl/DSC05362.JPG', .5, .36), ('pearl/DSC05349.JPG', .55, .45)]
    ims = [cv2.imread(f'{A}/src/bts/{f}') for f, *_ in shots]
    hold, xf = 4.0, 1.2                      # each shot 4 s on screen plus 1.2 s dissolves
    seg = hold + xf; total = seg * len(shots)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xx / W) if aspect == '16x9' else (yy / H)
    fall = np.clip(1 - (u - .08) / .52, 0, 1) ** 1.3 * .86
    navy = np.array([0x5A, 0x35, 0x13], np.float32)
    p = writer(f'{OD}/bd-hero-loop-{aspect}.mp4', W, H)
    n = int(round(total * FPS))
    for k in range(n):
        t = k / FPS
        def shot(i, tt):                     # tt = time since this shot began (can exceed seg during its fade-out)
            f, cx, cy = shots[i % len(shots)]
            wide = aspect == '16x9'
            z = (1.4 if wide else 1.0) + .07 * (tt / (seg + xf))
            return push(ims[i % len(shots)], W, H, cx - (.15 if wide else 0), cy, z)   # 16:9: Andrew on the right third
        i = int(t // seg); tt = t - i * seg
        fr = shot(i, tt + xf)
        if tt < xf:                          # dissolve from the previous shot (shot -1 wraps to the last: seamless)
            w = tt / xf; w = w * w * (3 - 2 * w)
            fr = shot(i - 1, tt + seg + xf) * (1 - w) + fr * w
        fr = fr * (1 - fall[..., None]) + navy * fall[..., None]
        p.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()

def pearl(aspect):
    W, H = SIZE[aspect]
    total = 10.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g0, mid, g1 = np.array([0x62, 0x1E, 0x3A], np.float32), np.array([0x47, 0x13, 0x28], np.float32), np.array([0x2B, 0x0A, 0x17], np.float32)
    u = np.clip(np.sqrt(((xx - W * .3) / (W * .9)) ** 2 + ((yy - H * .4) / (H * .9)) ** 2), 0, 1)[..., None]
    bg = np.where(u < .55, g0 + (mid - g0) * (u / .55), mid + (g1 - mid) * ((u - .55) / .45))
    blush, white = np.array([0xAE, 0xB8, 0xD2], np.float32), np.array([255, 255, 255], np.float32)
    s = (H * 1.25 / 408) if aspect == '16x9' else (W * 1.15 / 408)          # outer ring diameter 408 logo px
    foot = np.array([W * .74, H * .5 + 204 * s]) if aspect == '16x9' else np.array([W * .62, H * .66 + 204 * s])
    radii, stroke = [81.5, 143.0, 204.0], 32.0
    p = writer(f'{OD}/pearl-hero-loop-{aspect}.mp4', W, H)
    n = int(total * FPS)
    for k in range(n):
        ph = 2 * np.pi * k / n
        alpha = np.zeros((H, W), np.float32)
        for j, r in enumerate(radii):
            br = 1 + .012 * np.sin(ph + j * 2.1)              # each ring breathes a little, out of step
            rr = r * s * br; c = foot - [0, rr]
            d = np.sqrt((xx - c[0]) ** 2 + (yy - c[1]) ** 2)
            alpha = np.maximum(alpha, np.clip(rr - d + .5, 0, 1) * np.clip(d - (rr - stroke * s) + .5, 0, 1))
        ang = np.arctan2(yy - (foot[1] - 204 * s), xx - foot[0])
        da = np.angle(np.exp(1j * (ang - (ph - np.pi))))
        sheen = np.exp(-(da / .45) ** 2) * .5
        col = blush + (white - blush) * sheen[..., None] * .6
        a = alpha[..., None] * .22                            # quiet: a texture behind the headline, not a logo
        fr = bg * (1 - a) + col * a
        p.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()

if __name__ == '__main__':
    import sys
    for a in ('16x9', '9x16'):
        if 'pearl' not in sys.argv[1:]: bd(a)
        if 'bd' not in sys.argv[1:]: pearl(a)
        print('hero loops', a)
