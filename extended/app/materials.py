"""Bounded local text extraction. Originals never become public static files."""
import io
import os
import re
import zipfile
import posixpath
from pathlib import Path
from xml.etree import ElementTree as ET
from pypdf import PdfReader

MAX_BYTES = int(os.getenv('MATERIAL_MAX_BYTES', str(20 * 1024 * 1024)))
MAX_TEXT = int(os.getenv('MATERIAL_MAX_TEXT', '200000'))
MAX_COURSE_TEXT = int(os.getenv('MATERIAL_MAX_COURSE_TEXT', '2000000'))
MAX_PARTS = int(os.getenv('MATERIAL_MAX_PARTS', '600'))
if min(MAX_BYTES, MAX_TEXT, MAX_COURSE_TEXT, MAX_PARTS) < 1:
    raise RuntimeError('Material limits must be positive')
EXTENSIONS = {'.pdf', '.pptx', '.docx', '.txt', '.md', '.csv'}


def extract(filename, content):
    ext = Path(filename).suffix.lower()
    if ext not in EXTENSIONS:
        raise ValueError('支持文本型 PDF、PPTX、DOCX、TXT、Markdown；扫描件需要先转成文本。')
    parts = []
    if ext in ('.txt', '.md', '.csv'):
        try:
            text = content.decode('utf-8-sig')
        except UnicodeError:
            raise ValueError('文本文件请使用 UTF-8 编码')
        parts = [('文本', text)]
    elif ext == '.pdf':
        pdf = PdfReader(io.BytesIO(content))
        if pdf.is_encrypted:
            raise ValueError('请先移除 PDF 密码后再上传')
        if len(pdf.pages) > MAX_PARTS:
            raise ValueError(f'文件超过 {MAX_PARTS} 页，请拆分上传')
        for i, page in enumerate(pdf.pages, 1):
            stream = page.get_contents()
            if stream and len(stream.get_data()) > 8 * 1024 * 1024:
                raise ValueError('PDF 单页内容过于复杂，请拆分或导出为文本后上传')
            parts.append((f'第 {i} 页', page.extract_text() or ''))
            if sum(len(p[1]) for p in parts) > MAX_TEXT:
                raise ValueError(f'提取文本超过 {MAX_TEXT} 字符，请拆分上传')
    else:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = archive.infolist()
            if len(infos) > 5000 or sum(x.file_size for x in infos) > 80 * 1024 * 1024:
                raise ValueError('文件解压后过大，请拆分上传')
            if ext == '.docx':
                root = ET.fromstring(archive.read('word/document.xml'))
                ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
                for i, para in enumerate(root.iter(ns + 'p'), 1):
                    parts.append((f'第 {i} 段', ''.join(t.text or '' for t in para.iter(ns + 't'))))
            else:
                # Slide filenames are storage IDs, not presentation order.
                # PowerPoint keeps these IDs when users reorder or hide slides.
                presentation = ET.fromstring(archive.read('ppt/presentation.xml'))
                relationships = ET.fromstring(archive.read('ppt/_rels/presentation.xml.rels'))
                pns = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
                rns = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
                targets = {}
                for rel in relationships:
                    if rel.get('TargetMode') == 'External' or not rel.get('Type', '').endswith('/slide'):
                        continue
                    target = rel.get('Target', '')
                    path = posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'ppt/' + target)
                    if not path.startswith('ppt/slides/') or path not in archive.namelist():
                        raise ValueError('PPTX 幻灯片关系不完整，请重新另存为 PPTX 后上传')
                    targets[rel.get('Id')] = path
                slides = []
                for slide in presentation.findall(pns + 'sldIdLst/' + pns + 'sldId'):
                    path = targets.get(slide.get(rns + 'id'))
                    if not path:
                        raise ValueError('PPTX 幻灯片顺序与文件关系不一致，请重新另存后上传')
                    slides.append(path)
                if len(slides) > MAX_PARTS:
                    raise ValueError(f'文件超过 {MAX_PARTS} 张幻灯片，请拆分上传')
                for i, name in enumerate(slides, 1):
                    root = ET.fromstring(archive.read(name))
                    ns = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
                    parts.append((f'第 {i} 张幻灯片', '\n'.join(''.join(t.text or '' for t in p.iter(ns + 't')) for p in root.iter(ns + 'p'))))
    if sum(len(text) for _, text in parts) > MAX_TEXT:
        raise ValueError(f'提取文本超过 {MAX_TEXT} 字符，请拆分上传')
    chunks = []
    for location, text in parts:
        text = text.replace('\x00', '').strip()
        for offset in range(0, len(text), 4500):
            chunks.append((location + (f' · 片段 {offset // 4500 + 1}' if len(text) > 4500 else ''), text[offset:offset + 4500]))
    if not chunks:
        raise ValueError('未提取到文本，扫描 PDF、图片或空白文件需先转换；系统没有读取到其中知识。')
    if len(chunks) > MAX_PARTS:
        raise ValueError(f'文本片段超过 {MAX_PARTS} 个，请拆分上传')
    return chunks
