"""Builds trial 'plates' of one picture inside a private copy of the site, pulled apart in the ways a config file asks for.
usage: photo_plates.py <config.json> <site copy> <repo>
Each way is one of: light (bands of tone), depth (bands of distance), subject (cut-outs), colour (families of colour), frames (a list of picture files, one per sheet)."""
import sys, os, json, shutil, importlib.util
import numpy as np
from PIL import Image
cfg = json.load(open(sys.argv[1], encoding='utf-8')); SITE, REPO = sys.argv[2:4]
spec = importlib.util.spec_from_file_location('tones', os.path.join(REPO, 'scripts', 'layer_tones.py')); tones = importlib.util.module_from_spec(spec); spec.loader.exec_module(tones)
im = Image.open(cfg['image']).convert('RGB'); W0, H0 = im.size
W = min(1100, W0) if W0 <= H0 else min(1400, W0); H = round(W * H0 / W0); small = im.resize((W, H), Image.LANCZOS); rgb = np.asarray(small)
soft = lambda a, f=6: np.asarray(Image.fromarray(a.astype(np.float32)).resize((max(1, W // f), max(1, H // f)), Image.BOX).resize((W, H), Image.BICUBIC))
fit = lambda a: np.asarray(Image.fromarray(a.astype(np.float32)).resize((W, H), Image.BILINEAR))
edge = lambda m, k=6: np.clip((m - 0.5) * k + 0.5, 0, 1)
band = lambda v, cuts, w: [np.clip((v - lo) / w + 0.5, 0, 1) * np.clip((hi - v) / w + 0.5, 0, 1) for lo, hi in zip([-9] + cuts, cuts + [9])]

def oklab(c):                                           # colour as the eye spreads it: lightness, green-red, blue-yellow
    c = c.astype(np.float64) / 255; c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    l = 0.4122214708 * c[..., 0] + 0.5363325363 * c[..., 1] + 0.0514459929 * c[..., 2]
    m = 0.2119034982 * c[..., 0] + 0.6806995451 * c[..., 1] + 0.1073969566 * c[..., 2]
    s = 0.0883024619 * c[..., 0] + 0.2817188376 * c[..., 1] + 0.6299787005 * c[..., 2]
    l, m, s = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack([0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s], -1)

def ways(row):
    kind = row['kind']
    if kind == 'light':
        L = soft(np.asarray(small.convert('L')).astype(np.float32) / 255, 3)
        cuts = [float(q) for q in np.quantile(L, row.get('at', [0.30, 0.56, 0.82]))]
        return band(L, cuts, 0.02), 'tones cut at ' + ', '.join(f'{c:.2f}' for c in cuts)
    if kind == 'depth':
        D = fit(np.load(cfg['depth']))
        return band(D, list(row['cuts']), 0.012), 'distances cut at ' + ', '.join(str(c) for c in row['cuts'])
    if kind == 'subject':
        z = np.load(cfg['subjects']); order = row['order']
        stack = np.stack([fit(z[n]) for n in order]); who = np.where(stack.max(0) > 0, stack.argmax(0), -1)
        masks = [soft(who == -1, 8)] + [soft(who == i, 8) for i in range(len(order))]            # smooth the map of who is where, so stray specks join their neighbours
        who2 = np.stack(masks).argmax(0)
        return [edge(soft(who2 == i, 2)) for i in range(len(masks))], f'{len(masks)} cut-outs'
    if kind == 'colour':
        # Families of colour. The dark is set aside first, so that it does not swallow the colours; the rest is grouped by hue and strength more than by lightness.
        lab = oklab(rgb); L = lab[..., 0]; chroma = np.hypot(lab[..., 1], lab[..., 2])
        dark = (L < row.get('dark', 0.30)) & (chroma < row.get('dull', 0.045))
        feat = lab * np.array([0.5, 4.0, 4.0]); pick = feat[~dark][::7]
        rng = np.random.default_rng(7); k = row['k'] - 1
        cen = [pick[rng.integers(len(pick))]]
        for _ in range(k - 1):                           # start the families far apart
            d = np.min([((pick - c) ** 2).sum(1) for c in cen], 0); cen.append(pick[rng.choice(len(pick), p=d / d.sum())])
        cen = np.array(cen)
        for _ in range(40):
            lab_ = ((pick[:, None, :] - cen[None]) ** 2).sum(2).argmin(1)
            cen = np.array([pick[lab_ == i].mean(0) if (lab_ == i).any() else cen[i] for i in range(k)])
        fam = ((feat.reshape(-1, 3)[:, None, :] - cen[None]) ** 2).sum(2).argmin(1).reshape(H, W) + 1
        fam[dark] = 0
        order = [0] + [int(i) + 1 for i in np.argsort(cen[:, 0])]             # the dark first, then from deep to pale
        hexes = []
        for i in order:
            m = fam == i; c = rgb[m].mean(0) if m.any() else np.zeros(3); hexes.append('#%02x%02x%02x' % tuple(int(v) for v in c) + f' {m.mean():.0%}')
        masks = [soft(fam == i, 4) for i in order]; who = np.stack(masks).argmax(0)
        return [edge(soft(who == j, 2)) for j in range(len(order))], 'families: ' + ', '.join(hexes)
    if kind == 'frames':
        return [np.ones((H, W), np.float32) for _ in row['files']], f"{len(row['files'])} frames"
    if kind == 'motion':                                # the set, then what moved at each moment; the pictures and their cut-outs are given as files
        return [np.ones((H, W), np.float32) for _ in row['paint']], f"the set and {len(row['paint']) - 1} moments"
    raise SystemExit('unknown way ' + kind)

template = json.load(open(os.path.join(SITE, 'data', 'posters', 'the-wind-rises.json'), encoding='utf-8'))
cat_path = os.path.join(SITE, 'data', 'catalogue.json'); cat = json.load(open(cat_path, encoding='utf-8')); base = [p for p in cat['posters'] if p['id'] == 'the-wind-rises'][0]
for row in cfg['rows']:
    pid = row['id']; alphas, note = ways(row)
    names = row.get('names') or [[f'Sheet {i + 1}', ''] for i in range(len(alphas))]
    assert len(names) == len(alphas), (pid, len(names), len(alphas), note)
    ldir = os.path.join(SITE, 'img', 'layers', pid); os.makedirs(ldir, exist_ok=True)
    small.save(os.path.join(SITE, 'img', 'poster', pid + '.webp'), quality=88)
    seen = []
    for k, a in enumerate(alphas):
        pix = np.asarray(Image.open(row['files'][k]).convert('RGB').resize((W, H), Image.LANCZOS)) if row['kind'] == 'frames' else rgb
        if 'paint' in row and row['paint'][k]: pix = np.asarray(Image.open(row['paint'][k]).convert('RGB').resize((W, H), Image.LANCZOS))
        if 'alpha' in row and row['alpha'][k]: a = np.asarray(Image.open(row['alpha'][k]).convert('L').resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
        path = os.path.join(ldir, f'{k}.webp'); Image.fromarray(np.dstack([pix, (np.clip(a, 0, 1) * 255).astype(np.uint8)]), 'RGBA').save(path, quality=88, method=4)
        seen.append(tones.measure(path))
    clear = {g: sum(1 for x in seen if x[g] >= tones.ENOUGH) for g in ('night', 'paper')}; total = {g: sum(x[g] for x in seen) for g in ('night', 'paper')}
    stage = row.get('stage') or ('paper' if (clear['paper'], total['paper']) > (clear['night'], total['night']) else 'night'); other = 'paper' if stage == 'night' else 'night'
    p = dict(template); p.update({k: cfg[k] for k in ('title', 'year', 'when', 'country', 'category', 'creator', 'credit', 'alt')})
    p.update({'id': pid, 'yearNumber': int(cfg['year']), 'countries': [cfg['country']], 'ratio': round(W / H, 4), 'blurb': 'A trial plate.', 'ground': cfg.get('ground', '#1d1c1a'), 'ink': cfg.get('ink', '#f4f1ea'),
              'regions': [], 'tour': [], 'readings': [], 'palette': [], 'transcript': [], 'sources': [], 'began': None, 'full': None, 'layers': [{'label': n, 'desc': d} for n, d in names],
              'tones': {'stage': stage, 'film': [None if row['kind'] == 'frames' else (other if (x[stage] < tones.ENOUGH and x[other] > x[stage]) else None) for x in seen], 'veil': ['paper' if x['paper'] > x['night'] else 'night' for x in seen]}})
    json.dump(p, open(os.path.join(SITE, 'data', 'posters', pid + '.json'), 'w', encoding='utf-8'))
    os.makedirs(os.path.join(SITE, 'posters', pid), exist_ok=True); shutil.copy(os.path.join(SITE, 'posters', 'the-wind-rises', 'index.html'), os.path.join(SITE, 'posters', pid, 'index.html'))
    cat['posters'] = [x for x in cat['posters'] if x['id'] != pid]
    e = dict(base); e.update({'id': pid, 'title': cfg['title'], 'when': cfg['when'], 'yearNumber': int(cfg['year']), 'country': cfg['country'], 'countries': [cfg['country']], 'category': cfg['category'], 'creator': cfg['creator'], 'ratio': p['ratio'], 'ground': p['ground'], 'ink': p['ink'], 'layers': len(names)}); cat['posters'].append(e)
    print(f"{pid}: {row['kind']}, {len(alphas)} sheets ({note}); stage {stage}; backing {p['tones']['film']}; share on each sheet {[f'{a.mean():.0%}' for a in alphas]}")
json.dump(cat, open(cat_path, 'w', encoding='utf-8'))
