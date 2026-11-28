"""Recover textbook chapter and section titles from source document structure."""
import re
import zipfile
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from pypdf import PdfReader
from pypdf.errors import PdfReadError


_MAX_INDEX_PAGES = 40
_MAX_HEADINGS = 320
_MAX_PAGE_STREAM = 2 * 1024 * 1024
_MAX_DECODED_STREAM = 8 * 1024 * 1024
_MAX_DOCX_XML = 8 * 1024 * 1024
_MAX_DOCX_ENTRIES = 5000
_CHAPTER = re.compile(
    r'^(?:第\s*([0-9零〇一二三四五六七八九十百两]+)\s*章|chapter\s+(\d{1,3})\b)[\s:：.、-]*(.*)$',
    re.I,
)
_SECTION = re.compile(r'^(\d{1,3})[.．](\d{1,3})(?:[.．]\d{1,3})*(?:[\s、:：]+|(?=[^\d.．]))\s*(\S.*)$')
_PART = re.compile(r'^(?:第\s*[0-9零〇一二三四五六七八九十百两]+\s*篇|part\s+[0-9ivxlcdm]+\b)', re.I)
_APPENDIX = re.compile(r'^(?:附录|appendix\b)', re.I)
_CONTENTS = re.compile(r'^(?:目\s*录|(?:table of )?contents)\s*[|\[\]「」\d]*$', re.I)
_FRONT_MATTER = re.compile(r'^(?:封面|扉页|序\s*言|前\s*言|译\s*序|译后记|版权(?:页)?|索引|术语表|cover|title page|preface|foreword|copyright|index|glossary)$', re.I)
_PAGE_COLUMN = re.compile(r'\s+(?:[.．·…]\s*)*(\d{1,4})$|(?<=[^\x00-\x7F])(\d{1,4})$')
_PAGE_HEADER = re.compile(
    r'^(\d{1,4})(?:\s*[|｜\[\]「」{}丨!]\s*|\s+[1Il]\s+)|(?:[|｜\[\]「」{}丨!]|^[Il])\s*(\d{1,4})$'
)
_CHINESE_DIGITS = dict(zip('零一二三四五六七八九', range(10))) | {'〇': 0, '两': 2}


@dataclass
class _Entry:
    title: str
    chapter: int | None
    kind: str
    printed_page: int | None = None
    source_page: int | None = None


def _clean(value):
    return ' '.join(str(value or '').split())[:180]


def _number(value):
    if value.isdecimal():
        return int(value)
    number = digit = 0
    for char in value:
        if char in '十百':
            number += (digit or 1) * (10 if char == '十' else 100)
            digit = 0
        else:
            digit = _CHINESE_DIGITS[char]
    return number + digit


def _entry(text):
    if match := _CHAPTER.fullmatch(text):
        if match[3]:
            return _Entry(text, _number(match[1] or match[2]), 'chapter')
    if match := _SECTION.fullmatch(text):
        return _Entry(text, int(match[1]), 'section')
    if _APPENDIX.match(text):
        return _Entry(text, None, 'section')
    if _PART.match(text) or _FRONT_MATTER.fullmatch(text) or text.startswith(('结束语', '后记', '结语')):
        return _Entry(text, None, 'ignored')
    return None


def _contents_entries(text):
    entries, detached, pending = [], [], []

    def resolve_pages():
        if len(detached) == len(pending):
            for entry, page in zip(pending, detached):
                entry.printed_page = page
        detached.clear()
        pending.clear()

    for line in filter(None, map(_clean, text.splitlines())):
        if re.fullmatch(r'[0-9]{1,4}', line) and pending:
            detached.append(int(line))
            continue
        if detached:
            resolve_pages()
        if _CONTENTS.fullmatch(line):
            continue
        page = None
        if match := _PAGE_COLUMN.search(line):
            candidate = line[:match.start()].rstrip(' .．·…')
            if _entry(candidate):
                page = int(match[1] or match[2])
                line = candidate
        if entry := _entry(line):
            entry.printed_page = page
            entries.append(entry)
            if page is None and not _PART.match(line):
                pending.append(entry)
    resolve_pages()
    return entries


def _page_text(reader, index):
    page = reader.pages[index]
    contents = page.get('/Contents')
    if contents is None:
        return ''
    contents = contents.get_object()
    streams = [stream.get_object() for stream in contents] if isinstance(contents, list) else [contents]
    if sum(len(getattr(stream, '_data', b'')) for stream in streams) > _MAX_PAGE_STREAM:
        return ''
    try:
        remaining = _MAX_DECODED_STREAM
        for stream in streams:
            if not hasattr(stream, 'get'):
                return ''
            filters = stream.get('/Filter')
            if filters in ('/FlateDecode', '/Fl'):
                # Bound the decoded text stream before pypdf expands it for extraction.
                check = zlib.decompressobj()
                decoded = check.decompress(stream._data, remaining + 1)
                remaining -= len(decoded)
                if remaining < 0 or check.unconsumed_tail:
                    return ''
        return page.extract_text()[:40_000]
    except (PdfReadError, KeyError, TypeError, ValueError, zlib.error):
        return ''


