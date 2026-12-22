"""Frozen writing movements, pressure and row anchors. No sample pages are needed."""
import json
from collections import Counter
from math import hypot, sin, tanh
from pathlib import Path

from board import Board

_style = json.loads((Path(__file__).resolve().parents[1] / "assets" / "hand.json").read_text(encoding="utf-8"))
COMPACT = frozenset(_style["compact"])
GLYPHS = {c: tuple(codes) for group in _style.values() for c, codes in group.items()}

# Cadence of a run of glyphs. In order: reach, height, slant and pen pressure.
BEAT = ((1,.99,.01,1),(.94,.98,.057,1.08),(1.04,.91,-.018,.91),
      (.96,1.06,.018,1.03),(1.03,1.02,.045,.94),(.99,.95,.008,1.02),
      (1.06,1.075,-.031,.99),(.9,.92,.026,.9),(1.02,1.05,.064,1.09),
      (.97,1,.015,1.04),(.91,.99,.042,.98),(1.11,1.04,-.01,1.07),
      (.99,.93,-.022,1.03),(1,1,.014,.94),(.91,1.02,.042,.98),
      (.99,.96,.01,1.07),(1.03,.91,-.049,.98),(1,1.08,.035,1.04),
      (.96,.95,.033,.95),(1.09,1,.005,.99),(.97,.92,.024,.97),
      (1.03,1.02,-.036,1.03),(.96,.98,.051,1),(.97,1.04,.012,1.1))
# Natural advances between visible extents, measured on the enlarged reference.
PADS = (7,5,10,6,4,8,6,9,3.8,7,5,9,12,5,7,9,6,4.5,8,6,11,6,5,7,4,6,8,11,6)


def row_height(distance, z, slope, origin_y):
    """One drift per row, plus the writer-specified incline. Zero at the left edge."""
    phase=.135*origin_y
    return slope*distance + 1.12*z*(sin(phase+distance/(96*z))-sin(phase))

def vertical_shift(c, top, bottom, z, scale):
    """Place an already drawn glyph. Never stretch or rotate existing ink.

    Each anchor uses a small, bounded part of the glyph's native variation.
    Custom marks drawn outside the writing band keep their local offset.
    """
    t,b=top/z,bottom/z
    middle=(t+b)/2
    if (len(c)==1 and '\u4e00'<=c<='\u9fff'):
        # Exclude a long trailing stroke from the normal Chinese writing band.
        source=(max(-8.,t)+min(27.5,b))/2
        target,limit=10.5,1.05
    elif c in {'+','-','−','×','÷','=','≈','≠','>','<','±','∥','∞','Σ','…','(',')','[',']','{','}','|'}:
        source,target,limit=middle,12.1,.5
    elif c in {'.','。',','}:
        source,target,limit=(middle,22.7,.42) if c!=',' else (t,19.3,.6)
    elif c in {'y','g','j','q','p','μ','β','ρ','f'}:
        # The foot of a descender must not pull the rest of its letter up.
        source,target,limit=scale*45/z,.485*45,.65
    elif t>13 or b<10 or b>33 or t < -7:
        # A custom pre-positioned symbol, e.g. a subscript inside a fraction.
        source,target,limit=scale*45/z,.485*45,.6
    else:
        # Place Latin stems and digits by the foot. Shorter letters retain
        # their x-height. A small overshoot is normal on a long vertical.
        source=b
        target=23.1 if c.isupper() or c.isdecimal() else 22.4
        limit=.85
    error=source-target
    return z*(-error+limit*tanh(error/3.5))


def bounds(traces):
    points = [p for t in traces for p in t.samples()]
    if not points:
        raise ValueError("Empty stroke group or missing formula operand")
    return (min(x-r for x, y, r in points), min(y-r for x, y, r in points),
            max(x+r for x, y, r in points), max(y+r for x, y, r in points))


def move(traces, dx, dy=0):
    for tr in traces:
        tr.points = [(x+dx, y+dy, p) for x, y, p in tr.points]


