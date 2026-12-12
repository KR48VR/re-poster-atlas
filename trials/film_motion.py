"""From the frames of one locked-off shot: the set with nothing moving in it, and what moved, at several moments.
usage: film_motion.py <frames dir> <first> <last> <out dir> <moment> [<moment> ...]   (frame numbers count from 1, as in the file names)"""
import sys, os, glob, numpy as np
from PIL import Image
src, first, last, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; moments = [int(v) for v in sys.argv[5:]]
os.makedirs(out, exist_ok=True)
load = lambda i: np.asarray(Image.open(os.path.join(src, f'f{i:04d}.png')).convert('RGB')).astype(np.float32)
small = lambda a: np.asarray(Image.fromarray(a.mean(2).astype(np.float32)).resize((a.shape[1] // 2, a.shape[0] // 2), Image.BOX))
def settle(fr, ref, late=False):                        # old film weaves in the gate: slide each frame until it sits on the first one, judged on a part of the set the shadow is not crossing
    a, b, best = small(fr), small(ref), (1e9, 0, 0)
    ys, xs = (slice(125, 232), slice(8, 150)) if late else (slice(75, 232), slice(236, 312))     # late in the shot the shadow is at the door, so the banister is used instead
    for dy in range(-10, 11):
        for dx in range(-5, 6):
            v = float(np.abs(np.roll(a, (dy, dx), (0, 1))[ys, xs] - b[ys, xs]).mean())
            if v < best[0]: best = (v, dy, dx)
    return np.roll(fr, (best[1] * 2, best[2] * 2), (0, 1)), best[1:]
ref = load(first)
turn = first + int((last - first) * 0.82)              # from here on the shadow is at the door
ids = list(range(first, last + 1, 3)); stack = np.stack([settle(load(i), ref, i >= turn)[0] for i in ids])
grey = stack.mean(3); level = np.median(grey[:, 20:120, 300:440], axis=(1, 2))          # old film also flickers: steady each frame against a patch of wall the shadow never crosses
stack = stack * (np.median(level) / level)[:, None, None, None]
setp = np.percentile(stack, 80, axis=0)                 # the set: at each spot, nearly the brightest it ever is, which is how it looks when the shadow is elsewhere
H, W = setp.shape[:2]; up = lambda a: Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((W * 2, H * 2), Image.LANCZOS)
up(setp).save(os.path.join(out, 'set.png'))
soft = lambda a, f: np.asarray(Image.fromarray(a.astype(np.float32)).resize((W // f, H // f), Image.BOX).resize((W, H), Image.BICUBIC))
all_min = setp.copy()
for n, i in enumerate(moments):
    fr, moved = settle(load(i), ref, i >= turn); fr = fr * (np.median(level) / np.median(fr.mean(2)[20:120, 300:440]))
    drop = soft((setp.mean(2) - fr.mean(2)), 3)          # how much darker this moment is than the empty set
    a = np.clip((drop - 22) / 22, 0, 1); a = np.clip(soft(a, 2) * 1.15, 0, 1)
    up(fr).save(os.path.join(out, f'moment-{n + 1}.png')); Image.fromarray((a * 255).astype(np.uint8)).resize((W * 2, H * 2), Image.LANCZOS).save(os.path.join(out, f'moment-{n + 1}-alpha.png'))
    if n % 2 == 0: all_min = np.where(a[..., None] > 0.5, np.minimum(all_min, fr), all_min)
    print(f'moment {n + 1}: frame {i}, slid by {moved}, the shadow covers {a.mean():.0%} of the picture')
up(all_min).save(os.path.join(out, 'every-moment-at-once.png'))
print('set and', len(moments), 'moments written to', out)
