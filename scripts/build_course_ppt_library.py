"""Read supplied PPTX files without changing them; build a source-located corpus."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import posixpath
import re
import unicodedata
from xml.etree import ElementTree as ET
import zipfile


P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
C = '{http://schemas.openxmlformats.org/drawingml/2006/chart}'
TEXT_TAGS = {A + 't', M + 't'}
PREVIEW_ONLY_NAMES = {
    '第6章关系数据理论-2 - 预习版.pptx',
    '第9章 关系数据库存储管理-预习版.pptx',
}


def compact(value: str) -> str:
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', value))


def read_pptx(path: Path) -> dict:
    """The presentation's relationships define order, not slide filenames."""
    slides = []
    with zipfile.ZipFile(path) as archive:
        relations = {
            rel.attrib['Id']: rel.attrib['Target']
            for rel in ET.fromstring(archive.read('ppt/_rels/presentation.xml.rels'))
            if rel.attrib.get('TargetMode') != 'External'
        }
        presentation = ET.fromstring(archive.read('ppt/presentation.xml'))
        for number, slide in enumerate(presentation.find(P + 'sldIdLst'), 1):
            target = relations[slide.attrib[R + 'id']]
            slide_path = posixpath.normpath(
                target.lstrip('/') if target.startswith('/') else 'ppt/' + target
            )
            if not slide_path.startswith('ppt/slides/'):
                raise ValueError('Unexpected slide relationship: ' + slide_path)
            root = ET.fromstring(archive.read(slide_path))
            paragraphs = []
            for paragraph in root.iter(A + 'p'):
                text = ''.join(
                    item.text or '' for item in paragraph.iter() if item.tag in TEXT_TAGS
                ).replace('\x00', '').strip()
                if text:
                    paragraphs.append(text)
            slides.append({
                'slide_number': number,
                'xml_path': slide_path,
                'paragraphs': paragraphs,
                'content': '\n'.join(paragraphs),
                'hidden': root.attrib.get('show') == '0',
                'image_count': sum(1 for _ in root.iter(P + 'pic')),
                'chart_count': sum(1 for _ in root.iter(C + 'chart')),
                'math_count': sum(1 for _ in root.iter(M + 'oMath')),
                'table_count': sum(1 for _ in root.iter(A + 'tbl')),
                'ole_count': sum(1 for _ in root.iter(P + 'oleObj')),
            })
    chapter_match = re.search(r'第\s*(\d+)\s*章', path.name)
    chapter = int(chapter_match.group(1)) if chapter_match else None
    return {
        'title': path.stem,
        'path': str(path.resolve()),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'size_bytes': path.stat().st_size,
        'chapter': chapter,
        'slides': slides,
    }


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def build(root: Path, output: Path) -> dict:
    decks = {path.name: read_pptx(path) for path in sorted(root.glob('*.pptx'))}
    formal_by_chapter = {}
    for name, deck in decks.items():
        if deck['chapter'] and '预习' not in name and '练习' not in name:
            formal_by_chapter.setdefault(deck['chapter'], []).append(deck)

    sources, inventory = [], []
    for name, deck in decks.items():
        chapter = deck['chapter']
        preview = '预习' in name
        exercise = '练习' in name
        excluded_reason = None
        scope = 'database_course'
        priority = 100
        if name.startswith('大作业描述'):
            kind = 'assignment_instructions'
            excluded_reason = '作业管理要求，单独用于需求核对，不混入课程知识。'
        elif name.startswith('补充'):
            kind, scope, priority = 'web_programming_supplement', 'application_development', 30
        elif '答案更新' in name:
            kind, priority = 'exercise_updated_answer', 120
        elif exercise:
            kind, priority = 'exercise', 90
        elif preview and name not in PREVIEW_ONLY_NAMES and chapter in formal_by_chapter:
            kind, priority = 'lecture_preview_supplement', 50
        elif preview:
            kind, priority = 'lecture_preview_only', 80
        else:
            kind = 'lecture'

        formal_decks = formal_by_chapter.get(chapter, []) if preview and name not in PREVIEW_ONLY_NAMES else []
        formal_slides = [s for d in formal_decks for s in d['slides']]
        formal_text = '\n'.join(compact(s['content']) for s in formal_slides)
        formal_exact = {compact(s['content']) for s in formal_slides}
        selected, skipped, seen = [], [], set()
        for slide in deck['slides']:
            number, content = slide['slide_number'], slide['content']
            normalized = compact(content)
            reason = None
            novelty_chars = None
            if excluded_reason:
                reason = 'assignment_not_course_knowledge'
            elif name == '第2章课堂练习.pptx' and number >= 18:
                reason = 'superseded_by_updated_relational_algebra_answer_deck'
            elif not normalized:
                reason = 'no_extractable_text'
            elif normalized in seen:
                reason = 'exact_repeat_within_same_deck'
            elif formal_decks:
                # SQL formal parts were reorganized. Compare against the entire
                # formal chapter, rather than pairing preview/Part numbers.
                novel_paragraphs = [
                    p for p in slide['paragraphs']
                    if len(compact(p)) >= 15 and compact(p) not in formal_text
                ]
                novelty_chars = sum(len(compact(p)) for p in novel_paragraphs)
                if normalized in formal_exact:
                    reason = 'same_slide_text_in_formal_chapter'
                elif novelty_chars < 20 or novelty_chars / max(1, len(normalized)) < 0.15:
                    reason = 'no_substantial_new_paragraph_compared_with_formal_chapter'
            seen.add(normalized)
            if reason:
                skipped.append({'slide_number': number, 'reason': reason})
                continue
            selected.append(number)

        parts = []
        selected_set = set(selected)
        for slide in deck['slides']:
            if slide['slide_number'] not in selected_set:
                continue
            for offset in range(0, len(slide['content']), 4500):
                suffix = f' · 片段 {offset // 4500 + 1}' if len(slide['content']) > 4500 else ''
                parts.append({
                    'location': f"第 {slide['slide_number']} 张幻灯片{suffix}",
                    'content': slide['content'][offset:offset + 4500],
                    'slide_number': slide['slide_number'],
                    'image_count': slide['image_count'],
                    'has_math': bool(slide['math_count']),
                    'has_chart': bool(slide['chart_count']),
                    'hidden': slide['hidden'],
                })
        usage_notes = []
        if kind == 'exercise_updated_answer':
            usage_notes.append('关系代数题10—15的参考答案以此更新文件为优先来源；共用数据见原课堂练习第15—17张。')
        if name == '第2章课堂练习.pptx':
            usage_notes.append('仅索引第1—17张；第18—30张题10—15及旧答案由“关系代数部分-答案更新”替代。')
        if kind == 'lecture_preview_supplement':
            usage_notes.append('只索引与同章正式讲义相比包含实质新增段落的幻灯片，保留原页完整文本以提供上下文。正式讲义优先。')
        if kind == 'lecture_preview_only':
            usage_notes.append('当前目录没有对应正式版，保留预习版知识，不能称为已课堂讲授内容。')
        record = {
            'source_id': 'pptx-' + deck['sha256'][:16],
            'title': deck['title'],
            'path': deck['path'],
            'sha256': deck['sha256'],
            'kind': kind,
            'scope': scope,
            'chapter': chapter,
            'priority': priority,
            'parts': parts,
            'usage_notes': usage_notes,
            'extraction': 'PPTX XML text in presentation slide order; no OCR or image understanding',
        }
        if parts:
            sources.append(record)
        inventory.append({
            key: deck[key] for key in ('title', 'path', 'sha256', 'size_bytes', 'chapter')
        } | {
            'filename': name,
            'kind': kind,
            'scope': scope,
            'included': bool(parts),
            'excluded_reason': excluded_reason,
            'slide_count': len(deck['slides']),
            'nonempty_slide_count': sum(bool(s['content']) for s in deck['slides']),
            'selected_slide_numbers': selected,
            'indexed_part_count': len(parts),
            'indexed_characters': sum(len(p['content']) for p in parts),
            'skipped_slides': skipped,
            'formal_comparison_files': [d['title'] + '.pptx' for d in formal_decks],
            'risk_pages': [{
                key: slide[key]
                for key in ('slide_number', 'hidden', 'image_count', 'chart_count', 'math_count', 'table_count', 'ole_count')
            } for slide in deck['slides'] if slide['hidden'] or slide['image_count'] or slide['chart_count'] or slide['math_count'] or slide['table_count'] or slide['ole_count'] or not slide['content']],
            'usage_notes': usage_notes,
        })

    sources.sort(key=lambda x: (x['scope'] != 'database_course', x['chapter'] or 99, -x['priority'], x['title']))
    summary = {
        'pptx_file_count': len(inventory),
        'selected_source_count': len(sources),
        'database_source_count': sum(s['scope'] == 'database_course' for s in sources),
        'supplement_source_count': sum(s['scope'] != 'database_course' for s in sources),
        'all_slide_count': sum(i['slide_count'] for i in inventory),
        'selected_slide_count': sum(len(i['selected_slide_numbers']) for i in inventory),
        'indexed_part_count': sum(len(s['parts']) for s in sources),
        'indexed_characters': sum(len(p['content']) for s in sources for p in s['parts']),
        'source_kinds': dict(Counter(s['kind'] for s in sources)),
        'selection_policy': '正式讲义优先；预习按整章文本查重，仅补充实质新增段落；只有预习版则保留；关系代数新答案替代旧页；补充Web与课程核心分开；作业说明排除。',
        'limitations': [
            '抽取的是可编辑文本及可读数学文字，不是对图像、图表或扫描内容的理解。',
            '公式上下标与二维布局、E-R图线条关系、表格行列合并在纯文本中可能丢失，回答须回看原页。',
            'SQL、关系代数及课堂参考答案保留原文，未自动执行或宣称已核验其正确性。',
            '预习差异筛选基于文本段落，是去重策略，不代表逐项教学内容的人工语义审定。',
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / 'pptx_sources.json', {'schema_version': 1, 'sources': sources, 'summary': summary})
    write_json(output / 'pptx_inventory.json', {'schema_version': 1, 'root': str(root.resolve()), 'files': inventory, 'summary': summary})
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'data' / 'course_library')
    args = parser.parse_args()
    print(json.dumps(build(args.root, args.output), ensure_ascii=False, indent=2))
