"""Finds where each numbered square should stand on its sheet, so it does not hide the thing it marks.

A detail's own point is the middle of its subject: the word, the face, the seal. A square put there
covers exactly what it is pointing at. So, like the label of a town on a map, each square is moved to
the nearest quiet spot on its sheet (clear glass, or a flat field of colour) and joined to its
subject by a short line.

It reads the built site (dist/), so build first. It writes content/pin-places.json, which the next
build puts into each poster's data:

    node build.mjs && python3 scripts/pin_places.py && node build.mjs

Needs Pillow and numpy. Pass marks are written here, before the run, so a result cannot move its own goalposts.
"""
import json, os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')
OUT = os.path.join(ROOT, 'content', 'pin-places.json')

MARKS = {
    'overlap': 0,        # squares on the same sheet that touch each other
    'outside': 0,        # squares that are not wholly on their sheet
    'cover_drop': 0.5,   # the average amount of artwork under a square must fall to at most this share of what it was
    'heavy': 0.05,       # at most this share of squares may still sit on busy artwork
    'longest': 0.30,     # no joining line longer than this share of the sheet's diagonal
    'median': 0.12,      # the middle joining line, of those that needed one, no longer than this
    'crossing': 0.05,    # at most this share of joining lines may run across lettering or outlines for more than a tenth of their length
    'astray': 0.10,      # at most this share of joining lines may stop at artwork that is not their own subject
}

W = 200                  # sheets are measured at this width
SIDE = 0.10              # a square is at most about a tenth of its sheet's width (it is largest, relatively, on a phone)
GAP = 2                  # clear space kept round a square, in measured dots
BUSY = 0.25              # a square "sits on busy artwork" when this share of it covers lettering, outlines or texture


def measure(path, ratio):
    """Two maps of one sheet: how much there is to hide at each dot (cost), and where the busy artwork is."""
    H = max(8, round(W / ratio))
    px = np.asarray(Image.open(path).convert('RGBA').resize((W, H), Image.LANCZOS)).astype(np.float64) / 255
    a = np.where(px[..., 3] < 0.12, 0, px[..., 3])
    rgb = px[..., :3] * a[..., None]                       # clear glass counts as nothing
    gy, gx = np.gradient(rgb, axis=(0, 1))
    edge = np.clip(np.sqrt((gx ** 2 + gy ** 2).sum(axis=2)) * 4, 0, 1)   # lettering, outlines and texture
    k = np.ones(3) / 3                                     # soften a little, so the space inside a word counts as the word
    edge = np.apply_along_axis(lambda r: np.convolve(r, k, mode='same'), 1, edge)
    edge = np.apply_along_axis(lambda c: np.convolve(c, k, mode='same'), 0, edge)
    return a * 0.22 + 0.78 * edge, (edge > 0.18).astype(np.float64), H


