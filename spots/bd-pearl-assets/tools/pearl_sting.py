"""Pearl logo sting, built in code from the real logo: a pearl grows layer by layer.

A single pearl appears, opens into the small ring, and the middle and outer rings grow out of the same
point at the foot of the mark (the three rings of the logo share that point), like layers of nacre.
The mark eases into its place in the lockup, PEARL resolves letter by letter, the address fades in
under it and a soft sheen crosses the mark. The geometry is measured from the supplied logo
(rings tangent at the foot, radii 81.5, 143 and 204, stroke 32, in logo pixels) and the last 1.5 s
is the supplied logo itself, composited, so the end frame is exact.

Run from the repo root:  python3 spots/bd-pearl-assets/tools/pearl_sting.py [16x9|9x16|1x1 ...] [--strip]
Writes spots/bd-pearl-assets/out/pearl-sting/pearl-sting-<aspect>.mp4 (25 fps, 5 s, yuv420p, silent).
"""
import os, sys, subprocess, shutil
import numpy as np, cv2
import json, tempfile

A = 'spots/bd-pearl-assets'
FF = shutil.which('ffmpeg')
FPS, DUR = 25, 5.0
LOGO = cv2.imread('spots/pearl-interview/brand/pearl-logo-on-dark.png', cv2.IMREAD_UNCHANGED).astype(np.float32)
BLUSH = np.array([0xAE, 0xB8, 0xD2], np.float32)     # BGR of #D2B8AE
WHITE = np.array([255, 255, 255], np.float32)
G0, G1 = np.array([0x62, 0x1E, 0x3A], np.float32), np.array([0x2B, 0x0A, 0x17], np.float32)   # #3A1E62 -> #170A2B
FOOT = np.array([222.5, 453.5])                    # shared foot of the three rings, logo px
RADII, STROKE = [81.5, 143.0, 204.0], 32.0
WORD_X0 = 540                                      # the wordmark starts right of this column

def cl(x): return float(np.clip(x, 0, 1))
def ph(t, a, b): return cl((t - a) / (b - a))
def eout(x): x = cl(x); return 1 - (1 - x) ** 3
def eio(x): x = cl(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def back(x, s=1.6): x = cl(x); return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2

def layout(aspect):
    W, H = {'16x9': (1920, 1080), '9x16': (1080, 1920), '1x1': (1080, 1080)}[aspect]
    s = {'16x9': 1000 / 1507, '9x16': 900 / 1507, '1x1': 860 / 1507}[aspect]
    lx, ly = (W - 1507 * s) / 2, (H - 493 * s) / 2 - (40 if aspect == '16x9' else 80)
    return W, H, s, lx, ly

def ground(W, H):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W * .32) / (W * .8)) ** 2 + ((yy - H * .4) / (H * .9)) ** 2)
    u = np.clip(d / 1.0, 0, 1)[..., None]
    mid = np.array([0x47, 0x13, 0x28], np.float32)   # #281347, the brand ground
    col = np.where(u < .55, G0 + (mid - G0) * (u / .55), mid + (G1 - mid) * ((u - .55) / .45))
    return col, yy, xx

def text_layer(W, H, s, lx, ly, aspect):
    """the address under the lockup, Jost Light, rendered by design.mjs, as an alpha mask"""
    tmp = tempfile.mkdtemp()
    size = round(493 * s * (.15 if aspect == '16x9' else .17))
    job = [dict(kind='text', brand='pearl', aspect=aspect, text='pearlwealth.com.au', size=size,
                y=round(ly + 493 * s + (60 if aspect == '16x9' else 80)), out=f'{tmp}/url.png')]
    json.dump(job, open(f'{tmp}/j.json', 'w'))
    subprocess.run(['node', f'{A}/tools/design.mjs', f'{tmp}/j.json'], check=True, capture_output=True)
    return cv2.imread(f'{tmp}/url.png', cv2.IMREAD_UNCHANGED)[..., 3:].astype(np.float32) / 255

