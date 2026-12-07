"""Course materials keep their archive category with the original file."""

from io import BytesIO
import json

import pytest
from PIL import Image
from pypdf import PdfWriter
from reportlab.pdfgen import canvas
from sqlalchemy import select

from app import ai, config, study, textbook
from app.models import Material, StudyTask


API = '/api/v1'


@pytest.fixture(autouse=True)
def private_material_files(monkeypatch, tmp_path):
    monkeypatch.setattr(study, 'FILES', tmp_path)


@pytest.fixture
def course_id(client):
    response = client.post(API + '/courses', json={'name': '中级宏观经济学'})
    assert response.status_code == 201, response.text
    return response.json()['id']


def upload(client, course_id, filename, *, body=b'course material bytes', category=None, attachment_only=True):
    fields = {'attachment_only': str(attachment_only).lower()}
    if category is not None:
        fields['category'] = category
    response = client.post(API + f'/courses/{course_id}/materials', data=fields, files={'file': (filename, body)})
    assert response.status_code == 202, response.text
    return response.json()


def change_category(client, material_id, category):
    return client.patch(API + f'/materials/{material_id}/category', json={'category': category})


def test_custom_notebook_organizes_bookmarked_textbook_and_keeps_original(client, db, course_id, monkeypatch):
    pdf = PdfWriter()
    for _ in range(3):
        pdf.add_blank_page(width=500, height=500)
    chapter = pdf.add_outline_item('第一章 导言', 1)
    pdf.add_outline_item('1.1 经济模型', 2, parent=chapter)
    archive = BytesIO()
    pdf.write(archive)
    row = upload(client, course_id, '宏观经济学教材.pdf', body=archive.getvalue(), category='textbook')
    notebook_url = API + f'/courses/{course_id}/notebook'
    request_url = API + f"/materials/{row['id']}/textbook-outline"
    page_url = request_url + '/page'
    sample = b'\xff\xd8\xff\xe0test-jpeg'
    renders = []

    def render(path, modified_ns, page):
        renders.append(page)
        return sample

    monkeypatch.setattr(textbook, 'outline_page_image', render)

    assert client.get(notebook_url).json()['textbook_outline']['status'] == 'ready'
    assert client.get(page_url, params={'page': 3}).status_code == 404
    first = client.post(request_url)
    assert first.status_code == 202
    assert client.post(request_url).json()['id'] == first.json()['id']
    study.process_task(db, study.claim(db, first.json()['id']))
    db.expire_all()

    outline = client.get(notebook_url).json()['textbook_outline']
    assert outline['status'] == 'success'
    assert outline['entries'][0]['title'] == '第一章 导言'
    assert outline['entries'][0]['page'] == 2
    assert outline['entries'][0]['children'][0]['title'] == '1.1 经济模型'
    assert outline['entries'][0]['children'][0]['page'] == 3
    assert outline['last_page'] == 3
    assert client.get(outline['original_url']).content == archive.getvalue()
    response = client.get(page_url, params={'page': 3})
    assert response.status_code == 200
    assert response.headers['content-type'] == 'image/jpeg'
    assert response.headers['cache-control'] == 'private, no-store'
    assert response.content == sample
    assert client.get(page_url, params={'page': 4}).status_code == 404
    assert client.get(page_url, params={'page': 0}).status_code == 422
    assert renders == [3]
    client.post(API + '/auth/logout')
    login = client.post(API + '/auth/login', json={'login_name': 'demo_b', 'password': 'StudyDemo123!'})
    assert login.status_code == 200
    assert client.get(page_url, params={'page': 3}).status_code == 404
    assert renders == [3]


def test_textbook_outline_page_can_display_a_scan_without_poppler(monkeypatch, tmp_path):
    path = tmp_path / 'scan.pdf'
    Image.new('RGB', (300, 420), (30, 90, 120)).save(path, 'PDF')
    monkeypatch.setattr(textbook.shutil, 'which', lambda _: None)
    data = textbook.outline_page_image(path, path.stat().st_mtime_ns, 1)
    with Image.open(BytesIO(data)) as image:
        assert image.size == (300, 420)
        assert image.format == 'JPEG'


