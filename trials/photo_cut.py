"""Cut a picture into its subjects from a few pointed-at spots.
usage: photo_cut.py <image> <enc.onnx> <dec.onnx> <spots.json> <out.npz> <preview.png>
spots.json: {"base": [w, h], "subjects": {"name": [ part, part ... ]}} where a part is a list of [x, y, 1 or 0] read off a copy of the picture w by h:
1 means the spot is on the part, 0 means it is not."""
import sys, json, numpy as np, onnxruntime as ort
from PIL import Image
src, enc, dec, cfg, out, prev = sys.argv[1:7]
cfg = json.load(open(cfg)); bw, bh = cfg['base']
im = Image.open(src).convert('RGB'); W0, H0 = im.size
s = 1024 / max(W0, H0); W, H = int(round(W0 * s)), int(round(H0 * s))
x = np.asarray(im.resize((W, H), Image.BILINEAR)).astype(np.float32)
x = (x - np.array([123.675, 116.28, 103.53], np.float32)) / np.array([58.395, 57.12, 57.375], np.float32)
pad = np.zeros((1024, 1024, 3), np.float32); pad[:H, :W] = x
E = ort.InferenceSession(enc, providers=['CPUExecutionProvider']); D = ort.InferenceSession(dec, providers=['CPUExecutionProvider'])
emb, pos = E.run(None, {'pixel_values': pad.transpose(2, 0, 1)[None]})
logits = {}
for name, parts in cfg['subjects'].items():
    whole = None
    for part in parts:
        pts = [(px / bw, py / bh, l) for px, py, l in part]
        P = np.array([[[[px * W, py * H] for px, py, _ in pts]]], np.float32); L = np.array([[[l for _, _, l in pts]]], np.int64)
        iou, masks = D.run(None, {'input_points': P, 'input_labels': L, 'image_embeddings': emb, 'image_positional_embeddings': pos})
        best = None
        for k in range(3):                               # of the three cut-outs offered, keep the one that holds the spots on the part and leaves out the spots off it
            big = np.asarray(Image.fromarray(masks[0, 0, k]).resize((1024, 1024), Image.BILINEAR))[:H, :W]
            full = np.asarray(Image.fromarray(big).resize((W0, H0), Image.BILINEAR)).astype(np.float32)
            hit = lambda px, py: full[min(H0 - 1, int(py * H0)), min(W0 - 1, int(px * W0))] > 0
            score = sum(1 for px, py, l in pts if l and hit(px, py)) - 2 * sum(1 for px, py, l in pts if not l and hit(px, py)) + float(iou[0, 0, k]) * 0.5
            if best is None or score > best[0]: best = (score, k, full)
        whole = best[2] if whole is None else np.maximum(whole, best[2])
    f = max(2, W0 // 480)
    logits[name] = np.asarray(Image.fromarray(whole).resize((W0 // f, H0 // f), Image.BOX).resize((W0, H0), Image.BICUBIC))   # soften the edge a little
    print(name, 'covers', f"{(logits[name] > 0).mean():.1%}")
np.savez_compressed(out, **logits)
names = list(logits); stack = np.stack([logits[n] for n in names]); who = np.where(stack.max(0) > 0, stack.argmax(0), -1)
tint = np.array([[255, 90, 90], [90, 160, 255], [90, 220, 120], [255, 210, 80], [210, 110, 255], [80, 230, 230], [255, 140, 40]], np.float32)
g = np.asarray(im).astype(np.float32); o = g.copy()
for i in range(len(names)): o[who == i] = g[who == i] * 0.45 + tint[i % len(tint)] * 0.55
v = Image.fromarray(o.astype(np.uint8)); v.thumbnail((900, 900)); v.save(prev)
