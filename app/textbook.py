"""Original textbook page references and bounded PDF previews."""
import json
from functools import lru_cache
import os
import shutil
import subprocess
from threading import BoundedSemaphore
import zlib

from pypdf import PdfReader
from pypdf.generic import ContentStream

from . import config
from .course_defaults import DEFAULT_KNOWLEDGE_POINTS


SOURCE_ID = 'textbook-scanned-v6'
TITLE = '王珊《数据库系统概论》第6版'
CHECKSUM = '6b1060d2ed30aedc981696678358cd17c1ab66c67353a36271090c181b86952a'
PAGE_OFFSET = 26
# Printed page starts for course chapters 1–12 and the next chapter.
CHAPTER_STARTS = (3, 33, 67, 127, 151, 171, 201, 241, 275, 301, 319, 333, 355, 373)
INDEX_DIR = config.ROOT / 'data' / 'course_library'
RENDER_SLOTS = BoundedSemaphore(2)
MAX_PAGE_IMAGE_BYTES = 8 * 1024 ** 2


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


def indexed_outline():
    """Return the verified table of contents for the indexed scanned edition."""
    chapters = {}
    for point in DEFAULT_KNOWLEDGE_POINTS:
        chapter = int(point.chapter.split('章', 1)[0][1:])
        chapters.setdefault(chapter, {'title': point.chapter, 'printed_page': CHAPTER_STARTS[chapter - 1],
                                      'page': CHAPTER_STARTS[chapter - 1] + PAGE_OFFSET, 'children': []})
    sections = {row['section']: row['printed_page'] for row in _index().values()}
    for title, printed_page in sorted(sections.items(), key=lambda item: item[1]):
        chapter = int(title.split('.', 1)[0])
        if chapter in chapters:
            chapters[chapter]['children'].append({'title': title, 'printed_page': printed_page,
                                                  'page': printed_page + PAGE_OFFSET, 'children': []})
    return list(chapters.values())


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


@lru_cache(maxsize=32)
def pdf_page_count(path, modified_ns):
    info = shutil.which('pdfinfo')
    if info:
        try:
            metadata = _run_pdf_tool([info, str(path)])
            for line in metadata.splitlines():
                key, _, value = line.partition(b':')
                if key == b'Pages' and value.strip().isdigit():
                    return int(value)
        except (OSError, subprocess.SubprocessError):
            pass
    with path.open('rb') as stream:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ValueError('教材 PDF 已加密')
        return len(reader.pages)


def _run_pdf_tool(args):
    # The converter only needs platform settings, never application credentials.
    allowed = {'PATH', 'SYSTEMROOT', 'WINDIR', 'TMP', 'TEMP', 'TMPDIR', 'HOME', 'USERPROFILE',
               'APPDATA', 'LOCALAPPDATA', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMDATA',
               'LANG', 'LC_ALL', 'LC_CTYPE', 'FONTCONFIG_FILE', 'FONTCONFIG_PATH'}
    environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    return subprocess.run(
        args,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=12,
        env=environment, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=True,
    ).stdout


def _render_pdf_page(renderer, path, physical_page):
    page = str(physical_page)
    return _run_pdf_tool([renderer, '-f', page, '-l', page, '-cropbox', '-scale-to', '1600',
                          '-jpeg', '-singlefile', str(path)])


def _scan_image(path, physical_page):
    """Read the JPEG only for an unrotated scan with invisible OCR text."""
    with path.open('rb') as stream:
        reader = PdfReader(stream)
        page = reader.pages[physical_page - 1]
        if page.rotation or page.get('/Annots'):
            raise ValueError('页面需要 PDF 渲染器')
        content = page['/Contents']
        filters = content.get('/Filter') if hasattr(content, 'get') else None
        raw = getattr(content, '_data', b'')
        if not raw or len(raw) > 512 * 1024 or filters not in (None, '/FlateDecode', '/Fl'):
            raise ValueError('页面需要 PDF 渲染器')
        if filters:
            try:
                check = zlib.decompressobj()
                if len(check.decompress(raw, 512 * 1024 + 1)) > 512 * 1024 or check.unconsumed_tail:
                    raise ValueError('页面需要 PDF 渲染器')
            except zlib.error as exc:
                raise ValueError('页面需要 PDF 渲染器') from exc
        operations = ContentStream(content, reader).operations
        if any(operator not in {b'q', b'Q', b'cm', b'Do', b'gs', b'BT', b'ET', b'Tr', b'Tf',
                                b'Tm', b'Td', b'TD', b'T*', b'TJ', b'Tj'}
               for _, operator in operations):
            raise ValueError('页面需要 PDF 渲染器')
        image_uses = [operands[0] for operands, operator in operations if operator == b'Do']
        transforms = [operands for operands, operator in operations if operator == b'cm']
        if len(image_uses) != 1 or len(transforms) != 1:
            raise ValueError('页面需要 PDF 渲染器')
        width, skew_y, skew_x, height, x, y = transforms[0]
        cropbox = page.cropbox
        if (skew_y or skew_x or width < cropbox.width * 0.8 or height < cropbox.height * 0.8
                or x < cropbox.left - 1 or y < cropbox.bottom - 1
                or x + width > cropbox.right + 1 or y + height > cropbox.top + 1):
            raise ValueError('页面需要 PDF 渲染器')
        text_invisible = False
        for operands, operator in operations:
            if operator == b'Tr':
                text_invisible = operands == [3]
            elif operator in {b'q', b'Q', b'BT'}:
                text_invisible = False
            elif operator in {b'TJ', b'Tj'} and not text_invisible:
                raise ValueError('页面需要 PDF 渲染器')
        image = page['/Resources']['/XObject'][image_uses[0]]
        if (image.get('/Subtype') != '/Image' or image.get('/Filter') != '/DCTDecode'
                or image.get('/SMask') or image.get('/Mask')):
            raise ValueError('页面需要 PDF 渲染器')
        return image.get_data()


@lru_cache(maxsize=12)
def outline_page_image(path, modified_ns, physical_page):
    if not RENDER_SLOTS.acquire(timeout=3):
        raise ValueError('教材原页正在渲染，请稍后重试')
    try:
        renderer = shutil.which('pdftoppm')
        if renderer:
            try:
                image = _render_pdf_page(renderer, path, physical_page)
            except (OSError, subprocess.SubprocessError):
                image = _scan_image(path, physical_page)
        else:
            image = _scan_image(path, physical_page)
        if not (image.startswith(b'\xff\xd8\xff') and len(image) <= MAX_PAGE_IMAGE_BYTES):
            raise ValueError('无法显示教材原页')
        return image
    finally:
        RENDER_SLOTS.release()
