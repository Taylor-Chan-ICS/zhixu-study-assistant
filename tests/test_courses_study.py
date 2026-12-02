"""Course isolation, extraction, resumable jobs and evidence-backed assessments."""
import io
import json
import uuid
import zipfile
from datetime import timedelta
import pytest
from sqlalchemy import select, func, delete
from fastapi import HTTPException
from app import study, config, ai, materials
from app.models import (User, Course, Conversation, Message, KnowledgePoint, Material, MaterialChunk,
    StudyTask, KnowledgeEvidence, AssessmentQuestion, AssessmentAttempt, now)

A='/api/v1'
def key():return uuid.uuid4().hex

def course(client,name='数据结构'):
    r=client.post(A+'/courses',json={'name':name});assert r.status_code==201,r.text
    return r.json()['id']

def chat(db,cid,content='链表通过指针连接节点，插入节点通常不需要移动其他元素。',role='user'):
    c=Conversation(course_id=cid,user_id=db.get(Course,cid).user_id,title='学习讨论');db.add(c);db.flush()
    m=Message(conversation_id=c.id,role=role,content=content,status='success');db.add(m);db.commit();return m

def run(db,tid):
    task=study.claim(db,tid);assert task
    study.process_task(db,task);db.expire_all();return db.get(StudyTask,tid)

@pytest.fixture(autouse=True)
def local_files(monkeypatch,tmp_path):
    monkeypatch.setattr(study,'FILES',tmp_path)


def test_generated_code_uses_course_and_accepts_equivalent_query(client, db, monkeypatch):
    cid = course(client, '数据库 SQL')
    source = chat(db, cid, 'Student(sid) 存储学号。SQL 可使用 DISTINCT 或 GROUP BY 去除重复行。')
    monkeypatch.setattr(config, 'MODE', 'openai')
    def model(messages, tools):
        assert tools is False
        if '静态审阅' in messages[0]['content']:
            return {'content': json.dumps({'score':100, 'feedback':'GROUP BY 与去重要求等价。'})}
        payload = json.loads(messages[-1]['content'])
        assert payload['course_name'] == '数据库 SQL' and payload['question_type'] == 'code'
        return {'content':json.dumps({'title':'SQL 去重', 'questions':[{'question_type':'code',
            'stem':'Student(sid) 可能有重复行。查询不同的 sid，无需排序。','answer':'SELECT DISTINCT sid FROM Student;',
            'explanation':'应保留每个不同学号一次。','knowledge_points':[], 'source_ids':[f'm{source.id}']}]})}
    monkeypatch.setattr(ai, 'completion', model)
    created = client.post(f'{A}/courses/{cid}/assessments', json={'request_id':key(),'count':1,'question_type':'code'})
    tid = created.json()['id']
    task = run(db, tid)
    assert task.status == 'success', task.error
    question = client.get(f'{A}/assessments/{tid}/questions').json()['items'][0]
    assert 'answer' not in question and question['question_type'] == 'code'
    path = f"{A}/assessment-questions/{question['id']}/attempts"
    reply = client.post(path, json={'submitted_answer':'SELECT sid FROM Student GROUP BY sid;', 'request_id':key()}).json()
    assert reply['grading']['score'] == 100 and reply['is_correct'] is None and reply['sources'][0]['message_id'] == source.id


def test_generated_sql_code_and_offline_feedback(client, db):
    cid = course(client, '数据库 SQL 练习')
    chat(db, cid, 'SQL 查询可使用 ORDER BY 对学生编号排序。')
    task = client.post(f'{A}/courses/{cid}/assessments', json={'request_id':key(), 'question_type':'code', 'count':1})
    assert task.status_code == 202
    tid = task.json()['id']
    assert run(db, tid).status == 'success'
    question = client.get(f'{A}/assessments/{tid}/questions').json()['items'][0]
    assert question['question_type'] == 'code' and 'SQL' in question['stem'] and 'answer' not in question
    path = f"{A}/assessment-questions/{question['id']}/attempts"
    answer = ' SELECT sid\nFROM Student ORDER BY sid;\n'
    reply = client.post(path, json={'submitted_answer':answer, 'request_id':key()}).json()
    assert reply['submitted_answer'] == answer and '离线' in reply['grading']['feedback'] and 'score' not in reply['grading']
    assert client.get(f'{A}/assessments/{tid}/questions').json()['items'][0]['attempts'][0]['submitted_answer'] == answer


