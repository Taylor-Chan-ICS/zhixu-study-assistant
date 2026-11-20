"""Read-only ownership preview; does not print credentials or message content."""
from sqlalchemy import text
from app.db import engine

with engine.connect() as db:
    version=db.scalar(text('SELECT version_num FROM alembic_version'))
    print('Current revision:',version)
    if version in ('001','002','003'):
        for cid,name in db.execute(text('SELECT id,name FROM courses ORDER BY id')):
            owners=db.execute(text('SELECT u.id,u.login_name FROM users u WHERE u.id IN (SELECT user_id FROM conversations WHERE course_id=:c UNION SELECT user_id FROM question_banks WHERE course_id=:c) ORDER BY u.id'),{'c':cid}).all()
            print('Course',cid,name,'->',[(o.id,o.login_name) for o in owners])
    else:
        for row in db.execute(text('SELECT c.id,c.name,u.login_name FROM courses c JOIN users u ON u.id=c.user_id ORDER BY c.id')):
            print('Private course:',tuple(row))
    for table in ('conversations','messages','question_banks','questions','answer_attempts'):
        print(table,db.scalar(text('SELECT count(*) FROM '+table)))
