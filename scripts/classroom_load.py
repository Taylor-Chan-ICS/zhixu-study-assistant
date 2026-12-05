"""Run via python -m scripts.classroom_load on an empty migrated local classroom_test DB."""
import asyncio
from collections import Counter
import json
import math
import os
import resource
import secrets
import socket
import threading
from contextlib import contextmanager
import uvicorn
import time

import httpx
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import aliased


@contextmanager
def loopback(app):
    """Exercise the real HTTP server without exposing fixture users to the network."""
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level='warning'))
        worker = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 20
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError('Test HTTP server failed to start')
                time.sleep(.02)
            yield f'http://127.0.0.1:{sock.getsockname()[1]}/api/v1/'
        finally:
            server.should_exit = True
            worker.join(timeout=10)


def main():
    url = make_url(os.environ['TEST_DATABASE_URL'])
    if (url.get_backend_name() != 'postgresql' or url.database != 'classroom_test'
            or url.host not in ('localhost', '127.0.0.1', None) or url.query):
        raise SystemExit('Use a dedicated local classroom_test database.')
    os.environ.update(DATABASE_URL=os.environ['TEST_DATABASE_URL'], OPENAI_API_KEY='',
                      AI_MODE='openai', STUDY_WORKER='false', APP_SECRET=secrets.token_hex(32),
                      COOKIE_SECURE='false')
    from app import ai, chat_stream
    from app.main import app
    from app.db import Session, engine
    from app.courses import ensure_default_course
    from app.models import (User, Conversation, Message, StudyTask, AssessmentQuestion,
                            AssessmentAttempt)
    from app.security import hash_password

    def simulated(*args, **kwargs):
        time.sleep(10)
        return {'content': json.dumps({'content': '主键唯一标识记录。'})}

    ai.completion = simulated
    password = secrets.token_urlsafe(20)
    accounts = []
    with Session() as db:
        address = db.scalar(select(func.inet_server_addr()))
        if (str(address) not in ('None', '127.0.0.1', '::1')
                or db.scalar(select(func.current_database())) != 'classroom_test'
                or db.scalar(select(User.id).limit(1)) is not None):
            raise SystemExit('Expected an empty local test database.')
        hashed = hash_password(password)
        for i in range(100):
            user = User(login_name=f'load{i:03}', password_hash=hashed)
            db.add(user)
            db.flush()
            course = ensure_default_course(db, user)
            conv = Conversation(user_id=user.id, course_id=course.id, title='容量测试')
            task = StudyTask(course_id=course.id, kind='quiz', status='success',
                             request_id=f'loadtask{i:03}', mode='openai')
            db.add_all([conv, task])
            db.flush()
            q = AssessmentQuestion(task_id=task.id, position=1, question_type='single_choice',
                                   stem='1+1=?', options={'A': '2', 'B': '3'}, answer='A',
                                   explanation='1+1=2')
            db.add(q)
            db.flush()
            accounts.append((user.id, course.id, conv.id, q.id))
        db.commit()

    async def call(client, i, op, key):
        uid, cid, conv, qid = accounts[i]
        start = time.monotonic()
        error = ''
        try:
            if op == 'login':
                r = await client.post('auth/login', json={'login_name': f'load{i:03}', 'password': password})
                r.raise_for_status()
                assert r.json()['id'] == uid
            elif op == 'points':
                r = await client.get(f'knowledge-points?course_id={cid}')
                r.raise_for_status()
                assert len(r.json()) > 0
            elif op == 'save':
                r = await client.post(f'assessment-questions/{qid}/attempts',
                                      json={'submitted_answer': 'A', 'request_id': key})
                r.raise_for_status()
                assert r.json()['is_correct'] is True
            else:
                stream = bool(i % 2)
                r = await client.post(f'conversations/{conv}/messages',
                    json={'request_id': key, 'content': '主键是什么？'},
                    headers={'Accept': chat_stream.MIME if stream else 'application/json',
                             'X-Chat-Ticket': secrets.token_hex(16)})
                r.raise_for_status()
                data = json.loads(r.text.splitlines()[-1])['data'] if stream else r.json()
                assert data['answer']['content'] == '主键唯一标识记录。'
        except Exception as exc:
            error = (str(exc.response.status_code) if isinstance(exc, httpx.HTTPStatusError)
                     else type(exc).__name__)
        return op, time.monotonic() - start, error

    async def stage(clients, label, ops):
        rows = await asyncio.gather(*(call(clients[i], i, op, f'{label}-user{i:03}')
                                      for i, op in enumerate(ops)))
        report = {'stage': label, 'linux_peak_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        for op in sorted(set(ops)):
            times = sorted(t for k, t, e in rows if k == op)
            report[op] = {'n': len(times), 'p95': round(times[math.ceil(.95 * len(times)) - 1], 3),
                          'max': round(times[-1], 3),
                          'errors': dict(Counter(e for k, t, e in rows if k == op and e))}
        with Session() as db:
            if 'save' in ops:
                actual = db.execute(select(AssessmentAttempt.request_id, AssessmentAttempt.question_id)
                    .where(AssessmentAttempt.request_id.like(label + '-user%'),
                           AssessmentAttempt.submitted_answer == 'A', AssessmentAttempt.is_correct.is_(True))).all()
                expected = [(f'{label}-user{i:03}', accounts[i][3]) for i, op in enumerate(ops) if op == 'save']
                report['save']['verified'] = Counter(actual) == Counter(expected)
            if 'chat' in ops:
                reply = aliased(Message)
                pairs = db.execute(select(Message.request_id, Message.conversation_id)
                    .join(reply, reply.reply_to_id == Message.id)
                    .where(Message.request_id.like(label + '-user%'), Message.status == 'success',
                           reply.status == 'success', reply.conversation_id == Message.conversation_id)).all()
                expected = [(f'{label}-user{i:03}', accounts[i][2]) for i, op in enumerate(ops) if op == 'chat']
                report['chat']['verified'] = Counter(pairs) == Counter(expected)
        print(json.dumps(report), flush=True)
        if any(e for _, _, e in rows) or not all(report[op].get('verified', True) for op in set(ops)):
            raise SystemExit('Failed. Stopping before the next stage.')

    async def run(base_url):
        clients = [httpx.AsyncClient(trust_env=False, timeout=180,
                   base_url=base_url, headers={'X-Requested-With': 'StudyAssistant'})
                   for _ in accounts]
        try:
            for n in (20, 50, 100):
                for op in ('login', 'points', 'save'):
                    await stage(clients, f'{op}{n}', [op] * n)
            for k in (1, 2):
                await stage(clients, f'repeat{k}', ['save'] * 100)
            await stage(clients, 'authmix', ['login'] * 75 + ['save'] * 25)
            await stage(clients, 'mixed100', ['chat'] * 25 + ['save'] * 75)
            await stage(clients, 'chat100', ['chat'] * 100)
        finally:
            for client in clients:
                await client.aclose()
            engine.dispose()

    with loopback(app) as base_url:
        asyncio.run(run(base_url))


if __name__ == '__main__':
    main()
