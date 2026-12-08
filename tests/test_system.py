import json
import uuid
from datetime import datetime, timedelta
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from app.main import app
from app.models import (User, Course, Conversation, Message, KnowledgePoint, MessageKnowledgePoint,
                        MessageReference, QuestionBank, QuestionBankImport, Question, AnswerAttempt)
from app.history import last_week, TZ, history_query
from app.schemas import SearchArgs, AIAnswer
from app import ai, config, imports

A = '/api/v1'
def key(): return uuid.uuid4().hex
def new_chat(c): return c.post(A+'/conversations', json={'title':'测试会话'}).json()['id']
def send(c, cid, content, request_id=None):
    return c.post(f'{A}/conversations/{cid}/messages',json={'content':content,'request_id':request_id or key()})
def sample():
    return [{'question_type':'short_answer','stem':'解释第三范式','answer':'原始参考答案','explanation':'原始解析','knowledge_points':['3NF']}]
def preview(c, data=None, filename='test.json'):
    return c.post(A+'/question-banks/preview',files={'file':(filename,json.dumps(data or sample(),ensure_ascii=False).encode(),'application/json')})
def confirm(c, token):
    return c.post(A+'/question-banks/confirm',json={'preview_id':token,'name':'测试题库'})

def test_auth_cookie_csrf_and_preference(client):
    assert client.cookies.get('study_session')
    assert client.get(A+'/me').json()['login_name']=='demo_a'
    assert client.post(A+'/auth/login',json={'login_name':'demo_a','password':'wrong'}).status_code==401
    assert client.post(A+'/conversations',json={},headers={'Origin':'https://evil.example'}).status_code==403
    assert client.post(A+'/conversations',json={},headers={'X-Requested-With':''}).status_code==403
    assert client.patch(A+'/me/preferences',json={'answer_style':'concise'}).status_code==200
    assert client.get(A+'/me').json()['answer_style']=='concise'
    client.post(A+'/auth/logout')
    assert client.get(A+'/conversations').status_code==401

@pytest.mark.parametrize('resource', ['conversations','messages','question-banks','questions','reference','attempts','retry','tags','delete-bank','delete-conv'])
def test_cross_user_isolation(client,db,resource):
    other=db.scalar(select(User).where(User.login_name=='demo_b'))
    c=db.scalar(select(Conversation).join(Course).where(Course.user_id==other.id))
    m=db.scalar(select(Message).where(Message.conversation_id==c.id,Message.role=='user'))
    b=db.scalar(select(QuestionBank).join(Course).where(Course.user_id==other.id))
    q=db.scalar(select(Question).where(Question.bank_id==b.id))
    if resource=='conversations': r=client.get(f'{A}/conversations/{c.id}/messages')
    elif resource=='messages': r=client.get(f'{A}/messages/{m.id}')
    elif resource=='question-banks': r=client.get(f'{A}/question-banks/{b.id}')
    elif resource=='questions': r=client.get(f'{A}/questions/{q.id}')
    elif resource=='reference': r=client.get(f'{A}/questions/{q.id}/reference')
    elif resource=='attempts': r=client.post(f'{A}/questions/{q.id}/attempts',json={'submitted_answer':'x','request_id':key()})
    elif resource=='retry': r=client.post(f'{A}/messages/{m.id}/retry')
    elif resource=='tags': r=client.put(f'{A}/messages/{m.id}/knowledge-points',json={'knowledge_point_ids':[6]})
    elif resource=='delete-bank': r=client.delete(f'{A}/question-banks/{b.id}')
    else: r=client.delete(f'{A}/conversations/{c.id}')
    assert r.status_code==404