def render(aspect, strip=False):
    W, H, s, lx, ly = layout(aspect)
    bg, yy, xx = ground(W, H)
    # the supplied logo placed at its final spot
    M = np.float32([[s, 0, lx], [0, s, ly]])
    logo = cv2.warpAffine(LOGO, M, (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    la = logo[..., 3:] / 255
    word_a = la.copy(); word_a[:, :int(lx + WORD_X0 * s)] = 0
    mark_final_cx = lx + FOOT[0] * s
    # letter columns of the wordmark (for the staggered reveal)
    cols = np.nonzero(LOGO[:, WORD_X0:, 3].max(0) > 20)[0] + WORD_X0
    runs, st = [], cols[0]
    for a, b in zip(cols[:-1], cols[1:]):
        if b - a > 15: runs.append((st, a)); st = b
    runs.append((st, cols[-1]))
    url = text_layer(W, H, s, lx, ly, aspect)

    def frame(t):
        img = bg.copy()
        # mark position: centred alone, then eases left into the lockup
        slide = eio(ph(t, 2.25, 3.05))
        centred = W / 2
        cx = centred + (mark_final_cx - centred) * slide
        z = 1 + 0.7 * (1 - slide)                       # the mark grows large on its own, then settles to lockup size
        mcy = ly + (FOOT[1] - RADII[2]) * s             # mark centre height in the lockup
        foot = np.array([cx, mcy + RADII[2] * s * z])
        alpha = np.zeros((H, W), np.float32)
        sheen = np.zeros((H, W), np.float32)
        # 1) the pearl: a disc that appears and opens into the small ring
        p = back(ph(t, 0.15, 0.75))
        open_ = eout(ph(t, 0.7, 1.25))
        R = [RADII[0] * (0.42 + 0.58 * eout(ph(t, 0.55, 1.25))),
             RADII[1] * eout(ph(t, 0.95, 1.85)),
             RADII[2] * eout(ph(t, 1.35, 2.25))]
        for k, r in enumerate(R):
            rr = r * s * z
            if rr < 0.5: continue
            c = foot - np.array([0, rr])
            d = np.sqrt((xx - c[0]) ** 2 + (yy - c[1]) ** 2)
            if k == 0:
                w_out = rr * p
                inner = (rr - STROKE * s * z) * open_
                a = np.clip(w_out - d + 0.5, 0, 1) * np.clip(d - inner + 0.5, 0, 1)
            else:
                st_ = min(STROKE * s * z, rr * .5)
                a = np.clip(rr - d + 0.5, 0, 1) * np.clip(d - (rr - st_) + 0.5, 0, 1)
            alpha = np.maximum(alpha, a)
        # sheen: a soft highlight that travels round the rings while they grow, then a sweep at the end
        ang = np.arctan2(yy - (foot[1] - RADII[2] * s * z), xx - foot[0])
        sweep_ang = -2.6 + 3.2 * eio(ph(t, 0.3, 2.6))
        sheen += np.exp(-((ang - sweep_ang) / .5) ** 2) * .45 * (1 - ph(t, 2.4, 2.8))
        u = ph(t, 3.6, 4.5)
        if 0 < u < 1:
            pos = -400 + (W + 800) * eio(u)
            sheen += np.exp(-(((xx + .4 * yy) - pos) / 90) ** 2) * .5
        col = BLUSH + (WHITE - BLUSH) * np.clip(sheen, 0, 1)[..., None] * .6
        img = img * (1 - alpha[..., None]) + col * alpha[..., None]
        # 2) PEARL, letter by letter, rising a few pixels into place
        for i, (a0, a1) in enumerate(runs):
            v = eout(ph(t, 2.6 + i * 0.09, 3.05 + i * 0.09))
            if v <= 0: continue
            x0, x1 = int(lx + (a0 - 6) * s), int(lx + (a1 + 6) * s) + 1
            m = np.zeros((H, W, 1), np.float32); m[:, x0:x1] = word_a[:, x0:x1]
            dy = (1 - v) * 18 * s
            m = np.roll(m, int(round(dy)), axis=0) if dy >= .5 else m
            img = img * (1 - m * v) + WHITE * m * v
        # 3) the address
        v = eout(ph(t, 3.35, 3.95))
        if v > 0: img = img * (1 - url * v * .92) + WHITE * url * v * .92
        # 4) lock to the supplied logo (same geometry, so the change is invisible)
        k = ph(t, 3.25, 3.5)
        if k > 0:
            locked = bg * (1 - la) + logo[..., :3] * la
            if 0 < u < 1:
                pos = -400 + (W + 800) * eio(u)
                sh = np.exp(-(((xx + .4 * yy) - pos) / 90) ** 2)[..., None] * .5
                locked = locked + (WHITE - locked) * sh * la * .6
            v2 = eout(ph(t, 3.35, 3.95))
            locked = locked * (1 - url * v2 * .92) + WHITE * url * v2 * .92
            img = img * (1 - k) + locked * k
        return np.clip(img, 0, 255).astype(np.uint8)

    od = f'{A}/out/pearl-sting'; os.makedirs(od, exist_ok=True)
    if '--frames' in sys.argv:
        for t in (1.0, 1.9, 4.9): cv2.imwrite(f'{od}/frame-{aspect}-{t}.png', frame(t))
        return
    if strip:
        ts = [0.3, 0.7, 1.1, 1.5, 1.9, 2.4, 2.8, 3.1, 3.6, 4.1, 4.9]
        tiles = [cv2.resize(frame(t), None, fx=360 / H, fy=360 / H) for t in ts]
        cv2.imwrite(f'{od}/strip-{aspect}.png', np.hstack(tiles)); return
    out = f'{od}/pearl-sting-{aspect}.mp4'
    p = subprocess.Popen([FF, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for n in range(int(DUR * FPS)):
        p.stdin.write(frame(n / FPS).tobytes())
    p.stdin.close(); p.wait()
    print('wrote', out)

if __name__ == '__main__':
    asp = [a for a in sys.argv[1:] if not a.startswith('--')] or ['16x9', '9x16']
    for a in asp: render(a, '--strip' in sys.argv)
