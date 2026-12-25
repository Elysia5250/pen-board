"""A4 stroke board. Coordinates in 0.21 mm, y down. No glyph or font lookup."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from io import BytesIO
import json
import math as m
from pathlib import Path

import pypdfium2
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

PT = 210 * 72 / 25.4 / 1000
W, H = 1000, 297 / .21
INK = '#142641'


def _direction(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = m.hypot(dx, dy)
    return dx / d, dy / d, d


def _sample(points, smooth, rounding=1.0):
    """Hermite interpolation with short tangents at hooks and a linear pressure channel."""
    yield points[0]
    edges = [_direction(a, b) for a, b in zip(points, points[1:])]
    if not smooth:
        yield from points[1:]
        return
    if len(points) == 2:
        # A single vertical or bar still has a full-pressure middle. With just
        # the two end samples, lift-off thins the entire stroke.
        a, b = points
        n = max(3, min(64, m.ceil(edges[0][2] / 1.8)))
        for j in range(1, n):
            yield tuple(u + (v-u)*j/n for u,v in zip(a, b))
        yield b
        return
    tangents = [(0, 0)]
    for (u, v, l), (x, y, r) in zip(edges, edges[1:]):
        k = min(l, r) * .47
        if rounding != 1:
            # Keep broad sweeps continuous but shorten the tangent where
            # the pen reverses. The authored turn itself stays in place.
            alignment = max(0, u*x + v*y)
            k *= rounding + (1-rounding)*alignment**2
        tangents.append(((u + x) * k, (v + y) * k))
    tangents.append((0, 0))
    for i, (a, b) in enumerate(zip(points, points[1:])):
        dist = edges[i][2]
        n = max(3, min(30, m.ceil(dist / 2.4)))
        for j in range(1, n + 1):
            t = j / n
            h = t*t*(3 - 2*t)
            x, y = (a[k] + (b[k] - a[k])*h + t*(1-t)*(
                (1-t)*tangents[i][k] - t*tangents[i+1][k]) for k in (0, 1))
            yield x, y, a[2] + (b[2] - a[2])*t


@dataclass
class Trace:
    group: str
    color: str
    width: float
    smooth: bool
    points: list
    rounding: float = 1.

    def samples(self):
        pts = list(_sample(self.points, self.smooth, self.rounding))
        if len(pts) == 1:
            x, y, p = pts[0]
            yield x, y, self.width*p/2
            return
        distances = [0]
        for a, b in zip(pts, pts[1:]):
            distances.append(distances[-1] + m.dist(a[:2], b[:2]))
        total = distances[-1]
        for i, ((x, y, p), s) in enumerate(zip(pts, distances)):
            prev, nxt = pts[max(0, i-1)], pts[min(len(pts)-1, i+1)]
            dy = (nxt[1] - prev[1]) / max(m.dist(prev[:2], nxt[:2]), 1e-9)
            # Small directional nib bias and a softer lift at the end of free strokes.
            if self.smooth:
                p *= (1 + .085*dy - .06*(1-abs(dy)))
                p *= 1 - .20*m.exp(-s/2.6) - .34*m.exp((s-total)/3.8)
                # Lighten a quick upstroke and let a long exit trail off.
                if self.rounding < 1:
                    lift = .24*max(0, -dy) + .41*min(1, total/10)*m.exp((s-total)/2.2)
                    p *= 1 - (1-self.rounding)*lift
            yield x, y, max(.06, p*self.width/2)

    def draw(self, c):
        # One nonzero fill per stroke avoids seams between overlapping nib footprints.
        path = c.beginPath()
        pts = list(self.samples())
        edges = [_direction(a, b) for a, b in zip(pts, pts[1:])]
        for (x,y,r), (u,v,s), (dx,dy,_) in zip(pts, pts[1:], edges):
            path.moveTo(x + dy*r, y - dx*r)
            path.lineTo(u + dy*s, v - dx*s)
            path.lineTo(u - dy*s, v + dx*s)
            path.lineTo(x - dy*r, y + dx*r)
            path.close()
        for i, (x, y, r) in enumerate(pts):
            if 0 < i < len(edges):
                a, b = edges[i-1], edges[i]
                if a[0]*b[0] + a[1]*b[1] > .99999:
                    continue
            path.circle(x,y,r)
        c.setFillColor(HexColor(self.color))
        c.drawPath(path, fill=1, stroke=0, fillMode=1)


class Pen:
    def __init__(self, board, group, x, y, scale, width, lean, color, aspect=1, rise=0, rounding=1):
        if not 0 <= rounding <= 1:
            raise ValueError('rounding must be between 0 and 1')
        self.rounding = rounding
        self.board, self.group, self.x, self.y = board, group, x, y
        self.scale, self.width, self.lean, self.color = scale, width, lean, color
        self.aspect, self.rise = aspect, rise
        self._pending = None

    def stroke(self, points, *, smooth=True, width=None, rounding=None):
        """One pen contact. Points are (x,y) or (x,y,pressure)."""
        size = self.width if width is None else width
        rounding = self.rounding if rounding is None else rounding
        if not 0 <= rounding <= 1:
            raise ValueError('rounding must be between 0 and 1')
        if not m.isfinite(size) or size <= 0:
            raise ValueError('Pen width must be positive')
        out = []
        for x, y, *pressure in points:
            p, = pressure or (1.0,)
            u = self.aspect*x - self.lean*y
            point = (self.x + self.scale*u, self.y+self.scale*(y-self.rise*u), p)
            if not all(map(m.isfinite, point)) or p < 0:
                raise ValueError('Non-finite coordinates or negative pressure')
            if out and point[:2] == out[-1][:2]:
                out[-1] = point
            else:
                out.append(point)
        if not out:
            raise ValueError('Empty stroke')
        self.board.traces.append(Trace(self.group, self.color, size, smooth, out, rounding))
        return self

    def down(self, x, y, p=1):
        if self._pending is not None:
            raise RuntimeError('Lift the pen before starting a new stroke')
        self._pending = [(x,y,p)]
        self.board._open.add(self)
        return self

    def move(self, x, y, p=1):
        if self._pending is None:
            raise RuntimeError('Call down first')
        self._pending.append((x,y,p))
        return self

    def up(self):
        if self._pending is None:
            raise RuntimeError('No stroke in progress')
        self.stroke(self._pending)
        self._pending = None
        self.board._open.remove(self)
        return self

    def __call__(self, strokes, x=0, y=0, scale=1, width=None, *, rounding=None):
        """'/' lifts, '~' lightly links two movements, '!' marks corners, x y@p sets pressure."""
        for s in strokes.split('/'):
            s = s.strip()
            angular = s.startswith('!')
            points = []
            for part in (s[1:] if angular else s).split('~'):
                coords = part.replace(',', ' ').split()
                if len(coords) % 2 or not coords:
                    raise ValueError(f'Expected x y pairs in {self.group}: {part!r}')
                for i in range(0, len(coords), 2):
                    ordinate, sep, pressure = coords[i+1].partition('@')
                    u, v = x + scale*float(coords[i]), y + scale*float(ordinate)
                    if i == 0 and points:
                        # A deliberate light return within a glyph, in one contact.
                        a, b, _ = points[-1]
                        if (a,b) != (u,v):
                            for t in (.28, .72):
                                points.append((a+(u-a)*t, b+(v-b)*t, .31))
                    points.append((u, v, float(pressure) if sep else 1.0))
            self.stroke(points, smooth=not angular, width=width, rounding=rounding)
        return self


class Board:
    def __init__(self):
        self.traces = []
        self._open = set()

    def pen(self, group, x=0, y=0, scale=1, width=2.35, lean=0, color=INK, *, aspect=1, rise=0):
        return Pen(self, group, x, y, scale, width, lean, color, aspect, rise)

    def hand(self, group, x=0, y=0, scale=.82, width=1.65, lean=.025,
             color='#201e24', *, aspect=.84, rise=.012):
        """Compact writing in a local frame. Geometry stays on the unscaled pen."""
        return self.pen(group, x, y, scale, width, lean, color, aspect=aspect, rise=rise)

    def jot(self, group, x=0, y=0, scale=.87, width=1.56, lean=.03,
            color='#211f26', *, aspect=.71, rise=.012, rounding=.31):
        """Tall, narrow letters with a short turn. Ink and geometry are independent."""
        return Pen(self, group, x, y, scale, width, lean, color, aspect, rise, rounding)

    def undo(self):
        return self.traces.pop()

    def erase(self, group):
        self.traces[:] = [t for t in self.traces if t.group != group]

    def shift(self, group, dx, dy):
        for t in self.traces:
            if t.group == group:
                t.points = [(x+dx, y+dy, p) for x,y,p in t.points]

    def bounds(self):
        boxes = {}
        for t in self.traces:
            b = boxes.setdefault(t.group, [m.inf, m.inf, -m.inf, -m.inf])
            for x,y,r in t.samples():
                b[:] = min(b[0],x-r), min(b[1],y-r), max(b[2],x+r), max(b[3],y+r)
        return boxes

    def save(self, path):
        self._check()
        Path(path).write_text(json.dumps([asdict(t) for t in self.traces],
                                         ensure_ascii=False), encoding='utf8')

    @classmethod
    def load(cls, path):
        b = cls()
        b.traces = [Trace(**t) for t in json.loads(Path(path).read_text(encoding='utf8'))]
        return b

    def _check(self):
        if self._open:
            raise RuntimeError('Unfinished stroke, call up() before rendering')
        for name,(l,t,r,b) in self.bounds().items():
            if l < 0 or t < 0 or r > W or b > H:
                raise ValueError(f'Ink off page in {name}: {(l,t,r,b)}')

    def preview(self, path, box=None, scale=1, grid=False):
        """Render the actual PDF, optionally zooming to a (left,top,right,bottom) rectangle."""
        self._check()
        _png(_pdf([self], box, grid), path, 0, scale)

    def export(self, stem, scale=2.5):
        export(stem, [self], scale)


def _pdf(pages, box=None, grid=False):
    l,t,r,b = box if box is not None else (0,0,W,H)
    if not (0 <= l < r <= W and 0 <= t < b <= H):
        raise ValueError('Invalid preview rectangle')
    buf = BytesIO()
    c = Canvas(buf, pagesize=((r-l)*PT,(b-t)*PT), pageCompression=1, invariant=1)
    c.setTitle('Pen board')
    for page in pages:
        c.transform(PT,0,0,-PT,-l*PT,b*PT)
        if grid:
            c.setStrokeColor(HexColor('#bed2da'))
            for a in range(0, int(H), 25):
                c.setLineWidth(.65 if a % 100 == 0 else .24)
                c.line(0,a,W,a)
                if a < W:
                    c.line(a,0,a,H)
        for stroke in page.traces:
            stroke.draw(c)
        c.showPage()
    c.save()
    return buf.getvalue()


def _png(data, path, index, scale):
    with pypdfium2.PdfDocument(data) as doc:
        page = doc[index]
        bitmap = page.render(scale=scale*2/PT)
        image = bitmap.to_pil().convert('RGB')
        bitmap.close()
        page.close()
        options = {'quality': 95} if Path(path).suffix.lower() in ('.jpg', '.jpeg') else {}
        image.resize((round(image.width/2), round(image.height/2)),
                     Image.Resampling.LANCZOS).save(path, dpi=(scale*25.4/.21,)*2, **options)


def export(stem, pages, scale=2.5, *, formats=('pdf', 'json', 'png')):
    """Write requested files at an explicit stem. Keep the original defaults for scripts."""
    if isinstance(formats, str):
        formats = [formats]
    kinds = {str(f).lower().lstrip('.') for f in formats}
    if 'jpeg' in kinds:
        kinds.remove('jpeg')
        kinds.add('jpg')
    if not kinds or kinds - {'pdf', 'png', 'jpg', 'json'}:
        raise ValueError('Choose one or more formats: pdf, png, jpg, json')
    pages = list(pages)
    if not pages:
        raise ValueError('Supply at least one page')
    for p in pages:
        p._check()
    paths = []
    if kinds != {'json'}:
        data = _pdf(pages)
    if 'pdf' in kinds:
        target = Path(f'{stem}.pdf')
        target.write_bytes(data)
        paths.append(target)
    for i, p in enumerate(pages):
        name = str(stem) if len(pages)==1 else f'{stem}-{i+1:02}'
        if 'json' in kinds:
            target = Path(name+'.json')
            p.save(target)
            paths.append(target)
        for kind in ('png', 'jpg'):
            if kind in kinds:
                target = Path(f'{name}.{kind}')
                _png(data, target, i, scale)
                paths.append(target)
    return paths