def test_message_idempotency_style_and_followup(client):
    cid=new_chat(client); rid=key()
    r=send(client,cid,'什么是第三范式？',rid).json()
    assert r['question']['status']=='success' and '学生' in r['answer']['content']
    assert r['answer']['mode']=='mock'
    assert send(client,cid,'什么是第三范式？',rid).json()['question']['id']==r['question']['id']
    assert send(client,cid,'换个问题',rid).status_code==409
    f=send(client,cid,'请再举例').json()
    assert '第三范式' in f['answer']['content']
    client.patch(A+'/me/preferences',json={'answer_style':'concise'})
    brief=send(client,cid,'什么是第三范式？').json()['answer']['content']
    assert len(brief)<len(r['answer']['content'])
    assert client.get(f'{A}/conversations/{cid}/messages').json()['total']==6

def test_failure_retry_no_duplicate_question(client,monkeypatch,db):
    cid=new_chat(client);original=ai.generate
    def fail(*args): raise ai.AIError('模拟超时')
    monkeypatch.setattr(ai,'generate',fail)
    r=send(client,cid,'第三范式').json();mid=r['question']['id']
    assert r['question']['status']=='failed' and r['answer'] is None
    monkeypatch.setattr(ai,'generate',original)
    retry=client.post(f'{A}/messages/{mid}/retry').json()
    assert retry['question']['status']=='success' and retry['answer']
    assert client.post(f'{A}/messages/{mid}/retry').json()['answer']['id']==retry['answer']['id']
    assert client.get(f'{A}/conversations/{cid}/messages').json()['total']==2

def test_tag_edit_and_literal_search(client):
    cid=new_chat(client);r=send(client,cid,'第三范式 100%_test').json();mid=r['question']['id']
    assert client.put(f'{A}/messages/{mid}/knowledge-points',json={'knowledge_point_ids':[17]}).status_code==200
    result=client.get(A+'/history',params=[('keyword','100%_test'),('knowledge_point_ids',17)]).json()
    assert [m['id'] for m in result['items']]==[mid]
    assert client.get(A+'/history',params=[('keyword','100%_test'),('knowledge_point_ids',6)]).json()['total']==0
    assert client.put(f'{A}/messages/{mid}/knowledge-points',json={'knowledge_point_ids':[999999]}).status_code==422

def test_time_boundaries_and_or_tags(client,db):
    start,end=last_week(datetime(2026,11,11,12,tzinfo=TZ))
    assert start.isoformat()=='2026-11-02T00:00:00+08:00'
    assert end.isoformat()=='2026-11-08T23:59:59.999999+08:00'
    assert last_week(end+timedelta(microseconds=1))==(start,end)
    cid=new_chat(client);ids=[]
    for moment in [start-timedelta(microseconds=1),start,end-timedelta(microseconds=1),end,end+timedelta(microseconds=1)]:
        m=Message(conversation_id=cid,role='user',content='边界测试',status='success',created_at=moment)
        db.add(m);db.flush();ids.append(m.id)
        db.add(MessageKnowledgePoint(message_id=m.id,knowledge_point_id=6 if len(ids)%2 else 17,source='manual'))
    db.commit()
    r=client.get(A+'/history',params=[('start_time',start.isoformat()),('end_time',end.isoformat()),('keyword','边界测试'),('knowledge_point_ids',6),('knowledge_point_ids',17)]).json()
    assert [m['id'] for m in r['items']]==[ids[3],ids[2],ids[1]]
    exact=client.get(A+'/history',params={'start_time':end.isoformat(),'end_time':end.isoformat(),'keyword':'边界测试'})
    assert exact.status_code==200
    assert [m['id'] for m in exact.json()['items']]==[ids[3]]
    assert client.get(A+'/history',params={'start_time':'2026-11-02T00:00:00'}).status_code==422
    assert client.get(A+'/history',params={'start_time':end.isoformat(),'end_time':start.isoformat()}).status_code==422