def upload(client,cid,content='链表由节点和指针组成。',name='课件.txt'):
    return client.post(f'{A}/courses/{cid}/materials',files={'file':(name,content.encode() if isinstance(content,str) else content)})


def test_private_courses_create_rename_persist_and_legacy_default(client,db):
    cid=course(client);other=course(client,'数据库')
    assert cid!=other
    assert client.patch(f'{A}/courses/{cid}',json={'name':'数据结构（复习）'}).status_code==200
    assert client.get(f'{A}/courses/{cid}').json()['name']=='数据结构（复习）'
    assert cid in [c['id'] for c in client.get(A+'/courses').json()]
    assert client.post(A+'/courses',json={'name':'   '}).status_code==422
    assert client.post(A+'/conversations',json={'title':'讨论','course_id':cid}).status_code==201
    client.post(A+'/auth/login',json={'login_name':'demo_b','password':'StudyDemo123!'})
    assert cid not in [c['id'] for c in client.get(A+'/courses').json()]
    for path in [f'/courses/{cid}',f'/courses/{cid}/materials',f'/courses/{cid}/notebook',f'/courses/{cid}/assessments',f'/knowledge-points?course_id={cid}',f'/history?course_id={cid}',f'/question-banks?course_id={cid}',f'/questions?course_id={cid}']:
        assert client.get(A+path).status_code==404,path
    assert client.post(A+'/conversations',json={'course_id':cid}).status_code==404
    assert upload(client,cid).status_code==404


def test_course_switch_scopes_history_and_knowledge(client,db):
    one,two=course(client,'数据库'),course(client)
    first=chat(db,one,'只属于数据库的文字');chat(db,two,'只属于数据结构的文字')
    history=client.get(A+'/history',params={'course_id':two}).json()['items']
    assert len(history)==1 and history[0]['id']!=first.id
    assert not client.get(A+'/knowledge-points',params={'course_id':two}).json()


def test_history_searches_saved_question_and_answer_fragments(client, db, monkeypatch):
    cid = course(client, '历史检索')
    other = course(client, '另一门课程')
    question = chat(db, cid, '能用 B-Tree 索引做范围查询吗？')
    answer = Message(conversation_id=question.conversation_id, role='assistant', status='success',
                     reply_to_id=question.id, content='范围查询可以先定位到 B-TREE 的叶节点。')
    db.add(answer)
    db.commit()
    chat(db, cid, '只讨论 B-Tree 索引')
    chat(db, cid, '只讨论范围查询')
    chat(db, other, 'B-Tree 支持范围查询')

    def unexpected_ai_call(*args, **kwargs):
        pytest.fail('History search should not call the AI provider')

    monkeypatch.setattr(ai, 'completion', unexpected_ai_call)
    result = client.get(A+'/history', params={'course_id':cid, 'keyword':'  b-tree　范围查\t'})
    assert result.status_code == 200, result.text
    data = result.json()
    assert data['total'] == 2
    assert [(row['id'], row['role']) for row in data['items']] == [(answer.id, 'assistant'), (question.id, 'user')]
    assert data['filters']['keyword'] == 'b-tree 范围查'
    assert all(not row['knowledge_points'] for row in data['items'])
    assert all(client.get(f"{A}/conversations/{row['conversation_id']}/messages",
                          params={'anchor_id':row['id']}).status_code == 200 for row in data['items'])


def test_material_job_persists_keywords_sources_and_deduplicates(client,db):
    cid=course(client);r=upload(client,cid);assert r.status_code==202,r.text
    data=r.json();tid=data['task']['id'];mid=data['id']
    assert upload(client,cid).json()['id']==mid
    task=run(db,tid);assert task.status=='success',task.error
    note=client.get(f'{A}/courses/{cid}/notebook').json()
    assert note['keywords'] and note['points']
    point=note['points'][0]
    sources=client.get(f"{A}/knowledge-points/{point['id']}/sources").json()['items']
    assert sources[0]['material_id']==mid and '链表' in sources[0]['content']
    assert client.get(f'{A}/materials/{mid}').json()['chunks']
    assert client.get(f'{A}/materials/{mid}/file').content=='链表由节点和指针组成。'.encode()
    assert client.post(f'{A}/study-tasks/{tid}/retry').json()['status']=='success'
    assert db.scalar(select(func.count()).select_from(KnowledgeEvidence).where(KnowledgeEvidence.task_id==tid))==1


