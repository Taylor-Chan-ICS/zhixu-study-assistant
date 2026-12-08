"""Default database-course onboarding without fabricated learning records."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import uuid

from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.course_defaults import DEFAULT_COURSE_NAME
from app.courses import ensure_default_course
from app.db import engine
from app.models import Conversation, Course, KnowledgePoint, QuestionBank, User
from app.security import hash_password, signer


A = '/api/v1'
PASSWORD = 'StudyNew123!'


def new_empty_user(db, name):
    user = User(login_name=name, password_hash=hash_password(PASSWORD))
    db.add(user)
    db.commit()
    return user


def login(client, name):
    response = client.post(A + '/auth/login', json={'login_name': name, 'password': PASSWORD})
    assert response.status_code == 200, response.text


def test_empty_existing_account_gets_one_course_across_logins(client, db):
    user = new_empty_user(db, 'empty_existing')
    login(client, user.login_name)
    courses = client.get(A + '/courses').json()
    assert len(courses) == 1 and courses[0]['name'] == DEFAULT_COURSE_NAME
    cid = courses[0]['id']
    assert client.get(A + '/conversations', params={'course_id': cid}).json()['total'] == 0
    assert client.get(A + '/history', params={'course_id': cid}).json()['total'] == 0
    assert client.get(A + '/question-banks', params={'course_id': cid}).json()['total'] == 0
    for _ in range(2):
        login(client, user.login_name)
        assert client.get(A + '/me').status_code == 200
    assert [c['id'] for c in client.get(A + '/courses').json()] == [cid]
    assert db.scalar(select(func.count()).select_from(KnowledgePoint).where(KnowledgePoint.course_id == cid)) == 254


def test_restoring_an_old_empty_account_session_initializes_the_default(client, db):
    user = new_empty_user(db, 'empty_old_session')
    client.cookies.clear()
    client.cookies.set('study_session', signer.dumps({'user_id': user.id}))
    assert client.get(A + '/me').json()['id'] == user.id
    courses = client.get(A + '/courses').json()
    assert len(courses) == 1 and courses[0]['name'] == DEFAULT_COURSE_NAME
    assert client.get(A + '/me').status_code == 200
    assert client.get(A + '/courses').json() == courses
    assert db.scalar(select(func.count()).select_from(Conversation).join(Course).where(Course.user_id == user.id)) == 0
    assert db.scalar(select(func.count()).select_from(QuestionBank).join(Course).where(Course.user_id == user.id)) == 0


def test_existing_custom_course_and_knowledge_are_not_replaced(client, db):
    user = new_empty_user(db, 'custom_course_owner')
    course = Course(user_id=user.id, name='数据结构（我的课程）', description='保留的个人课程说明')
    db.add(course)
    db.flush()
    point = KnowledgePoint(course_id=course.id, name='二叉树', chapter='树',
                           aliases=['binary tree'], description='个人笔记', manually_edited=True)
    db.add(point)
    db.commit()
    login(client, user.login_name)
    assert client.get(A + '/me').status_code == 200
    assert client.get(A + '/courses').json() == [
        {'id': course.id, 'name': '数据结构（我的课程）', 'description': '保留的个人课程说明'}
    ]
    points = client.get(A + '/knowledge-points', params={'course_id': course.id}).json()
    assert len(points) == 1 and points[0]['id'] == point.id
    assert points[0]['description'] == '个人笔记'


def test_simultaneous_empty_account_initialization_creates_one_private_course():
    """Use independent committed transactions to exercise the PostgreSQL row lock."""
    account_name = 'default_parallel_' + uuid.uuid4().hex
    with Session(engine) as session:
        user = User(login_name=account_name, password_hash=hash_password(PASSWORD))
        session.add(user)
        session.commit()
        uid = user.id
    barrier = Barrier(2)

    def initialize():
        with Session(engine) as session:
            session.execute(text("SET LOCAL statement_timeout = '10s'"))
            account = session.get(User, uid)
            barrier.wait(timeout=10)
            course_id = ensure_default_course(session, account).id
            session.commit()
            return course_id

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: initialize(), range(2)))
        assert len(set(results)) == 1
        with Session(engine) as session:
            courses = session.scalars(select(Course).where(Course.user_id == uid)).all()
            assert len(courses) == 1
            assert session.scalar(select(func.count()).select_from(KnowledgePoint).where(
                KnowledgePoint.course_id == courses[0].id)) == 254
    finally:
        with Session(engine) as session:
            course_ids = select(Course.id).where(Course.user_id == uid)
            session.execute(delete(KnowledgePoint).where(KnowledgePoint.course_id.in_(course_ids)))
            session.execute(delete(Course).where(Course.user_id == uid))
            session.execute(delete(User).where(User.id == uid))
            session.commit()


def test_registration_default_course_is_atomic_with_the_new_account(client, db, monkeypatch):
    from app import main

    assert client.post(A + '/auth/logout').status_code == 200
    users_before = db.scalar(select(func.count()).select_from(User))
    courses_before = db.scalar(select(func.count()).select_from(Course))
    points_before = db.scalar(select(func.count()).select_from(KnowledgePoint))

    def fail_after_initialization(session, user):
        ensure_default_course(session, user)
        raise IntegrityError('forced initialization failure', {}, RuntimeError('rollback check'))

    monkeypatch.setattr(main, 'ensure_default_course', fail_after_initialization)
    response = client.post(A + '/auth/register', json={'login_name': 'atomic_new_user', 'password': PASSWORD})
    assert response.status_code == 409
    assert 'study_session' not in response.headers.get('set-cookie', '')
    assert db.scalar(select(func.count()).select_from(User)) == users_before
    assert db.scalar(select(func.count()).select_from(Course)) == courses_before
    assert db.scalar(select(func.count()).select_from(KnowledgePoint)) == points_before