def corner(p, q, c):
    return tuple(x*(1-c) + y*c for x, y in zip(p, q))


def pressure(tr, phase):
    pts = tr.points
    if len(pts) < 2:
        return
    sm = []
    for j, (x, y, w) in enumerate(pts):
        a, b = pts[max(j-1, 0)], pts[min(j+1, len(pts)-1)]
        dx, dy = b[0]-a[0], b[1]-a[1]
        dip = .12*dy/(hypot(dx, dy)+.01)
        w *= 1 + dip + .117*sin(phase+j*1.51)
        if j == len(pts)-1:
            w *= .8 if phase % 4 else 1.04
        sm.append((x, y, max(.23, w)))
    if len(sm) > 2:
        # Round each corner once, retaining the narrow folds on reversals.
        out = [sm[0]]
        for a, b, c in zip(sm, sm[1:], sm[2:]):
            u, v = (b[0]-a[0], b[1]-a[1]), (c[0]-b[0], c[1]-b[1])
            ct = (u[0]*v[0] + u[1]*v[1])/(hypot(*u)*hypot(*v)+.001)
            k = .08 if ct < -.57 else .19
            out.extend([corner(b, a, k), corner(b, c, k)])
        sm = out + [sm[-1]]
    tr.points = sm


class Hand:
    def __init__(self, phase=11):
        self.b = Board()
        self.counter = Counter()
        self.i = phase
        self.rows = []
        self.log = []
        self.extra = {}

    def define(self, label, code):
        """A local gesture is private to this page."""
        codes = (code,) if isinstance(code, str) else tuple(code)
        if len(label) != 1 or not codes or not all(isinstance(v, str) and v.strip() for v in codes):
            raise ValueError("Supply one character and one or more stroke strings")
        self.extra[label] = codes

    def draw(self, c, z, code=None):
        i, n = self.i, self.counter[c]
        sx, sy, lean, ink = BEAT[i % len(BEAT)]
        if code is None:
            variants = self.extra.get(c) or GLYPHS.get(c)
            if not variants:
                raise ValueError(f"Missing gesture {c!r}. Define it on this page with s.define().")
            code = variants[(n + n//(len(variants)+1)) % len(variants)]
        start = len(self.b.traces)
        height = .485*z*(1+(sy-1)*1.38)
        width = .485*z*(1+(sx-1)*1.33)
        pen = self.b.jot('pen'+str(start), 0, 0, scale=height, aspect=width/height,
                         width=1.58*(1+(ink-1)*1.4)*z**.34, lean=0 if c == '1' else lean,
                         rise=(.002, .042, -.022, .065, -.025)[i % 5],
                         color=('#2e2b30', '#27262c', '#3b393f', '#29272c', '#2d2b30')[i % 5],
                         rounding=.97)
        pen(code)
        strokes = self.b.traces[start:]
        for j, tr in enumerate(strokes):
            pressure(tr, i+5*j)
        _, top, _, bottom = bounds(strokes)
        move(strokes, 0, vertical_shift(c, top, bottom, z, height))
        self.log.append([c, start, len(strokes)])
        self.i += 1
        self.counter[c] += 1
        return strokes

    def line(self, x, y, x2, y2, width=1.6):
        self.b.pen('edge', width=width, color='#27232b').stroke([(x,y), (x2,y2)], smooth=False)

    def bar(self, x, y, w, z=1):
        dy = (-1, -1.45, -.64, .38, -1.7, .56, -1.1)[self.i % 7]*z
        self.b.pen('bar', width=1.58*z**.29, color='#25232a').stroke(
            [(x, y, .87), (x+w*.36, y+dy*.56, 1.09), (x+w, y+dy, .85)])

    def check(self):
        self.b._check()
        for c, i, n in self.log:
            if c == '1' and (n != 1 or len({p[0] for p in self.b.traces[i].points}) != 1):
                raise ValueError("Digit 1 must be a single vertical stroke")
        return [r.summary() for r in self.rows if r.items]

    def render(self):
        self.check()
        return self.b
