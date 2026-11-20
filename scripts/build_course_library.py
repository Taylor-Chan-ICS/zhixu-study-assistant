"""Assemble audited, local-only teaching text without changing source files."""
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / 'data' / 'course_library'


def read_sources(filename):
    data = json.loads((LIBRARY / filename).read_text(encoding='utf-8'))
    return data.get('sources', []) if isinstance(data, dict) else data


def build():
    slides = read_sources('pptx_sources.json')
    sources = [s for s in slides if s.get('scope') == 'database_course']
    sources.extend(read_sources('lab_sources.json'))
    seen = set()
    for source in sources:
        if source['source_id'] in seen:
            raise ValueError('Duplicate source: ' + source['source_id'])
        seen.add(source['source_id'])
        if not source['parts']:
            raise ValueError('Empty source: ' + source['title'])
        for part in source['parts']:
            if not part['content'].strip() or len(part['content']) > 4500 or len(part['location']) > 120:
                raise ValueError('Invalid part: ' + source['title'])
            compact = ''.join(part['content'].split())
            if '3NF的定义' in compact and 'Y⊇Z' in compact:
                part['usable_for_retrieval'] = False
                part['extraction_note'] = '本页范式定义的集合关系、否定符号和例子有文字提取歧义，已暂停自动引用；请回看原PPT图形。'
    payload = json.dumps(sources, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    version = hashlib.sha256(payload.encode('utf-8')).hexdigest()
    catalog = {'schema_version': 1, 'version': version, 'course': '数据库系统概论',
               'sources': sources, 'source_count': len(sources),
               'chunk_count': sum(len(s['parts']) for s in sources),
               'text_chars': sum(len(p['content']) for s in sources for p in s['parts']),
               'quarantined_chunk_count': sum(p.get('usable_for_retrieval') is False for s in sources for p in s['parts']),
               'excluded': ['扫描教材正文（尚未OCR）', '大作业描述与分工等管理文档',
                            '学生成绩、个人提交和账号资料', '应用代码、运行配置和密钥'],
               'limitations': ['纯文字提取不包含图片、E-R连线、复杂公式和图表布局。',
                               '实验说明属于待完成任务，不能视为已经核验的SQL答案。',
                               '数据库产品方言以各实验说明为准。']}
    (LIBRARY / 'catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = ['# 数据库课程资料整理清单', '',
             '默认数据库课程预置教师课件和实验说明的文字提取版，进入课程时自动收录，无需逐份上传。'
             '原始文件保留在原目录；资料按文件、幻灯片或段落位置追溯。', '',
             f'本批次共 {catalog["source_count"]} 个来源、{catalog["chunk_count"]} 个文本片段、'
             f'{catalog["text_chars"]:,} 个字符。教师课件覆盖第1—9章；预习版仅补充正式版没有的内容，'
             '原目录仅有预习版的章节保留。课堂关系代数练习优先采用更新答案。', '',
             '| 来源文件 | 类型 | 文本片段 | 字符 |', '|---|---|---:|---:|']
    labels = {'lecture': '正式讲义', 'preview': '预习补充', 'exercise': '课堂练习',
              'answers': '课堂答案', 'lab': '实验说明与SQL示例',
              'lecture_preview_supplement': '预习版独有补充',
              'lecture_preview_only': '仅有预习版的章节',
              'exercise_updated_answer': '课堂练习更新答案'}
    for source in sources:
        lines.append(f'| {Path(source["path"]).name} | {labels.get(source["kind"], source["kind"])} | '
                     f'{len(source["parts"])} | {sum(len(p["content"]) for p in source["parts"])} |')
    lines.extend(['', '## 教材与读取边界', '',
                  '教材PDF为扫描版，正文没有可提取文字层。本轮已盘点目录和页码，但未执行整本OCR，'
                  '没有将教材正文加入自动检索。详细核对见 data/course_library/textbook_reading_notes.md。', '',
                  'PPT中的图片、图形连线、公式上下标和二维表格不能仅凭文字提取完整还原。'
                  '需要图形细节时应回看原文件；引用不能伪造教材页码。实验题目和SQL示例保留来源与方言边界，'
                  '不表示所有题目已经运行验证。', '',
                  f'已单独标记 {catalog["quarantined_chunk_count"]} 个范式公式歧义片段：文字仍保留供核对，'
                  '自动问答不引用这些片段，资料详情给出回看原PPT的提示。', '',
                  '## 使用与数据范围', '',
                  '每个账号的数据库课程使用独立资料记录，沿用现有资料、片段与任务表。'
                  '重复进入不重复导入；其他课程继续由用户上传资料。导入仅在本机提取和保存文字，'
                  '不批量调用模型。答疑时只把检索命中的有限片段提供给当前配置的模型。', '',
                  '未导入管理要求、分工、成绩、个人提交、注册说明或应用配置。原有28题题库只盘点，'
                  '没有在此次资料收录中重复导入。动态Web编程补充单独保存在PPT盘点中，不混入默认课程核心检索。', '',
                  '原文件SHA256、版本取舍、每页位置和提取限制均在 data/course_library/ 的结构化清单中。', ''])
    (ROOT / 'docs' / '课程资料整理清单.md').write_text('\n'.join(lines), encoding='utf-8')
    return {k: catalog[k] for k in ('version', 'source_count', 'chunk_count', 'text_chars')}


if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