def test_indexed_database_edition_preserves_chapter_one_and_course_page_boundaries():
    entries = textbook.indexed_outline()
    assert len(entries) == 12
    assert entries[0]['title'].startswith('第1章 ')
    assert entries[0]['page'] == textbook.CHAPTER_STARTS[0] + textbook.PAGE_OFFSET
    for chapter, next_start in zip(entries, textbook.CHAPTER_STARTS[1:]):
        starts = [section['page'] for section in chapter['children']]
        assert starts and starts == sorted(starts)
        assert chapter['page'] <= starts[0] <= starts[-1] < next_start + textbook.PAGE_OFFSET


def test_book_notes_split_sections_that_start_on_the_same_page():
    from pypdf import PdfReader
    from app.textbook_notes import chapter_units, unit_sources

    archive = BytesIO()
    pdf = canvas.Canvas(archive)
    lines = ('Chapter 1 Databases', '1.1 Relations', 'A relation is a set of tuples.',
             '1.2 Keys', 'A candidate key uniquely identifies a row.', 'Chapter 2 SQL',
             'SQL is a query language.')
    body = pdf.beginText(50, 760)
    for line in lines:
        body.textLine(line)
    pdf.drawText(body)
    pdf.showPage()
    pdf.save()
    reader = PdfReader(archive)
    entries = [{'title': lines[0], 'page': 1, 'children': [
        {'title': lines[1], 'page': 1}, {'title': lines[3], 'page': 1},
    ]}, {'title': lines[5], 'page': 1}]
    intro, relations, keys = chapter_units(entries, 0, 1)
    assert not unit_sources(reader, intro)
    assert [source['content'] for source in unit_sources(reader, relations)] == ['\n'.join(lines[1:3])]
    assert [source['content'] for source in unit_sources(reader, keys)] == ['\n'.join(lines[3:5])]
    assert [source['content'] for source in unit_sources(reader, chapter_units(entries, 1, 1)[0])] == ['\n'.join(lines[5:])]


def test_non_macro_course_locates_sections_from_printed_contents(client, db):
    course = client.post(API + '/courses', json={'name': '线性代数'}).json()
    archive = BytesIO()
    pdf = canvas.Canvas(archive)
    for lines in (
        ['Linear Algebra'],
        ['Contents', 'Chapter 1 Matrices .... 1', '1.1 Matrix Multiplication .... 2',
         '1.2 Matrix Inverses .... 3', 'Chapter 2 Vector Spaces .... 4'],
        ['Chapter 1 Matrices'],
        ['1.1 Matrix Multiplication', 'A matrix product represents composition.'],
        ['1.2 Matrix Inverses'],
        ['Chapter 2 Vector Spaces'],
    ):
        text = pdf.beginText(50, 750)
        for line in lines:
            text.textLine(line)
        pdf.drawText(text)
        pdf.showPage()
    pdf.save()
    row = upload(client, course['id'], 'Linear Algebra.pdf', body=archive.getvalue(), category='textbook')
    task = client.post(API + f"/materials/{row['id']}/textbook-outline").json()
    study.process_task(db, study.claim(db, task['id']))
    db.expire_all()

    outline = client.get(API + f"/courses/{course['id']}/notebook").json()['textbook_outline']
    assert outline['status'] == 'success'
    assert [(chapter['title'], chapter['page']) for chapter in outline['entries']] == [
        ('Chapter 1 Matrices', 3), ('Chapter 2 Vector Spaces', 6),
    ]
    section = outline['entries'][0]['children'][0]
    assert section['title'] == '1.1 Matrix Multiplication'
    assert section['printed_page'] == 2 and section['page'] == 4
    assert client.get(outline['original_url']).content == archive.getvalue()
    if textbook.shutil.which('pdftoppm'):
        preview = client.get(API + f"/materials/{row['id']}/textbook-outline/page", params={'page': section['page']})
        assert preview.status_code == 200
        with Image.open(BytesIO(preview.content)) as image:
            assert image.format == 'JPEG'


