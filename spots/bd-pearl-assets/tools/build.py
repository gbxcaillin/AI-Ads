"""Build a Brightday or Pearl piece from a spec, at every aspect it asks for.

Run from the repo root:  python3 spots/bd-pearl-assets/tools/build.py spots/bd-pearl-assets/pieces/<name>.json [--aspect 9x16] [--check]

Spec (pieces/*.json):
  name, brand (brightday|pearl), aspects ["16x9","4x5","9x16"], hold (text; outputs are prefixed HOLD-)
  headline (9:16 top band; *word* is the accent), eyebrow, title (optional headline over picture on 16:9/4:5)
  super {name, role, at, dur}, captions true|false, fix [["Bright Day","Brightday"], ...]
  cx {src: 0.47}   horizontal centre of the speaker in the source (default 0.5)
  segments:
    {kind: clip, src, parts: [[t0, t1, framing?] | {t: [t0, t1], f: framing, pic: {file, from}}]}
        sound from src/<src>.mp4; picture from the same, or from pic (a cutaway, e.g. the logo animation)
        framing: wide | punch (alternates automatically when omitted)
    {kind: video, file, from, dur}           silent full-frame video (fitted to each aspect)
    {kind: endcard|qcard, dur, ...fields}    designed frames (design.mjs)
    {kind: gap, dur}                          brand ground, silent
  music {file, db, fade_out}                 optional bed under everything

Every cut point is moved to the quietest 5 ms step between the neighbouring words (the word timings are
loose at word ends), with 12 ms ramps. Output: spots/bd-pearl-assets/out/<name>/<name>-<aspect>.mp4,
25 fps, yuv420p, -14 LUFS integrated, -1.5 dBTP ceiling.
"""
import json, os, re, subprocess, sys, tempfile, shutil
import numpy as np

A = 'spots/bd-pearl-assets'
FF = shutil.which('ffmpeg')
FPS, SR = 25, 48000
SIZE = {'16x9': (1920, 1080), '4x5': (1080, 1350), '9x16': (1080, 1920)}
BOX = {'y': 400, 'h': 1350}            # the 4:5 picture inside the 9:16 canvas (design.mjs BOX_9x16)
PUNCH, CY = 1.16, 0.40
BRAND = {
    'brightday': dict(font='Ubuntu', bold=-1, accent='F5157A', edge='3A2311', box='40230B', ground='#13355A'),
    'pearl': dict(font='Jost', bold=0, accent='D2B8AE', edge='2B0A17', box='2B0A17', ground='#281347'),
}
CAP = {   # caption font size, bottom margin, max characters per caption
    '16x9': (64, 64, 38), '4x5': (66, 250, 24), '9x16': (68, 440, 22)}

