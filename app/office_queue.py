"""Single-host persistent Office preview queue. Web processes never run Impress."""
import logging
import os
import shutil
import signal
import sqlite3
import tempfile
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from . import material_office_preview as office

LOG = logging.getLogger(__name__)
QUEUE_LIMIT = 24
CACHE_LIMIT = 1024 ** 3
DISK_RESERVE = 512 * 1024 ** 2
SCHEMA = (
    'CREATE TABLE IF NOT EXISTS jobs (key TEXT PRIMARY KEY, token TEXT NOT NULL, '
    'state TEXT NOT NULL, attempts INTEGER DEFAULT 0, message TEXT DEFAULT "", '
    'code INTEGER DEFAULT 200, created REAL NOT NULL)',
    'CREATE TABLE IF NOT EXISTS sources (mid INTEGER PRIMARY KEY, key TEXT NOT NULL, path TEXT NOT NULL)',
    'CREATE INDEX IF NOT EXISTS sources_key ON sources(key)',
    'CREATE TABLE IF NOT EXISTS worker (id INTEGER PRIMARY KEY, seen REAL NOT NULL)',
)


@contextmanager
def transaction():
    office.CACHE.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(office.CACHE / 'queue.sqlite3', timeout=3)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN IMMEDIATE')
        for statement in SCHEMA:
            db.execute(statement)
        yield db


def drop_unused(db, key):
    if not db.execute('SELECT 1 FROM sources WHERE key=? LIMIT 1', (key,)).fetchone():
        db.execute('DELETE FROM jobs WHERE key=?', (key,))
        (office.CACHE / key).unlink(missing_ok=True)


def forget(mid):
    if not (office.CACHE / 'queue.sqlite3').exists():
        return
    with transaction() as db:
        old = db.execute('SELECT key FROM sources WHERE mid=?', (mid,)).fetchone()
        if old:
            db.execute('DELETE FROM sources WHERE mid=?', (mid,))
            drop_unused(db, old['key'])


def request(mid, path, filename, checksum, *, retry=False):
    target = office.cache_target(filename, checksum)
    key = target.name
    with transaction() as db:
        old = db.execute('SELECT key FROM sources WHERE mid=?', (mid,)).fetchone()
        if not old or old['key'] != key:
            db.execute('INSERT OR REPLACE INTO sources VALUES (?,?,?)', (mid, key, str(path)))
            if old:
                drop_unused(db, old['key'])
        else:
            db.execute('UPDATE sources SET path=? WHERE mid=? AND path<>?', (str(path), mid, str(path)))
        if office.is_pdf(target):
            os.utime(target, None)
            return {'state': 'ready'}
        if path.stat().st_size > office.MAX_BYTES:
            raise office.PreviewError(f'原文件超过 {office.MAX_BYTES // 2**20} MiB 在线预览上限，请下载课件。', 413)
        job = db.execute('SELECT * FROM jobs WHERE key=?', (key,)).fetchone()
        if job and job['state'] == 'failed' and not retry:
            return dict(state='failed', message=job['message'], code=job['code'])
        heartbeat = db.execute('SELECT seen FROM worker WHERE id=1').fetchone()
        active = db.execute("SELECT 1 FROM jobs WHERE state='running' LIMIT 1").fetchone()
        grace = office.TIMEOUT_SECONDS + 45 if active else 15
        if not heartbeat or time.time() - heartbeat[0] > grace:
            raise office.PreviewError('预览服务尚未启动或暂时离线，请稍后重试。', 503)
        if job and job['state'] in ('queued', 'running'):
            return {'state': job['state']}
        count = db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]
        if count >= QUEUE_LIMIT:
            raise office.PreviewError('预览队列已满，请稍后重试。', 429)
        db.execute('INSERT OR REPLACE INTO jobs(key,token,state,created) VALUES(?,?,?,?)',
                   (key, uuid.uuid4().hex, 'queued', time.time()))
        return {'state': 'queued'}