@pytest.mark.parametrize('preset', [False, True])
def test_textbook_chapter_notes_follow_course_catalog(client, db, course_id, monkeypatch, preset):
    courses = client.get(API + '/courses').json()
    course = next(c for c in courses if c['name'] == '数据库系统概论') if preset else {'id': course_id}
    archive = BytesIO()
    pdf = canvas.Canvas(archive)
    pages = (
        ('one', 'Chapter 1 Databases', 0, 'A database is an organized collection of data.'),
        ('one-a', '1.1 Relations', 1, 'A relation is a set of tuples.'),
        ('two', 'Chapter 2 Queries', 0, 'Queries retrieve data.'),
        ('two-a', '2.1 Selection', 1, 'Selection filters rows by a predicate.'),
        ('two-b', '2.2 Projection', 1, 'Projection selects columns.'),
        ('two-c', '2.3 Sorting', 1, 'Sorting orders the selected rows.'),
        ('two-d', '2.4 Aggregation', 1, 'Aggregation combines multiple values.'),
    )
    for key, title, depth, definition in pages:
        pdf.bookmarkPage(key)
        pdf.addOutlineEntry(title, key, level=depth)
        pdf.drawString(50, 760, title)
        pdf.drawString(50, 735, definition)
        pdf.showPage()
    pdf.save()
    row = upload(client, course['id'], 'Database Textbook.pdf', body=archive.getvalue(), category='textbook')
    url = API + f"/materials/{row['id']}/textbook-notes"
    notebook_url = API + f"/courses/{course['id']}/notebook"
    assert client.post(url).status_code == 409
    outline = client.post(API + f"/materials/{row['id']}/textbook-outline").json()
    study.process_task(db, study.claim(db, outline['id']))
    assert client.post(url).status_code == 409
    monkeypatch.setattr(config, 'MODE', 'openai')
    if preset:
        assert client.post(url).status_code == 409
        book = client.get(notebook_url).json()['textbook_outline']
        assert book['entries'] and not book['chapter_notes_enabled'] and not book['chapters']
        assert db.scalar(select(StudyTask.id).where(StudyTask.kind == 'book_notes', StudyTask.material_id == row['id'])) is None
        return
    calls = []
    failure = True
    definitions = {title: definition for _, title, _, definition in pages}

    def completion(messages, tools, *, read_timeout):
        assert read_timeout == 90
        payload = json.loads(messages[-1]['content'])
        sections = payload['sections']
        titles = tuple(section['title'] for section in sections)
        calls.append(titles)
        if failure and '2.4 Aggregation' in titles:
            raise ai.AIError('test retry')
        for section in sections:
            assert section['sources'] == [{'content': section['title'] + '\n' + definitions[section['title']]}]
        return {'content': json.dumps({'points': [{
            'section_id': section['id'], 'name': section['title'], 'description': definitions[section['title']],
        } for section in sections]})}

    monkeypatch.setattr(ai, 'completion', completion)
    assert client.post(url).status_code == 202
    assert client.post(url).status_code == 202
    ids = db.scalars(select(StudyTask.id).where(StudyTask.kind == 'book_notes', StudyTask.material_id == row['id'])
                     .order_by(StudyTask.id)).all()
    assert len(ids) == 2
    for tid in ids:
        study.process_task(db, study.claim(db, tid))
    partial = client.get(notebook_url).json()['textbook_outline']
    assert [chapter['status'] for chapter in partial['chapters']] == ['success', 'failed']
    assert partial['chapters'][0]['units'][1]['points'] == [
        {'name': '1.1 Relations', 'description': definitions['1.1 Relations']},
    ]
    saved = partial['chapters'][1]['units']
    assert [unit['title'] for unit in saved] == ['Chapter 2 Queries', '2.1 Selection', '2.2 Projection', '2.3 Sorting']
    failure = False
    assert client.post(url, params={'retry_failed': 'false'}).status_code == 202
    assert study.claim(db, ids[1]) is None
    assert client.post(url).status_code == 202
    assert study.claim(db, ids[0]) is None
    study.process_task(db, study.claim(db, ids[1]))
    complete = client.get(notebook_url).json()
    chapters = complete['textbook_outline']['chapters']
    assert [chapter['status'] for chapter in chapters] == ['success', 'success']
    assert chapters[1]['units'][:-1] == saved
    assert chapters[1]['units'][-1]['points'] == [
        {'name': '2.4 Aggregation', 'description': definitions['2.4 Aggregation']},
    ]
    assert calls == [
        ('Chapter 1 Databases', '1.1 Relations'),
        ('Chapter 2 Queries', '2.1 Selection', '2.2 Projection', '2.3 Sorting'),
        ('2.4 Aggregation',), ('2.4 Aggregation',),
    ]
    assert not any(point['catalog_number'] is not None for point in complete['points'])
    assert client.delete(API + f"/materials/{row['id']}").status_code == 204
    assert all(db.get(StudyTask, tid) is None for tid in ids)


