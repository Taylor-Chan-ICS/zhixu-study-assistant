"""Read-only database/schema check before starting the local Windows server."""
import sys
from sqlalchemy import text
from alembic.config import Config
from alembic.script import ScriptDirectory
from app.db import engine
from app.config import ROOT
from app.history import TZ  # Verify the Windows timezone dependency too.

def main():
    expected = set(ScriptDirectory.from_config(Config(str(ROOT / 'alembic.ini'))).get_heads())
    try:
        with engine.connect() as db:
            actual = set(db.scalars(text('SELECT version_num FROM alembic_version')))
    except Exception:
        print('Cannot read database schema. Check PostgreSQL, DATABASE_URL, then run python -m alembic upgrade head. No database changes were made.', file=sys.stderr)
        return 1
    if actual != expected:
        print('Database migrations are pending. Back up existing data, then run python -m alembic upgrade head.', file=sys.stderr)
        return 1
    print('Database connection and schema OK; timezone: ' + str(TZ))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
