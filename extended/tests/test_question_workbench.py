import json
import uuid

from app import ai, config

API = '/api/v1'


def test_unified_library_and_attachment_grading(client, monkeypatch):
    questions = [{'question_type': 'extended_answer', 'stem': '比较两种关系模式',
                  'answer': '需要说明键、依赖和分解条件'}]
    preview = client.post(API + '/question-banks/preview',
                          files={'file': ('sample.json', json.dumps(questions))})
    assert preview.status_code == 200
    bank = client.post(API + '/question-banks/confirm',
                       json={'preview_id': preview.json()['preview_id'], 'name': '大题练习'})
    assert bank.status_code == 201
    query = API + '/my-questions'
    page = client.get(query, params={'question_type': 'extended_answer', 'status': 'unanswered'})
    assert page.status_code == 200, page.text
    question = page.json()['items'][0]
    assert question['source'] == 'upload'

    def fake(messages, tools):
        assert not tools
        assert '关系模式' in messages[-1]['content'][0]['text']
        assert messages[-1]['content'][1]['type'] == 'image_url'
        return {'content': '{"score":80,"feedback":"遗漏分解条件。"}'}

    monkeypatch.setattr(config, 'MODE', 'deepseek')
    monkeypatch.setattr(ai, 'completion', fake)
    path = f"{API}/questions/{question['id']}/attachment-attempts"
    params = {'request_id': uuid.uuid4().hex}
    files = {'attachment': ('solution.png', bytes.fromhex('89504e470d0a1a0a'))}
    attempt = client.post(path, data=params, files=files)
    assert attempt.status_code == 201, attempt.text
    assert attempt.json()['grading']['score'] == 80
    assert attempt.json()['is_correct'] is False
    assert client.post(path, data=params, files=files).json()['id'] == attempt.json()['id']
    page = client.get(query, params={'question_type': 'extended_answer', 'status': 'incorrect'})
    assert [q['id'] for q in page.json()['items']] == [question['id']]


def test_system_question_appears_in_same_library(client, db):
    from app.models import AssessmentQuestion, StudyTask
    course_id = client.get(API + '/courses').json()[0]['id']
    task = StudyTask(course_id=course_id, kind='quiz', request_id=uuid.uuid4().hex,
                     parameters={}, result={}, progress=100, status='success', mode='deepseek')
    db.add(task)
    db.flush()
    question = AssessmentQuestion(task_id=task.id, position=1, question_type='extended_answer',
                                  stem='推导模式分解', answer='说明分解步骤', explanation='列出各步骤依据',
                                  knowledge_points=[], sources=[])
    db.add(question)
    db.commit()
    result = client.get(API + '/my-questions', params={'course_id': course_id, 'source': 'system',
                                                       'question_type': 'extended_answer'})
    assert result.status_code == 200, result.text
    entry = next(item for item in result.json()['items'] if item['id'] == question.id)
    assert entry['task_id'] == task.id
    assert entry['status'] == 'unanswered'
