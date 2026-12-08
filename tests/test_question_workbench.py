import json
import uuid

from app import ai, config

API = '/api/v1'


def test_code_import_review_and_replay(client, monkeypatch):
    sample = client.get('/samples/sql_code_sample.json')
    assert sample.status_code == 200
    preview = client.post(API + '/question-banks/preview', files={'file': ('sql.json', sample.content)}).json()
    assert preview['valid_count'] == 2 and not preview['errors']
    bank = client.post(API + '/question-banks/confirm', json={'name': 'SQL 测试', 'preview_id': preview['preview_id']}).json()
    question = client.get(API + '/questions', params={'bank_id': bank['id'], 'question_type': 'code'}).json()['items'][0]
    path = f"{API}/questions/{question['id']}/attempts"
    code = '  SELECT s.sid, COUNT(e.cid)\nFROM Student AS s LEFT JOIN Enrollment AS e ON s.sid=e.sid\nGROUP BY s.sid ORDER BY s.sid;\n'
    payload = {'submitted_answer': code, 'request_id': uuid.uuid4().hex}
    assert client.post(path, json={**payload, 'submitted_answer': ' \n'}).status_code == 422
    calls = []
    def review(messages, tools):
        assert tools is False and '静态审阅' in messages[0]['content'] and '等价实现' in messages[0]['content']
        assert json.loads(messages[1]['content'][0]['text'])['学生回答'] == code
        calls.append(1)
        return {'content': '{"score":95,"feedback":"连接与计数正确，可补上要求的列名。"}'}
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(ai, 'completion', review)
    result = client.post(path, json=payload)
    assert result.status_code == 201 and result.json()['grading']['score'] == 95
    assert result.json()['is_correct'] is None
    assert client.post(path, json=payload).json()['id'] == result.json()['id'] and len(calls) == 1
    assert client.get(path).json()['items'][0]['submitted_answer'] == code
    filters = {'source': 'upload', 'question_type': 'code', 'status': 'answered'}
    def listed(**bounds):
        return {row['id']: row['score'] for row in client.get(API + '/my-questions', params={**filters, **bounds}).json()['items']}
    assert listed(min_score=95, max_score=95)[question['id']] == 95
    assert question['id'] not in listed(max_score=94)
    def fail(*args):
        raise ai.AIError('模型暂时不可用')
    monkeypatch.setattr(ai, 'completion', fail)
    failure = client.post(path, json={**payload, 'request_id': uuid.uuid4().hex}).json()
    assert 'score' not in failure['grading'] and '未完成' in failure['grading']['feedback']
    assert listed()[question['id']] is None
    assert question['id'] not in listed(min_score=0)
    assert client.get(API + '/my-questions', params={'status': 'unanswered', 'min_score': 0}).status_code == 422
    assert client.get(API + '/my-questions', params={**filters, 'min_score': 76, 'max_score': 75}).status_code == 422
    missing = client.post(API + '/question-banks/preview', files={'file': ('bad.json', json.dumps([{'question_type':'code','stem':'写 SQL'}]))}).json()
    assert missing['errors'] and not missing['preview_id']


def test_unified_library_and_attachment_grading(client, db, monkeypatch):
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
    assert question['source'] == 'upload' and question['score'] is None

    def fake(messages, tools):
        assert not db.in_transaction()
        assert not tools
        assert '关系模式' in messages[-1]['content'][0]['text']
        assert messages[-1]['content'][1]['type'] == 'input_image'
        return {'content': '{"score":80,"feedback":"遗漏分解条件。"}'}

    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(ai, 'completion', fake)
    path = f"{API}/questions/{question['id']}/attachment-attempts"
    params = {'request_id': uuid.uuid4().hex}
    files = {'attachment': ('solution.png', bytes.fromhex('89504e470d0a1a0a'))}
    attempt = client.post(path, data=params, files=files)
    assert attempt.status_code == 201, attempt.text
    assert attempt.json()['grading']['score'] == 80
    assert attempt.json()['is_correct'] is None
    assert client.post(path, data=params, files=files).json()['id'] == attempt.json()['id']
    page = client.get(query, params={'question_type': 'extended_answer', 'status': 'answered', 'min_score': 80})
    assert [q['id'] for q in page.json()['items']] == [question['id']]
    delete_path = f"{query}/upload/{question['id']}"
    assert client.delete(delete_path).status_code == 200
    assert client.get(f"{API}/questions/{question['id']}").status_code == 404
    assert client.delete(delete_path).status_code == 404


