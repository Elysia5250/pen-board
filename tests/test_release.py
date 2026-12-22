"""Run from the repository with scripts/ink -m unittest discover -s tests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import pypdfium2 as pdf
from PIL import Image

from board import Board, H, PT, W
from formula import page, publish
from guard import layout
from hand import BEAT, GLYPHS, bounds


class WritingTests(TestCase):
    def test_all_gestures(self):
        for name, variants in GLYPHS.items():
            self.assertEqual(len(name), 1)
            self.assertTrue(variants)
            for code in variants:
                with self.subTest(name=name):
                    s = page()
                    s.define(name, code)
                    s.row(100, 100).t(name)
                    self.assertTrue(s.check())

    def test_page_local(self):
        a, b = page(), page()
        self.assertEqual(a.missing('右移x_1√{10}移'), '移')
        a.define('移', '0 0 10 20')
        self.assertFalse(a.missing('右移'))
        self.assertEqual(b.missing('右移'), '移')

    def test_digit_baseline(self):
        for phase in range(len(BEAT)):
            s = page(phase)
            items = s.row(80, 80, slope=-.02).t('32110642').items
            feet = [bounds(s.b.traces[q['start']:q['stop']])[3]-q['y'] for q in items]
            self.assertLess(max(feet)-min(feet), 1.71)
            s.check()

    def test_limits_on_right(self):
        for k in range(len(BEAT)):
            s = page(k)
            s.row(95, 95).integral(0, 1)
            stem = s.b.traces[0]
            for end, (_, start, count) in zip((stem.points[0], stem.points[-1]), s.log[1:]):
                l, t, _, b = bounds(s.b.traces[start:start+count])
                self.assertAlmostEqual((t+b)/2, end[1])
                self.assertGreaterEqual(l-end[0], 5)

    def test_exponents_and_bars(self):
        s = page()
        s.row(80, 86).sigma('n=0','N-1').t('x(n)').expfrac('-j','2π','N','nk')
        s.row(80, 196).expfrac('', '1', '2').frac('T_s^2', '2πk')
        self.assertEqual(sum(t.group == 'bar' for t in s.b.traces), 3)
        self.assertFalse(layout(s)['unresolved'])

    def test_invalid_input(self):
        for invalid in ('x_', 'x^{}', 'x^{n', 'x__1', 'x_1_2', '√', '√{}', '1/2'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                page().row(80, 50).expr(invalid)

    def test_fixed_labels_are_counted(self):
        s = page()
        s.row(100, 100).t('x')
        s.label(200, 300, axis='fixed').t('0')
        s.label(200, 350, axis='y').t('1')
        self.assertEqual(layout(s)['labels'], 2)

    def test_preflight_all_pages(self):
        a, b = page(), page()
        a.row(80, 80).t('1')
        b.line(50, 90, 500, 90)
        b.row(80, 80).t('1')
        with TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, 'overlapping'):
                publish(Path(d)/'doc', [a, b])
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_export_roundtrip(self):
        a, b = page(), page(23)
        a.row(65, 70).expr('P_s=').root('2','N_0')
        b.row(70, 75).t('求和').sigma('n=0', '3').t('x(n)')
        with TemporaryDirectory() as d:
            stem = Path(d)/'out'/'test'
            publish(stem, [a, b])
            with pdf.PdfDocument(stem.with_suffix('.pdf')) as doc:
                self.assertEqual(len(doc), 2)
                self.assertAlmostEqual(doc[0].get_width(), W*PT, places=2)
                self.assertAlmostEqual(doc[1].get_height(), H*PT, places=2)
            for i in [1, 2]:
                target = Path(f'{stem}-{i:02}.json')
                Board.load(target).save(stem.with_suffix('.json'))
                self.assertEqual(json.loads(target.read_text()), json.loads(stem.with_suffix('.json').read_text()))
                with Image.open(target.with_suffix('.png')) as im:
                    self.assertEqual(im.size, (2500, 3536))
                    im.verify()