def test_history_ignores_extracted_keywords_that_do_not_appear_in_messages(client, db):
    cid = course(client)
    material_task = upload(client, cid).json()['task']['id']
    assert run(db, material_task).status == 'success'
    note_url = f'{A}/courses/{cid}/notebook'
    note = client.get(note_url).json()
    message = chat(db, cid, '链表如何插入节点？')
    legacy_task = StudyTask(course_id=cid, kind='memory', status='success', request_id=key(), mode='mock')
    db.add(legacy_task)
    db.flush()
    legacy = KnowledgeEvidence(knowledge_point_id=note['points'][0]['id'], task_id=legacy_task.id,
                               message_id=message.id, source_snapshot=message.content, keywords=['旧提炼词'])
    db.add(legacy)
    db.commit()

    assert '旧提炼词' in {entry['name'] for entry in client.get(note_url).json()['keywords']}
    assert client.get(A+'/history', params={'course_id':cid, 'keyword':'旧提炼词'}).json()['total'] == 0


def test_outline_only_material_accepts_empty_points(client, db, monkeypatch):
    cid = course(client)
    outline = '目录\n第一章 栈\n第二章 队列'
    summary = '本批只有目录，未展开讲解。'
    monkeypatch.setattr(config, 'MODE', 'openai')

    def respond(messages, tools_enabled):
        assert messages[0]['content'].startswith(study.MATERIAL_EXTRACTION_PROMPT)
        assert json.loads(messages[1]['content'])['sources'][0]['content'] == outline
        return {'content': json.dumps({'summary': summary, 'points': []})}

    monkeypatch.setattr(ai, 'completion', respond)
    uploaded = upload(client, cid, outline).json()
    task = run(db, uploaded['task']['id'])
    assert task.status == 'success', task.error
    assert task.result['summaries'] == [summary]
    assert not client.get(f'{A}/courses/{cid}/notebook').json()['points']


@pytest.mark.parametrize('filename,body',[('坏文件.pdf',b'broken'),('空白.txt',b'  '),('编码.txt',b'\xff\xff')])
def test_material_parse_failure_visible_and_retryable(client,db,filename,body):
    cid=course(client);data=upload(client,cid,body,filename).json()
    t=run(db,data['task']['id']);assert t.status=='failed' and t.error
    assert client.post(f'{A}/study-tasks/{t.id}/retry').json()['status']=='pending'
    assert run(db,t.id).status=='failed'
    assert not client.get(f'{A}/courses/{cid}/notebook').json()['points']


def test_upload_type_size_and_cross_owner_download(client,db):
    cid=course(client)
    assert upload(client,cid,b'x','a.exe').status_code==422
    assert upload(client,cid,b'x'*(materials.MAX_BYTES+1)).status_code==413
    assert upload(client,cid,b'').status_code==422
    m=upload(client,cid).json()
    client.post(A+'/auth/login',json={'login_name':'demo_b','password':'StudyDemo123!'})
    for suffix in ['', '/file']:
        assert client.get(f"{A}/materials/{m['id']}"+suffix).status_code==404
    assert client.get(f"{A}/study-tasks/{m['task']['id']}").status_code==404
    assert client.post(f"{A}/study-tasks/{m['task']['id']}/retry").status_code==404


def archive(entries):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for path,content in entries.items():z.writestr(path,content)
    return b.getvalue()


def test_extract_supported_office_formats_and_long_text():
    word=archive({'word/document.xml':'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>链表测试</w:t></w:r></w:p></w:document>'})
    slides=presentation([1,2])
    assert materials.extract('a.docx',word)==[('第 1 段','链表测试')]
    assert materials.extract('a.pptx',slides)[0]==('第 1 张幻灯片','第一张')
    assert len(materials.extract('a.md',('字'*9500).encode()))==3
    with pytest.raises(ValueError):materials.extract('a.txt',b'x'*(materials.MAX_TEXT+1))