def test_system_question_appears_in_same_library(client, db, monkeypatch):
    from app.models import AssessmentQuestion, StudyTask
    course_id = client.get(API + '/courses').json()[0]['id']
    task = StudyTask(course_id=course_id, kind='quiz', request_id=uuid.uuid4().hex,
                     parameters={}, result={}, progress=100, status='success', mode='openai')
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

    def model_grade(messages, tools):
        assert not db.in_transaction()
        return {'content': '{"score":75,"feedback":"列出了主要步骤。"}'}

    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(ai, 'completion', model_grade)
    path = f'{API}/assessment-questions/{question.id}/attempts'
    answer = {'submitted_answer': '先验明候选键，再分解。', 'request_id': uuid.uuid4().hex}
    attempt = client.post(path, json=answer)
    assert attempt.status_code == 201, attempt.text
    assert attempt.json()['grading']['score'] == 75
    assert attempt.json()['is_correct'] is None
    assert client.post(path, json=answer).json()['id'] == attempt.json()['id']
    result = client.get(API + '/my-questions', params={'course_id': course_id, 'source': 'system',
                                                       'status': 'answered', 'max_score': 75})
    assert any(item['id'] == question.id and item['score'] == 75 for item in result.json()['items'])
    qid, tid = question.id, task.id
    delete_path = f'{API}/my-questions/system/{qid}'
    client.post(API + '/auth/login', json={'login_name':'demo_b', 'password':'StudyDemo123!'})
    assert client.delete(delete_path).status_code == 404
    client.post(API + '/auth/login', json={'login_name':'demo_a', 'password':'StudyDemo123!'})
    assert client.delete(delete_path).status_code == 200
    remaining = client.get(f'{API}/assessments/{tid}/questions').json()
    assert remaining['items'] == [] and remaining['task']['question_count'] == 0


def test_multiple_choice_uses_option_sets_and_keeps_unknown_reference_ungraded(client, db, monkeypatch):
    from app.models import AnswerAttempt
    def unexpected_model_call(*args, **kwargs):
        raise AssertionError('Objective questions must not call the grading model')

    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(ai, 'completion', unexpected_model_call)
    options = {'A': '主键约束', 'B': '整页文本', 'C': '外键约束'}
    questions = [
        {'question_type': 'multiple_choice', 'stem': '完整的选项编号', 'options': options,
         'answer': '["A", "C"]'},
        {'question_type': 'multiple_choice', 'stem': '未给出选项编号', 'options': options,
         'answer': '答案取决于实现中的约束类型。'},
    ]
    preview = client.post(API + '/question-banks/preview',
                          files={'file': ('multi.json', json.dumps(questions))}).json()
    bank = client.post(API + '/question-banks/confirm',
                       json={'preview_id': preview['preview_id'], 'name': '客观题判定'}).json()
    listed = client.get(API + '/questions', params={'bank_id': bank['id']}).json()['items']
    standard, unknown = [f"{API}/questions/{item['id']}/attempts" for item in listed]

    attempt = client.post(standard, json={'submitted_answer': 'c， a', 'request_id': uuid.uuid4().hex}).json()
    assert attempt['is_correct'] is True and attempt['grading']['score'] == 100
    assert 'score' not in db.get(AnswerAttempt, attempt['id']).grading
    attempt = client.post(standard, json={'submitted_answer': 'A', 'request_id': uuid.uuid4().hex}).json()
    assert attempt['is_correct'] is False and attempt['grading']['score'] == 0
    invalid = client.post(standard, json={'submitted_answer': 'X', 'request_id': uuid.uuid4().hex})
    assert invalid.status_code == 422
    attempt = client.post(unknown, json={'submitted_answer': 'A,C', 'request_id': uuid.uuid4().hex}).json()
    assert attempt['is_correct'] is None and 'score' not in attempt['grading']
    bounds = {'status': 'answered', 'source': 'upload', 'question_type': 'multiple_choice', 'max_score': 0}
    scores = {row['id']: row['score'] for row in client.get(API + '/my-questions', params=bounds).json()['items']}
    assert scores[listed[0]['id']] == 0 and listed[1]['id'] not in scores