def test_tool_references_scope_and_delete_cleanup(client,db):
    cid=new_chat(client)
    r=send(client,cid,'查上周关于第三范式的问题').json()
    refs=r['answer']['reference_ids']
    assert refs and r['question']['id'] not in refs
    trace=r['answer']['tool_trace'];assert len(trace)==1
    assert set(refs).issubset(set(trace[0]['result_ids']))
    assert client.get(f'{A}/messages/{refs[0]}').status_code==200
    source=db.get(Message,refs[0]);source_cid=source.conversation_id
    assert client.delete(f'{A}/conversations/{source_cid}').status_code==200
    remaining=client.get(f"{A}/messages/{r['answer']['id']}").json()['reference_ids']
    assert refs[0] not in remaining

def test_empty_and_ambiguous_mock_search(client,db):
    cid=new_chat(client)
    r=send(client,cid,'查上周关于死锁的问题').json()
    assert '未找到记录' in r['answer']['content'] and not r['answer']['reference_ids']
    r=send(client,cid,'查最近关于第三范式的问题').json()
    assert '哪段时间' in r['answer']['content']

def test_valid_import_repeat_confirm_and_practice(client,db):
    p=preview(client).json();assert p['valid_count']==1 and not p['errors']
    b=confirm(client,p['preview_id']).json()
    (imports.PREVIEWS / (p['preview_id'] + '.json')).unlink()
    assert confirm(client,p['preview_id']).json()['id']==b['id']
    q=client.get(A+'/questions',params={'bank_id':b['id']}).json()['items'][0]
    assert 'answer' not in q and 'explanation' not in q
    assert q['knowledge_points'][0]['name']=='3NF 定义以及潜在异常'
    rid=key();payload={'submitted_answer':'我的答案','request_id':rid}
    a=client.post(f"{A}/questions/{q['id']}/attempts",json=payload).json()
    assert a['is_correct'] is None
    assert client.post(f"{A}/questions/{q['id']}/attempts",json=payload).json()['id']==a['id']
    payload['request_id']=key()
    assert client.post(f"{A}/questions/{q['id']}/attempts",json=payload).json()['id']!=a['id']
    assert client.get(f"{A}/questions/{q['id']}/reference").json()['answer']=='原始参考答案'
    assert client.get(f"{A}/questions/{q['id']}/attempts").json()['total']==2
    assert client.delete(f"{A}/question-banks/{b['id']}").status_code==409

@pytest.mark.parametrize('data,expected', [
    ([{'question_type':'single_choice','stem':'缺少选项'}],1),
    ([{'question_type':'short_answer','stem':'未知知识点','knowledge_points':['UNKNOWN']}],1),
    ([{'question_type':'essay','stem':'题型错误'}],1),
    ([{'question_type':'short_answer','stem':''}],1),
    ([{'question_type':'short_answer','stem':'合法'},{'stem':'缺少题型'}],1),
])
def test_invalid_rows_no_bank(client,db,data,expected):
    before=db.scalar(select(func.count()).select_from(QuestionBank))
    r=preview(client,data).json()
    assert r['preview_id'] is None and len(r['errors'])==expected
    assert db.scalar(select(func.count()).select_from(QuestionBank))==before

def test_invalid_files_and_limits(client):
    for filename,body in [('a.json',b'{broken'),('a.csv',b'wrong,columns\na,b'),('a.csv',b'\xff\xff'),('a.docx',b'anything')]:
        assert client.post(A+'/question-banks/preview',files={'file':(filename,body)}).status_code==422
    assert preview(client,sample()*501).status_code==422
    assert client.post(A+'/question-banks/preview',files={'file':('a.json',b'x'*(5*1024*1024+1))}).status_code==413

def test_csv_import_and_missing_reference(client):
    body='question_type,stem,knowledge_points\nshort_answer,解释第三范式,3NF\n'.encode('utf-8-sig')
    p=client.post(A+'/question-banks/preview',files={'file':('a.csv',body)}).json()
    bid=confirm(client,p['preview_id']).json()['id']
    q=client.get(A+'/questions',params={'bank_id':bid}).json()['items'][0]
    assert client.get(f"{A}/questions/{q['id']}/reference").json()['answer'] is None
    assert client.delete(f'{A}/question-banks/{bid}').status_code==200

