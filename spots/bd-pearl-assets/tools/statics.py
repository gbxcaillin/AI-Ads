"""Pull-quote statics and the "Meet the people" carousel for Brightday and Pearl.

Portraits come from the on-set stills (src/bts/, Drive) or a frame of the interview at a pause.
Every quote is word for word from the transcripts in words/. Patrick's are marked HOLD.
Run from the repo root:  python3 spots/bd-pearl-assets/tools/statics.py
Writes spots/bd-pearl-assets/out/statics/<name>-<aspect>.png and a contact sheet.
"""
import json, os, subprocess, tempfile
import cv2, numpy as np

A = 'spots/bd-pearl-assets'
O = f'{A}/out/statics'; os.makedirs(O, exist_ok=True)
T = tempfile.mkdtemp()
BTS = f'{A}/src/bts'

def frame(src, t, crop=None):
    """a still of the interview at a pause in speech, saved as a jpg"""
    c = cv2.VideoCapture(f'{A}/src/{src}.mp4'); c.set(cv2.CAP_PROP_POS_MSEC, t * 1000); im = c.read()[1]
    if crop: x0, x1 = crop; im = im[:, int(x0 * im.shape[1]):int(x1 * im.shape[1])]
    p = f'{T}/{src}-{t}.jpg'; cv2.imwrite(p, im, [cv2.IMWRITE_JPEG_QUALITY, 95]); return p

def tight(path, x0, x1, y0=0.0, y1=1.0):
    """crop a still around the face so it reads at thumbnail size"""
    im = cv2.imread(path); h, w = im.shape[:2]
    p = f'{T}/tight-{os.path.basename(path)}'
    cv2.imwrite(p, im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)], [cv2.IMWRITE_JPEG_QUALITY, 95]); return p

ANDREW_BD = dict(name='Andrew Ludekens', role='Owner, Brightday')
ANDREW_PEARL = dict(name='Andrew Ludekens', role='Founder, Pearl')
PATRICK = dict(name='Patrick Gray', role='Financial Adviser, Brightday')
QUOTES = [
    ('bd-quote-next-decision', 'brightday', 'The next decision is the most *important* one.', tight(f'{BTS}/pearl/DSC05362.JPG', .26, .74, 0, .85), '50% 30%', ANDREW_BD, False),
    ('bd-quote-seven-stones', 'brightday', 'We deliberately put seven *stepping stones* in there.', tight(f'{BTS}/pearl/DSC05364.JPG', .26, .74, 0, .85), '50% 30%', ANDREW_BD, False),
    ('HOLD-bd-quote-dont-know', 'brightday', "You don't know what you *don't know*.", f'{BTS}/patrick/DSC05457.JPG', '50% 30%', PATRICK, True),
    ('HOLD-bd-quote-education', 'brightday', 'I really do enjoy leading with *education*.', f'{BTS}/patrick/DSC05459.JPG', '50% 30%', PATRICK, True),
    ('pearl-quote-sophisticated', 'pearl', "Sophisticated doesn't necessarily mean *complicated*.", frame('andrew-sophisticated', 10.45, (.22, .78)), '50% 30%', ANDREW_PEARL, False),
    ('pearl-quote-perfectly-imperfect', 'pearl', "It's not perfect, but it's sort of perfectly *imperfect*.", frame('andrew-name', 17.6, (.22, .78)), '50% 30%', ANDREW_PEARL, False),
    ('pearl-quote-string', 'pearl', 'I often think about investing as being a *string of pearls*.', frame('andrew-pearls', 4.55, (.22, .78)), '50% 30%', ANDREW_PEARL, False),
]
jobs = []
for name, brand, q, img, focus, who, hold in QUOTES:
    for a in ('1x1', '4x5', '9x16'):
        jobs.append(dict(kind='quote', brand=brand, aspect=a, quote=q, img=img, focus=focus, **who, out=f'{O}/{name}-{a}.png'))

# carousel, 4:5, five slides; the Patrick slide holds the whole carousel until he is qualified
car = [
    dict(kind='qcard', eyebrow='Our people', question='The people behind *Brightday*'),
    dict(kind='quote', quote='When we designed the Brightday logo, we deliberately put seven *stepping stones* in there.', img=tight(f'{BTS}/pearl/DSC05362.JPG', .26, .74, 0, .85), focus='50% 30%', **ANDREW_BD),
    dict(kind='quote', noquote=True, quote='More than 30 years advising Australian *families*.', img=None, focus='52% 35%', name='Scott Brouwer', role='Leads advice, Brightday'),
    dict(kind='quote', quote="We want every client to feel like they've left with at minimum a better *education* and some support.", img=f'{BTS}/patrick/DSC05457.JPG', focus='50% 30%', **PATRICK),
    dict(kind='endcard', line='Every stage. Every *decision*.'),
]
c = cv2.VideoCapture(f'{A}/src/attempt1/scott-short2.mov'); c.set(cv2.CAP_PROP_POS_FRAMES, 97); im = c.read()[1]
car[2]['img'] = f'{T}/scott.jpg'; cv2.imwrite(car[2]['img'], im[:, 1000:3200], [cv2.IMWRITE_JPEG_QUALITY, 95])
for i, s in enumerate(car):
    jobs.append(dict(brand='brightday', aspect='4x5', **s, out=f'{O}/HOLD-bd-carousel-people-{i + 1}.png'))

json.dump(jobs, open(f'{T}/jobs.json', 'w'))
subprocess.run(['node', f'{A}/tools/design.mjs', f'{T}/jobs.json'], check=True)

# contact sheet
rows = []
for name, *_ in QUOTES:
    ims = [cv2.imread(f'{O}/{name}-{a}.png') for a in ('1x1', '4x5', '9x16')]
    rows.append(np.hstack([cv2.resize(im, (int(im.shape[1] * 480 / im.shape[0]), 480)) for im in ims]))
rows.append(np.hstack([cv2.resize(cv2.imread(f'{O}/HOLD-bd-carousel-people-{i + 1}.png'), (384, 480)) for i in range(5)]))
w = max(r.shape[1] for r in rows)
cv2.imwrite(f'{O}/contact-sheet.jpg', np.vstack([np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0))) for r in rows]), [cv2.IMWRITE_JPEG_QUALITY, 85])
print('wrote', len(jobs), 'statics')