def run(cmd, quiet=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: sys.exit(' '.join(cmd)[:400] + '\n' + r.stderr[-3000:])
    return r.stderr

def pcm(path, ss, dur):
    raw = subprocess.run([FF, '-v', 'error', '-ss', f'{max(ss, 0):.4f}', '-t', f'{dur:.4f}', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)

def words(src):
    p = f'{A}/words/{src}.json'
    return json.load(open(p)) if os.path.exists(p) else []

def quietest(src, lo, hi):
    """time in [lo, hi] (source seconds) with the lowest 20 ms RMS, 5 ms steps"""
    if hi - lo < 0.02: return (lo + hi) / 2
    x = pcm(f'{A}/src/{src}.mp4', lo - 0.01, hi - lo + 0.02)
    win, hop = int(0.02 * SR), int(0.005 * SR)
    best, bt = 1e9, (lo + hi) / 2
    for i in range(0, max(1, len(x) - win), hop):
        e = float(np.sqrt(np.mean(x[i:i + win] ** 2)))
        if e < best * 0.97: best, bt = e, lo - 0.01 + (i + win / 2) / SR
    return min(max(bt, lo), hi)

def snap(src, t0, t1):
    ws = words(src)
    if not ws: return t0, t1
    before = [w for w in ws if w['e'] <= t0 + 0.02]
    after = [w for w in ws if w['s'] >= t1 - 0.02]
    first = min((w for w in ws if w['s'] >= t0 - 0.06), key=lambda w: w['s'], default=None)
    last = max((w for w in ws if w['e'] <= t1 + 0.12), key=lambda w: w['e'], default=None)
    lo = max(t0 - 0.30, before[-1]['e'] if before else t0 - 0.30)
    hi0 = first['s'] if first else t0
    a = quietest(src, lo, min(hi0, t0 + 0.03)) if lo < hi0 else t0
    lo1 = max(t1 - 0.03, last['e'] if last else t1)
    hi = min(t1 + 0.35, after[0]['s'] + 0.02 if after else t1 + 0.35)
    b = quietest(src, lo1, hi) if hi > lo1 else t1
    return trim_dead_air(src, a, b)

def trim_dead_air(src, a, b, head=0.12, tail=0.20):
    """pull the in and out points to the speech when a part starts or ends on more than a beat of silence"""
    x = pcm(f'{A}/src/{src}.mp4', a, b - a)
    hop = int(0.01 * SR)
    env = np.sqrt(np.convolve(x ** 2, np.ones(2 * hop) / (2 * hop), 'same')[::hop])
    if not len(env): return a, b
    loud = np.nonzero(env > max(env.max() * 0.08, 1e-3))[0]
    if not len(loud): return a, b
    on, off = a + loud[0] * 0.01, a + loud[-1] * 0.01
    return (max(a, on - head) if on - a > head + 0.05 else a), (min(b, off + tail) if b - off > tail + 0.05 else b)

def parts_of(seg):
    out = []
    for i, p in enumerate(seg['parts']):
        if isinstance(p, dict): t0, t1, f, pic = p['t'][0], p['t'][1], p.get('f'), p.get('pic')
        else: t0, t1, f, pic = p[0], p[1], (p[2] if len(p) > 2 else None), None
        out.append(dict(t0=t0, t1=t1, f=f or ('wide' if i % 2 == 0 else 'punch'), pic=pic))
    return out

def crop_filter(aspect, framing, cx, sw=1920, sh=1080):
    """picture filter from a 16:9 source to the aspect's picture box"""
    z = PUNCH if framing == 'punch' else 1.0
    if aspect == '16x9': cw, ch = sw / z, sh / z
    else: ch = sh / z; cw = ch * 1080 / 1350
    x = min(max(cx * sw - cw / 2, 0), sw - cw)
    y = min(max(CY * sh - ch * CY, 0), sh - ch) if z > 1 else 0
    W, H = (1920, 1080) if aspect == '16x9' else (1080, 1350)
    return f'crop={cw:.0f}:{ch:.0f}:{x:.0f}:{y:.0f},scale={W}:{H}:flags=lanczos'

def fit_filter(aspect, pad):
    if aspect == '16x9': return 'scale=1920:1080:flags=lanczos'
    return f'scale=1080:-2:flags=lanczos,pad=1080:1350:0:(oh-ih)/2:color={pad}'

def edge_colour(path, t):
    raw = subprocess.run([FF, '-v', 'error', '-ss', f'{t}', '-i', path, '-frames:v', '1', '-vf', 'scale=192:108', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    im = np.frombuffer(raw, np.uint8).reshape(108, 192, 3)
    c = np.median(np.r_[im[0], im[-1]], axis=0).astype(int)
    return '0x%02X%02X%02X' % tuple(c)

# ---------------------------------------------------------------- captions
def tokens(src, t0, t1, fix):
    ws = [dict(w) for w in words(src) if w['s'] >= t0 - 0.06 and w['e'] <= t1 + 0.15]
    for a, b in fix:
        pat = a.lower().split()
        i = 0
        while i <= len(ws) - len(pat):
            if [re.sub(r'[^\w\']', '', w['w']).lower() for w in ws[i:i + len(pat)]] == [re.sub(r'[^\w\']', '', p) for p in pat]:
                tail = re.sub(r'^[\w\'-]+', '', ws[i + len(pat) - 1]['w'])
                ws[i:i + len(pat)] = [dict(w=b + tail, s=ws[i]['s'], e=ws[i + len(pat) - 1]['e'])]
            i += 1
    return ws

def chunks(ws, maxc):
    out, cur = [], []
    for i, w in enumerate(ws):
        txt = ' '.join(x['w'] for x in cur + [w])
        gap = cur and (w['s'] - cur[-1]['e'] > 0.6 or w.get('brk'))
        if cur and (len(txt) > maxc or gap): out.append(cur); cur = []
        cur.append(w)
        n = len(' '.join(x['w'] for x in cur))
        if re.search(r'[.?!]$', w['w']) or (re.search(r',$', w['w']) and n > maxc * 0.45): out.append(cur); cur = []
    if cur: out.append(cur)
    return out

def ass_time(t):
    t = max(t, 0); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f'{h}:{m:02d}:{s:05.2f}'

def write_ass(path, aspect, brand, lines):
    W, H = SIZE[aspect]; fs, mv, _ = CAP[aspect]; B = BRAND[brand]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{B['font']}{' Medium' if brand == 'pearl' else ''},{fs},&H00FFFFFF,&H00FFFFFF,&H28{B['box']},&H28{B['box']},{B['bold']},0,0,0,100,100,0,0,3,{14 if aspect != '16x9' else 12},0,2,60,60,{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    acc = B['accent']; bgr = acc[4:6] + acc[2:4] + acc[0:2]
    ev = []
    for c, (st, en) in lines:
        for k, w in enumerate(c):
            a = w['s'] if k else st
            b = c[k + 1]['s'] if k + 1 < len(c) else en
            txt = ' '.join((f'{{\\c&H{bgr}&}}{x["w"]}{{\\c&HFFFFFF&}}' if j == k else x['w']) for j, x in enumerate(c))
            ev.append(f'Dialogue: 0,{ass_time(a)},{ass_time(b)},Cap,,0,0,0,,{txt}')
    open(path, 'w').write(head + '\n'.join(ev) + '\n')

# ---------------------------------------------------------------- stills
def still(seg, aspect, out, bgpng, venc, aenc):
    """a slow push-in on one frame: {kind: still, file (image, or video with at=seconds), dur, cx, cy, zoom: [z0, z1]}"""
    import cv2
    f = seg['file']
    if f.lower().endswith(('.png', '.jpg', '.jpeg')): im = cv2.imread(f)   # imread applies the EXIF rotation
    else:
        c = cv2.VideoCapture(f); c.set(cv2.CAP_PROP_POS_FRAMES, seg.get('frame', 0)); im = c.read()[1]
    sh, sw = im.shape[:2]
    bw, bh = (1920, 1080) if aspect == '16x9' else (1080, 1350)
    cx, cy = seg.get('cx', .5) * sw, seg.get('cy', .45) * sh
    z0, z1 = seg.get('zoom', [1.0, 1.08])
    base = min(sw / bw, sh / bh)                      # source px per output px at zoom 1 (frame filled)
    bg = cv2.imread(bgpng) if bgpng else None
    W, H = SIZE[aspect]
    p = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-f', 'lavfi', '-t', f'{seg["dur"]}', '-i', f'anullsrc=r={SR}:cl=stereo', *venc, *aenc, '-t', f'{seg["dur"]}', out], stdin=subprocess.PIPE)
    n = int(round(seg['dur'] * FPS))
    for k in range(n):
        u = k / max(n - 1, 1); u = u * u * (3 - 2 * u) * .6 + u * .4
        z = z0 + (z1 - z0) * u
        sc = 1 / (base / z)                           # output px per source px
        x0 = min(max(cx - bw / sc / 2, 0), sw - bw / sc); y0 = min(max(cy - bh / sc / 2, 0), sh - bh / sc)
        M = np.float32([[sc, 0, -x0 * sc], [0, sc, -y0 * sc]])
        fr = cv2.warpAffine(im, M, (bw, bh), flags=cv2.INTER_AREA if sc < 1 else cv2.INTER_CUBIC)
        if bg is not None:
            full = bg.copy(); full[BOX['y']:BOX['y'] + BOX['h']] = fr; fr = full
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()

# ---------------------------------------------------------------- music
def bed(music, t, spans, tmp, aspect):
    """the bed from its start (never looped), ducked under speech and lifted between, faded out at the end"""
    blen = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', music['file']], capture_output=True, text=True).stdout) - music.get('from', 0)
    tempo = max(0.8, min(1.0, blen / (t + 0.3)))      # a bed shorter than the cut is slowed (never looped), at most 20 percent
    raw = subprocess.run([FF, '-v', 'error', '-ss', f'{music.get("from", 0)}', '-i', music['file'], '-af', f'atempo={tempo:.4f}', '-t', f'{t + 0.5}', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    n = int(t * SR); x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]
    tt = np.arange(n) / SR
    under, lift, ramp = music.get('under_db', -24), music.get('lift_db', -12), 0.35
    g = np.full(n, lift, np.float32)
    for a, b in spans:
        g = np.minimum(g, np.interp(tt, [a - ramp, a, b, b + ramp], [lift, under, under, lift], left=lift, right=lift))
    g = 10 ** (g / 20)
    fi, fo = music.get('fade_in', 0.4), music.get('fade_out', 1.6)
    g *= np.clip(tt / fi, 0, 1) * np.clip((t - tt) / fo, 0, 1)
    out = f'{tmp}/{aspect}-bed.wav'
    p = subprocess.run([FF, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_s16le', out], input=(x * g[:, None]).astype(np.float32).tobytes())
    return out

# ---------------------------------------------------------------- build
def build(spec, aspect, tmp):
    W, H = SIZE[aspect]; brand = spec['brand']; name = spec['name']
    if aspect != '16x9' and spec['segments'][0]['kind'] == 'qcard' and not spec.get('keep_first_card_social'):
        # social formats open on the answer: the question is already the headline (9:16) or the title (4:5)
        spec = dict(spec, segments=spec['segments'][1:], super=dict(spec['super'], at=0.4) if spec.get('super') else None)
    cards = f'{tmp}/cards-{aspect}'; os.makedirs(cards, exist_ok=True)
    jobs = []
    if aspect == '9x16':
        jobs.append(dict(kind='bg', brand=brand, aspect=aspect, headline=spec.get('headline', ''), eyebrow=spec.get('eyebrow'), out=f'{cards}/bg.png'))
    if spec.get('super'):
        jobs.append(dict(kind='super', brand=brand, aspect=aspect, **{k: spec['super'][k] for k in ('name', 'role')}, out=f'{cards}/super.png'))
    if spec.get('title') and aspect in spec.get('title_aspects', ['4x5']):
        jobs.append(dict(kind='title', brand=brand, aspect=aspect, headline=spec['title'], out=f'{cards}/title.png'))
    for i, o in enumerate(spec.get('overlays', [])):
        jobs.append(dict(brand=brand, aspect=aspect, **{k: v for k, v in o.items() if k not in ('at', 'dur')}, out=f'{cards}/ov{i}.png'))
    for i, s in enumerate(spec['segments']):
        if s['kind'] in ('endcard', 'qcard'):
            jobs.append(dict(kind=s['kind'], brand=brand, aspect=aspect, **{k: v for k, v in s.items() if k not in ('kind', 'dur')}, out=f'{cards}/seg{i}.png'))
    json.dump(jobs, open(f'{cards}/jobs.json', 'w'))
    run(['node', f'{A}/tools/design.mjs', f'{cards}/jobs.json'])

    venc = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', str(FPS)]
    aenc = ['-c:a', 'pcm_s16le', '-ar', str(SR), '-ac', '2']
    on_canvas = (lambda f: f) if aspect != '9x16' else (lambda f: f'{f}[p];[bg][p]overlay=0:{BOX["y"]}:shortest=1')
    bgin = ['-loop', '1', '-framerate', str(FPS), '-i', f'{cards}/bg.png'] if aspect == '9x16' else []
    pieces, caps, clip_spans, t = [], [], [], 0.0
    fix = spec.get('fix', [])
    for i, s in enumerate(spec['segments']):
        k = s['kind']
        if k in ('endcard', 'qcard', 'gap'):
            out = f'{tmp}/{aspect}-{i:02d}.mov'
            img = ['-loop', '1', '-framerate', str(FPS), '-t', f'{s["dur"]}', '-i', f'{cards}/seg{i}.png'] if k != 'gap' else ['-f', 'lavfi', '-i', f'color=c={BRAND[brand]["ground"]}:s={W}x{H}:r={FPS}:d={s["dur"]}']
            run([FF, '-y', *img, '-f', 'lavfi', '-t', f'{s["dur"]}', '-i', f'anullsrc=r={SR}:cl=stereo',
                 '-vf', f'scale={W}:{H},format=yuv420p', *venc, *aenc, '-t', f'{s["dur"]}', out])
            pieces.append(out); t += s['dur']; continue
        if k == 'still':
            out = f'{tmp}/{aspect}-{i:02d}.mov'
            still(s, aspect, out, f'{cards}/bg.png' if aspect == '9x16' else None, venc, aenc)
            pieces.append(out); clip_spans.append((t, t + s['dur'])) if s.get('speechlike') else None; t += s['dur']; continue
        if k == 'video':
            out = f'{tmp}/{aspect}-{i:02d}.mov'
            pad = edge_colour(s['file'], s.get('from', 0) + s['dur'] - 0.1)
            if aspect == '9x16':
                fc = f'[1:v]trim=start={s.get("from", 0)}:duration={s["dur"]},setpts=PTS-STARTPTS,fps={FPS},{fit_filter(aspect, pad)}[p];[0:v]drawbox=c={pad}:t=fill:x=0:y={BOX["y"]}:w=1080:h={BOX["h"]}[bg];[bg][p]overlay=0:{BOX["y"]}:shortest=1,format=yuv420p[v]'
            else:
                fc = f'[1:v]trim=start={s.get("from", 0)}:duration={s["dur"]},setpts=PTS-STARTPTS,fps={FPS},{fit_filter(aspect, pad)},format=yuv420p[v]'
            base = bgin if aspect == '9x16' else ['-f', 'lavfi', '-i', f'color=c=black:s={W}x{H}:r={FPS}']
            run([FF, '-y', *base, '-i', s['file'], '-f', 'lavfi', '-t', f'{s["dur"]}', '-i', f'anullsrc=r={SR}:cl=stereo',
                 '-filter_complex', fc, '-map', '[v]', '-map', '2:a', *venc, *aenc, '-t', f'{s["dur"]}', out])
            pieces.append(out); t += s['dur']; continue
        # clip
        src = s['src']; path = f'{A}/src/{src}.mp4' if not src.startswith('attempt1/') else f'{A}/src/{src}.mov'
        cx = spec.get('cx', {}).get(src, 0.5)
        for j, p in enumerate(parts_of(s)):
            a, b = (p['t0'], p['t1']) if s.get('nosnap') else snap(src, p['t0'], p['t1'])
            dur = b - a
            out = f'{tmp}/{aspect}-{i:02d}-{j}.mov'
            fade = f'afade=t=in:d=0.012,afade=t=out:st={dur - 0.012:.4f}:d=0.012'
            if p['pic']:
                pf = p['pic']['file']; pad = edge_colour(pf, p['pic'].get('from', 0) + 1)
                vin = ['-ss', f'{p["pic"].get("from", 0):.3f}', '-t', f'{dur:.4f}', '-i', pf]
                pic = f'fps={FPS},{fit_filter(aspect, pad)}'
                if aspect == '9x16': fc = f'[1:v]{pic}[p];[0:v]drawbox=c={pad}:t=fill:x=0:y={BOX["y"]}:w=1080:h={BOX["h"]}[bg];[bg][p]overlay=0:{BOX["y"]}:shortest=1,format=yuv420p[v]'
                else: fc = f'[1:v]{pic},format=yuv420p[v]'
            else:
                vin = ['-ss', f'{a:.4f}', '-t', f'{dur:.4f}', '-i', path]
                pic = f'{crop_filter(aspect, p["f"], cx)},fps={FPS}'
                if aspect == '9x16': fc = f'[1:v]{pic}[p];[0:v][p]overlay=0:{BOX["y"]}:shortest=1,format=yuv420p[v]'
                else: fc = f'[1:v]{pic},format=yuv420p[v]'
            base = bgin if aspect == '9x16' else ['-f', 'lavfi', '-i', f'color=c=black:s=16x16:r={FPS}']
            run([FF, '-y', *base, *vin, '-ss', f'{a:.4f}', '-t', f'{dur:.4f}', '-i', path,
                 '-filter_complex', f'{fc};[2:a]aresample={SR},{fade}[a]', '-map', '[v]', '-map', '[a]', *venc, *aenc, '-t', f'{dur:.4f}', out])
            pieces.append(out)
            if spec.get('captions', True):
                for n_, w in enumerate(tokens(src, a, b, fix)):
                    caps.append(dict(w=w['w'], s=max(w['s'], a) - a + t, e=min(w['e'], b) - a + t, brk=n_ == 0))
            clip_spans.append((t, t + dur))
            t += dur

    lst = f'{tmp}/{aspect}.txt'
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in pieces))
    raw = f'{tmp}/{aspect}-raw.mov'
    run([FF, '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', raw])

    # overlays: title over the clips (16:9 and 4:5), name super, captions
    vf, inputs, n = [], [], 1
    chain = '[0:v]'
    if spec.get('title') and aspect in spec.get('title_aspects', ['4x5']):
        st, en = clip_spans[0][0], clip_spans[-1][1]
        inputs += ['-loop', '1', '-framerate', str(FPS), '-i', f'{cards}/title.png']
        vf.append(f'[{n}:v]format=rgba,fade=t=in:st={st + 0.2}:d=0.3:alpha=1,fade=t=out:st={min(en, st + spec.get("title_dur", 4.5))}:d=0.3:alpha=1[t{n}];{chain}[t{n}]overlay=shortest=1[c{n}]')
        chain = f'[c{n}]'; n += 1
    if spec.get('super'):
        su = spec['super']; st, du = su.get('at', 0.5), su.get('dur', 3.6)
        inputs += ['-loop', '1', '-framerate', str(FPS), '-i', f'{cards}/super.png']
        vf.append(f'[{n}:v]format=rgba,fade=t=in:st={st}:d=0.3:alpha=1,fade=t=out:st={st + du - 0.3}:d=0.3:alpha=1[t{n}];{chain}[t{n}]overlay=shortest=1[c{n}]')
        chain = f'[c{n}]'; n += 1
    for i, o in enumerate(spec.get('overlays', [])):
        st, du = o['at'], o['dur']
        inputs += ['-loop', '1', '-framerate', str(FPS), '-i', f'{cards}/ov{i}.png']
        vf.append(f'[{n}:v]format=rgba,fade=t=in:st={st}:d=0.35:alpha=1,fade=t=out:st={st + du - 0.35}:d=0.35:alpha=1[t{n}];{chain}[t{n}]overlay=shortest=1[c{n}]')
        chain = f'[c{n}]'; n += 1
    if caps:
        lines = []
        for c in chunks(caps, CAP[aspect][2]):
            lines.append([c, [c[0]['s'], c[-1]['e'] + 0.12]])
        for k in range(len(lines) - 1):        # hold a caption until the next one when the gap is short
            if lines[k + 1][1][0] - lines[k][1][1] < 0.45: lines[k][1][1] = lines[k + 1][1][0]
        ass = f'{tmp}/{aspect}.ass'; write_ass(ass, aspect, brand, lines)
        vf.append(f"{chain}subtitles={ass}:fontsdir={A}/fonts[c{n}]"); chain = f'[c{n}]'
    music = spec.get('music')
    af = '[0:a]anull[a0]'
    if music:
        inputs += ['-i', bed(music, t, clip_spans, tmp, aspect)]
        mi = len([x for x in inputs if x == '-i'])
        af = f'[0:a][{mi}:a]amix=inputs=2:normalize=0:duration=first[a0]'
    mixed = f'{tmp}/{aspect}-mix.mov'
    af = af.replace('[a0]', '[am]') + ';[am]alimiter=limit=0.5:attack=3:release=60:level=false[a0]'   # catch peaks so loudnorm stays linear
    fc = ';'.join(vf + [af]) if vf else af
    vmap = chain if vf else '0:v'
    run([FF, '-y', '-i', raw, *inputs, '-filter_complex', fc, '-map', vmap, '-map', '[a0]', *venc, *aenc, '-t', f'{t:.3f}', mixed])

    m = run([FF, '-i', mixed, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'])
    js = json.loads(m[m.rindex('{'):m.rindex('}') + 1])
    od = f'{A}/out/{name}'; os.makedirs(od, exist_ok=True)
    out = f'{od}/{"HOLD-" if spec.get("hold") else ""}{name}-{aspect}.mp4'
    gain = -14.0 - float(js['input_i'])     # plain gain to -14 LUFS, then a limiter; re-encode lower if the true peak still misses
    ceiling = -1.7
    for attempt in range(3):
        ln = f'volume={gain:.2f}dB,aresample=192000,alimiter=limit={10 ** (ceiling / 20):.4f}:attack=5:release=50:level=false,aresample={SR}'
        run([FF, '-y', '-i', mixed, '-af', ln, '-c:v', 'libx264', '-preset', 'slow', '-crf', '19', '-maxrate', '14M', '-bufsize', '28M',
             '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out])
        m2 = run([FF, '-i', out, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'])
        tp = float(json.loads(m2[m2.rindex('{'):m2.rindex('}') + 1])['input_tp'])
        if tp <= -1.0: break
        ceiling -= tp + 1.5
        print(f'{os.path.basename(out)}: true peak {tp} dBTP, limiter down to {ceiling:.1f} dB and again')
    return out, t

def check(out):
    """loudness, peak, pixel format, silences over 0.6 s, and a 8-frame strip next to the file"""
    m = run([FF, '-i', out, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'])
    j = json.loads(m[m.rindex('{'):m.rindex('}') + 1])
    pj = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=pix_fmt,width,height:format=duration', '-of', 'json', out], capture_output=True, text=True).stdout)
    st = pj['streams'][0]; pf = [st['pix_fmt'], st['width'], st['height'], pj['format']['duration']]
    sd = run([FF, '-i', out, '-af', 'silencedetect=n=-45dB:d=0.6', '-f', 'null', '-'])
    sil = re.findall(r'silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)', sd)
    dur = float(pf[-1])
    ts = np.linspace(0.3, dur - 0.2, 8)
    strip = out[:-4] + '-strip.png'
    tiles = ''.join(f'[{k}:v]' for k in range(8))
    ins = sum([['-ss', f'{x:.2f}', '-i', out] for x in ts], [])
    run([FF, '-y', *ins, '-filter_complex', ';'.join(f'[{k}:v]scale=-2:360,trim=end_frame=1[s{k}]' for k in range(8)) + ';' + ''.join(f'[s{k}]' for k in range(8)) + 'hstack=inputs=8', '-frames:v', '1', strip])
    print(f'{os.path.basename(out)}: {dur:.2f} s, {pf[0]}, {pf[1]}x{pf[2]}, {j["input_i"]} LUFS, {j["input_tp"]} dBTP, silences {[(round(float(a), 2), round(float(b), 2)) for a, b in sil]}')
    return strip

if __name__ == '__main__':
    spec = json.load(open(sys.argv[1]))
    aspects = [sys.argv[sys.argv.index('--aspect') + 1]] if '--aspect' in sys.argv else spec.get('aspects', ['16x9', '4x5', '9x16'])
    tmp = tempfile.mkdtemp(prefix=f'{spec["name"]}-', dir=os.environ.get('TMPDIR'))
    for a in aspects:
        out, t = build(spec, a, tmp)
        check(out)
    shutil.rmtree(tmp, ignore_errors=True)
