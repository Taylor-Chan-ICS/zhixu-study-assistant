import json
from io import BytesIO
import uuid

from app.models import AssessmentQuestion, StudyTask
from pypdf import PdfReader

API = '/api/v1'


def test_question_export_returns_answers_only_when_requested(client, db):
    course_id = client.get(API + '/courses').json()[0]['id']
    point_name = client.get(API + '/knowledge-points', params={'course_id': course_id}).json()[0]['name']
    content = [{
        'question_type': 'single_choice',
        'stem': '数据库中的主键用于什么？',
        'options': {'A': '唯一标识元组', 'B': '排序所有行'},
        'answer': 'A',
        'explanation': '主键值唯一标识关系中的元组。',
        'knowledge_points': [point_name]
    }]
    preview = client.post(API + '/question-banks/preview',
                          files={'file': ('export.json', json.dumps(content))}).json()
    bank = client.post(API + '/question-banks/confirm',
                       json={'preview_id': preview['preview_id'], 'name': '导出测试题库'}).json()
    question = client.get(API + '/questions', params={'bank_id': bank['id']}).json()['items'][0]

    payload = {'course_id': course_id, 'questions': [{'source': 'upload', 'id': question['id']}]}
    practice = client.post(API + '/question-export', json=payload)
    assert practice.status_code == 200
    assert 'answer' not in practice.json()['items'][0]
    assert 'explanation' not in practice.json()['items'][0]
    assert practice.json()['items'][0]['options'] == content[0]['options']

    solution = client.post(API + '/question-export', json={**payload, 'include_answers': True})
    assert solution.status_code == 200
    assert solution.json()['items'][0]['answer'] == 'A'
    assert solution.json()['items'][0]['explanation'] == content[0]['explanation']
    assert solution.json()['items'][0]['knowledge_points'] == [point_name]

    pdf_path = API + '/question-export/pdf'
    settings = {**payload, 'title': '数据库练习卷', 'paper': 'a5', 'orientation': 'landscape', 'font_size': 16}
    preview_pdf = client.post(pdf_path, json={**settings, 'preview': True}).json()
    assert preview_pdf['width'] > preview_pdf['height']
    stem = next(row for row in preview_pdf['pages'][0] if row.get('text') == content[0]['stem'])
    assert stem['size'] == 16
    practice_pdf = client.post(pdf_path, json={**settings, 'include_answers': True})
    assert practice_pdf.status_code == 200
    assert practice_pdf.headers['content-type'] == 'application/pdf'
    reader = PdfReader(BytesIO(practice_pdf.content))
    assert '数据库中的主键用于什么？' in reader.pages[0].extract_text()
    assert '参考答案' not in reader.pages[0].extract_text()
    solutions_pdf = client.post(pdf_path, json={**settings, 'layout': 'answer-key'})
    pages = PdfReader(BytesIO(solutions_pdf.content)).pages
    assert len(pages) == 2 and '答案与解析' in pages[1].extract_text()

    a3 = client.post(pdf_path, json={**settings, 'paper': 'a3'})
    assert a3.status_code == 200
    sheet = PdfReader(BytesIO(a3.content)).pages[0].mediabox
    assert round(float(sheet.width) * 25.4 / 72) == 420
    assert round(float(sheet.height) * 25.4 / 72) == 297


def test_question_export_checks_course_owner_and_includes_generated_answers(client, db):
    course_id = client.get(API + '/courses').json()[0]['id']
    task = StudyTask(course_id=course_id, kind='quiz', request_id=uuid.uuid4().hex,
                     parameters={'question_type': 'short_answer'}, result={'title': '范式小测'},
                     progress=100, status='success', mode='openai')
    db.add(task)
    db.flush()
    question = AssessmentQuestion(task_id=task.id, position=1, question_type='short_answer',
                                  stem='说明候选键的定义。', answer='满足唯一性和最小性。',
                                  explanation='候选键是最小超键。', knowledge_points=['候选键'], sources=[])
    db.add(question)
    db.commit()
    db.expire(question, ['_question_type'])

    payload = {'course_id': course_id, 'questions': [{'source': 'system', 'id': question.id}],
               'include_answers': True}
    exported = client.post(API + '/question-export', json=payload)
    assert exported.status_code == 200
    assert exported.json()['items'][0]['answer'] == question.answer
    assert exported.json()['items'][0]['question_type'] == 'short_answer'
    assert exported.json()['items'][0]['source_title'] == '范式小测'

    other_course = client.post(API + '/courses', json={'name': '另一个课程'}).json()
    unauthorized = client.post(API + '/question-export',
                               json={**payload, 'course_id': other_course['id']})
    assert unauthorized.status_code == 404
    assert client.post(API + '/question-export/pdf',
                       json={**payload, 'title': '测试', 'course_id': other_course['id']}).status_code == 404
    duplicate = client.post(API + '/question-export', json={
        **payload,
        'questions': [{'source': 'system', 'id': question.id}] * 2
    })
    assert duplicate.status_code == 422