def presentation(order, missing=False):
    entries={
        'ppt/presentation.xml':'<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst>'+''.join(f'<p:sldId id="{255+n}" r:id="rId{n}"/>' for n in order)+'</p:sldIdLst></p:presentation>',
        'ppt/_rels/presentation.xml.rels':'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="rId{n}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{n}.xml"/>' for n in [1,2] if not (missing and n==2))+'</Relationships>'}
    for n,label in [(1,'第一张'),(2,'第二张')]:
        entries[f'ppt/slides/slide{n}.xml']=f'<a:p xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:r><a:t>{label}</a:t></a:r></a:p>'
    return archive(entries)


def test_ppt_reordered_slides_keep_actual_page_numbers():
    assert materials.extract('a.pptx',presentation([2,1]))==[('第 1 张幻灯片','第二张'),('第 2 张幻灯片','第一张')]


def test_ppt_missing_relationship_fails_instead_of_inventing_order():
    with pytest.raises(ValueError):materials.extract('a.pptx',presentation([2,1],missing=True))


def chunks(db,cid,texts):
    m=Material(course_id=cid,filename='课件.txt',storage_key=key(),checksum=key(),size=100);db.add(m);db.flush()
    db.add_all(MaterialChunk(material_id=m.id,position=i,location=f'第 {i+1} 段',content=t) for i,t in enumerate(texts));db.commit()
    return m


def test_material_search_excludes_zero_matches(client,db):
    cid=course(client);chunks(db,cid,['链表通过指针连接。','栈先进后出。'])
    assert ai.course_materials(db,cid,'数据库事务')==[]
    assert ai.course_materials(db,cid,'?')==[]


def test_material_search_chinese_shifted_keyword(client,db):
    cid=course(client);chunks(db,cid,['索引加速定位记录。'])
    assert ai.course_materials(db,cid,'请解释索引的用途')[0]['content']=='索引加速定位记录。'


def test_material_search_keeps_course_scope(client,db):
    one,two=course(client),course(client,'数据库');chunks(db,one,['链表通过指针连接。']);chunks(db,two,['数据库索引。'])
    assert ai.course_materials(db,one,'数据库索引')==[]


def test_material_search_english_case_and_relevance(client,db):
    cid=course(client);chunks(db,cid,['unrelated paragraph','JOIN combines tables.','SQL JOIN example'])
    hits=ai.course_materials(db,cid,'sql join')
    assert [h['content'] for h in hits]==['SQL JOIN example','JOIN combines tables.']


def test_retired_memory_route_and_queued_jobs_cannot_change_catalog(client, db):
    cid = course(client)
    chat(db, cid)
    assert client.post(f'{A}/courses/{cid}/memory', json={'request_id': key()}).status_code == 410
    # Simulate work persisted before the feature was retired, including a cached batch.
    task = StudyTask(course_id=cid, kind='memory', request_id=key(), mode='mock',
                     result={'batches': [{'points': [{'name':'过期知识点'}]}]})
    db.add(task); db.commit()
    assert run(db, task.id).status == 'failed'
    assert client.post(f'{A}/study-tasks/{task.id}/retry').status_code == 410
    assert client.get(f'{A}/courses/{cid}/notebook').json()['points'] == []


def test_manual_add_deduplicates_names_and_aliases_and_respects_course_scope(client, db):
    cid = course(client)
    fixed = course(client, '数据库系统概论')
    data = {'name':'FIFO','chapter':'队列','description':'先进先出'}
    path = f'{A}/courses/{cid}/knowledge-points'
    created = client.post(path, json=data)
    assert created.status_code == 201
    pid = created.json()['id']
    assert db.get(KnowledgePoint, pid).manually_edited
    assert client.post(path, json={**data, 'name':' fifo '}).status_code == 409
    assert client.patch(f'{A}/knowledge-points/{pid}', json={**data, 'name':'先进先出'}).status_code == 200
    assert client.post(path, json=data).status_code == 409
    assert client.post(f'{A}/courses/{fixed}/knowledge-points', json=data).status_code == 409
    other = db.scalar(select(Course).where(Course.user_id != db.get(Course, cid).user_id))
    assert client.post(f'{A}/courses/{other.id}/knowledge-points', json=data).status_code == 404


def test_empty_history_is_not_replaced_by_later_messages(client,db):
    cid=course(client);t=client.post(f'{A}/courses/{cid}/assessments',json={'request_id':key()}).json()
    chat(db,cid)
    task=run(db,t['id']);assert task.status=='failed' and '没有' in task.error