def _heading_key(value):
    # An OCR pipe immediately before a colon can be a Roman I in a title.
    value = re.sub(r'\|\s*(?=[:：])', 'I', value)
    return ''.join(char for char in value.casefold() if char.isalnum())


def _printed_header(lines, entry):
    for line in lines[:3]:
        if match := _PAGE_HEADER.search(line):
            return int(match[1] or match[2])
    if not lines:
        return None
    first = lines[0]
    if _CHAPTER.match(first) or entry.kind == 'chapter':
        if match := re.search(r'[\s，,]\s*(\d{2,4})$', first):
            return int(match[1])
    return None


def _pdf_pages(reader, entries, contents_end):
    """Resolve printed numbers through labels or matching body text near the expected offset."""
    numbered = {entry.printed_page for entry in entries if entry.printed_page and entry.kind != 'ignored'}
    if not numbered:
        return {}
    if reader.root_object.get('/PageLabels'):
        labels = reader.page_labels
        counts = Counter(labels[contents_end:])
        hits = {int(label): index for index, label in enumerate(labels, 1)
                if index > contents_end and label.isdecimal() and counts[label] == 1 and int(label) in numbered}
        if hits:
            return hits
    cache = {}
    offset = contents_end - min(numbered) + 1
    mapped = {}
    page_count = len(reader.pages)
    chapters = [entry for entry in entries if entry.kind == 'chapter']
    sections = [entry for entry in entries if entry.kind == 'section']
    for entry in chapters + sections:
        number = entry.printed_page
        if number is None or number in mapped:
            continue
        if mapped:
            nearest = min(mapped, key=lambda known: abs(known - number))
            offset = mapped[nearest] - nearest
        target = _heading_key(entry.title)
        if entry.kind == 'chapter':
            target = _heading_key(_CHAPTER.fullmatch(entry.title)[3])
        window = 6 if entry.kind == 'chapter' else 2
        deltas = [0] + [delta for n in range(1, window + 1) for delta in (n, -n)]
        for delta in deltas:
            candidate = number + offset + delta
            if not contents_end < candidate <= page_count:
                continue
            if candidate not in cache:
                if len(cache) >= 160:
                    return mapped
                cache[candidate] = list(filter(None, map(_clean, _page_text(reader, candidate - 1).splitlines())))
            lines = cache[candidate]
            header_page = _printed_header(lines, entry)
            chapter_match = _CHAPTER.fullmatch(lines[0]) if lines and entry.kind == 'chapter' else None
            if chapter_match:
                evidence = _heading_key(chapter_match[3] + ''.join(lines[1:3]))
                title_match = (_number(chapter_match[1] or chapter_match[2]) == entry.chapter and evidence.startswith(target))
            else:
                title_match = entry.kind == 'section' and any(_heading_key(line).startswith(target) for line in lines[:4])
            if header_page == number or (header_page is None and title_match):
                mapped[number] = candidate
                break
    return mapped


def _entry_result(entry, page):
    result = {'title': entry.title, 'page': page}
    if entry.printed_page:
        result['printed_page'] = entry.printed_page
    if entry.source_page:
        result['source_page'] = entry.source_page
    return result


def _from_contents(reader):
    entries, contents_end = [], 0
    for index in range(min(_MAX_INDEX_PAGES, len(reader.pages))):
        text = _page_text(reader, index)
        page_entries = _contents_entries(text)
        chapters = sum(entry.kind == 'chapter' for entry in page_entries)
        sections = sum(entry.kind == 'section' for entry in page_entries)
        numbered = sum(entry.printed_page is not None for entry in page_entries)
        heading = any(_CONTENTS.fullmatch(_clean(line)) for line in text.splitlines()[:4])
        if (chapters and sections >= 2) or (chapters >= 2 and (heading or numbered >= 2)) or (entries and sections >= 2 and numbered >= 2):
            for entry in page_entries:
                entry.source_page = index + 1
            entries.extend(page_entries)
            contents_end = index + 1
            if len(entries) >= _MAX_HEADINGS:
                break
        elif entries:
            break
    pages = _pdf_pages(reader, entries[:_MAX_HEADINGS], contents_end)
    chapters = {}
    active = None
    for entry in entries[:_MAX_HEADINGS]:
        if entry.kind == 'chapter':
            if entry.chapter in chapters:
                active = None
                continue
            active = chapters[entry.chapter] = dict(_entry_result(entry, pages.get(entry.printed_page)), sections=[])
        elif entry.kind == 'section' and active and entry.chapter in (None, next(reversed(chapters))):
            active['sections'].append(_entry_result(entry, pages.get(entry.printed_page)))
    return list(chapters.values())


