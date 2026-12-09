"""Exam labels retain their spelling while the question library follows catalogue IDs."""
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import config, question_topics
from app.db import engine
from app.main import classify_question_topics, delete_library_question
from app.models import AssessmentQuestion, AssessmentQuestionTopic, Course, KnowledgePoint, StudyTask, User
from app.study_api import PointEdit, edit_point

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


@pytest.mark.parametrize('operation', ['relabel', 'delete'])
def test_assessment_topic_writes_serialize_with_knowledge_point_merge(monkeypatch, operation):
    with Session(engine, expire_on_commit=False) as setup:
        user_id = setup.scalar(select(User.id).where(User.login_name == 'demo_a'))
        course = Course(user_id=user_id, name=f'topic-lock-{uuid4().hex}')
        setup.add(course)
        setup.flush()
        cid = course.id
        original = KnowledgePoint(course_id=cid, name='原考点', chapter='一')
        target = KnowledgePoint(course_id=cid, name='保留考点', chapter='一')
        task = StudyTask(course_id=cid, kind='quiz', request_id=uuid4().hex, mode='openai',
                         status='success', result={'question_count': 1})
        setup.add_all([original, target, task])
        setup.flush()
        question = AssessmentQuestion(task_id=task.id, position=1, question_type='short_answer',
                                      stem='题目', answer='答案', explanation='解析', knowledge_points=[original.name])
        setup.add(question)
        setup.commit()
        old_id, target_id, tid, qid = original.id, target.id, task.id, question.id

    model_called = Event()
    writer_pid = Queue()

    def classify(*args):
        model_called.set()
        return [target_id]

    def write_question():
        with Session(engine) as db:
            db.execute(text("SET LOCAL statement_timeout = '10s'"))
            writer_pid.put(db.scalar(text('SELECT pg_backend_pid()')))
            user = db.get(User, user_id)
            if operation == 'relabel':
                return classify_question_topics('system', qid, user, db)
            return delete_library_question('system', qid, user, db)

    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(question_topics, 'classify', classify)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            with Session(engine) as merging:
                user = merging.get(User, user_id)
                merging.get(Course, cid, with_for_update=True)
                merging.get(AssessmentQuestionTopic, (qid, 1), with_for_update=True)
                future = pool.submit(write_question)
                pid = writer_pid.get(timeout=6)
                if operation == 'relabel':
                    assert model_called.wait(6), 'AI classification waited for a write lock'
                with engine.connect() as monitor:
                    deadline = monotonic() + 6
                    while not monitor.scalar(text('SELECT cardinality(pg_blocking_pids(:pid))'), {'pid': pid}):
                        assert not future.done() and monotonic() < deadline, 'The competing write did not wait'
                        sleep(0.025)
                # The other transaction should be waiting at the course, before locking either parent.
                assert merging.get(StudyTask, tid, with_for_update={'nowait': True})
                assert merging.get(AssessmentQuestion, qid, with_for_update={'nowait': True})
                edit_point(old_id, PointEdit(name='原考点', chapter='一', description='知识点',
                                             merge_into=target_id), user, merging)
            response = future.result(timeout=10)

        with Session(engine) as check:
            assert check.get(KnowledgePoint, old_id) is None
            if operation == 'relabel':
                assert response == {'knowledge_points': ['保留考点']}
                topic = check.get(AssessmentQuestionTopic, (qid, 1))
                assert (topic.knowledge_point_id, topic.label_snapshot) == (target_id, '保留考点')
            else:
                assert response == {'ok': True}
                assert check.get(AssessmentQuestionTopic, (qid, 1)) is None
                assert check.get(StudyTask, tid).result['question_count'] == 0
    finally:
        with Session(engine) as cleanup:
            cleanup.execute(delete(AssessmentQuestion).where(AssessmentQuestion.id == qid))
            cleanup.execute(delete(StudyTask).where(StudyTask.id == tid))
            cleanup.execute(delete(KnowledgePoint).where(KnowledgePoint.course_id == cid))
            cleanup.execute(delete(Course).where(Course.id == cid))
            cleanup.commit()
