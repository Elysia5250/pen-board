"""Public entry points for a handwritten page and checked, multi-page output."""
from pathlib import Path

from board import export
from delivery import deliver_boards
from guard import layout
from hand import COMPACT, GLYPHS, PADS, Hand, bounds, move, row_height


class Page(Hand):
    def row(self, x, y, z=1, slope=-.008):
        r = Row(self, x, y, z, slope)
        self.rows.append(r)
        return r

    def label(self, x, y, z=.92, slope=-.008, axis='both'):
        if axis not in ('x', 'y', 'both', 'fixed'):
            raise ValueError("Label axis must be x, y, both or fixed")
        r = self.row(x, y, z, slope)
        r.label_axis = axis
        return r

    def missing(self, text):
        """List undefined movements in order, ignoring inline math markup."""
        return ''.join(dict.fromkeys(c for c in normalize(text)
                                     if c not in GLYPHS and c not in self.extra and c not in '_^√'))


def page(phase=11):
    return Page(phase)


def _checked(pages):
    sheets = [pages] if isinstance(pages, Page) else list(pages)
    if not sheets or any(not s.b.traces for s in sheets):
        raise ValueError("Supply at least one non-empty sheet and omit blank pages")
    reports = [layout(s) for s in sheets]
    pending = {i: r['unresolved'] for i, r in enumerate(reports, 1) if r['unresolved']}
    if pending:
        raise ValueError(f"Adjust overlapping rows or labels, then rerun: {pending}")
    return [s.b for s in sheets], reports


def deliver(title, questions, *, directory=None, formats='pdf', pagination=1):
    """Return the final paths. Default to one PDF with one A4 page per question.

    Pass a Page or ordered iterable of Pages. For short questions, pagination
    accepts a count per page or an exact list of counts, e.g. [2, 1].
    """
    boards, _ = _checked(questions)
    return deliver_boards(title, boards, directory=directory, formats=formats,
                          pagination=pagination)


def publish(stem, pages):
    """Write the original PDF/PNG/JSON working set at an explicit path."""
    boards, reports = _checked(pages)
    Path(stem).parent.mkdir(parents=True, exist_ok=True)
    export(stem, boards)
    return reports


def normalize(text):
    return ''.join(str(text).replace('，', ',').replace('−', '-').split())


def part(text, start):
    """Read a single symbol or a balanced group after a script or radical."""
    if start >= len(text) or text[start] in '_^}':
        raise ValueError(f'Missing operand in {text!r}')
    if text[start] != '{':
        return text[start], start+1
    depth = 1
    for i in range(start+1, len(text)):
        depth += (text[i] == '{') - (text[i] == '}')
        if depth == 0:
            if i == start+1:
                break
            return text[start+1:i], i+1
    raise ValueError(f'Empty or unbalanced group in {text!r}')


