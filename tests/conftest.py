import os
from sqlalchemy.engine import make_url

test_url = os.environ.get('TEST_DATABASE_URL', 'postgresql+psycopg2:///study_assistant_test')
if not (make_url(test_url).database or '').endswith('_test'):
    raise RuntimeError('TEST_DATABASE_URL 必须指向名称以 _test 结尾的专用测试库')
os.environ['DATABASE_URL'] = test_url
os.environ['AI_MODE'] = 'mock'
os.environ['STUDY_WORKER'] = 'false'
os.environ['OPENAI_API_KEY'] = ''
os.environ['DEEPSEEK_API_KEY'] = ''

import pytest
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient
from app.db import engine, get_db
from app.main import app

@pytest.fixture(autouse=True)
def isolated_previews(monkeypatch, tmp_path):
    from app import imports
    monkeypatch.setattr(imports, 'PREVIEWS', tmp_path)

@pytest.fixture
def db():
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode='create_savepoint', expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()

@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, headers={'X-Requested-With': 'StudyAssistant'}) as c:
        result = c.post('/api/v1/auth/login', json={'login_name': 'demo_a', 'password': 'StudyDemo123!'})
        assert result.status_code == 200
        yield c
    app.dependency_overrides.clear()