def test_fixed_assessment_type_and_objective_score_are_derived(client, db):
    from sqlalchemy import select
    from app.models import AssessmentAttempt, AssessmentQuestion, StudyTask

    course_id = client.get(API + '/courses').json()[0]['id']
    task = StudyTask(course_id=course_id, kind='quiz', request_id=uuid.uuid4().hex,
                     parameters={'question_type': 'single_choice'}, progress=100,
                     status='success', mode='openai')
    db.add(task)
    db.flush()
    question = AssessmentQuestion(task_id=task.id, position=1, question_type='single_choice',
                                  stem='数据库的主键是否唯一？', options={'A': '是', 'B': '否'},
                                  answer='A', explanation='主键是唯一标识。')
    db.add(question)
    db.commit()
    stored_type = db.scalar(select(AssessmentQuestion.__table__.c.question_type)
                            .where(AssessmentQuestion.id == question.id))
    assert stored_type is None
    db.expire(question, ['_question_type'])

    path = f'{API}/assessments/{task.id}/questions'
    assert client.get(path).json()['items'][0]['question_type'] == 'single_choice'
    submitted = client.post(f'{API}/assessment-questions/{question.id}/attempts',
                            json={'submitted_answer': 'A', 'request_id': uuid.uuid4().hex})
    assert submitted.status_code == 201, submitted.text
    assert submitted.json()['grading'] == {'score': 100, 'feedback': '按参考答案判定。'}
    row = db.get(AssessmentAttempt, submitted.json()['id'])
    assert row.grading.get('score') is None
    assert client.get(path).json()['items'][0]['attempts'][0]['grading'] == submitted.json()['grading']
    filtered = client.get(API + '/my-questions', params={'source': 'system', 'question_type': 'single_choice',
                                                         'status': 'answered', 'min_score': 100})
    assert any(item['id'] == question.id and item['score'] == 100 for item in filtered.json()['items'])


def test_question_topics_use_course_catalog_and_filter_both_sources(client, db, monkeypatch):
    from sqlalchemy import select
    from app.models import AssessmentQuestion, Course, KnowledgePoint, StudyTask, User

    cid = client.get(API + '/courses').json()[0]['id']
    point = db.scalar(select(KnowledgePoint).where(KnowledgePoint.course_id == cid))
    task = StudyTask(course_id=cid, kind='quiz', request_id=uuid.uuid4().hex,
                     parameters={}, result={}, progress=100, status='success', mode='openai')
    db.add(task)
    db.flush()
    question = AssessmentQuestion(task_id=task.id, position=1, question_type='short_answer',
                                  stem='测试系统题', answer='测试答案', explanation='测试解析',
                                  knowledge_points=[point.name, '模型虚构的知识点'], sources=[])
    db.add(question)
    db.commit()
    qid, point_id, name = question.id, point.id, point.name
    reply = lambda: client.get(API + '/my-questions', params={'knowledge_point_id': point_id}).json()
    result = next(q for q in reply()['items'] if q['source'] == 'system' and q['id'] == qid)
    assert result['knowledge_points'] == [name]

    preview = client.post(API + '/question-banks/preview', files={'file': ('sample.json',
                          json.dumps([{'question_type':'short_answer','stem':'测试上传题'}]))}).json()
    bank = client.post(API + '/question-banks/confirm', json={'name':'知识点验收',
                       'preview_id':preview['preview_id']}).json()
    imported = client.get(API + '/questions', params={'bank_id':bank['id']}).json()['items'][0]['id']
    assert not any(q['source'] == 'upload' and q['id'] == imported for q in reply()['items'])

    user = db.get(User, db.get(Course, cid).user_id)
    user.ai_model = 'gpt-6.1-sol'
    db.commit()

    def model(messages, tools):
        assert ai._request_model.get() == 'gpt-6.1-sol'
        payload = json.loads(messages[-1]['content'])
        assert payload['question']['stem'] == '测试上传题'
        assert any(row['id'] == point_id for row in payload['catalog'])
        return {'content':json.dumps({'knowledge_point_ids':[point_id, 2147483647]})}
    monkeypatch.setattr(config,'MODE','openai')
    monkeypatch.setattr(ai,'completion',model)
    classified = client.post(f'{API}/my-questions/upload/{imported}/knowledge-points')
    assert classified.status_code == 200, classified.text
    assert classified.json()['knowledge_points'] == [name]
    assert any(q['source'] == 'upload' and q['id'] == imported for q in reply()['items'])
    other = db.scalar(select(KnowledgePoint.id).where(KnowledgePoint.course_id == cid, KnowledgePoint.id != point_id))
    matches = client.get(API+'/my-questions',params=[('knowledge_point_id',str(point_id)),('knowledge_point_id',str(other))])
    assert matches.status_code == 200
    assert {('upload', imported), ('system', qid)} <= {(q['source'],q['id']) for q in matches.json()['items']}



