"""Estimate how far away each part of a picture is. usage: photo_depth.py <image> <model.onnx> <out.npy> <preview.png>"""
import sys, numpy as np, onnxruntime as ort
from PIL import Image
src, model, out, prev = sys.argv[1:5]
im = Image.open(src).convert('RGB'); W0, H0 = im.size
H = 1008; W = int(round(H * W0 / H0 / 14)) * 14
x = np.asarray(im.resize((W, H), Image.BICUBIC)).astype(np.float32) / 255
x = ((x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)).transpose(2, 0, 1)[None]
s = ort.InferenceSession(model, providers=['CPUExecutionProvider'])
d = s.run(None, {'pixel_values': x})[0][0]                      # larger = nearer
d = (d - d.min()) / (d.max() - d.min())
D = np.asarray(Image.fromarray((d * 65535).astype(np.uint16)).resize((W0, H0), Image.BICUBIC)).astype(np.float32) / 65535
np.save(out, D)
Image.fromarray((D * 255).astype(np.uint8)).resize((W0 // 3, H0 // 3)).save(prev)
print('depth map', D.shape, 'near share >0.66:', round(float((D > .66).mean()), 2), 'mid:', round(float(((D > .33) & (D <= .66)).mean()), 2), 'far:', round(float((D <= .33).mean()), 2))
print('quantiles', [round(float(q), 2) for q in np.quantile(D, [.05, .25, .5, .75, .95])])