def test_preview_owner_expiry_and_revalidation(client,db):
    p=preview(client).json();token=p['preview_id']
    path=imports.PREVIEWS/(token+'.json');raw=json.loads(path.read_text(encoding='utf-8'))
    client.post(A+'/auth/login',json={'login_name':'demo_b','password':'StudyDemo123!'})
    assert confirm(client,token).status_code==404
    client.post(A+'/auth/login',json={'login_name':'demo_a','password':'StudyDemo123!'})
    raw['expires']=0;path.write_text(json.dumps(raw),encoding='utf-8')
    assert confirm(client,token).status_code==410
    raw['expires']=9999999999;raw['items'][0]['knowledge_point_ids']=[99999];path.write_text(json.dumps(raw),encoding='utf-8')
    assert confirm(client,token).status_code==422

def test_import_transaction_rolls_back(client,db,monkeypatch):
    p=preview(client,sample()*3).json()
    before=db.scalar(select(func.count()).select_from(QuestionBank));original=db.add
    count=[0]
    def fail(obj,*args,**kwargs):
        if isinstance(obj,Question):
            count[0]+=1
            if count[0]==2: raise RuntimeError('injected database failure')
        return original(obj,*args,**kwargs)
    monkeypatch.setattr(db,'add',fail)
    with TestClient(app,headers={'X-Requested-With':'StudyAssistant'},raise_server_exceptions=False) as c:
        c.cookies.update(client.cookies)
        assert confirm(c,p['preview_id']).status_code==500
    assert db.scalar(select(func.count()).select_from(QuestionBank))==before
    assert db.scalar(select(func.count()).select_from(Question).join(QuestionBank).join(QuestionBankImport)
                     .where(QuestionBankImport.request_id==p['preview_id']))==0

def test_database_constraints(client,db):
    cid=new_chat(client)
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(Message(conversation_id=cid,role='invalid',content='x',status='success'));db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(Message(conversation_id=999999,role='user',content='x',status='success'));db.flush()
    m=db.scalar(select(Message).where(Message.role=='user'))
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(MessageKnowledgePoint(message_id=m.id,knowledge_point_id=6,source='bad'));db.flush()

def test_question_filters_pagination_and_stable_order(client):
    all_rows=client.get(A+'/questions',params={'page_size':100}).json()
    assert all_rows['total']==12
    third_nf=next(p['id'] for p in client.get(A+'/knowledge-points').json() if p['catalog_number']==110)
    r=client.get(A+'/questions',params=[('question_type','short_answer'),('knowledge_point_ids',third_nf),('keyword','第三范式')]).json()
    assert r['total']==1
    p1=client.get(A+'/history',params={'page_size':3,'page':1}).json()
    p2=client.get(A+'/history',params={'page_size':3,'page':2}).json()
    assert not set(m['id'] for m in p1['items']) & set(m['id'] for m in p2['items'])
    assert client.get(A+'/history',params={'page_size':0}).status_code==422

def test_real_adapter_tool_contract_and_forged_citation(client,db,monkeypatch):
    monkeypatch.setattr(config,'MODE','openai')
    third_nf=next(p['id'] for p in client.get(A+'/knowledge-points').json() if p['catalog_number']==110)
    calls=[]
    def fake(messages,tools):
        calls.append(messages)
        if len(calls)==1:
            call = {'type': 'function_call', 'call_id': 'call1', 'name': 'search_history',
                    'arguments': json.dumps({'knowledge_point_ids': [third_nf], 'limit': 2})}
            return {'tool_calls': [call], 'output': [call]}
        tool=json.loads(messages[-1]['output'])
        mid=tool['records'][0]['id']
        return {'content':json.dumps({'content':'找到了历史记录','knowledge_point_ids':[third_nf,99999],'reference_ids':[mid]})}
    monkeypatch.setattr(ai,'completion',fake)
    r=send(client,new_chat(client),'查第三范式历史').json()
    assert r['answer']['reference_ids'] and len(r['answer']['knowledge_points'])==1
    monkeypatch.setattr(ai,'completion',lambda *x:{'content':json.dumps({'content':'伪造引用','reference_ids':[99999]})})
    r=send(client,new_chat(client),'查历史').json()
    assert r['answer'] is None and r['question']['status']=='failed'