class Row:
    def __init__(self, s, x, y, z, slope, inline=False):
        if z <= 0:
            raise ValueError("Scale must be positive")
        self.s, self.x, self.y, self.z, self.slope = s, x, y, z, slope
        self.right = x
        self.items = []
        self.pad = None
        self.inline = inline
        self.label_axis = None

    def space(self, v):
        self.pad = v
        return self

    def _compact(self, c):
        return c in COMPACT or c in self.s.extra or '\u4e00' <= c <= '\u9fff'

    def _gap(self, a, b):
        if self.pad is not None:
            gap, self.pad = self.pad, None
            return gap
        if not a:
            return 0
        r = PADS[(self.s.i+len(self.items)*3) % len(PADS)]
        if self._compact(a) and self._compact(b):
            r = r*.67-1.85
        elif b in ',.':
            r *= .68
        elif a == ',':
            r += 3
        elif a == '.':
            r += 7 if self._compact(b) else 0
        elif self._compact(a) or self._compact(b):
            r += 2.4
        elif a == 'Σ' or b == 'Σ':
            r += 3
        elif a == '=' or b == '=':
            r += 1.8
        elif a == '-' and b == '1':
            r = 2.8
        elif a == '1' and b == '1':
            r += 4
        elif b in '()' or a in '([{' or b in '}]':
            r *= .62
        elif a in '+-' or b in '+-':
            r += .9
        return max(.45*max(.65, self.z), r*.485*self.z)

    def _place(self, start, c, adjust=0):
        strokes = self.s.b.traces[start:]
        left, _, right, _ = bounds(strokes)
        gap = self._gap(self.items[-1]['c'] if self.items else '', c)
        x, y = self.right+gap, self.y+adjust
        if not self.inline:
            y += row_height(x-self.x, self.z, self.slope, self.y)
        move(strokes, x-left, y)
        self.right = x+right-left
        self.items.append(dict(c=c, x=x, y=y, start=start, stop=start+len(strokes), gap=gap))
        if self.right > 988:
            raise ValueError(f'Row y={self.y} exceeds the right margin at {c!r}')
        return self

    def t(self, text):
        for c in normalize(text):
            start = len(self.s.b.traces)
            self.s.draw(c, self.z)
            self._place(start, c)
        return self

    def expr(self, text):
        text = normalize(text)
        pos = 0
        while pos < len(text):
            c = text[pos]
            if c in '_^':
                raise ValueError(f'No base before script in {text!r}')
            pos += 1
            if c == '√':
                term, pos = part(text, pos)
                self.root(term, z=1)
                continue
            scripts = {}
            while pos < len(text) and text[pos] in '_^':
                key = 'up' if text[pos] == '^' else 'down'
                if key in scripts:
                    raise ValueError(f'Duplicate script in {text!r}')
                scripts[key], pos = part(text, pos+1)
            if scripts:
                self.p(c, **scripts)
            else:
                self.t(c)
        return self

    def _mini(self, txt, x=0, y=0, z=1):
        start = len(self.s.b.traces)
        Row(self.s, x, y, z*self.z, 0, inline=True).expr(txt)
        return self.s.b.traces[start:]

    def p(self, base, up='', down=''):
        start = len(self.s.b.traces)
        right = bounds(self._mini(base))[2]
        z = self.z
        if up != '':
            u = self._mini(up, right+1.1*z, -10*z, .69 if base == 'W' else .65)
            move(u, 0, min(0, 10*z-bounds(u)[3]))
        if down != '':
            d = self._mini(down, right+1.35*z, 14.8*z, .618)
            if up != '':
                move(d, 0, max(0, bounds(u)[3]+2.1*z-bounds(d)[1]))
        return self._place(start, str(base))

    def _fraction(self, u, d, z):
        top, bot = self._mini(u, z=z), self._mini(d, z=z)
        width = max(bounds(g)[2]-bounds(g)[0] for g in (top, bot)) + 9*z*self.z
        for ink, sign in ((top, -1), (bot, 1)):
            l, t, r, b = bounds(ink)
            move(ink, (width-r-l)/2, (3.15*z+1.2)*self.z*sign-(b if sign < 0 else t))
        self.s.bar(0, 0, width, z*self.z)
        return width

    def frac(self, u, d, z=.79):
        start = len(self.s.b.traces)
        self._fraction(u, d, z)
        return self._place(start, f'{u}/{d}', 12.6*self.z)

    def expfrac(self, prefix, u, d, suffix=''):
        start = len(self.s.b.traces)
        right = bounds(self._mini('e'))[2]
        if prefix:
            right = bounds(self._mini(prefix, right+1, -14.5*self.z, .62))[2]
        i = len(self.s.b.traces)
        width = self._fraction(u, d, .46)
        dx = right+2*self.z
        move(self.s.b.traces[i:], dx, -6.8*self.z)
        if suffix:
            self._mini(suffix, dx+width+1.3*self.z, -14*self.z, .59)
        return self._place(start, 'e')

    def sigma(self, lo, hi):
        start = len(self.s.b.traces)
        l, t, r, b = bounds(self._mini('Σ', 0, -.7*self.z, 1.07))
        for txt, sign in ((hi, -1), (lo, 1)):
            ink = self._mini(txt, z=.6)
            u, v, w, h = bounds(ink)
            move(ink, (l+r-u-w)/2+sign*1.2*self.z,
                 t-h-2.5*self.z if sign < 0 else b-v+3*self.z)
        return self._place(start, 'Σ')

    def summary(self):
        ink = [tr for q in self.items for tr in self.s.b.traces[q['start']:q['stop']]]
        return {'y': self.y, 'text': ''.join(i['c'] for i in self.items),
                'bounds': bounds(ink), 'items': self.items}

    def integral(self, lo='', hi=''):
        # Both labels start to the right of the corresponding end of the stem.
        a = len(self.s.b.traces)
        zz = self.z
        stem = self._mini('∫')
        _, t, _, b = bounds(stem)
        move(stem, 0, 12*zz-(t+b)/2)
        for label, end in ((hi,stem[0].points[0]), (lo,stem[-1].points[-1])):
            if label == '':
                continue
            part = self._mini(label, z=.58)
            l,t,r,b = bounds(part)
            band = [x+rad for tr in stem for x,y,rad in tr.samples()
                    if abs(y-end[1]) <= .5*(b-t)+3*zz]
            left = max([end[0]]+band) + 5.3*zz
            move(part, left-l, end[1]-(t+b)/2)
        return self._place(a, '∫')

    def root(self, top, denominator=None, z=.85):
        """A radical with either simple, scripted or stacked contents."""
        start=len(self.s.b.traces)
        k=self.z
        if denominator is None:
            self._mini(top,z=z)
        else:
            self._fraction(top,denominator,z)
        body=self.s.b.traces[start:]
        l,t,r,b=bounds(body)
        # A regular character sits on the same baseline as the surrounding row.
        dy=12.6*k if denominator is not None else 22.7*k*(1-z)
        move(body,20*k-l,dy)
        t+=dy
        b+=dy
        w=r-l+24*k
        yy=t-4.3*k
        h=b-yy
        self.s.b.pen('sqrt',width=1.54*k**.4,color='#29272e').stroke(
             [(0,yy+.66*h),(4*k,yy+.57*h),(9*k,b+1*k),(17*k,yy),
              (w*.66+6*k,yy-.5*k),(w,yy-.8*k)],smooth=False)
        return self._place(start,'√')
