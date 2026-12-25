from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import pypdfium2 as pdf
from PIL import Image, ImageOps

from board import Board, H, PT, W
from formula import deliver, page
from hand import bounds


def question(n):
    s = page()
    s.row(180*n, 80).t(str(n))
    return s


class DeliveryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        home = patch.object(Path, 'home', return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        self.folder = self.home / 'Documents' / 'pen-board'

    def test_default_pdf_only_in_question_order(self):
        questions = [question(i) for i in (2, 1, 3)]
        with patch('board._png', side_effect=AssertionError('Unrequested bitmap')):
            paths = deliver('通信原理_6.14-6.16', questions)
        self.assertEqual(paths, [self.folder / '通信原理_6.14-6.16.pdf'])
        self.assertEqual(list(self.folder.iterdir()), paths)
        with pdf.PdfDocument(paths[0]) as doc:
            self.assertEqual(len(doc), 3)
            for i, q in enumerate(questions):
                sheet = doc[i]
                self.assertAlmostEqual(sheet.get_width(), W*PT, places=2)
                self.assertAlmostEqual(sheet.get_height(), H*PT, places=2)
                bitmap = sheet.render(scale=1/PT)
                ink = ImageOps.invert(bitmap.to_pil().convert('L')).getbbox()
                self.assertIsNotNone(ink)
                for actual, expected in zip(ink, bounds(q.b.traces)):
                    self.assertAlmostEqual(actual, expected, delta=2)
                bitmap.close()
                sheet.close()

    def test_duplicate_name(self):
        path, = deliver('试写.PDF', question(1))
        content = path.read_bytes()
        second, = deliver('试写', question(2))
        self.assertEqual(second.name, '试写 (2).pdf')
        self.assertEqual(path.read_bytes(), content)
        self.assertNotEqual(second.read_bytes(), content)

    def test_grouping_and_multiple_formats(self):
        questions = [question(n) for n in (1, 2, 3)]
        originals = [deepcopy(q.b.traces) for q in questions]
        directory = self.home / 'elsewhere'
        paths = deliver('合页', questions, directory=directory,
                        formats=('pdf', 'json'), pagination=[2, 1])
        self.assertFalse(self.folder.exists())
        self.assertEqual([p.name for p in paths], ['合页.pdf', '合页-01.json', '合页-02.json'])
        self.assertCountEqual(directory.iterdir(), paths)
        with pdf.PdfDocument(paths[0]) as doc:
            self.assertEqual(len(doc), 2)
        combined = Board.load(paths[1])
        first, second = [bounds([t for t in combined.traces if t.group.startswith(prefix)])
                         for prefix in ('q1/', 'q2/')]
        self.assertGreater(second[1], first[3] + 50)
        self.assertAlmostEqual(second[3]-second[1], bounds(originals[1])[3]-bounds(originals[1])[1])
        self.assertEqual(bounds(Board.load(paths[2]).traces), bounds(originals[2]))
        self.assertEqual([q.b.traces for q in questions], originals)

    def test_image_only_and_fixed_count(self):
        paths = deliver('试写', [question(n) for n in (1, 2, 3)], formats='PNG', pagination=2)
        self.assertEqual([p.name for p in paths], ['试写-01.png', '试写-02.png'])
        jpg, = deliver('照片', question(1), formats='jpeg')
        self.assertCountEqual(self.folder.iterdir(), paths + [jpg])
        for path in paths + [jpg]:
            with Image.open(path) as im:
                self.assertEqual(im.format, 'JPEG' if path == jpg else 'PNG')
                self.assertEqual(im.size, (2500, 3536))
                im.verify()

    def test_late_collision_renumbers_entire_set(self):
        self.folder.mkdir(parents=True)
        old = self.folder / '试写-02.json'
        old.write_bytes(b'previous')
        paths = deliver('试写', [question(1), question(2)], formats=('json', 'pdf'))
        self.assertEqual([p.name for p in paths],
                         ['试写 (2).pdf', '试写 (2)-01.json', '试写 (2)-02.json'])
        self.assertEqual(old.read_bytes(), b'previous')
        self.assertCountEqual(self.folder.iterdir(), paths + [old])

    def test_bad_inputs_and_overflow_leave_no_files(self):
        for value in (0, -1, True, [2], [1, 0], [1.0], []):
            with self.subTest(value=value), self.assertRaises(ValueError):
                deliver('test', question(1), pagination=value)
        for title in ('', '..', '../test', 'a\\b', '.pdf'):
            with self.subTest(title=title), self.assertRaises(ValueError):
                deliver(title, question(1))
        for formats in ('docx', []):
            with self.assertRaises(ValueError):
                deliver('test', question(1), formats=formats)
        tall = question(1)
        tall.row(80, 800).t('2')
        with self.assertRaisesRegex(ValueError, 'Page 2 cannot fit question 3'):
            deliver('test', [question(3), tall, tall], pagination=[1, 2])
        with self.assertRaisesRegex(ValueError, 'blank'):
            deliver('test', [question(1), page()])
        overlap = question(1)
        overlap.line(50, 90, 500, 90)
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            deliver('test', [question(2), overlap])
        self.assertFalse(any(p.is_file() for p in self.home.rglob('*')))

    def test_write_failure_rolls_back_all_files(self):
        with patch('delivery.copyfileobj', side_effect=[None, OSError('disk full')]):
            with self.assertRaisesRegex(OSError, 'disk full'):
                deliver('test', question(1), formats=('pdf', 'json'))
        self.assertFalse(list(self.folder.iterdir()))
