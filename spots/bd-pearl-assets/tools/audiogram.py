"""Audiograms: the founder's voice with a live waveform, a round portrait and word-by-word captions.

For feeds where people scroll with the sound off but stop for type, and for LinkedIn and podcasts.
Run from the repo root:  python3 spots/bd-pearl-assets/tools/audiogram.py
Writes spots/bd-pearl-assets/out/audiograms/<name>-<aspect>.mp4 (1:1 and 9:16, 25 fps, -14 LUFS).
"""
import json, os, subprocess, sys, tempfile
import numpy as np, cv2
sys.path.insert(0, 'spots/bd-pearl-assets/tools')
import build as B

A = B.A; FF = B.FF; FPS, SR = B.FPS, B.SR
B.SIZE['1x1'] = (1080, 1080)
B.CAP['1x1'] = (60, 200, 26)
B.CAP['9x16a'] = (66, 430, 24)

PIECES = [
    dict(name='bd-audiogram-seven-decisions', brand='brightday', src='andrew-sevensteps',
         parts=[[25.64, 32.06], [33.70, 38.24], [39.00, 43.00]], fix=[['Bright Day', 'Brightday']],
         portrait=('spots/bd-pearl-assets/src/bts/pearl/DSC05362.JPG', .5, .29, .165),
         who='Andrew Ludekens  ·  Owner, Brightday', ring=(0x7A, 0x15, 0xF5), ground=((0x5A, 0x35, 0x13), (0x40, 0x23, 0x0B))),
    dict(name='pearl-audiogram-string-of-pearls', brand='pearl', src='andrew-pearls',
         parts=[[0.0, 4.5], [4.9, 10.75], [11.74, 15.9]], fix=[],
         portrait=('frame:andrew-pearls:4.55', .5, .40, .17),
         who='Andrew Ludekens  ·  Founder, Pearl', ring=(0xAE, 0xB8, 0xD2), ground=((0x47, 0x13, 0x28), (0x2B, 0x0A, 0x17))),
]

def portrait(spec, size):
    path, cx, cy, frac = spec
    if path.startswith('frame:'):
        _, src, t = path.split(':'); c = cv2.VideoCapture(f'{A}/src/{src}.mp4'); c.set(cv2.CAP_PROP_POS_MSEC, float(t) * 1000); im = c.read()[1]
    else: im = cv2.imread(path)
    h, w = im.shape[:2]; r = int(frac * w)
    x0, y0 = int(cx * w - r), int(cy * h - r)
    crop = im[max(y0, 0):y0 + 2 * r, max(x0, 0):x0 + 2 * r]
    crop = cv2.resize(crop, (size, size), interpolation=cv2.INTER_AREA)
    yy, xx = np.mgrid[0:size, 0:size]; d = np.sqrt((xx - size / 2 + .5) ** 2 + (yy - size / 2 + .5) ** 2)
    return crop.astype(np.float32), np.clip(size / 2 - d, 0, 1)[..., None].astype(np.float32)