def heartbeat(db):
    db.execute('INSERT OR REPLACE INTO worker VALUES (1,?)', (time.time(),))


def recover():
    """Called only by the holder of the lifetime worker lock."""
    with transaction() as db:
        heartbeat(db)
        db.execute("UPDATE jobs SET state='queued' WHERE state='running' AND attempts<2")
        db.execute("UPDATE jobs SET state='failed', code=503, message=? WHERE state='running'",
                   ('转换服务两次中断，请下载原文件或稍后重试。',))
        for path in office.CACHE.glob('.publish-*'):
            path.unlink(missing_ok=True)
        scratch = Path(os.environ.get('OFFICE_WORKDIR') or office.CACHE)
        for path in scratch.glob('zhixu-office-*'):
            if path.is_dir():
                shutil.rmtree(path)


def check_space(directory):
    if shutil.disk_usage(directory).free < DISK_RESERVE + office.MAX_PDF_BYTES:
        raise office.PreviewError('服务器磁盘余量不足，请稍后重试。', 507)


def publish(db, key, pdf):
    size = pdf.stat().st_size
    files = sorted(office.CACHE.glob('v*-*.pdf'), key=lambda path: path.stat().st_mtime)
    total = sum(path.stat().st_size for path in files)
    for path in files:
        if total + size <= CACHE_LIMIT:
            break
        total -= path.stat().st_size
        path.unlink()
    os.replace(pdf, office.CACHE / key)
    db.execute('DELETE FROM jobs WHERE key=?', (key,))


def run_one():
    with transaction() as db:
        heartbeat(db)
        job = db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
        if not job:
            return False
        key, token = job['key'], job['token']
        if office.is_pdf(office.CACHE / key):
            # A prior worker may have exited after rename but before SQLite committed.
            db.execute('DELETE FROM jobs WHERE key=?', (key,))
            return True
        sources = db.execute('SELECT path FROM sources WHERE key=?', (key,)).fetchall()
        db.execute("UPDATE jobs SET state='running', attempts=attempts+1 WHERE key=?", (key,))
    staged = None
    try:
        check_space(office.CACHE)
        path = next((Path(row[0]) for row in sources if Path(row[0]).is_file()), None)
        if path is None:
            raise office.PreviewError('原文件已移除。', 404)
        _, checksum, ext = key[:-4].split('-')
        # Production sets a size-limited private /tmp. Local installations use the cache volume.
        scratch = Path(os.environ.get('OFFICE_WORKDIR') or office.CACHE)
        with tempfile.TemporaryDirectory(dir=scratch, prefix='zhixu-office-') as directory:
            pdf = office.render(path, 'document.' + ext, checksum, Path(directory))
            check_space(office.CACHE)
            staged = office.CACHE / ('.publish-' + token)
            shutil.copyfile(pdf, staged)
        with transaction() as db:
            if db.execute('SELECT 1 FROM jobs WHERE key=? AND token=?', (key, token)).fetchone():
                publish(db, key, staged)
            heartbeat(db)
    except Exception as exc:
        known = isinstance(exc, office.PreviewError)
        if not known:
            LOG.exception('Office preview failed for %s', key)
        with transaction() as db:
            db.execute("UPDATE jobs SET state='failed',message=?,code=? WHERE key=? AND token=?",
                       (str(exc) if known else '生成预览失败，请重试或下载原文件。',
                        exc.status_code if known else 503, key, token))
            heartbeat(db)
    finally:
        if staged:
            staged.unlink(missing_ok=True)
    return True


@contextmanager
def worker_lock():
    office.CACHE.mkdir(parents=True, exist_ok=True)
    with (office.CACHE / 'worker.lock').open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def serve():
    with worker_lock():
        recover()
        while True:
            if not run_one():
                time.sleep(2)


if __name__ == '__main__':
    def stop_worker(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop_worker)
    serve()
