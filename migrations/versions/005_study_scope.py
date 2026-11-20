"""Guard study evidence and task scope at the database boundary."""
from alembic import op
revision='005'
down_revision='004'
branch_labels=None
depends_on=None

def upgrade():
    op.execute('''
    CREATE FUNCTION check_study_scope() RETURNS trigger LANGUAGE plpgsql SET search_path TO public,pg_temp AS $$
    DECLARE cid INTEGER;
    BEGIN
      IF TG_TABLE_NAME='study_tasks' THEN
        IF NEW.material_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM materials WHERE id=NEW.material_id AND course_id=NEW.course_id) THEN
          RAISE EXCEPTION 'Material/task course mismatch' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='knowledge_evidence' THEN
        SELECT course_id INTO cid FROM study_tasks WHERE id=NEW.task_id;
        IF NOT EXISTS(SELECT 1 FROM knowledge_points WHERE id=NEW.knowledge_point_id AND course_id=cid)
          OR (NEW.chunk_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM material_chunks c JOIN materials m ON m.id=c.material_id WHERE c.id=NEW.chunk_id AND m.course_id=cid))
          OR (NEW.message_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id WHERE m.id=NEW.message_id AND c.course_id=cid)) THEN
          RAISE EXCEPTION 'Evidence source course mismatch' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='assessment_questions' THEN
        IF NOT EXISTS(SELECT 1 FROM study_tasks WHERE id=NEW.task_id AND kind='quiz') THEN
          RAISE EXCEPTION 'Assessment requires quiz task' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='courses' THEN
        IF OLD.user_id<>NEW.user_id THEN
          RAISE EXCEPTION 'Course ownership is immutable' USING ERRCODE='23514';
        END IF;
      END IF;
      RETURN NEW;
    END; $$;
    CREATE TRIGGER trg_task_scope BEFORE INSERT OR UPDATE ON study_tasks FOR EACH ROW EXECUTE FUNCTION check_study_scope();
    CREATE TRIGGER trg_evidence_scope BEFORE INSERT OR UPDATE ON knowledge_evidence FOR EACH ROW EXECUTE FUNCTION check_study_scope();
    CREATE TRIGGER trg_assessment_scope BEFORE INSERT OR UPDATE ON assessment_questions FOR EACH ROW EXECUTE FUNCTION check_study_scope();
    CREATE TRIGGER trg_course_immutable BEFORE UPDATE ON courses FOR EACH ROW EXECUTE FUNCTION check_study_scope();
    ''')

def downgrade():
    for table,trigger in [('study_tasks','trg_task_scope'),('knowledge_evidence','trg_evidence_scope'),('assessment_questions','trg_assessment_scope'),('courses','trg_course_immutable')]:
        op.execute('DROP TRIGGER '+trigger+' ON '+table)
    op.execute('DROP FUNCTION check_study_scope()')