def _bounded_bookmarks(reader):
    outlines = reader.root_object.get('/Outlines')
    if outlines is None:
        return []
    outline = outlines.get_object()
    first = outline.get('/First') if hasattr(outline, 'get') else None
    pending = [(first, 0)] if first is not None else []
    seen = set()
    while pending:
        reference, depth = pending.pop()
        node = reference.get_object()
        if not hasattr(node, 'get') or depth > 8 or id(node) in seen or len(seen) >= _MAX_HEADINGS:
            return []
        seen.add(id(node))
        for name, distance in (('/First', 1), ('/Next', 0)):
            if child := node.get(name):
                pending.append((child, depth + distance))
    return reader.outline if seen else []


def _from_bookmarks(reader):
    chapters = []
    visits = 0

    def walk(items, parent=None, depth=0):
        nonlocal visits
        latest = parent
        if depth > 8:
            return
        for item in items:
            visits += 1
            if visits > _MAX_HEADINGS:
                return
            if isinstance(item, list):
                walk(item, latest, depth + 1)
                continue
            title = _clean(item.title)
            if not title or _CONTENTS.fullmatch(title) or _FRONT_MATTER.fullmatch(title) or _PART.match(title):
                latest = parent
                continue
            index = reader.get_destination_page_number(item)
            data = {'title': title, 'page': index + 1 if index is not None and index >= 0 else None}
            chapter = _CHAPTER.fullmatch(title)
            section = _SECTION.fullmatch(title)
            if chapter or (parent is None and section is None):
                latest = dict(data, sections=[])
                chapters.append(latest)
            elif destination := parent or latest:
                destination['sections'].append(data)
                latest = destination

    walk(_bounded_bookmarks(reader))
    # Some books wrap all chapter destinations under one title bookmark.
    numbered = [row for row in chapters if _CHAPTER.fullmatch(row['title'])]
    return numbered or chapters


_WORD_NS = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def _docx_xml(archive, name):
    info = archive.getinfo(name)
    if info.file_size > _MAX_DOCX_XML:
        raise ValueError('教材文档结构过大')
    return ET.fromstring(archive.read(info))


def _from_docx(path):
    ns = _WORD_NS
    tag = ns + 'val'
    aliases = {}
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist()) > _MAX_DOCX_ENTRIES:
            raise ValueError('教材文档结构过大')
        if 'word/styles.xml' in archive.namelist():
            for style in _docx_xml(archive, 'word/styles.xml').findall(ns + 'style'):
                name = style.find(ns + 'name')
                if name is not None:
                    aliases[style.get(ns + 'styleId')] = name.get(tag, '')
        paragraphs = _docx_xml(archive, 'word/document.xml').iter(ns + 'p')
    chapters, active, count = [], None, 0
    for paragraph in paragraphs:
        title = _clean(''.join(element.text or '' for element in paragraph.iter(ns + 't')))
        if not title or _PART.match(title) or _CONTENTS.fullmatch(title) or _FRONT_MATTER.fullmatch(title):
            continue
        style = paragraph.find(f'{ns}pPr/{ns}pStyle')
        name = style.get(tag, '') if style is not None else ''
        level = paragraph.find(f'{ns}pPr/{ns}outlineLvl')
        if level is not None:
            heading_level = int(level.get(tag, '9')) + 1
        elif match := re.fullmatch(r'(?:heading|标题)\s*([1-9])', aliases.get(name, name), re.I):
            heading_level = int(match[1])
        else:
            continue
        if heading_level > 9:
            continue
        item = {'title': title, 'page': None}
        if heading_level == 1 or _CHAPTER.fullmatch(title):
            active = dict(item, sections=[])
            chapters.append(active)
        elif active is not None:
            active['sections'].append(item)
        count += 1
        if count >= _MAX_HEADINGS:
            break
    return chapters


def read_outline(path: Path, filename: str | None = None) -> dict | None:
    """Return a source-backed chapter/section tree with 1-based PDF pages when available."""
    try:
        if Path(filename or path.name).suffix.lower() == '.docx':
            chapters = _from_docx(path)
            return {'source': 'headings', 'chapters': chapters} if chapters else None
        with path.open('rb') as stream:
            reader = PdfReader(stream)
            if reader.is_encrypted:
                return None
            chapters = _from_bookmarks(reader)
            if chapters:
                return {'source': 'bookmarks', 'chapters': chapters}
            chapters = _from_contents(reader)
            return {'source': 'contents', 'chapters': chapters} if chapters else None
    except (ET.ParseError, PdfReadError, OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile, RecursionError):
        return None


def extract_outline(path: Path, filename: str) -> list[dict]:
    """Read the original document and expose its chapters and sections to the notebook."""
    outline = read_outline(path, filename)
    if outline is None:
        raise ValueError('未读取到教材目录。PDF 需要有书签或可读的目录文字，DOCX 需要使用标题样式。')
    entries = []
    for chapter in outline['chapters']:
        entry = {key: value for key, value in chapter.items() if key != 'sections'}
        entry['children'] = [dict(section, children=[]) for section in chapter['sections']]
        entries.append(entry)
    return entries
