"""Saved answers become factual, private and time-bounded practice memory."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models import AssessmentAttempt, AssessmentQuestion, Course, KnowledgePoint, StudyTask, User
from app.recommendations import performance_summary, topic_resolver, is_er_topic


CLOCK = datetime(2026, 11, 19, 0, 30, tzinfo=timezone.utc)  # Shanghai08:30


@pytest.fixture
def practice(db):
    user = db.scalar(select(User).where(User.login_name == 'demo_a'))
    course = Course(user_id=user.id, name='跨日推荐测试', description='独立事务测试')
    db.add(course); db.flush()
    task = StudyTask(course_id=course.id, kind='quiz', status='success', progress=100,
                     mode='deepseek', request_id=uuid.uuid4().hex, parameters={}, result={})
    db.add(task); db.flush()
    return user, course, task


def question(db, task, labels, *, kind='single_choice', stem='请判断实体与联系的语义。'):
    position = len(db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.task_id == task.id)).all())+1
    row = AssessmentQuestion(task_id=task.id, position=position, question_type=kind, stem=stem,
                             options={'A':'甲','B':'乙'} if kind=='single_choice' else None,
                             answer='A' if kind=='single_choice' else '正确', explanation='测试参考说明',
                             knowledge_points=labels, sources=[])
    db.add(row); db.flush(); return row


def attempt(db, q, correct, when=None):
    row = AssessmentAttempt(question_id=q.id, submitted_answer='A', is_correct=correct,
                            request_id=uuid.uuid4().hex, answered_at=when or CLOCK-timedelta(days=1))
    db.add(row); db.flush(); return row


def add_topic(db, cid, name, aliases=()):
    row = KnowledgePoint(course_id=cid, name=name, aliases=list(aliases), chapter='测试', description='')
    db.add(row); db.flush(); return row


def test_yesterday_low_er_accuracy_is_persisted_memory_with_factual_counts(db, practice):
    user, course, task = practice
    kp = add_topic(db, course.id, '陈氏 ER 图', ['ER图', 'Chen图'])
    for label, correct in [('ER图',False), ('Chen 图',False), ('陈氏ER图',True), ('E-R图',False), ('实体联系图',True)]:
        attempt(db, question(db, task, [label]), correct)
    result = performance_summary(db, user, course.id, CLOCK)
    assert result['status']=='ready' and result['scored_question_count']==5
    entry = result['recommendations'][0]
    assert entry['topic_key']=='family:chen_er' and entry['topic']=='陈氏 ER 图'
    assert entry['knowledge_point_ids']==[kp.id]
    assert entry['question_count']==5 and entry['correct_count']==2 and entry['incorrect_count']==3
    assert entry['accuracy']==pytest.approx(0.4)
    assert entry['category']=='weakness' and entry['confidence']=='sufficient'
    assert entry['yesterday']=={'question_count':5,'correct_count':2,'incorrect_count':3,'accuracy':0.4}
    assert '昨天5道' in entry['reason'] and '答对2道' in entry['reason']
    assert all(e['is_correct'] is False for e in entry['evidence'])
    assert all(not {'answer','options','sources'} & set(e) for e in entry['evidence'])
    db.expire_all()
    assert performance_summary(db, user, course.id, CLOCK)==result


def test_latest_answer_per_question_improves_recommendation_without_inflated_samples(db, practice):
    user, course, task = practice
    q = question(db, task, ['ER图'])
    for n in range(5): attempt(db, q, False, CLOCK-timedelta(days=1, minutes=n))
    one = performance_summary(db, user, course.id, CLOCK)
    assert one['scored_question_count']==1 and one['recommendations'][0]['question_count']==1
    assert one['status']=='limited' and one['recommendations'][0]['category']=='review'
    assert '样本较少' in one['recommendations'][0]['reason']
    attempt(db, q, True, CLOCK-timedelta(minutes=1))
    improved = performance_summary(db, user, course.id, CLOCK)
    assert improved['scored_question_count']==1 and improved['status']=='no_weakness'
    assert improved['recommendations']==[]


def test_exact_timestamp_ties_use_later_record_id(db, practice):
    user, course, task = practice
    q = question(db, task, ['ER图'])
    at = CLOCK-timedelta(hours=1)
    first = attempt(db, q, False, at); second = attempt(db, q, True, at)
    assert second.id > first.id
    assert performance_summary(db, user, course.id, CLOCK)['status']=='no_weakness'


def test_ungraded_mock_short_and_unfinished_jobs_are_not_scored_or_wrong(db, practice):
    user, course, task = practice
    attempt(db, question(db, task, ['ER图'], kind='short_answer'), False)
    attempt(db, question(db, task, ['ER图']), None)
    for mode, status in [('mock','success'), ('local','success'), ('deepseek','failed')]:
        other = StudyTask(course_id=course.id,kind='quiz',status=status,mode=mode,
                          request_id=uuid.uuid4().hex,parameters={},result={})
        db.add(other); db.flush()
        attempt(db, question(db, other, ['ER图']), False)
    result = performance_summary(db,user,course.id,CLOCK)
    assert result['scored_question_count']==0 and result['ungraded_question_count']==4
    assert result['status']=='no_scored' and result['recommendations']==[]


def test_window_and_shanghai_yesterday_boundaries_exclude_future_and_older_answers(db, practice):
    user, course, task = practice
    # YesterdayShanghai startsNov17 16:00UTC, endsNov18 16:00UTC.
    stamps = [CLOCK-timedelta(days=14,seconds=1), CLOCK-timedelta(days=14),
              datetime(2026,11,17,15,59,59,tzinfo=timezone.utc),
              datetime(2026,11,17,16,0,tzinfo=timezone.utc),
              datetime(2026,11,18,15,59,59,tzinfo=timezone.utc),
              datetime(2026,11,18,16,0,tzinfo=timezone.utc), CLOCK+timedelta(seconds=1)]
    for at in stamps: attempt(db, question(db,task,['ER图']),False,at)
    result = performance_summary(db,user,course.id,CLOCK)
    assert result['scored_question_count']==5
    assert result['recommendations'][0]['yesterday']['question_count']==2
    assert result['start_time']==(CLOCK-timedelta(days=14)).isoformat()
    with pytest.raises(ValueError,match='时区'):
        performance_summary(db,user,course.id,CLOCK.replace(tzinfo=None))


def test_exact_aliases_and_multiple_labels_do_not_double_count_same_topic(db, practice):
    user, course, task = practice
    kp = add_topic(db,course.id,'第三范式',['3NF','third normal form'])
    q = question(db,task,['3NF',' 第三 范式 ','Third Normal Form','3NF'])
    attempt(db,q,False)
    result = performance_summary(db,user,course.id,CLOCK)
    entry = result['recommendations'][0]
    assert result['scored_question_count']==1 and entry['question_count']==1
    assert entry['topic_key']==f'kp:{kp.id}' and entry['knowledge_point_ids']==[kp.id]


@pytest.mark.parametrize('label', ['server', 'order', 'serializable', 'helper', 'teacher'])
def test_er_family_never_matches_arbitrary_english_er_substrings(label):
    assert not is_er_topic(label)


def test_unknown_topic_identity_is_stable_and_exact_without_foreign_aliases(db, practice):
    user, course, task = practice
    other_course = Course(user_id=user.id,name='其他课程',description='')
    db.add(other_course); db.flush()
    foreign_kp = add_topic(db,other_course.id,'外课程秘密主题',['Mystery'])
    attempt(db,question(db,task,['Mystery']),False)
    result=performance_summary(db,user,course.id,CLOCK)['recommendations'][0]
    assert result['topic']=='Mystery' and result['knowledge_point_ids']==[]
    assert result['topic_key'].startswith('label:') and str(foreign_kp.id) not in result['knowledge_point_ids']
    resolver=topic_resolver([])
    assert resolver(' Mystery ')[0]==resolver('mys tery')[0]


def test_threshold_priority_and_top_three_are_recomputed_from_latest_evidence(db, practice):
    user, course, task = practice
    for name, values in [('A薄弱',[False,False,True]), ('B错题',[False]),
                          ('C高正确率',[True,True,True,False]), ('D全对',[True,True,True]),
                          ('E全错',[False,False,False])]:
        for ok in values: attempt(db,question(db,task,[name]),ok)
    result=performance_summary(db,user,course.id,CLOCK)
    assert len(result['recommendations'])==3
    assert [r['topic'] for r in result['recommendations']]==['E全错','A薄弱','B错题']
    assert result['recommendations'][0]['category']=='weakness'
    # Correct evidence is included in the denominator even if not in the evidence list.
    assert result['recommendations'][1]['accuracy']==pytest.approx(1/3)


def test_course_and_account_isolation_and_minimal_evidence(db, practice):
    user, course, task=practice
    attempt(db,question(db,task,['ER图']),False)
    foreign = db.scalar(select(User).where(User.login_name=='demo_b'))
    own_other = Course(user_id=user.id,name='本账号其他课程',description='')
    foreign_course = Course(user_id=foreign.id,name='他人课程',description='')
    db.add_all([own_other,foreign_course]);db.flush()
    for c in (own_other,foreign_course):
        t=StudyTask(course_id=c.id,kind='quiz',status='success',mode='deepseek',request_id=uuid.uuid4().hex,parameters={},result={})
        db.add(t);db.flush()
        for _ in range(4):attempt(db,question(db,t,['他人秘密弱点']),False)
    result=performance_summary(db,user,course.id,CLOCK)
    assert result['scored_question_count']==1 and result['recommendations'][0]['topic']=='陈氏 ER 图'
    with pytest.raises(HTTPException) as exc: performance_summary(db,user,foreign_course.id,CLOCK)
    assert exc.value.status_code==404


def test_evidence_is_bounded_and_latest_correctness_ignores_older_score(db, practice):
    user, course, task=practice
    for i in range(8):
        q=question(db,task,['ER图'],stem='实体含义'+str(i))
        attempt(db,q,False,CLOCK-timedelta(hours=9-i))
    result=performance_summary(db,user,course.id,CLOCK)['recommendations'][0]
    assert result['question_count']==8 and len(result['evidence'])==5
    assert result['evidence'][0]['stem']=='实体含义7'
