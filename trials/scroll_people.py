"""Find small figures in a crowded painting without pointing at each one: try a spot every few dots, keep the cut-outs that are the size and shape of a person.
usage: scroll_people.py <image> <enc.onnx> <dec.onnx> <out alpha.png> <preview.png> [min height] [max height]"""
import sys, time, numpy as np, onnxruntime as ort
from PIL import Image
src, enc, dec, out, prev = sys.argv[1:6]; hmin = int(sys.argv[6]) if len(sys.argv) > 6 else 44; hmax = int(sys.argv[7]) if len(sys.argv) > 7 else 150
im = Image.open(src).convert('RGB'); W0, H0 = im.size; rgb = np.asarray(im).astype(np.float32)
E = ort.InferenceSession(enc, providers=['CPUExecutionProvider']); D = ort.InferenceSession(dec, providers=['CPUExecutionProvider'])
mean, std = np.array([123.675, 116.28, 103.53], np.float32), np.array([58.395, 57.12, 57.375], np.float32)
T = 1024; xs = sorted(set([0] + [min(x, W0 - T) for x in range(896, W0, 896)] + [W0 - T])); ys = sorted(set([0] + [min(y, H0 - T) for y in range(896, H0, 896)] + [H0 - T]))
found = []; t0 = time.time()
for ty in ys:
    for tx in xs:
        tile = (rgb[ty:ty + T, tx:tx + T] - mean) / std
        emb, pos = E.run(None, {'pixel_values': tile.transpose(2, 0, 1)[None]})
        gx, gy = np.meshgrid(np.arange(12, T, 22), np.arange(12, T, 22)); pts = np.stack([gx.ravel(), gy.ravel()], 1).astype(np.float32)
        for i in range(0, len(pts), 24):                             # a few spots at a time: asking for hundreds at once ran the machine out of memory
            P = pts[i:i + 24][None, :, None, :]; L = np.ones((1, P.shape[1], 1), np.int64)
            iou, masks = D.run(None, {'input_points': P, 'input_labels': L, 'image_embeddings': emb, 'image_positional_embeddings': pos})
            m = masks[0] > 0                                         # [points, 3, 256, 256]; one cell is 4 dots of the tile
            area = m.reshape(m.shape[0], 3, -1).sum(2) * 16
            for p in range(m.shape[0]):
                for k in np.argsort(-iou[0, p]):
                    if iou[0, p, k] < 0.86 or not (hmin * 14 <= area[p, k] <= hmax * 70): continue
                    yy, xx = np.nonzero(m[p, k]); h, w = (yy.max() - yy.min() + 1) * 4, (xx.max() - xx.min() + 1) * 4
                    if hmin <= h <= hmax and 16 <= w <= hmax * 0.9 and 0.9 <= h / w <= 4.2 and 0.38 < area[p, k] / (h * w) < 0.76:      # upright, compact, person-sized, and not a box (windows and railing panels fill their outline; a figure does not)
                        found.append((float(iou[0, p, k]), tx, ty, np.packbits(m[p, k])))
                    break
        print(f'tile at {tx},{ty}: {len(found)} candidates so far, {time.time() - t0:.0f}s', flush=True)
# keep the surest, drop repeats of the same figure
canvas = np.zeros((H0 // 4 + 1, W0 // 4 + 1), bool); kept = 0
for score, tx, ty, bits in sorted(found, key=lambda f: -f[0]):
    m = np.unpackbits(bits).reshape(256, 256).astype(bool); ys_, xs_ = np.nonzero(m); gy_, gx_ = ys_ + ty // 4, xs_ + tx // 4
    if canvas[gy_, gx_].mean() > 0.35: continue
    canvas[gy_, gx_] = True; kept += 1
a = Image.fromarray((canvas[:H0 // 4, :W0 // 4] * 255).astype(np.uint8)).resize((W0, H0), Image.BICUBIC)
a.save(out)
al = np.asarray(a).astype(np.float32)[..., None] / 255; o = rgb * (1 - al * 0.6) + np.array([255, 60, 60], np.float32) * al * 0.6
v = Image.fromarray(o.astype(np.uint8)); v.thumbnail((1200, 1200)); v.save(prev)
print(f'{kept} figure-sized cut-outs kept of {len(found)} candidates; they cover {canvas.mean():.1%} of the picture; {time.time() - t0:.0f}s')
