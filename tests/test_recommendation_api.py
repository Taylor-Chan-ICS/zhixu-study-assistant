"""Recommendation endpoints use real saved scores and preserve private snapshots."""
import json
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app import ai
from app.models import (AssessmentAttempt, AssessmentQuestion, Course, KnowledgePoint,
                        Material, MaterialChunk, StudyTask, User, now)
from app.recommendation_service import is_recommendation_request, revalidate_recommendation_sources
from app.schemas import AIAnswer


A = '/api/v1'


@pytest.mark.parametrize('text', ['你推荐的题目答案为什么是A？','你推荐的练习太难了，解释一下第二题','推荐做题功能有什么用？','我不需要推荐做题'])
def test_explaining_old_recommendations_does_not_queue_new_practice(text):
    assert is_recommendation_request(text) is False


def seeded_course(db, *, user_name='demo_a', with_source=True):
    user = db.scalar(select(User).where(User.login_name == user_name))
    course = Course(user_id=user.id, name='推荐接口验收课程')
    db.add(course); db.flush()
    point = KnowledgePoint(course_id=course.id, name='陈氏 ER 图', chapter='数据库设计', aliases=['ER图'], description='实体、联系、属性与基数')
    db.add(point); db.flush()
    chunk = None
    if with_source:
        material = Material(course_id=course.id, filename='ER图知识.md', storage_key=uuid.uuid4().hex, checksum=uuid.uuid4().hex*2, size=80)
        db.add(material); db.flush()
        chunk = MaterialChunk(material_id=material.id, position=1, location='第1段', content='陈氏 ER 图以矩形表示实体、菱形表示联系、椭圆表示属性。联系可有基数和属性。')
        db.add(chunk); db.flush()
    task = StudyTask(course_id=course.id, kind='quiz', mode='deepseek', status='success', progress=100,
                     request_id=uuid.uuid4().hex, parameters={'basis':'materials'}, result={})
    db.add(task); db.flush()
    questions = []
    for i, correct in enumerate((False, False, True), 1):
        q = AssessmentQuestion(task_id=task.id, position=i, question_type='true_false',
            stem=f'ER图第{i}题：联系是否有属性？', options=None, answer='正确', explanation='联系可以有属性。',
            knowledge_points=['ER图'], sources=[{'id':f'c{chunk.id}', 'chunk_id':chunk.id, 'content':'stale embedded content'}] if chunk else [])
        db.add(q); db.flush()
        db.add(AssessmentAttempt(question_id=q.id, submitted_answer='正确' if correct else '错误', is_correct=correct,
                                 request_id=uuid.uuid4().hex, answered_at=now()-timedelta(days=1)))
        questions.append(q)
    db.flush()
    return course, task, questions, chunk


def post_recommended(client, cid, request_id=None, **kwargs):
    return client.post(A+f'/courses/{cid}/recommended-assessments',json={'request_id':request_id or uuid.uuid4().hex,**kwargs})


def test_summary_is_factual_and_get_does_not_queue_work(client, db):
    course, _, _, _ = seeded_course(db)
    before=db.scalar(select(func.count()).select_from(StudyTask))
    summary=client.get(A+f'/courses/{course.id}/recommendations').json()
    assert summary['status']=='ready' and summary['scored_question_count']==3
    recommendation=summary['recommendations'][0]
    assert recommendation['topic']=='陈氏 ER 图' and recommendation['incorrect_count']==2
    assert recommendation['accuracy']==pytest.approx(1/3)
    assert all('answer' not in e and 'sources' not in e for e in recommendation['evidence'])
    assert db.scalar(select(func.count()).select_from(StudyTask))==before


def test_er_recommendations_do_not_use_sql_where_substring_as_an_er_source(client,db):
    course,_,_,er=seeded_course(db)
    sql=MaterialChunk(material_id=er.material_id,position=2,location='SQL查询段',content='SQL的WHERE筛选行，ORDER BY排序。')
    db.add(sql);db.flush()
    response=post_recommended(client,course.id)
    assert response.status_code==202
    task=db.get(StudyTask,response.json()['id'])
    assert {source['chunk_id'] for source in task.parameters['recommendation_sources']}=={er.id}


def test_recommended_job_has_frozen_owned_sources_and_hides_internal_payload(client, db):
    course, _, _, chunk=seeded_course(db)
    response=post_recommended(client,course.id)
    assert response.status_code==202,response.text
    result=response.json(); task=db.get(StudyTask,result['id'])
    assert task.parameters['basis']=='recommendation'
    assert task.parameters['recommendation']['incorrect_count']==2
    assert task.parameters['recommendation_sources'][0]['content']==chunk.content
    assert 'stale embedded content' not in json.dumps(task.parameters)
    assert 'recommendation_sources' not in result['parameters']
    assert 'recommendation_prior_stems' not in result['parameters']
    assert result['recommendation']==result['parameters']['recommendation']
    public=client.get(A+f'/study-tasks/{task.id}').json()
    assert 'recommendation_sources' not in public['parameters']
    original=task.parameters['recommendation_sources'][0]['content']
    chunk.content='更改后的文字';db.flush()
    assert revalidate_recommendation_sources(db,task)[0]['content']==original