def test_draft_lifecycle_for_both_sources(client, db, monkeypatch):
    from app.models import AssessmentQuestion, StudyTask
    cid = client.get(API + '/courses').json()[0]['id']
    task = StudyTask(course_id=cid, kind='quiz', request_id=uuid.uuid4().hex, parameters={},
                     result={}, progress=100, status='success', mode='openai')
    db.add(task)
    db.flush()
    system_q = AssessmentQuestion(task_id=task.id, position=1, question_type='short_answer',
        stem='系统测试题', answer='答案', explanation='依据', knowledge_points=[], sources=[])
    db.add(system_q)
    db.commit()
    upload = [{'question_type':'short_answer','stem':'上传测试题','answer':'答案'}]
    preview = client.post(API+'/question-banks/preview', files={'file':('draft.json',json.dumps(upload))}).json()
    bank = client.post(API+'/question-banks/confirm',json={'preview_id':preview['preview_id'],'name':'暂存测试'}).json()
    upload_id = client.get(API+'/questions',params={'bank_id':bank['id']}).json()['items'][0]['id']
    calls = []
    def model(*args):
        calls.append(1)
        return {'content':'{"score":83,"feedback":"已批改"}'}
    monkeypatch.setattr(config,'MODE','openai')
    monkeypatch.setattr(ai,'completion',model)
    for source, qid, attempt_path in [('upload', upload_id, 'questions'), ('system', system_q.id, 'assessment-questions')]:
        url=f'{API}/my-questions/{source}/{qid}/draft'
        def listed(status):
            return {r['id']:r['score'] for r in client.get(API+'/my-questions',params={
                'course_id':cid,'source':source,'status':status}).json()['items']}
        before=len(calls)
        saved=client.put(url,data={'answer':'写到一半'},files={'attachment':('notes.txt',b'first draft')})
        assert saved.status_code==200, saved.text
        draft=saved.json();assert draft['filename']=='notes.txt'
        assert qid in listed('draft') and qid not in listed('answered') and len(calls)==before
        response=client.get(f'{API}/questions/{qid}') if source=='upload' else client.get(f'{API}/assessments/{task.id}/questions')
        item=response.json() if source=='upload' else response.json()['items'][0]
        assert item['draft']==draft
        assert client.get(url+'/file',params={'revision':draft['revision']}).content==b'first draft'
        assert client.put(url,data={'answer':'旧页面写入'}).status_code==409
        changed=client.put(url,data={'answer':'第二版','keep_attachment':'true','revision':draft['revision']}).json()
        assert changed['filename']=='notes.txt' and changed['revision']!=draft['revision']
        client.post(API+'/auth/login',json={'login_name':'demo_b','password':'StudyDemo123!'})
        assert client.put(url,data={'answer':'其他人'}).status_code==404
        assert client.get(url+'/file',params={'revision':changed['revision']}).status_code==404
        client.post(API+'/auth/login',json={'login_name':'demo_a','password':'StudyDemo123!'})
        attempt={'request_id':uuid.uuid4().hex,'submitted_answer':'我的提交'}
        graded=client.post(f'{API}/{attempt_path}/{qid}/attempts',json=attempt)
        assert graded.status_code==201,graded.text
        assert qid not in listed('draft') and listed('answered')[qid]==83 and len(calls)==before+1
        saved=client.put(url,data={'answer':'重新作答'})
        assert saved.status_code==200 and listed('draft')[qid]==83
        assert client.post(f'{API}/{attempt_path}/{qid}/attempts',json=attempt).status_code==201
        assert listed('draft')[qid]==83 and len(calls)==before+1
