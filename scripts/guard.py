"""Check ink clearance without moving body text or diagram geometry."""
from math import ceil, floor
from types import SimpleNamespace

import numpy as np
import pypdfium2 as pdf

from board import Board, H, PT, W, _pdf
from hand import GLYPHS, Hand, bounds, move


def indices(row):
    for item in row.items:
        yield from range(item['start'], item['stop'])


def clear_equals(s):
    """Switch joined equals signs to two strokes only in rows containing z."""
    marks = {start: (c, n) for c, start, n in s.log}
    double = [code for code in GLYPHS['='] if code.count('/') == 1]
    swap = {}
    for row in s.rows:
        ids = [i for i in indices(row) if i in marks]
        if not any(marks[i][0] in ('z', 'Z') for i in ids):
            continue
        for i in ids:
            if marks[i] != ('=', 1):
                continue
            l, t, u, b = bounds(s.b.traces[i:i+1])
            scale = min((u-l)/15.4, (b-t)/11.1)
            new = Hand(i).draw('=', scale, double[i % len(double)])
            x, y, p, q = bounds(new)
            move(new, (l+u-x-p)/2, (t+b-y-q)/2)
            for tr in new:
                tr.group = s.b.traces[i].group
            swap[i] = new
    if swap:
        # Remap every half-open stroke range, including scripts inside fractions.
        offsets, ink = [0], []
        for i, tr in enumerate(s.b.traces):
            ink.extend(swap.get(i, [tr]))
            offsets.append(len(ink))
        for row in s.rows:
            for item in row.items:
                for k in ('start', 'stop'):
                    item[k] = offsets[item[k]]
        s.log = [[c, offsets[i], offsets[i+n]-offsets[i]] for c, i, n in s.log]
        s.b.traces = ink
    return len(swap)


def tile(traces):
    """Read the ink mask of a single group at one board unit per pixel."""
    sheet = Board()
    sheet.traces = traces
    l, t, r, b = bounds(traces)
    x, y = max(0, floor(l)-1), max(0, floor(t)-1)
    box = x, y, min(W, ceil(r)+1), min(H, ceil(b)+1)
    with pdf.PdfDocument(_pdf([sheet], box=box)) as doc:
        bm = doc[0].render(scale=1/PT, grayscale=True)
        try:
            yy, xx = np.nonzero(bm.to_numpy().reshape(bm.height, bm.width) < 219)
        finally:
            bm.close()
    return yy+y, xx+x


def mask_hits(mask, ys, xs, margin, reach):
    """Use an integral image for constant time per sample at each offset."""
    band = margin+reach+3
    y0, x0 = max(0, int(ys.min())-band), max(0, int(xs.min())-band)
    sub = mask[y0:int(ys.max())+band+1, x0:int(xs.max())+band+1] > 0
    a = np.pad(sub, margin+1).cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)
    d = 2*margin+1
    occupied = (a[d:, d:]-a[d:, :-d]-a[:-d, d:]+a[:-d, :-d]) > 0
    y, x = ys-y0, xs-x0
    return lambda dx, dy: bool(occupied[y+dy, x+dx].any())


def shifts(axis, limit):
    choices = range(-limit, limit+1)
    return sorted((a*a+b*b, abs(a*b), a, b)
                  for a in (choices if axis != 'y' else [0])
                  for b in (choices if axis != 'x' else [0])
                  if 0 < a*a+b*b <= limit*limit)


def layout(s, fix=True, clearance=5, reach=26):
    """Measure each row against other rows and the chart, moving only labels."""
    if any(not isinstance(v, int) or v < 0 for v in (clearance, reach)):
        raise ValueError("Use nonnegative integer distances")
    swaps = clear_equals(s) if fix else 0
    s.check()
    rows, used = [], set()
    for i, row in enumerate(s.rows):
        if not row.items:
            continue
        ids = list(indices(row))
        if used.intersection(ids):
            raise ValueError('Overlapping trace membership')
        used.update(ids)
        ink = [s.b.traces[j] for j in ids]
        ys, xs = tile(ink)
        if not len(ys):
            raise ValueError(f'Row {i} is too small or too light to check')
        rows.append(SimpleNamespace(id=i, row=row, ink=ink, ys=ys, xs=xs, axis=row.label_axis or 'fixed',
                                    name=''.join(q['c'] for q in row.items)))
    chart = [tr for i, tr in enumerate(s.b.traces) if i not in used]
    lines = np.zeros((ceil(H)+2, ceil(W)+2), np.int16)
    if chart:
        lines[tile(chart)] = 1
    text = np.zeros_like(lines)
    for t in rows:
        text[t.ys, t.xs] += 1
    report = dict(swapped_equals=swaps, labels=sum(t.row.label_axis is not None for t in rows),
                  moves=[], unresolved=[])
    for t in sorted(rows, key=lambda t: t.axis == 'fixed'):
        # Temporarily remove the row's own pixels from the occupancy counts.
        ys, xs = t.ys, t.xs
        text[ys, xs] -= 1
        limit = reach if t.axis != 'fixed' and fix else 0
        hits_ink = mask_hits(text, ys, xs, clearance, limit)
        hits_line = mask_hits(lines, ys, xs, clearance, limit)
        blockers = [key for key, fn in [('graph', hits_line), ('row', hits_ink)] if fn(0, 0)]
        dx = dy = 0
        if blockers:
            log = dict(row=t.id, name=t.name, reason=blockers)
            l, u, r, v = bounds(t.ink)
            for _, _, a, b in shifts(t.axis, limit):
                if l+a < 30 or r+a > W-30 or u+b < 30 or v+b > H-30:
                    continue
                if hits_line(a, b) or hits_ink(a, b):
                    continue
                dx, dy = a, b
                move(t.ink, a, b)
                for q in t.row.items:
                    q['x'] += a
                    q['y'] += b
                t.row.x += a
                t.row.right += a
                t.row.y += b
                report['moves'].append(dict(log, dx=a, dy=b))
                break
            else:
                report['unresolved'].append(log)
        text[ys+dy, xs+dx] += 1
    s.b._check()
    return report