def test_history_quiz_without_question_bank_and_answers_hidden(client,db):
    cid=course(client);message=chat(db,cid)
    rid=key();r=client.post(f'{A}/courses/{cid}/assessments',json={'request_id':rid,'count':2});assert r.status_code==202
    tid=r.json()['id'];task=run(db,tid);assert task.status=='success',task.error
    assert client.post(f'{A}/courses/{cid}/assessments',json={'request_id':rid,'count':2}).json()['id']==tid
    q=client.get(f'{A}/assessments/{tid}/questions').json()['items'][0]
    assert 'answer' not in q and 'explanation' not in q and 'sources' not in q
    attempt={'submitted_answer':'节点和指针','request_id':key()}
    a=client.post(f"{A}/assessment-questions/{q['id']}/attempts",json=attempt).json()
    assert a['is_correct'] is None and a['sources'][0]['message_id']==message.id
    assert client.post(f"{A}/assessment-questions/{q['id']}/attempts",json=attempt).json()['id']==a['id']
    assert client.get(f'{A}/assessments/{tid}/questions').json()['items'][0]['answer']
    client.post(A+'/auth/login',json={'login_name':'demo_b','password':'StudyDemo123!'})
    assert client.get(f'{A}/assessments/{tid}/questions').status_code==404
    assert client.post(f"{A}/assessment-questions/{q['id']}/attempts",json=attempt).status_code==404


@pytest.mark.parametrize(('kind','options','answer','submission'), [
    ('single_choice', {'A': '指针', 'B': '固定数组下标'}, 'A', 'A'),
    ('multiple_choice', {'A': '前驱指针', 'B': '固定数组下标', 'C': '后继指针'}, 'A,C', 'C,A'),
])
def test_real_structured_quiz_validates_answers_and_scores_objective(client,db,monkeypatch,kind,options,answer,submission):
    cid=course(client);m=chat(db,cid)
    monkeypatch.setattr(config,'MODE','openai')
    def fake(messages,tools):
        assert tools is False
        return {'content':json.dumps({'title':'链表测试','questions':[{'question_type':kind,'stem':'链表使用什么连接节点？','options':options,'answer':answer,'explanation':'依据历史中的节点与指针关系。','knowledge_points':['链表'],'source_ids':[f'm{m.id}']}]})}
    monkeypatch.setattr(ai,'completion',fake)
    t=client.post(f'{A}/courses/{cid}/assessments',json={'request_id':key(),'count':1,'question_type':kind}).json()
    task=run(db,t['id']);assert task.status=='success',task.error
    q=client.get(f"{A}/assessments/{t['id']}/questions").json()['items'][0]
    assert client.post(f"{A}/assessment-questions/{q['id']}/attempts",json={'request_id':key(),'submitted_answer':'X'}).status_code==422
    scored=client.post(f"{A}/assessment-questions/{q['id']}/attempts",json={'request_id':key(),'submitted_answer':submission}).json()
    assert scored['is_correct'] is True and scored['grading']['score']==100


@pytest.mark.parametrize('invalid',['source','answer','duplicate'])
def test_bad_model_quiz_not_saved_and_recoverable(client,db,monkeypatch,invalid):
    cid=course(client);m=chat(db,cid);monkeypatch.setattr(config,'MODE','openai')
    question={'question_type':'single_choice','stem':'测试题','options':{'A':'甲','B':'乙'},'answer':'A','explanation':'解释','knowledge_points':['知识点'],'source_ids':[f'm{m.id}']}
    if invalid=='source':question['source_ids']=['m999999']
    if invalid=='answer':question['answer']='X'
    questions=[question,question] if invalid=='duplicate' else [question]
    monkeypatch.setattr(ai,'completion',lambda *args:{'content':json.dumps({'title':'测试','questions':questions})})
    task=client.post(f'{A}/courses/{cid}/assessments',json={'request_id':key()}).json();t=run(db,task['id'])
    assert t.status=='failed'
    assert db.scalar(select(func.count()).select_from(AssessmentQuestion).where(AssessmentQuestion.task_id==t.id))==0


def test_bad_extraction_source_rejected(client,db,monkeypatch):
    cid=course(client)
    monkeypatch.setattr(config,'MODE','openai')
    monkeypatch.setattr(ai,'completion',lambda *args:{'content':json.dumps({'summary':'概要','points':[{'name':'知识点','description':'说明','source_ids':['c9999']}]})})
    task=upload(client,cid).json()['task']
    assert run(db,task['id']).status=='failed'
    assert not client.get(f'{A}/courses/{cid}/notebook').json()['points']


