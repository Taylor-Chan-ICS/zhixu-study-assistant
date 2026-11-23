"""Page references for the scanned sixth-edition database textbook."""
import json
from functools import lru_cache

from pypdf import PdfReader

from . import config
from .course_defaults import DEFAULT_KNOWLEDGE_POINTS


SOURCE_ID = 'textbook-scanned-v6'
TITLE = '王珊《数据库系统概论》第6版'
CHECKSUM = '6b1060d2ed30aedc981696678358cd17c1ab66c67353a36271090c181b86952a'
PAGE_OFFSET = 26
# Printed page starts for course chapters 1–12 and the next chapter.
CHAPTER_STARTS = (3, 33, 67, 127, 151, 171, 201, 241, 275, 301, 319, 333, 355, 373)
INDEX_DIR = config.ROOT / 'data' / 'course_library'


@lru_cache(maxsize=1)
def _index():
    points = {point.number: point for point in DEFAULT_KNOWLEDGE_POINTS}
    references = {}
    for part in ('1_6', '7_12'):
        path = INDEX_DIR / f'textbook_sections_{part}.json'
        for row in json.loads(path.read_text(encoding='utf-8')):
            printed_page = row['printed_page']
            chapter = int(row['section'].split()[0].split('.')[0])
            if not CHAPTER_STARTS[chapter - 1] <= printed_page < CHAPTER_STARTS[chapter]:
                raise ValueError(f'Textbook page outside chapter: {row}')
            for number in range(row['from'], row['to'] + 1):
                point = points.get(number)
                if not point or number in references:
                    raise ValueError(f'Invalid or repeated textbook reference: {number}')
                references[number] = row
    if references.keys() != points.keys():
        raise ValueError('Textbook index must cover the numbered course syllabus')
    return references


def reference(point):
    if point.catalog_number is None:
        return None
    row = _index().get(point.catalog_number)
    if row is None:
        return None
    start = row['printed_page']
    chapter = int(row['section'].split()[0].split('.')[0])
    later_starts = {entry['printed_page'] for entry in _index().values()
                    if start < entry['printed_page'] < CHAPTER_STARTS[chapter]}
    # Adjacent sections can begin partway down the same page.
    end = min(later_starts, default=CHAPTER_STARTS[chapter] - 1)
    return {
        'title': TITLE,
        'section': row['section'],
        'printed_page': start,
        'last_preview_page': end,
        'pdf_page': start + PAGE_OFFSET,
        'related': bool(row.get('related')) or not point.chapter.startswith(f'第{chapter}章 '),
    }


@lru_cache(maxsize=12)
def page_image(path, modified_ns, physical_page):
    """Return the original full-page JPEG from this edition's scanned PDF."""
    with path.open('rb') as stream:
        page = PdfReader(stream).pages[physical_page - 1]
        objects = page['/Resources']['/XObject']
        images = [objects[key] for key in objects if objects[key].get('/Subtype') == '/Image']
        if len(images) != 1 or page.rotation or images[0].get('/Filter') != '/DCTDecode':
            raise ValueError('Page is not a single full-page JPEG')
        data = images[0].get_data()
    if not data.startswith(b'\xff\xd8\xff'):
        raise ValueError('Invalid JPEG')
    return data
