"""A painted scroll, taken apart by how it was made. usage: scroll_layers.py seals|line <image> <out dir> [x0 y0 x1 y1]
seals: the paper, the writing in ink, the red seals.   line: the silk, the colour, the ink line."""
import sys, os, numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS = None
mode, src, out = sys.argv[1:4]; box = [int(v) for v in sys.argv[4:8]] if len(sys.argv) >= 8 else None
os.makedirs(out, exist_ok=True)
im = Image.open(src).convert('RGB')
if box: im = im.crop(box)
if im.width > 2000: im = im.resize((2000, round(2000 * im.height / im.width)), Image.LANCZOS)
W, H = im.size; rgb = np.asarray(im).astype(np.float32)
def blur(a, r):                                         # the average of each spot's surroundings
    if a.ndim == 3: return np.dstack([blur(a[..., i], r) for i in range(a.shape[2])])
    if r < 1: return a
    p = np.pad(a.astype(np.float64), r, mode='edge'); c = np.pad(p, ((1, 0), (1, 0))).cumsum(0).cumsum(1); k = 2 * r + 1
    return ((c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)).astype(np.float32)
save_a = lambda a, name: Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, name))
lum = rgb.mean(2)
ground = im.resize((W // 10, H // 10), Image.BOX).filter(ImageFilter.MedianFilter(9)).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(12))   # what is left when the marks are taken away
gr = np.asarray(ground).astype(np.float32)
im.save(os.path.join(out, 'whole.png')); ground.save(os.path.join(out, 'ground.png'))
if mode == 'seals':
    red = rgb[..., 0] - np.maximum(rgb[..., 1], rgb[..., 2])                       # seal paste is cinnabar red
    paper_red = gr[..., 0] - np.maximum(gr[..., 1], gr[..., 2])                   # old paper is reddish too, so a seal is judged against the paper round it
    seal = np.clip((blur(red, 1) - paper_red - 12) / 18, 0, 1)
    ink = np.clip((gr.mean(2) - lum - 34) / 40, 0, 1) * (1 - np.clip(seal * 3, 0, 1))
    save_a(seal, 'seals-alpha.png'); save_a(ink, 'ink-alpha.png')
    print(f'seals cover {seal.mean():.1%} of the page, writing {ink.mean():.1%}')
else:
    def oklab(c):
        c = c / 255; c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        l = np.cbrt(0.4122214708 * c[..., 0] + 0.5363325363 * c[..., 1] + 0.0514459929 * c[..., 2]); m = np.cbrt(0.2119034982 * c[..., 0] + 0.6806995451 * c[..., 1] + 0.1073969566 * c[..., 2]); s = np.cbrt(0.0883024619 * c[..., 0] + 0.2817188376 * c[..., 1] + 0.6299787005 * c[..., 2])
        return np.stack([0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s], -1)
    lab, glab = oklab(rgb), oklab(gr); L = lab[..., 0]
    B = lum / 255
    line = np.maximum(np.clip((blur(B, 5) - B - 0.018) / 0.04, 0, 1), np.clip((0.335 - B) / 0.04, 0, 1))       # ink: darker than what is round it, or simply dark
    hue = np.hypot(lab[..., 1] - glab[..., 1], lab[..., 2] - glab[..., 2]); pale = L - glab[..., 0]           # colour: a different hue from the silk, or paler than it (white pigment)
    h0, h1 = np.quantile(hue, [0.78, 0.94]); p0, p1 = np.quantile(pale, [0.90, 0.985])                        # the cut-offs are taken from this picture, since old silk mutes everything
    colour = np.clip(np.maximum((hue - h0) / (h1 - h0), (pale - p0) / (p1 - p0)), 0, 1) * (1 - np.clip(line * 1.5, 0, 1))
    colour = np.clip(blur(colour, 1) * 1.2, 0, 1)
    save_a(line, 'line-alpha.png'); save_a(colour, 'colour-alpha.png')
    print(f'ink line covers {line.mean():.1%} of the picture, colour {colour.mean():.1%}')
print('size', im.size)