def test_manual_edit_and_merge_preserves_sources(client,db):
    cid=course(client)
    for chapter in ['栈','队列']:
        t=upload(client,cid,chapter).json()['task']
        assert run(db,t['id']).status=='success'
    ps=client.get(f'{A}/courses/{cid}/notebook').json()['points'];one,two=ps[:2]
    data={'name':'人工名称','chapter':'分组','description':'人工解释'}
    assert client.patch(f"{A}/knowledge-points/{one['id']}",json=data).status_code==200
    data['merge_into']=one['id']
    assert client.patch(f"{A}/knowledge-points/{two['id']}",json=data).status_code==200
    ps=client.get(f'{A}/courses/{cid}/notebook').json()['points']
    assert len(ps)==1 and ps[0]['name']=='人工名称' and ps[0]['evidence_count']==2


def test_worker_lease_takeover_and_retry_no_duplicate_evidence(client,db):
    cid=course(client);m=upload(client,cid).json();tid=m['task']['id']
    t=study.claim(db,tid);old_token=t.token
    assert study.claim(db,tid) is None
    t.updated_at=now()-timedelta(seconds=study.LEASE+1);db.commit()
    newer=study.claim(db,tid);assert newer.token!=old_token
    with pytest.raises(ai.AIError):study.heartbeat(db,tid,old_token,{},0)
    db.rollback();study.process_task(db,newer)
    assert db.get(StudyTask,tid).status=='success'
    assert study.claim(db,tid) is None


def test_course_chat_only_tags_existing_points_and_can_request_quiz(client,db):
    cid=course(client)
    added=client.post(f'{A}/courses/{cid}/knowledge-points',json={'name':'链表','chapter':'线性表','description':'节点构成的线性表'}).json()
    conv=client.post(A+'/conversations',json={'course_id':cid,'title':'学习'}).json()['id']
    first=client.post(f'{A}/conversations/{conv}/messages',json={'content':'链表是什么','request_id':key()}).json()
    assert first['question']['status']=='success'
    task=db.scalar(select(StudyTask).where(StudyTask.course_id==cid,StudyTask.kind=='memory'))
    assert task is None
    assert first['answer']['knowledge_points']==[{'id':added['id'],'name':'链表'}]
    assert len(client.get(f'{A}/courses/{cid}/notebook').json()['points'])==1
    quiz=client.post(f'{A}/conversations/{conv}/messages',json={'content':'根据这门课的历史聊天考考我','request_id':key()}).json()
    assert quiz['answer']['assessment_task_id']
    assert db.get(StudyTask,quiz['answer']['assessment_task_id']).kind=='quiz'


def test_material_retrieval_scoped_and_forged_citation_fails(client,db,monkeypatch):
    one,two=course(client,'数据库'),course(client)
    for cid,content in [(one,'数据库事务有ACID。'),(two,'链表使用指针。')]:
        m=upload(client,cid,content).json();run(db,m['task']['id'])
    snippets=ai.course_materials(db,two,'链表')
    assert snippets and all('ACID' not in s['content'] for s in snippets)
    monkeypatch.setattr(config,'MODE','openai')
    monkeypatch.setattr(ai,'completion',lambda *args:{'content':json.dumps({'content':'回答','material_reference_ids':[999999]})})
    conv=client.post(A+'/conversations',json={'course_id':two}).json()['id']
    r=client.post(f'{A}/conversations/{conv}/messages',json={'content':'课件讲了什么','request_id':key()}).json()
    assert r['question']['status']=='failed' and r['answer'] is None


def test_pdf_text_extraction_and_scanned_blank_detection():
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    writer=PdfWriter();page=writer.add_blank_page(width=600,height=800)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
    stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 50 700 Td (Stack uses LIFO.) Tj ET');page[NameObject('/Contents')]=stream
    out=io.BytesIO();writer.write(out)
    assert 'Stack uses LIFO.' in materials.extract('a.pdf',out.getvalue())[0][1]
    writer=PdfWriter();writer.add_blank_page(width=600,height=800);out=io.BytesIO();writer.write(out)
    with pytest.raises(ValueError,match='未提取到文本'):materials.extract('blank.pdf',out.getvalue())


