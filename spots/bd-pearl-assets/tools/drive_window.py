"""Cut exact time windows out of multi-GB Drive videos without downloading them.

Anonymous Drive links throttle; signed-in byte ranges work, but only through the Composio
proxy (one MCP call per range, each answered with a short-lived download URL). This tool keeps a
sparse local copy of each file and tells you which byte ranges a window needs:

  head  NAME SIZE URL            create the sparse file (SIZE bytes) and write URL's bytes at 0
  plan  NAME START DUR [...]     ranges (offset, length) still missing for those windows
  patch NAME OFFSET URL          write URL's bytes at OFFSET
  cut   NAME START DUR OUT       stream-copy the window to OUT once its bytes are present

Sparse files live in $SPARSE (default ./sparse). Times are seconds on the file's own clock.
"""
import os, sys, json, subprocess, urllib.request
import shutil
FF = shutil.which('ffmpeg') or __import__('imageio_ffmpeg').get_ffmpeg_exe()
FFPROBE = os.environ.get('FFPROBE', 'ffprobe')
D = os.environ.get('SPARSE', 'sparse'); os.makedirs(D, exist_ok=True)
path = lambda n: os.path.join(D, n + '.mp4')
have = lambda n: os.path.join(D, n + '.have.json')

def fetch(url):
    with urllib.request.urlopen(url, timeout=600) as r: return r.read()

def mark(n, off, ln):
    h = json.load(open(have(n))) if os.path.exists(have(n)) else []
    h.append([off, off + ln]); h.sort()
    m = []
    for a, b in h:
        if m and a <= m[-1][1]: m[-1][1] = max(m[-1][1], b)
        else: m.append([a, b])
    json.dump(m, open(have(n), 'w'))

def index(n):
    """every packet's (stream, dts, pos, size, key) from the file's own index; cached per file"""
    cache = os.path.join(D, n + '.packets.csv')
    if not os.path.exists(cache):
        out = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'packet=stream_index,pts_time,dts_time,size,pos,flags',
                              '-of', 'csv=p=0', path(n)], capture_output=True, text=True).stdout
        open(cache, 'w').write(out)
    rows = []
    for line in open(cache):
        r = line.strip().split(',')
        if len(r) < 6 or r[4] in ('N/A', ''): continue
        t = r[2] if r[2] not in ('N/A', '') else r[1]
        rows.append((int(r[0]), float(t), int(r[4]), int(r[3]), 'K' in r[5]))
    return rows

cmd, n = sys.argv[1], sys.argv[2]
if cmd == 'head':
    size, url = int(sys.argv[3]), sys.argv[4]
    b = fetch(url)
    with open(path(n), 'wb') as f: f.truncate(size); f.seek(0); f.write(b)
    mark(n, 0, len(b)); print(f'{n}: sparse {size} bytes, head {len(b)} written')
elif cmd == 'plan':
    args = list(map(float, sys.argv[3:])); need = []
    rows = index(n)
    for s, d in zip(args[::2], args[1::2]):
        t0 = max(0.0, s - float(os.environ.get('GOP', '2.5')))  # keyframe flags are only known where data is present
        spans = sorted((pos, pos + size) for st, t, pos, size, k in rows if t0 <= t <= s + d + 0.6)
        for a, b in spans:                                # merge, bridging gaps under 1 MB
            if need and a - need[-1][1] < (1 << 20): need[-1][1] = max(need[-1][1], b)
            else: need.append([a, b])
    h = json.load(open(have(n))) if os.path.exists(have(n)) else []
    for lo, hi in sorted(need):
        gaps, cur = [], lo
        for a, b in h:
            if b <= cur or a >= hi: continue
            if a > cur: gaps.append([cur, a])
            cur = max(cur, b)
        if cur < hi: gaps.append([cur, hi])
        for a, b in gaps:
            while a < b:                                   # 40 MB per proxy request (the proxy has served 40 MB fine)
                e = min(b, a + int(os.environ.get("CHUNK", 40_000_000)))
                print(f'{a} {e - a}  bytes={a}-{e - 1}'); a = e
elif cmd == 'patch':
    off, url = int(sys.argv[3]), sys.argv[4]
    b = fetch(url)
    with open(path(n), 'r+b') as f: f.seek(off); f.write(b)
    mark(n, off, len(b)); print(f'{n}: wrote {len(b)} at {off}')
elif cmd == 'cut':
    s, d, out = float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    r = subprocess.run([FF, '-v', 'error', '-y', '-ss', f'{s}', '-t', f'{d}', '-i', path(n), '-map', '0:v:0', '-map', '0:a:0?',
                        '-c', 'copy', out], capture_output=True, text=True)
    print(r.stderr[-800:] or f'wrote {out}')
