"""Rebuild frames/end-frame.png (gitignored): the supplied logo resized to 1920x960, padded with navy to
1080, then lit with render_steps.light() so it matches the animation. Run from the repo root."""
import sys, cv2, numpy as np
D = 'spots/brightday-logo-steps'
lg = cv2.imread(f'{D}/brand/brightday-logo-on-navy-2000x1000.jpg').astype(np.float32)
img = np.full((1080, 1920, 3), (0x5A, 0x35, 0x13), np.float32)
img[60:1020] = cv2.resize(lg, (1920, 960), interpolation=cv2.INTER_AREA)
cv2.imwrite(f'{D}/frames/end-frame.png', img.clip(0, 255).astype(np.uint8))   # placeholder so the import loads
sys.path.insert(0, D)
import render_steps
cv2.imwrite(f'{D}/frames/end-frame.png', np.clip(render_steps.light(img), 0, 255).astype(np.uint8))
print('wrote frames/end-frame.png')