def test_failed_batch_resumes_without_repeating_completed_batch(client,db,monkeypatch):
    cid=course(client)
    t=upload(client,cid,'链'*9000).json()['task']
    original=study.extract_batch;calls=[]
    def fail_second(sources):
        calls.append(sources[0]['id'])
        if len(calls)==2:raise ai.AIError('模拟第二批超时')
        return original(sources)
    monkeypatch.setattr(study,'extract_batch',fail_second)
    failed=run(db,t['id']);assert failed.status=='failed' and len(failed.result['batches'])==1
    first=calls[0]
    monkeypatch.setattr(study,'extract_batch',lambda sources:(calls.append(sources[0]['id']) or original(sources)))
    assert client.post(f"{A}/study-tasks/{t['id']}/retry").status_code==202
    assert run(db,t['id']).status=='success'
    assert calls.count(first)==1
    assert db.scalar(select(func.count()).select_from(KnowledgeEvidence).where(KnowledgeEvidence.task_id==t['id']))==2


def test_database_guards_study_scope(client,db):
    from sqlalchemy.exc import IntegrityError
    one,two=course(client,'数据库'),course(client)
    m=upload(client,one).json();run(db,m['task']['id'])
    point=KnowledgePoint(course_id=two,name='跨课程',chapter='测试',description='测试',aliases=[]);db.add(point);db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(KnowledgeEvidence(knowledge_point_id=point.id,task_id=m['task']['id'],source_snapshot='x',keywords=[]));db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(StudyTask(course_id=two,material_id=m['id'],kind='material',status='pending',request_id=key(),parameters={},result={},progress=0,mode='mock'));db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            other=db.scalar(select(User.id).where(User.login_name=='demo_b'))
            db.get(Course,one).user_id=other;db.flush()


def test_material_based_quiz_and_history_parameter_validation(client,db):
    cid=course(client);m=upload(client,cid).json();run(db,m['task']['id'])
    task=client.post(f'{A}/courses/{cid}/assessments',json={'request_id':key(),'basis':'materials'}).json()
    assert run(db,task['id']).status=='success'
    assert client.post(f'{A}/courses/{cid}/assessments',json={'request_id':key(),'count':0}).status_code==422
    assert client.post(f'{A}/courses/{cid}/assessments',json={'request_id':key(),'start_time':'2026-11-01T00:00:00'}).status_code==422
    assert client.post(f'{A}/courses/{cid}/assessments',json={'request_id':key(),'start_time':'2026-11-02T00:00:00+08:00','end_time':'2026-11-01T00:00:00+08:00'}).status_code==422


def test_chat_tags_stay_cleared_when_uploading_material(client,db):
    cid=course(client);m=chat(db,cid)
    assert client.put(f'{A}/messages/{m.id}/knowledge-points',json={'knowledge_point_ids':[]}).status_code==200
    task=upload(client,cid).json()['task']
    assert run(db,task['id']).status=='success'
    assert client.get(f'{A}/messages/{m.id}').json()['knowledge_points']==[]
    assert client.get(f'{A}/courses/{cid}/notebook').json()['points']


def test_database_syllabus_only_attaches_evidence_to_existing_items(client, db, monkeypatch):
    cid = course(client, '数据库系统概论')
    original = client.get(f'{A}/courses/{cid}/notebook').json()['points']
    assert len(original) == 254
    third_nf = original[109]
    def extract(group, *, preset):
        assert preset
        return study.MaterialExtraction(summary='本轮整理', points=[
            study.Point(name=name, chapter='临时分组', description='临时描述', source_ids=[group[0]['id']])
            for name in ('第三范式', '这是一条流程提示')])
    monkeypatch.setattr(study, 'extract_batch', extract)
    task = upload(client, cid, '第三范式如何判断？').json()['task']
    finished = run(db, task['id'])
    assert finished.status == 'success'
    assert [p['name'] for p in finished.result['batches'][0]['points']] == [third_nf['name']]
    points = client.get(f'{A}/courses/{cid}/notebook').json()['points']
    assert points[109] == {**third_nf, 'evidence_count': 1}
    assert [p['name'] for p in points] == [p['name'] for p in original]
    assert client.patch(f"{A}/knowledge-points/{third_nf['id']}", json={
        'name': '覆盖', 'description': '覆盖', 'chapter': '覆盖'}).status_code == 409