def render(p, aspect):
    W, H = B.SIZE[aspect]
    tmp = tempfile.mkdtemp()
    # sound: the parts, snapped to quiet points, 12 ms ramps
    wavs, caps, t = [], [], 0.0
    for k, (t0, t1) in enumerate(p['parts']):
        a, b = B.snap(p['src'], t0, t1); d = b - a
        out = f'{tmp}/{k}.wav'
        B.run([FF, '-y', '-ss', f'{a:.4f}', '-t', f'{d:.4f}', '-i', f'{A}/src/{p["src"]}.mp4', '-vn', '-ac', '2', '-ar', str(SR),
               '-af', f'afade=t=in:d=0.012,afade=t=out:st={d - .012:.4f}:d=0.012', out])
        wavs.append(out)
        for n, w in enumerate(B.tokens(p['src'], a, b, p['fix'])):
            caps.append(dict(w=w['w'], s=max(w['s'], a) - a + t, e=min(w['e'], b) - a + t, brk=n == 0))
        t += d
    tail = 1.6
    lst = f'{tmp}/a.txt'; open(lst, 'w').write(''.join(f"file '{w}'\n" for w in wavs))
    voice = f'{tmp}/voice.wav'
    B.run([FF, '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-af', f'apad=pad_dur={tail}', '-c:a', 'pcm_s16le', voice])
    total = t + tail
    x = B.pcm(voice, 0, total)
    # picture
    g0, g1 = np.array(p['ground'][0], np.float32), np.array(p['ground'][1], np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = np.clip(np.sqrt(((xx - W * .5) / W) ** 2 + ((yy - H * .3) / H) ** 2) * 1.6, 0, 1)[..., None]
    bg = g0 * (1 - u) + g1 * u
    ps = 420 if aspect == '1x1' else 520
    py = 110 if aspect == '1x1' else 330
    pim, pa = portrait(p['portrait'], ps)
    px = (W - ps) // 2
    ring = np.array(p['ring'], np.float32)
    logo = cv2.imread('spots/brightday-every-stage/brand/brightday-logo-white-on-transparent.webp' if p['brand'] == 'brightday'
                      else 'spots/pearl-interview/brand/pearl-logo-on-dark.png', cv2.IMREAD_UNCHANGED).astype(np.float32)
    lh = 58 if p['brand'] == 'brightday' else 64
    logo = cv2.resize(logo, (int(logo.shape[1] * lh / logo.shape[0]), lh), interpolation=cv2.INTER_AREA)
    ly = H - 120 - lh if aspect == '9x16' else H - 70 - lh
    lx = (W - logo.shape[1]) // 2
    base = bg.copy()
    sl = base[ly:ly + lh, lx:lx + logo.shape[1]]; la = logo[..., 3:] / 255
    base[ly:ly + lh, lx:lx + logo.shape[1]] = sl * (1 - la) + logo[..., :3] * la
    # name line under the portrait, drawn by design.mjs
    job = [dict(kind='text', brand=p['brand'], aspect=aspect if aspect != '1x1' else '1x1', text=p['who'], size=26, spacing='.08em',
                y=py + ps + 34, out=f'{tmp}/who.png', color='rgba(255,255,255,.8)', weight=400)]
    json.dump(job, open(f'{tmp}/j.json', 'w')); B.run(['node', f'{A}/tools/design.mjs', f'{tmp}/j.json'])
    who = cv2.imread(f'{tmp}/who.png', cv2.IMREAD_UNCHANGED).astype(np.float32)
    base = base * (1 - who[..., 3:] / 255) + who[..., :3] * (who[..., 3:] / 255)
    # waveform: 48 bars either side of centre under the name, driven by the voice envelope
    nb, bw, gap = 41, 10, 8
    wy = py + ps + 150 if aspect == '9x16' else py + ps + 115
    hop = SR // FPS
    x = np.pad(x, (0, max(0, int(total * SR) + hop - len(x))))
    env = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(int(total * FPS))])
    env = env / (np.percentile(env, 97) + 1e-9)
    vp = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', f'{tmp}/pic.mov'], stdin=subprocess.PIPE)
    rng = np.random.default_rng(3)
    shape = np.exp(-np.linspace(-1.6, 1.6, nb) ** 2) * .75 + .25
    jitter = rng.uniform(.55, 1.0, (int(total * FPS) + 2, nb))
    sm = np.zeros(nb)
    for n in range(int(total * FPS)):
        f = base.copy()
        e = min(env[n], 1.4)
        pulse = 1 + .035 * e
        # portrait with a ring that breathes with the voice
        rs = int(ps * pulse) | 1; off = (rs - ps) // 2
        cy0, cx0 = py + ps // 2, px + ps // 2
        rr = np.sqrt((xx[cy0 - rs // 2 - 12:cy0 + rs // 2 + 12, cx0 - rs // 2 - 12:cx0 + rs // 2 + 12] - cx0) ** 2 +
                     (yy[cy0 - rs // 2 - 12:cy0 + rs // 2 + 12, cx0 - rs // 2 - 12:cx0 + rs // 2 + 12] - cy0) ** 2)
        ringa = np.clip(1 - np.abs(rr - (rs / 2 + 4)) / 3.5, 0, 1)[..., None] * (.55 + .45 * min(e, 1))
        reg = f[cy0 - rs // 2 - 12:cy0 + rs // 2 + 12, cx0 - rs // 2 - 12:cx0 + rs // 2 + 12]
        f[cy0 - rs // 2 - 12:cy0 + rs // 2 + 12, cx0 - rs // 2 - 12:cx0 + rs // 2 + 12] = reg * (1 - ringa) + ring * ringa
        reg = f[py:py + ps, px:px + ps]
        f[py:py + ps, px:px + ps] = reg * (1 - pa) + pim * pa
        target = shape * jitter[n] * e
        sm = sm * .45 + target * .55
        x0 = (W - (nb * bw + (nb - 1) * gap)) // 2
        for i in range(nb):
            hgt = int(6 + sm[i] * 120)
            xi = x0 + i * (bw + gap)
            cv2.rectangle(f, (xi, wy - hgt // 2), (xi + bw - 1, wy + hgt // 2), tuple(int(c) for c in ring), -1, lineType=cv2.LINE_AA)
        vp.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    vp.stdin.close(); vp.wait()
    # captions over the lower part, the builder's chunking and karaoke style
    lines = [[c, [c[0]['s'], c[-1]['e'] + .12]] for c in B.chunks(caps, B.CAP[aspect if aspect == '1x1' else '9x16a'][2])]
    for k in range(len(lines) - 1):
        if lines[k + 1][1][0] - lines[k][1][1] < .45: lines[k][1][1] = lines[k + 1][1][0]
    key = aspect if aspect == '1x1' else '9x16a'
    B.SIZE[key] = (W, H)
    ass = f'{tmp}/c.ass'; B.write_ass(ass, key, p['brand'], lines)
    mixed = f'{tmp}/mix.mov'
    B.run([FF, '-y', '-i', f'{tmp}/pic.mov', '-i', voice, '-filter_complex', f"[0:v]subtitles={ass}:fontsdir={A}/fonts[v]", '-map', '[v]', '-map', '1:a',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', '-c:a', 'pcm_s16le', '-t', f'{total:.3f}', mixed])
    m = B.run([FF, '-i', mixed, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'])
    js = json.loads(m[m.rindex('{'):m.rindex('}') + 1])
    od = f'{A}/out/audiograms'; os.makedirs(od, exist_ok=True)
    out = f'{od}/{p["name"]}-{aspect}.mp4'
    gain = -14.0 - float(js['input_i'])
    B.run([FF, '-y', '-i', mixed, '-af', f'volume={gain:.2f}dB,aresample=192000,alimiter=limit={10 ** (-1.7 / 20):.4f}:attack=1:release=50:level=false,aresample={SR}',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out])
    B.check(out)

if __name__ == '__main__':
    for p in PIECES:
        for a in ('1x1', '9x16'): render(p, a)