def box_mean(m, side):
    """The average of m under a square of this side, for every place the square could stand. Returns (means, offset)."""
    s = np.pad(m, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    return (s[side:, side:] - s[:-side, side:] - s[side:, :-side] + s[:-side, :-side]) / (side * side)


STEP = 3                 # candidate places are tried on a grid this many measured dots apart
SAMPLES = 64             # points looked at along each candidate joining line


def line_cost(busy, H, cx, cy, ax, ay, box):
    """For many candidate places at once: would the joining line reach its own subject? A line runs from the square
    towards the subject's point and stops at the first artwork it meets, so it never strikes anything through.
    That is free when the first artwork is the subject's own (inside its box), or when the way is clear to the point.
    It costs when something else is in the way: the line would stop short, pointing at the wrong thing."""
    side = round(SIDE * W)
    t = np.linspace(0, 1, SAMPLES)[None, :]
    X = cx[:, None] + (ax - cx)[:, None] * t
    Y = cy[:, None] + (ay - cy)[:, None] * t
    b = busy[np.clip(np.rint(Y), 0, H - 1).astype(int), np.clip(np.rint(X), 0, W - 1).astype(int)] > 0
    hit = b & ~((np.abs(X - cx[:, None]) <= side / 2) & (np.abs(Y - cy[:, None]) <= side / 2))
    first = np.where(hit.any(1), hit.argmax(1), SAMPLES - 1)
    rows = np.arange(len(cx))
    fx, fy = X[rows, first], Y[rows, first]
    x0, y0, x1, y1 = box
    own = ~hit.any(1) | ((fx >= x0) & (fx <= x1) & (fy >= y0) & (fy <= y1))
    short = np.hypot(ax - fx, ay - fy) / float(np.hypot(W, H))
    return np.where(own, 0.0, 0.12 + 0.5 * short)       # kept small: a square moved off its subject matters more than a line that stops a little short


def place(cost, busy, H, anchors, boxes):
    """Greedy: each detail in turn takes the cheapest free spot. Cheap means little hidden under the square,
    not far from its subject, and a joining line that crosses as little other artwork as it can."""
    side = round(SIDE * W) + 2 * GAP
    m = box_mean(cost, side)[::STEP, ::STEP]               # m[y, x]: the square with its top-left corner at (x * STEP, y * STEP)
    ys, xs = np.mgrid[0:m.shape[0], 0:m.shape[1]]
    cx, cy = xs * STEP + side / 2, ys * STEP + side / 2
    diag = float(np.hypot(W, H))
    taken, out = [], []
    for i, (ax, ay) in enumerate(anchors):
        d = np.hypot(cx - ax, cy - ay) / diag
        total = m + 0.5 * d + 2.5 * d * d                  # a long reach has to earn its keep
        total = total + np.where(cx / W > 0.84, 0.04, 0)   # the right edge of a sheet can sit behind its neighbour
        total = total + line_cost(busy, H, cx.ravel(), cy.ravel(), ax, ay, boxes[i]).reshape(cx.shape)
        for j, (ox, oy) in enumerate(anchors):             # do not stand on another detail's subject
            if j != i:
                total = total + np.where((np.abs(cx - ox) < side / 2) & (np.abs(cy - oy) < side / 2), 0.5, 0)
        for (tx, ty) in taken:                             # nor on a square already placed
            total = np.where((np.abs(cx - tx) < side) & (np.abs(cy - ty) < side), np.inf, total)
        y, x = np.unravel_index(np.argmin(total), total.shape)
        taken.append((float(cx[y, x]), float(cy[y, x])))
        out.append(taken[-1])
    return out


def line_end(busy, H, sx, sy, ax, ay, box):
    """Where the joining line stops: just short of the first artwork it meets on the way to the subject's point.
    Returns None when the square already stands beside its subject, else (x, y, own): own says the line reached its own subject."""
    side = round(SIDE * W)
    reach = float(np.hypot(ax - sx, ay - sy))
    if reach < 1:
        return None
    ux, uy = (ax - sx) / reach, (ay - sy) / reach
    x0, y0, x1, y1 = box
    stop, own = reach, True
    for t in np.arange(0, reach, 0.5):
        x, y = sx + ux * t, sy + uy * t
        if abs(x - sx) <= side / 2 and abs(y - sy) <= side / 2:
            continue                                        # still under the square
        if busy[min(H - 1, max(0, int(round(y)))), min(W - 1, max(0, int(round(x))))]:
            stop, own = t - 4, (x0 <= x <= x1 and y0 <= y <= y1)   # leave room for the dot at the end of the line
            break
    edge = (side / 2) / max(abs(ux), abs(uy))               # how far along the line the square's own edge is
    if stop - edge < 0.03 * W:
        return None                                         # the square stands beside what it marks: a stub of a line would only look like a fault
    return sx + ux * stop, sy + uy * stop, own


def crossed(busy, H, sx, sy, ex, ey):
    """The share of a joining line, from the edge of its square to its end, that runs over lettering or outlines."""
    side = round(SIDE * W)
    n = max(2, int(np.hypot(ex - sx, ey - sy) * 2))
    pts = [(sx + (ex - sx) * t, sy + (ey - sy) * t) for t in np.linspace(0, 1, n)]
    pts = [(x, y) for x, y in pts if abs(x - sx) > side / 2 or abs(y - sy) > side / 2]
    if not pts:
        return 0.0
    return float(np.mean([busy[min(H - 1, max(0, int(round(y)))), min(W - 1, max(0, int(round(x))))] for x, y in pts]))


def under(busy, H, x, y):
    """The share of a square at (x, y) that covers busy artwork. The square itself, without the clear space round it."""
    side = round(SIDE * W)
    x0 = int(round(min(max(x - side / 2, 0), W - side))); y0 = int(round(min(max(y - side / 2, 0), H - side)))
    return float(busy[y0:y0 + side, x0:x0 + side].mean())


def main():
    cat = json.load(open(os.path.join(DIST, 'data', 'catalogue.json'), encoding='utf-8'))
    places, rows = {}, []
    side = round(SIDE * W)
    for c in cat['posters']:
        p = json.load(open(os.path.join(DIST, 'data', 'posters', c['id'] + '.json'), encoding='utf-8'))
        mine = {}
        for k in range(len(p['layers'])):
            dets = [r for r in p['regions'] if r['layer'] == k]
            if not dets:
                continue
            cost, busy, H = measure(os.path.join(DIST, 'img', 'layers', p['id'], f'{k}.webp'), p['ratio'])
            anchors = [(r['x'] / 100 * W, r['y'] / 100 * H) for r in dets]
            boxes = [(r['b'][0] / 100 * W - 2, r['b'][1] / 100 * H - 2, (r['b'][0] + r['b'][2]) / 100 * W + 2, (r['b'][1] + r['b'][3]) / 100 * H + 2) for r in dets]
            spots = place(cost, busy, H, anchors, boxes)
            diag = float(np.hypot(W, H))
            for r, (ax, ay), (sx, sy), box in zip(dets, anchors, spots, boxes):
                end = line_end(busy, H, sx, sy, ax, ay, box)
                mine[r['id']] = [round(sx / W * 100, 1), round(sy / H * 100, 1)] + ([round(end[0] / W * 100, 1), round(end[1] / H * 100, 1)] if end else [])
                rows.append({'poster': p['id'], 'layer': k, 'id': r['id'], 'before': under(busy, H, ax, ay), 'after': under(busy, H, sx, sy),
                             'reach': float(np.hypot(end[0] - sx, end[1] - sy)) / diag if end else 0.0, 'line': bool(end), 'own': end[2] if end else True,
                             'crossed': crossed(busy, H, sx, sy, end[0], end[1]) if end else 0.0, 'x': sx, 'y': sy, 'H': H})
        places[p['id']] = mine
    json.dump(places, open(OUT, 'w', encoding='utf-8'), separators=(',', ':'))

    # the checks
    n = len(rows)
    by = {}
    for r in rows:
        by.setdefault((r['poster'], r['layer']), []).append(r)
    overlap = sum(1 for g in by.values() for i in range(len(g)) for j in range(i + 1, len(g))
                  if abs(g[i]['x'] - g[j]['x']) < side and abs(g[i]['y'] - g[j]['y']) < side)
    outside = sum(1 for r in rows if r['x'] - side / 2 < -0.01 or r['y'] - side / 2 < -0.01 or r['x'] + side / 2 > W + 0.01 or r['y'] + side / 2 > r['H'] + 0.01)
    before, after = np.mean([r['before'] for r in rows]), np.mean([r['after'] for r in rows])
    heavy_b, heavy_a = np.mean([r['before'] > BUSY for r in rows]), np.mean([r['after'] > BUSY for r in rows])
    reaches = [r['reach'] for r in rows if r['line']]
    cross = np.mean([r['crossed'] > 0.10 for r in rows if r['line']])
    astray = np.mean([not r['own'] for r in rows if r['line']])
    checks = [
        ('Squares that touch another on the same sheet', overlap, overlap <= MARKS['overlap'], f"needs {MARKS['overlap']}"),
        ('Squares not wholly on their sheet', outside, outside <= MARKS['outside'], f"needs {MARKS['outside']}"),
        ('Artwork under a square, on average', f'{before:.1%} before, {after:.1%} after', after <= before * MARKS['cover_drop'], f"needs at most {MARKS['cover_drop']:.0%} of before"),
        ('Squares still on busy artwork', f'{heavy_b:.1%} before, {heavy_a:.1%} after', heavy_a <= MARKS['heavy'], f"needs at most {MARKS['heavy']:.0%}"),
        ('The longest joining line, as a share of the sheet', f'{max(reaches):.0%}', max(reaches) <= MARKS['longest'], f"needs at most {MARKS['longest']:.0%}"),
        ('The middle joining line', f'{np.median(reaches):.0%}', np.median(reaches) <= MARKS['median'], f"needs at most {MARKS['median']:.0%}"),
        ('Joining lines that run across lettering or outlines', f'{cross:.1%}', cross <= MARKS['crossing'], f"needs at most {MARKS['crossing']:.0%}"),
        ('Joining lines that stop at something other than their own subject', f'{astray:.1%}', astray <= MARKS['astray'], f"needs at most {MARKS['astray']:.0%}"),
    ]
    for name, got, ok, need in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {got} ({need})")
    print(f"\n{sum(1 for c in checks if c[2])} of {len(checks)} checks pass. {n} squares on {len(by)} sheets of {len(places)} posters. "
          f"{len(reaches)} are joined to their subject by a line; {n - len(reaches)} stand on it or right beside it.")
    if '--crossing' in sys.argv:
        print('Lines that stop short of their own subject:', '; '.join(f"{r['poster']}/{r['id']}" for r in rows if r['line'] and not r['own']))
    worst = sorted(rows, key=lambda r: -r['after'])[:6]
    print('Still on the most artwork:', '; '.join(f"{r['poster']}/{r['id']} {r['after']:.0%}" for r in worst))
    sys.exit(0 if all(c[2] for c in checks) else 1)


if __name__ == '__main__':
    main()