def test_invalid_tool_args_never_query_and_call_limit(client,monkeypatch):
    monkeypatch.setattr(config,'MODE','openai')
    calls=[0]
    def invalid(messages,tools):
        calls[0]+=1
        if calls[0]==1:
            call = {'type': 'function_call', 'call_id': 'x', 'name': 'search_history',
                    'arguments': json.dumps({'user_id': 2, 'limit': 1000})}
            return {'tool_calls': [call], 'output': [call]}
        assert 'error' in json.loads(messages[-1]['output'])
        return {'content':json.dumps({'content':'请修正条件','reference_ids':[]})}
    monkeypatch.setattr(ai,'completion',invalid)
    r=send(client,new_chat(client),'查历史').json()
    assert r['answer'] and 'error' in r['answer']['tool_trace'][0]
    monkeypatch.setattr(ai,'completion',lambda *x:{'tool_calls':[{'id':str(i),'type':'function','function':{'name':'search_history','arguments':'{}'}} for i in range(3)]})
    r=send(client,new_chat(client),'查历史').json()
    assert r['question']['status']=='failed' and r['answer'] is None

def test_http_adapter_model_auth_timeout_and_no_silent_fallback(monkeypatch):
    import httpx
    monkeypatch.setattr(config,'API_KEY','test-placeholder')
    RealClient=httpx.Client
    captured=[]
    def handle(request):
        body=json.loads(request.content);captured.append(body)
        assert body['model']=='gpt-6.2-astra' and body['store'] is False
        assert request.url.path == '/v1/responses' and 'thinking' not in body
        assert request.headers['authorization']=='Bearer test-placeholder'
        return httpx.Response(200,json={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{}'}]}]})
    monkeypatch.setattr(ai.httpx,'Client',lambda **kw:RealClient(transport=httpx.MockTransport(handle),**kw))
    assert ai.completion([{'role':'user','content':'x'}],True)=={'content':'{}'}
    assert captured[0]['tools'][0]['name']=='search_history'
    attempts=[0]
    def timeout(request):
        attempts[0]+=1;raise httpx.ReadTimeout('timeout')
    monkeypatch.setattr(ai.httpx,'Client',lambda **kw:RealClient(transport=httpx.MockTransport(timeout),**kw))
    with pytest.raises(ai.AIError):ai.completion([],False)
    assert attempts[0]==2

def test_private_seed_files_not_downloadable(client):
    assert client.get('/samples/history_seed.json').status_code==404
    assert client.get('/samples/practice_seed.json').status_code==404
    assert client.get('/samples/question_bank_sample.json').status_code==200

def test_cross_course_tags_and_cross_user_database_guards(client,db):
    course=Course(user_id=db.scalar(select(User.id).where(User.login_name=='demo_a')),name='另一门课',description='测试');db.add(course);db.flush()
    point=KnowledgePoint(course_id=course.id,name='跨课程标签',chapter='测试',aliases=[]);db.add(point);db.flush()
    m=db.scalar(select(Message).join(Conversation).join(Course).join(User).where(User.login_name=='demo_a',Message.role=='user'))
    assert client.put(f'{A}/messages/{m.id}/knowledge-points',json={'knowledge_point_ids':[point.id]}).status_code==422
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(MessageKnowledgePoint(message_id=m.id,knowledge_point_id=point.id,source='manual'));db.flush()
    other=db.scalar(select(User).where(User.login_name=='demo_b'))
    ownq=db.scalar(select(Question).join(QuestionBank).join(Course).join(User).where(User.login_name=='demo_a'))
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(AnswerAttempt(user_id=other.id,question_id=ownq.id,submitted_answer='x',request_id=key()));db.flush()
