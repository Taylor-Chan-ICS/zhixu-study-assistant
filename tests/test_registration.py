"""Self-registration contracts against the isolated PostgreSQL test database."""

from sqlalchemy import func, select

from app.models import Conversation, Course, KnowledgePoint, Message, QuestionBank, User
from app.security import hash_password, verify_password


A = '/api/v1'
PASSWORD = 'StudyNew123!'


def register(client, name='new_student', password=PASSWORD, **kwargs):
    return client.post(A + '/auth/register', json={'login_name': name, 'password': password}, **kwargs)


def logout(client):
    assert client.post(A + '/auth/logout').status_code == 200


def test_register_normalizes_account_hashes_exact_password_and_signs_in(client, db):
    logout(client)
    password = '  StudyNew123!  '
    response = register(client, '  New_Student  ', password)
    assert response.status_code == 201, response.text
    user = response.json()
    assert set(user) == {'id', 'login_name', 'answer_style', 'ai_model'}
    assert user['login_name'] == 'new_student'
    assert user['answer_style'] == 'basic'
    cookie = response.headers['set-cookie'].lower()
    assert 'httponly' in cookie and 'samesite=strict' in cookie and 'max-age=86400' in cookie
    assert password not in response.text and 'password_hash' not in response.text
    stored = db.get(User, user['id'])
    assert stored.password_hash != password
    assert stored.password_hash.startswith('pbkdf2_sha256$')
    assert verify_password(password, stored.password_hash)
    assert not verify_password(password.strip(), stored.password_hash)
    assert client.get(A + '/me').json() == user
    logout(client)
    assert client.post(A + '/auth/login', json={'login_name': 'NEW_STUDENT', 'password': password.strip()}).status_code == 401
    assert client.post(A + '/auth/login', json={'login_name': ' New_Student ', 'password': password}).status_code == 200


def test_new_registration_has_private_default_course_without_demo_history(client, db):
    other_course = db.scalar(select(Course).join(User).where(User.login_name == 'demo_a'))
    other_conv = db.scalar(select(Conversation).join(Course).where(Course.user_id == other_course.user_id))
    other_message = db.scalar(select(Message).where(Message.conversation_id == other_conv.id))
    logout(client)
    response = register(client)
    assert response.status_code == 201, response.text
    uid = response.json()['id']
    courses = client.get(A + '/courses').json()
    assert len(courses) == 1
    assert courses[0]['name'] == '数据库系统概论'
    default_cid = courses[0]['id']
    assert default_cid != other_course.id
    assert db.get(Course, default_cid).user_id == uid
    points = client.get(A + '/knowledge-points', params={'course_id': default_cid}).json()
    assert [p['catalog_number'] for p in points] == list(range(1, 255))
    assert len({p['chapter'] for p in points}) == 12
    assert points[0]['name'] == '数据' and points[-1]['name'] == '垃圾回收'
    assert points[109]['name'] == '3NF 定义以及潜在异常'
    assert '第三范式' in points[109]['aliases']
    assert all(p['history_count'] == 0 for p in points)
    assert db.scalar(select(func.count()).select_from(Course).where(Course.user_id == uid)) == 1
    assert db.scalar(select(func.count()).select_from(Conversation).join(Course).where(Course.user_id == uid)) == 0
    assert db.scalar(select(func.count()).select_from(QuestionBank).join(Course).where(Course.user_id == uid)) == 0
    for path in [f'/courses/{other_course.id}', f'/conversations/{other_conv.id}/messages', f'/messages/{other_message.id}']:
        assert client.get(A + path).status_code == 404
    assert client.patch(A + f'/courses/{other_course.id}', json={'name': 'should not change'}).status_code == 404
    created = client.post(A + '/courses', json={'name': '我的新课程', 'description': '自主注册验收'})
    assert created.status_code == 201
    cid = created.json()['id']
    logout(client)
    assert client.post(A + '/auth/login', json={'login_name': 'new_student', 'password': PASSWORD}).status_code == 200
    assert [c['id'] for c in client.get(A + '/courses').json()] == [default_cid, cid]
    assert db.get(Course, cid).user_id == uid
    assert db.scalar(select(func.count()).select_from(KnowledgePoint).where(KnowledgePoint.course_id == cid)) == 0


def test_duplicate_names_are_case_insensitive_without_new_user_or_login(client, db):
    logout(client)
    before = db.scalar(select(func.count()).select_from(User))
    for name in ('demo_a', ' DEMO_A '):
        response = register(client, name)
        assert response.status_code == 409
        assert '该账号已被使用' in response.json()['error']['message']
        assert 'study_session' not in response.headers.get('set-cookie', '')
        assert client.get(A + '/me').status_code == 401
    assert db.scalar(select(func.count()).select_from(User)) == before


def test_registration_does_not_replace_an_existing_signed_in_account(client, db):
    before = db.scalar(select(func.count()).select_from(User))
    current = client.get(A + '/me').json()
    response = register(client)
    assert response.status_code == 409
    assert client.get(A + '/me').json() == current
    assert db.scalar(select(func.count()).select_from(User)) == before


def test_registration_rejects_bad_names_passwords_and_extra_fields_without_inserts(client, db):
    logout(client)
    before = db.scalar(select(func.count()).select_from(User))
    cases = [
        {'login_name': name, 'password': PASSWORD}
        for name in ['ab', '1student', 'student-name', 'student name', '学生账号', 'a' * 33, '   ']
    ] + [
        {'login_name': 'valid_student', 'password': password}
        for password in ['Abc1234', 'abcdefgh', '12345678', 'Ab1' + 'x' * 198]
    ] + [
        {'login_name': 'valid_student', 'password': PASSWORD, 'answer_style': 'basic'},
        {'login_name': 'valid_student'},
    ]
    for body in cases:
        response = client.post(A + '/auth/register', json=body)
        assert response.status_code == 422, (body.keys(), response.text)
        assert 'study_session' not in response.headers.get('set-cookie', '')
    assert db.scalar(select(func.count()).select_from(User)) == before


def test_registration_keeps_existing_origin_and_write_header_checks(client, db):
    logout(client)
    before = db.scalar(select(func.count()).select_from(User))
    for headers in ({'X-Requested-With': ''}, {'Origin': 'https://other.example'}):
        response = register(client, headers=headers)
        assert response.status_code == 403
    assert db.scalar(select(func.count()).select_from(User)) == before


def test_registration_database_unique_conflict_recovers_cleanly(client, db, monkeypatch):
    """A stale availability result must still map the database conflict to 409."""
    db.add(User(login_name='duplicate_db', password_hash=hash_password(PASSWORD)))
    db.commit()
    logout(client)
    original = db.scalar

    def stale_availability(statement, *args, **kwargs):
        if 'lower(users.login_name)' in str(statement):
            return None
        return original(statement, *args, **kwargs)

    monkeypatch.setattr(db, 'scalar', stale_availability)
    response = register(client, 'DUPLICATE_DB')
    assert response.status_code == 409
    assert '该账号已被使用' in response.json()['error']['message']
    monkeypatch.setattr(db, 'scalar', original)
    assert db.scalar(select(func.count()).select_from(User).where(User.login_name == 'duplicate_db')) == 1
    assert client.get(A + '/me').status_code == 401
    assert client.post(A + '/auth/login', json={'login_name': 'duplicate_db', 'password': PASSWORD}).status_code == 200
