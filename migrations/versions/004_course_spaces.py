"""Private courses, resumable study jobs, source evidence and assessments."""
from alembic import op
import sqlalchemy as sa

revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    op.add_column('courses', sa.Column('user_id', sa.Integer(), nullable=True))
    op.add_column('courses', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.add_column('knowledge_points', sa.Column('manually_edited', sa.Boolean(), server_default=sa.false(), nullable=False))
    # All mapping changes are transactional; preserve the first user's original IDs.
    for old in bind.execute(sa.text('SELECT id FROM courses ORDER BY id')).scalars().all():
        owners = bind.execute(sa.text('SELECT user_id FROM conversations WHERE course_id=:c UNION SELECT user_id FROM question_banks WHERE course_id=:c ORDER BY user_id'), {'c': old}).scalars().all()
        if not owners:
            owners = bind.execute(sa.text('SELECT id FROM users ORDER BY id LIMIT 1')).scalars().all()
        if not owners:
            raise RuntimeError('Existing courses have no user; assign ownership before migration.')
        bind.execute(sa.text('UPDATE courses SET user_id=:u WHERE id=:c'), {'u': owners[0], 'c': old})
        for owner in owners[1:]:
            new = bind.execute(sa.text('INSERT INTO courses(name,description,user_id) SELECT name,description,:u FROM courses WHERE id=:c RETURNING id'), {'u': owner, 'c': old}).scalar_one()
            points = bind.execute(sa.text('SELECT id FROM knowledge_points WHERE course_id=:c ORDER BY id'), {'c': old}).scalars().all()
            mapping = {}
            for point in points:
                mapping[point] = bind.execute(sa.text('INSERT INTO knowledge_points(course_id,name,chapter,aliases,description) SELECT :c,name,chapter,aliases,description FROM knowledge_points WHERE id=:p RETURNING id'), {'c': new, 'p': point}).scalar_one()
            bind.execute(sa.text('UPDATE conversations SET course_id=:n WHERE user_id=:u AND course_id=:c'), {'n': new, 'u': owner, 'c': old})
            bind.execute(sa.text('UPDATE question_banks SET course_id=:n WHERE user_id=:u AND course_id=:c'), {'n': new, 'u': owner, 'c': old})
            for previous, current in mapping.items():
                bind.execute(sa.text('UPDATE message_knowledge_points t SET knowledge_point_id=:n FROM messages m,conversations c WHERE t.message_id=m.id AND m.conversation_id=c.id AND c.user_id=:u AND c.course_id=:c AND t.knowledge_point_id=:p'), {'n': current, 'p': previous, 'u': owner, 'c': new})
                bind.execute(sa.text('UPDATE question_knowledge_points t SET knowledge_point_id=:n FROM questions q,question_banks b WHERE t.question_id=q.id AND q.bank_id=b.id AND b.user_id=:u AND b.course_id=:c AND t.knowledge_point_id=:p'), {'n': current, 'p': previous, 'u': owner, 'c': new})
    op.alter_column('courses', 'user_id', nullable=False)
    op.create_foreign_key('fk_course_user', 'courses', 'users', ['user_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_courses_user_id', 'courses', ['user_id'])
    op.create_check_constraint('ck_course_name', 'courses', 'length(trim(name)) > 0')
    op.execute('''
    CREATE FUNCTION check_course_owner() RETURNS trigger LANGUAGE plpgsql SET search_path TO public,pg_temp AS $$
    BEGIN
      IF NOT EXISTS(SELECT 1 FROM courses WHERE id=NEW.course_id AND user_id=NEW.user_id) THEN
        RAISE EXCEPTION 'Course owner mismatch' USING ERRCODE='23514';
      END IF;
      RETURN NEW;
    END; $$;
    CREATE TRIGGER trg_conversation_course BEFORE INSERT OR UPDATE ON conversations FOR EACH ROW EXECUTE FUNCTION check_course_owner();
    CREATE TRIGGER trg_bank_course BEFORE INSERT OR UPDATE ON question_banks FOR EACH ROW EXECUTE FUNCTION check_course_owner();
    ''')
    # New tables only; their schema is frozen in this migration.
    op.execute('''
    CREATE TABLE materials (
      id SERIAL PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
      filename VARCHAR(255) NOT NULL, storage_key VARCHAR(80) NOT NULL UNIQUE,
      checksum VARCHAR(64) NOT NULL, size INTEGER NOT NULL, created_at TIMESTAMPTZ NOT NULL,
      UNIQUE(course_id,checksum));
    CREATE TABLE material_chunks (
      id SERIAL PRIMARY KEY, material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
      position INTEGER NOT NULL, location VARCHAR(120) NOT NULL, content TEXT NOT NULL,
      UNIQUE(material_id,position));
    CREATE TABLE study_tasks (
      id SERIAL PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
      material_id INTEGER REFERENCES materials(id) ON DELETE RESTRICT,
      kind VARCHAR(16) NOT NULL CHECK(kind IN ('material','memory','quiz')),
      status VARCHAR(16) NOT NULL CHECK(status IN ('pending','running','success','failed')),
      request_id VARCHAR(80) NOT NULL, parameters JSONB NOT NULL, result JSONB NOT NULL,
      progress INTEGER NOT NULL, token VARCHAR(64), error TEXT, mode VARCHAR(16) NOT NULL,
      created_at TIMESTAMPTZ NOT NULL, updated_at TIMESTAMPTZ NOT NULL, UNIQUE(course_id,request_id));
    CREATE TABLE knowledge_evidence (
      id SERIAL PRIMARY KEY, knowledge_point_id INTEGER NOT NULL REFERENCES knowledge_points(id) ON DELETE RESTRICT,
      task_id INTEGER NOT NULL REFERENCES study_tasks(id) ON DELETE RESTRICT,
      message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
      chunk_id INTEGER REFERENCES material_chunks(id) ON DELETE RESTRICT,
      source_snapshot TEXT NOT NULL, keywords JSONB NOT NULL);
    CREATE TABLE assessment_questions (
      id SERIAL PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES study_tasks(id) ON DELETE RESTRICT,
      position INTEGER NOT NULL, question_type VARCHAR(24) NOT NULL CHECK(question_type IN ('single_choice','true_false','short_answer')),
      stem TEXT NOT NULL, options JSONB, answer TEXT NOT NULL, explanation TEXT NOT NULL,
      knowledge_points JSONB NOT NULL, sources JSONB NOT NULL, UNIQUE(task_id,position));
    CREATE TABLE assessment_attempts (
      id SERIAL PRIMARY KEY, question_id INTEGER NOT NULL REFERENCES assessment_questions(id) ON DELETE RESTRICT,
      submitted_answer TEXT NOT NULL, is_correct BOOLEAN, request_id VARCHAR(80) NOT NULL,
      answered_at TIMESTAMPTZ NOT NULL, UNIQUE(question_id,request_id));
    CREATE INDEX ix_materials_course_id ON materials(course_id);
    CREATE INDEX ix_material_chunks_material_id ON material_chunks(material_id);
    CREATE INDEX ix_study_tasks_course_id ON study_tasks(course_id);
    CREATE INDEX ix_task_queue ON study_tasks(status,created_at);
    CREATE INDEX ix_knowledge_evidence_knowledge_point_id ON knowledge_evidence(knowledge_point_id);
    CREATE INDEX ix_knowledge_evidence_task_id ON knowledge_evidence(task_id);
    CREATE INDEX ix_assessment_questions_task_id ON assessment_questions(task_id);
    CREATE INDEX ix_assessment_attempts_question_id ON assessment_attempts(question_id);
    ''')


def downgrade():
    raise RuntimeError('Ownership migration preserves private data; restore the verified backup for rollback.')
