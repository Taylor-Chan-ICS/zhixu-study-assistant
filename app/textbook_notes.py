"""Plan textbook notes from verified PDF page starts, independent of course name."""
import unicodedata

from .textbook_outline import _page_text


def _physical_page(entry, total_pages):
    page = entry.get('page')
    return page if type(page) is int and 0 < page <= total_pages else None


def chapter_units(entries, chapter_index, total_pages):
    """Keep chapter and section boundaries, including headings sharing a page."""
    def flatten(entry, path):
        yield entry, path
        for index, child in enumerate(entry.get('children', [])):
            yield from flatten(child, f'{path}.{index}')

    chapter = entries[chapter_index]
    rows = list(flatten(chapter, str(chapter_index)))
    following_chapter = entries[chapter_index + 1] if chapter_index + 1 < len(entries) else None
    units = []
    previous_chapter = entries[chapter_index - 1] if chapter_index else None
    previous_starts = [_physical_page(entry, total_pages) for entry, _ in flatten(previous_chapter, '')] if previous_chapter else []
    last_start = max((page for page in previous_starts if page is not None), default=0)
    for index, (entry, path) in enumerate(rows):
        start = _physical_page(entry, total_pages)
        # A bad or out-of-order link must not turn another section into a source.
        if start and start < last_start:
            start = None
        peer = rows[index + 1][0] if index + 1 < len(rows) else None
        following = peer or following_chapter
        boundary = _physical_page(following, total_pages) if following else None
        stop_title = peer['title'] if peer and boundary is not None else None
        end = None
        if start is not None:
            if boundary is not None and boundary >= start:
                end = boundary if peer or boundary == start else boundary - 1
            elif following:
                # An unresolved next start does not justify reading across it.
                end = start
            else:
                end = total_pages
        if following_chapter:
            chapter_boundary = _physical_page(following_chapter, total_pages)
            if chapter_boundary and start and chapter_boundary < start:
                start = end = None
            elif chapter_boundary and end and end >= chapter_boundary:
                if start < chapter_boundary:
                    end, stop_title = chapter_boundary - 1, None
                else:
                    end = chapter_boundary
                    if stop_title is None or boundary != chapter_boundary:
                        stop_title = following_chapter['title']
        units.append({'path': path, 'title': entry['title'], 'start': start, 'end': end,
                      'shares_start': start == last_start, 'stop_title': stop_title})
        if start is not None:
            last_start = start
    return units


def _heading_key(title):
    return ''.join(char for char in unicodedata.normalize('NFKC', title).casefold() if char.isalnum())


def _heading_at(lines, title):
    wanted = _heading_key(title)
    if not wanted:
        return None
    for index, line in enumerate(lines):
        key = _heading_key(line)
        if key == wanted or (key and _heading_key(''.join(lines[index:index + 2])) == wanted):
            return index
    return None


def unit_sources(reader, unit):
    """Return bounded text excerpt identifiers and candidates for scan reading."""
    sources = []
    for page in range(unit['start'], unit['end'] + 1):
        raw = _page_text(reader, page - 1).replace('\x00', '')
        if not raw.strip():
            if reader.pages[page - 1].get('/Contents') is not None:
                sources.append({'id': f'p{page}-scan', 'page': page, 'content': '', 'scan': True})
            continue
        lines = raw.splitlines()
        start = 0
        if page == unit['start']:
            heading = _heading_at(lines, unit['title'])
            if heading is not None:
                start = heading
            elif unit['shares_start']:
                continue
        end = len(lines)
        if page == unit['end'] and unit['stop_title']:
            stop = _heading_at(lines, unit['stop_title'])
            if stop is not None:
                end = stop
            elif page != unit['start'] or unit['shares_start']:
                continue  # Do not treat an unverified next-section page as evidence.
        prose = '\n'.join(lines[start:end]).strip()
        if len(prose) <= len(unit['title']) and _heading_key(prose) == _heading_key(unit['title']):
            continue
        for offset in range(0, len(prose), 4500):
            sources.append({'id': f'p{page}-{offset // 4500 + 1}', 'page': page,
                            'content': prose[offset:offset + 4500]})
    return sources