def test_bookmarked_scanned_textbook_uses_page_image_for_the_section(client, db, course_id, monkeypatch):
    archive = BytesIO()
    Image.new('RGB', (200, 200), 'white').save(archive, 'PDF')
    pdf = PdfWriter(clone_from=BytesIO(archive.getvalue()))
    pdf.add_outline_item('第一章 导言', 0)
    scanned = BytesIO()
    pdf.write(scanned)
    row = upload(client, course_id, '扫描教材.pdf', body=scanned.getvalue(), category='textbook')
    base = API + f"/materials/{row['id']}"
    outline = client.post(base + '/textbook-outline').json()
    study.process_task(db, study.claim(db, outline['id']))
    monkeypatch.setattr(config, 'MODE', 'openai')
    rendered = []

    def render(path, modified, page):
        rendered.append(page)
        return b'\xff\xd8\xffsample'

    def completion(messages, tools, *, read_timeout):
        assert read_timeout == 90
        parts = messages[-1]['content']
        sections = json.loads(parts[0]['text'])['sections']
        assert sections == [{'id': '0', 'title': '第一章 导言', 'next_heading': None,
                             'sources': [{'image': '0:p1-scan'}]}]
        assert parts[1]['text'].endswith('0:p1-scan')
        assert parts[-1]['type'] == 'input_image'
        return {'content': json.dumps({'points': [
            {'section_id': '0', 'name': '测试知识点', 'description': '扫描页测试。'},
        ]})}

    monkeypatch.setattr(textbook, 'outline_page_image', render)
    monkeypatch.setattr(ai, 'completion', completion)
    assert client.post(base + '/textbook-notes').status_code == 202
    tid = db.scalar(select(StudyTask.id).where(StudyTask.kind == 'book_notes', StudyTask.material_id == row['id']))
    study.process_task(db, study.claim(db, tid))
    result = client.get(API + f'/courses/{course_id}/notebook').json()['textbook_outline']
    assert result['chapters'][0]['units'][0]['points'] == [{'name': '测试知识点', 'description': '扫描页测试。'}]
    assert rendered == [1]


def test_textbook_notes_resume_a_checkpoint_made_before_sections_were_grouped(client, db, course_id, monkeypatch):
    from app import textbook_notes

    archive = BytesIO()
    pdf = canvas.Canvas(archive)
    pdf.bookmarkPage('first')
    pdf.addOutlineEntry('Chapter 1 Markets', 'first')
    pdf.drawString(50, 760, 'Chapter 1 Markets')
    pdf.showPage()
    pdf.save()
    row = upload(client, course_id, 'Markets Textbook.pdf', body=archive.getvalue(), category='textbook')
    base = API + f"/materials/{row['id']}"
    outline = client.post(base + '/textbook-outline').json()
    study.process_task(db, study.claim(db, outline['id']))
    monkeypatch.setattr(config, 'MODE', 'openai')
    assert client.post(base + '/textbook-notes').status_code == 202
    task = db.scalar(select(StudyTask).where(StudyTask.kind == 'book_notes', StudyTask.material_id == row['id']))
    old_point = {'name': '已有知识点', 'description': '早先保存的说明。', 'pages': [1]}
    task.result = {'units': [], 'current_unit': {'path': '0', 'batches': 1, 'points': [old_point]}}
    db.commit()

    skipped = '已处理正文' * 900
    remaining = '尚未处理正文' * 750
    monkeypatch.setattr(textbook_notes, 'unit_sources', lambda reader, unit: [
        {'id': 'p1-1', 'page': 1, 'content': skipped},
        {'id': 'p1-2', 'page': 1, 'content': remaining},
    ])
    new_point = {'name': '新增知识点', 'description': '续跑生成的说明。'}

    def completion(messages, tools, *, read_timeout):
        sections = json.loads(messages[-1]['content'])['sections']
        assert len(sections) == 1
        assert sections[0]['sources'] == [{'content': remaining}]
        return {'content': json.dumps({'points': [{'section_id': sections[0]['id'], **new_point}]})}

    monkeypatch.setattr(ai, 'completion', completion)
    study.process_task(db, study.claim(db, task.id))
    assert task.status == 'success', task.error
    assert 'current_unit' not in task.result
    assert task.result['units'][0]['points'] == [old_point, new_point]


