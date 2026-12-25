"""Pagination and non-overwriting delivery of checked handwriting."""
from contextlib import ExitStack
from dataclasses import replace
from itertools import count
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

from board import Board, H, export
from hand import bounds


def _page_counts(total, pagination):
    if type(pagination) is int and pagination > 0:
        return [min(pagination, total-i) for i in range(0, total, pagination)]
    if (isinstance(pagination, (list, tuple))
            and all(type(n) is int and n > 0 for n in pagination)
            and sum(pagination) == total):
        return pagination
    raise ValueError(f'Use a positive count per page or positive counts adding up to {total}')


def _paginate(boards, pagination):
    """Stack short answers by ink bounds without scaling or editing the originals."""
    start = 0
    margin, gap = 65, 60
    for number, size in enumerate(_page_counts(len(boards), pagination), 1):
        first = start + 1
        group = boards[start:start+size]
        start += size
        if size == 1:
            yield group[0]
            continue
        sheet = Board()
        y = margin
        for index, board in enumerate(group, first):
            _, top, _, bottom = bounds(board.traces)
            if y + bottom - top > H - margin:
                raise ValueError(f'Page {number} cannot fit question {index}. '
                                 'Use fewer questions on this page.')
            dy = y - top
            for t in board.traces:
                sheet.traces.append(replace(t, group=f'q{index}/{t.group}',
                                            points=[(x, v+dy, p) for x, v, p in t.points]))
            y += bottom - top + gap
        yield sheet


def _place(files, directory, title):
    """Give all pages the same revision number, even on a late collision."""
    for version in count(1):
        name = title if version == 1 else f'{title} ({version})'
        paths = [directory / (name + suffix) for _, suffix in files]
        with ExitStack() as rollback:
            for (source, _), path in zip(files, paths):
                try:
                    output = path.open('xb')
                except FileExistsError:
                    break
                rollback.callback(path.unlink, missing_ok=True)
                with output, source.open('rb') as data:
                    copyfileobj(data, output)
            else:
                rollback.pop_all()
                return paths


def deliver_boards(title, boards, *, directory=None, formats='pdf', pagination=1):
    """Render the entire set before creating any final file."""
    title = str(title).strip()
    if title.lower().endswith('.pdf'):
        title = title[:-4].rstrip()
    if (not title or title.endswith('.') or any(c in title for c in '<>:"/\\|?*')
            or any(ord(c) < 32 for c in title)):
        raise ValueError('Use a plain file name and pass folders with directory=')
    pages = list(_paginate(list(boards), pagination))
    if directory is None:
        directory = Path.home() / 'Documents' / 'pen-board'
    directory = Path(directory).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp:
        stem = Path(temp) / 'book'
        files = export(stem, pages, formats=formats)
        return _place([(f, f.name[len(stem.name):]) for f in files], directory, title)