def test_replay_keeps_original_stats_but_different_request_inputs_conflict(client, db):
    course, _, questions, _=seeded_course(db)
    request_id=uuid.uuid4().hex
    first=post_recommended(client,course.id,request_id,count=3).json()
    for q in questions:
        db.add(AssessmentAttempt(question_id=q.id,submitted_answer='正确',is_correct=True,request_id=uuid.uuid4().hex,answered_at=now()))
    db.flush()
    assert client.get(A+f'/courses/{course.id}/recommendations').json()['status']=='no_weakness'
    replay=post_recommended(client,course.id,request_id,count=3)
    assert replay.status_code==202 and replay.json()['id']==first['id']
    assert replay.json()['recommendation']['incorrect_count']==2
    assert post_recommended(client,course.id,request_id,count=4).status_code==409
    assert post_recommended(client,course.id).status_code==409


def test_recommendations_and_creation_require_course_ownership(client, db):
    foreign, _, _, _=seeded_course(db,user_name='demo_b')
    assert client.get(A+f'/courses/{foreign.id}/recommendations').status_code==404
    assert post_recommended(client,foreign.id).status_code==404
    client.post(A+'/auth/logout')
    assert client.get(A+f'/courses/{foreign.id}/recommendations').status_code==401
    assert post_recommended(client,foreign.id).status_code==401


def test_foreign_or_missing_source_does_not_become_usable_snapshot(client, db):
    course, _, questions, _=seeded_course(db,with_source=False)
    _, _, _, foreign_chunk=seeded_course(db,user_name='demo_b')
    for q in questions:
        q.sources=[{'id':f'c{foreign_chunk.id}','chunk_id':foreign_chunk.id,'content':'foreign secret content'}]
    db.flush()
    result=post_recommended(client,course.id)
    assert result.status_code==409 and '暂缺' in result.json()['error']['message']
    assert 'foreign secret content' not in result.text


def test_removed_source_revalidation_fails_closed(client, db):
    course, _, _, _=seeded_course(db)
    task=db.get(StudyTask,post_recommended(client,course.id).json()['id'])
    task.parameters={**task.parameters,'recommendation_sources':[{'id':'c99999999','chunk_id':99999999,'content':'unowned snapshot'}]}
    with pytest.raises(ai.AIError,match='来源'):
        revalidate_recommendation_sources(db,task)


def test_new_course_has_no_fake_scores_or_automatic_practice(client, db):
    user=db.scalar(select(User).where(User.login_name=='demo_a'))
    course=Course(user_id=user.id,name='无作答课程');db.add(course);db.flush()
    summary=client.get(A+f'/courses/{course.id}/recommendations').json()
    assert summary['status']=='no_scored' and summary['recommendations']==[]
    assert post_recommended(client,course.id).status_code==409


def test_chat_recommendation_uses_same_service_without_model_chat_or_duplicate_jobs(client, db, monkeypatch):
    course, _, _, _=seeded_course(db)
    cid=client.post(A+'/conversations',json={'title':'推荐练习测试','course_id':course.id}).json()['id']
    def forbidden(*args):raise AssertionError('recommendation routing must use persisted stats')
    monkeypatch.setattr(ai,'generate',forbidden)
    request={'content':'今天推荐做题','request_id':uuid.uuid4().hex}
    first=client.post(A+f'/conversations/{cid}/messages',json=request).json()
    assert first['question']['status']=='success',first
    assert first['answer']['recommendation']['topic']=='陈氏 ER 图'
    assert first['answer']['assessment_task_id']
    assert '2' in first['answer']['content']
    again=client.post(A+f'/conversations/{cid}/messages',json=request).json()
    assert again['answer']['id']==first['answer']['id']
    tasks=list(db.scalars(select(StudyTask).where(StudyTask.course_id==course.id)))
    assert len(tasks)==2 and all(t.kind=='quiz' for t in tasks)


def test_chat_no_records_is_honest_success_not_failed_or_fake_task(client, db, monkeypatch):
    user=db.scalar(select(User).where(User.login_name=='demo_a'))
    course=Course(user_id=user.id,name='无记录聊天推荐');db.add(course);db.flush()
    cid=client.post(A+'/conversations',json={'course_id':course.id}).json()['id']
    monkeypatch.setattr(ai,'generate',lambda *args: pytest.fail('must not ask model to guess scores'))
    result=client.post(A+f'/conversations/{cid}/messages',json={'content':'推荐做题','request_id':uuid.uuid4().hex}).json()
    assert result['question']['status']=='success'
    assert result['answer']['assessment_task_id'] is None
    assert result['answer']['recommendation'] is None
    assert '未评分' in result['answer']['content']
    assert not list(db.scalars(select(StudyTask).where(StudyTask.course_id==course.id)))


@pytest.mark.parametrize('text,expected',[
    ('推荐做题',True),('今天练什么',True),('根据昨天的错题出题',True),
    ('针对薄弱点练习',True),('不要推荐做题',False),('推荐做题是什么意思',False),
    ('这个推荐功能如何实现',False),('请解释ER图',False),
])
def test_recommendation_chat_intent_is_explicit(text,expected):
    assert is_recommendation_request(text) is expected