@pytest.mark.parametrize(('filename', 'category'), [
    ('第1章 宏观经济的测量.pptx', 'slides'),
    ('消费函数_课堂练习.docx', 'classwork'),
    ('实验1_数据整理.xlsx', 'lab'),
    ('中级宏观经济学教材.pdf', 'textbook'),
    ('宏观经济学 第十一版（N.格里高利·曼昆）.pdf', 'textbook'),
    ('Macroeconomics 11th Edition (N. Gregory Mankiw).pdf', 'textbook'),
    ('宏观经济学 第十一版（N.格里高利·曼昆）配套习题.pdf', 'classwork'),
    ('宏观经济学 第十一版配套课件.pdf', 'slides'),
    ('课程大纲 第2版（更新说明）.pdf', 'other'),
    ('课程资料 第2版（高清）.pdf', 'other'),
    ('资料汇总.pdf', 'other'),
])
def test_archive_falls_back_to_filename_rules_offline(client, course_id, monkeypatch, filename, category):
    def unexpected_model_call(*args, **kwargs):
        pytest.fail('offline classification should not call the model')

    monkeypatch.setattr(ai, 'completion', unexpected_model_call)
    row = upload(client, course_id, filename, category='auto')
    assert row['category'] == category
    assert row['category_source'] == 'rule'
    assert row['classification_pending'] is False

    listing = client.get(API + f'/courses/{course_id}/materials').json()['items']
    assert [(item['id'], item['category']) for item in listing] == [(row['id'], category)]


def test_existing_uncategorized_builtin_uses_its_catalog_kind(client, db, course_id):
    row = Material(course_id=course_id, filename='material-01.md', storage_key='test-legacy-material',
                   checksum='a' * 64, size=3)
    db.add(row)
    db.flush()
    db.add(StudyTask(course_id=course_id, material_id=row.id, kind='material', request_id='legacy-material',
                     status='success', mode='local', parameters={'builtin': True, 'source_kind': 'exercise'}))
    db.commit()

    material = client.get(API + f'/materials/{row.id}').json()
    assert material['category'] == 'classwork' and material['category_source'] == 'rule'
    assert material['classification_pending'] is False


def test_existing_editioned_textbook_updates_automatic_category_only(client, db, course_id):
    row = upload(client, course_id, '宏观经济学 第十一版（N.格里高利·曼昆）.pdf')
    material = db.get(Material, row['id'])
    material.category, material.category_source = 'other', 'ai'
    db.commit()

    result = client.get(API + f"/materials/{row['id']}").json()
    assert result['category'] == 'textbook' and result['category_source'] == 'rule'

    changed = change_category(client, row['id'], 'other')
    assert changed.json()['category'] == 'other'
    assert client.get(API + f"/materials/{row['id']}").json()['category_source'] == 'manual'


def test_manual_archive_survives_duplicates_and_keeps_file(client, course_id):
    original_body = b'macro experiment attachment'
    row = upload(client, course_id, '宏观模型实验.pdf', body=original_body, category='slides')
    assert row['category'] == 'slides'
    assert row['category_source'] == 'manual'

    changed = change_category(client, row['id'], 'other')
    assert changed.status_code == 200, changed.text
    assert changed.json()['category'] == 'other'
    assert changed.json()['category_source'] == 'manual'
    assert changed.json()['task']['id'] == row['task']['id']

    for category in (None, 'auto'):
        repeated = upload(client, course_id, '实验1.pdf', body=original_body, category=category)
        assert repeated['id'] == row['id']
        assert repeated['category'] == 'other'
        assert repeated['category_source'] == 'manual'
        assert repeated['classification_pending'] is False
    assert client.get(row['original_file']['download_url']).content == original_body

    auto = change_category(client, row['id'], 'auto')
    assert auto.status_code == 200, auto.text
    assert auto.json()['category'] == 'lab'
    assert auto.json()['category_source'] == 'rule'


