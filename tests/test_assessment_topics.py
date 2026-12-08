"""Exam labels retain their spelling while the question library follows catalogue IDs."""
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app import config, question_topics
from app.models import AssessmentQuestion, AssessmentQuestionTopic, Course, KnowledgePoint, StudyTask, User

API = '/api/v1'


def test_assessment_links_and_snapshots_follow_different_lifetimes(client, db, monkeypatch):
    def add(model):
        db.add(model)
        db.flush()
        return model

    uid = db.scalar(select(User.id).where(User.login_name == 'demo_a'))
    course = add(Course(user_id=uid, name='测试课程'))
    foreign = db.scalar(select(KnowledgePoint).where(KnowledgePoint.course_id != course.id))
    alpha = add(KnowledgePoint(course_id=course.id, name='甲', chapter='一', aliases=['A', '共用']))
    beta = add(KnowledgePoint(course_id=course.id, name='乙', chapter='一', aliases=['共用', '甲']))
    task = add(StudyTask(course_id=course.id, kind='quiz', status='success', mode='openai',
                         request_id=uuid4().hex))
    labels = ['A', '共用', '甲', '缺录', '乙']
    question = add(AssessmentQuestion(task_id=task.id, position=1, question_type='short_answer',
                                      stem='举例', answer='答案', explanation='解析', sources=[{'id':'s1'}],
                                      knowledge_points=labels))
    db.commit()
    cid, qid, tid = course.id, question.id, task.id
    def links():
        return db.execute(select(AssessmentQuestionTopic.knowledge_point_id, AssessmentQuestionTopic.label_snapshot)
                          .where(AssessmentQuestionTopic.question_id == qid).order_by(AssessmentQuestionTopic.position)).all()

    def library(pid):
        r = client.get(API + '/my-questions', params={'course_id':cid, 'knowledge_point_id':pid, 'source':'system'})
        assert r.status_code == 200
        return r.json()['items']

    def exam():
        r = client.get(f'{API}/assessments/{tid}/questions')
        assert r.status_code == 200
        return r.json()['items'][0]

    assert links() == list(zip([alpha.id, None, alpha.id, None, beta.id], labels))
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text('UPDATE assessment_question_topics SET knowledge_point_id=:pid WHERE question_id=:qid AND position=1'),
                   {'pid':foreign.id, 'qid':qid})
    assert exam()['knowledge_points'] == labels
    assert 'answer' not in exam() and exam()['source_count'] == 1

    payload = dict(name='甲新', chapter='一', description='改名')
    assert client.patch(f'{API}/knowledge-points/{alpha.id}', json=payload).status_code == 200
    assert library(alpha.id)[0]['knowledge_points'] == ['甲新', '乙']
    assert exam()['knowledge_points'] == labels

    assert client.patch(f'{API}/knowledge-points/{alpha.id}', json={**payload,'merge_into':beta.id}).status_code == 200
    assert links()[0] == (beta.id, 'A')
    assert library(beta.id)[0]['knowledge_points'] == ['乙']
    assert exam()['knowledge_points'] == labels

    # A later explicit annotation replaces the labels, including their order.
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(question_topics, 'classify', lambda *args: [beta.id])
    assert client.post(f'{API}/my-questions/system/{qid}/knowledge-points').status_code == 200
    assert links() == [(beta.id, '乙')]
    assert exam()['knowledge_points'] == ['乙']
    assert client.delete(f'{API}/my-questions/system/{qid}').status_code == 200
    assert not links()