def test_archive_category_validation_and_ownership(client, course_id):
    row = upload(client, course_id, '宏观经济学讲义.pdf')
    assert change_category(client, row['id'], 'invalid').status_code == 422
    assert client.post(API + f'/courses/{course_id}/materials', data={'category': 'all'},
                       files={'file': ('练习.txt', b'one')}).status_code == 422

    client.post(API + '/auth/logout')
    assert change_category(client, row['id'], 'lab').status_code == 401
    login = client.post(API + '/auth/login', json={'login_name': 'demo_b', 'password': 'StudyDemo123!'})
    assert login.status_code == 200, login.text
    assert change_category(client, row['id'], 'lab').status_code == 404


def process_classification(db, material_id):
    task_id = db.scalar(select(StudyTask.id).where(
        StudyTask.material_id == material_id, StudyTask.kind != 'material', StudyTask.status == 'pending'))
    assert task_id is not None
    study.process_task(db, study.claim(db, task_id))
    db.expire_all()


def test_ai_archive_attachment_uses_metadata_only(client, db, course_id, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    calls = []

    def complete(messages, tools_enabled):
        calls.append(messages)
        return {'content': '{"category":"classwork"}'}

    monkeypatch.setattr(ai, 'completion', complete)
    row = upload(client, course_id, 'reading-01.txt', body=b'very private attachment content', category='auto')
    assert row['classification_pending'] is True and not calls
    process_classification(db, row['id'])
    updated = client.get(API + f'/materials/{row["id"]}').json()
    assert updated['category'] == 'classwork' and updated['category_source'] == 'ai'
    assert updated['classification_pending'] is False
    assert updated['attachment_only'] and updated['chunks'] == []
    assert len(calls) == 1
    assert 'reading-01.txt' in str(calls)
    assert '中级宏观经济学' in str(calls)
    assert 'very private attachment content' not in str(calls)


def test_ai_archive_uses_extracted_text_for_an_organized_material(client, db, course_id, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(study, 'extract_batch', lambda sources: study.MaterialExtraction(summary='课程资料', points=[]))
    calls = []

    def complete(messages, tools_enabled):
        calls.append(messages)
        return {'content': '{"category":"slides"}'}

    monkeypatch.setattr(ai, 'completion', complete)
    body = '总需求和短期总供给模型。'
    row = upload(client, course_id, 'notes.txt', body=body.encode(), category='auto', attachment_only=False)
    assert row['task']['status'] == 'pending'
    study.process_task(db, study.claim(db, row['task']['id']))
    db.expire_all()
    process_classification(db, row['id'])
    updated = client.get(API + f'/materials/{row["id"]}').json()
    assert updated['category'] == 'slides' and updated['category_source'] == 'ai'
    assert updated['task']['status'] == 'success'
    assert updated['chunks']
    assert len(calls) == 1 and body in str(calls)


def test_manual_archive_wins_while_ai_is_processing(client, db, course_id, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    row = upload(client, course_id, 'reading-02.txt', category='auto')

    def complete(messages, tools_enabled):
        response = change_category(client, row['id'], 'textbook')
        assert response.status_code == 200, response.text
        return {'content': '{"category":"classwork"}'}

    monkeypatch.setattr(ai, 'completion', complete)
    process_classification(db, row['id'])
    updated = client.get(API + f'/materials/{row["id"]}').json()
    assert updated['category'] == 'textbook' and updated['category_source'] == 'manual'
    assert updated['classification_pending'] is False


def test_ai_archive_failure_falls_back_and_keeps_original(client, db, course_id, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    body = b'attachment retained regardless of AI status'

    def fail(*args, **kwargs):
        raise ai.AIError('test model unavailable')

    monkeypatch.setattr(ai, 'completion', fail)
    row = upload(client, course_id, '实验2.xlsx', body=body, category='auto')
    assert row['classification_pending'] is True
    process_classification(db, row['id'])
    updated = client.get(API + f'/materials/{row["id"]}').json()
    assert updated['category'] == 'lab' and updated['category_source'] == 'rule'
    assert updated['classification_pending'] is False
    assert client.get(updated['original_file']['download_url']).content == body


def test_delete_material_with_queued_classification(client, db, course_id, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    row = upload(client, course_id, 'reading-md.txt', category='auto')
    assert row['classification_pending'] is True
    assert client.delete(API + f'/materials/{row["id"]}').status_code == 204
    assert db.scalar(select(StudyTask.id).where(StudyTask.material_id == row['id'])) is None
