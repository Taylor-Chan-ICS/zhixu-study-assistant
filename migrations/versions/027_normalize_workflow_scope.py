"""Store one owner for attachments and intervals, and separate task sources."""
from alembic import op
import sqlalchemy as sa


revision = '027_normalize_workflow_scope'
down_revision = '026_course_plan_key'
branch_labels = None
depends_on = None

_TASK_KINDS = "kind IN ('material','memory','quiz','classify','book_outline','book_notes')"
_REQUIRES_MATERIAL = "kind IN ('classify','book_outline','book_notes')"


def upgrade():
    op.execute("LOCK TABLE chat_attachments, growth_intervals, study_tasks IN ACCESS EXCLUSIVE MODE")
    op.execute("""
    DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM chat_attachments a JOIN messages m ON m.id = a.message_id
                   WHERE a.conversation_id <> m.conversation_id) THEN
            RAISE EXCEPTION 'Chat attachment conversation differs from linked message conversation';
        END IF;
        IF EXISTS (SELECT 1 FROM growth_intervals i JOIN courses c ON c.id = i.course_id
                   WHERE i.user_id <> c.user_id) THEN
            RAISE EXCEPTION 'Learning interval owner differs from course owner';
        END IF;
        IF EXISTS (SELECT 1 FROM study_tasks t JOIN materials m ON m.id = t.material_id
                   WHERE t.course_id <> m.course_id) THEN
            RAISE EXCEPTION 'Material/task course mismatch';
        END IF;
    END $$;
    """)

    op.drop_index('ix_chat_attachments_conversation_id', table_name='chat_attachments')
    op.alter_column('chat_attachments', 'conversation_id', new_column_name='staged_conversation_id', nullable=True)
    op.execute("UPDATE chat_attachments SET staged_conversation_id = NULL WHERE message_id IS NOT NULL")
    op.create_check_constraint('ck_chat_attachment_owner', 'chat_attachments',
                               '(staged_conversation_id IS NULL) <> (message_id IS NULL)')
    op.create_index('ix_chat_attachments_staged_conversation_id', 'chat_attachments', ['staged_conversation_id'])

    op.drop_index('ix_growth_interval_end', table_name='growth_intervals')
    op.drop_index('ix_growth_intervals_course', table_name='growth_intervals')
    op.alter_column('growth_intervals', 'user_id', new_column_name='legacy_user_id', nullable=True)
    op.execute("UPDATE growth_intervals SET legacy_user_id = NULL WHERE course_id IS NOT NULL")
    op.create_check_constraint('ck_growth_interval_owner', 'growth_intervals',
                               '(legacy_user_id IS NULL) <> (course_id IS NULL)')
    op.create_index('ix_growth_interval_course_end', 'growth_intervals', ['course_id', 'ended_at'])
    op.create_index('ix_growth_interval_legacy_user_end', 'growth_intervals', ['legacy_user_id', 'ended_at'])

    op.create_table('study_task_materials',
                    sa.Column('task_id', sa.Integer(), sa.ForeignKey('study_tasks.id', ondelete='CASCADE'),
                              primary_key=True),
                    sa.Column('material_id', sa.Integer(), sa.ForeignKey('materials.id', ondelete='RESTRICT'),
                              nullable=False))
    op.create_index('ix_study_task_materials_material_id', 'study_task_materials', ['material_id'])
    op.execute("""INSERT INTO study_task_materials (task_id, material_id)
                  SELECT id, material_id FROM study_tasks WHERE material_id IS NOT NULL""")
    op.execute('DROP TRIGGER trg_task_scope ON study_tasks')
    op.drop_constraint('study_tasks_kind_check', 'study_tasks', type_='check')
    op.drop_column('study_tasks', 'material_id')
    op.create_check_constraint('study_tasks_kind_check', 'study_tasks', _TASK_KINDS)
    op.execute(f"""
    CREATE FUNCTION check_task_material_scope() RETURNS trigger
    LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
    DECLARE former_task_id integer;
    BEGIN
        IF TG_TABLE_NAME = 'study_tasks' THEN
            IF EXISTS (SELECT 1 FROM study_task_materials s JOIN materials m ON m.id = s.material_id
                       WHERE s.task_id = NEW.id AND m.course_id <> NEW.course_id) THEN
                RAISE EXCEPTION 'Material/task course mismatch' USING ERRCODE = '23514';
            END IF;
        ELSE
            -- Serialize source changes with task updates, including the required-kind check.
            IF TG_OP = 'DELETE' THEN
                PERFORM 1 FROM study_tasks WHERE id = OLD.task_id FOR NO KEY UPDATE;
                RETURN OLD;
            END IF;
            IF TG_OP = 'UPDATE' THEN
                former_task_id := OLD.task_id;
            END IF;
            PERFORM 1 FROM study_tasks WHERE id IN (NEW.task_id, former_task_id) ORDER BY id FOR NO KEY UPDATE;
            IF NOT EXISTS (SELECT 1 FROM study_tasks t JOIN materials m ON m.id = NEW.material_id
                           WHERE t.id = NEW.task_id AND m.course_id = t.course_id) THEN
                RAISE EXCEPTION 'Material/task course mismatch' USING ERRCODE = '23514';
            END IF;
        END IF;
        RETURN NEW;
    END $$;
    CREATE TRIGGER trg_task_scope BEFORE UPDATE ON study_tasks
    FOR EACH ROW EXECUTE FUNCTION check_task_material_scope();
    CREATE TRIGGER trg_task_material_scope BEFORE INSERT OR UPDATE OR DELETE ON study_task_materials
    FOR EACH ROW EXECUTE FUNCTION check_task_material_scope();

    CREATE FUNCTION check_required_task_material() RETURNS trigger
    LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
    DECLARE affected_task_id integer;
    BEGIN
        IF TG_TABLE_NAME = 'study_tasks' THEN
            affected_task_id := NEW.id;
        ELSE
            affected_task_id := OLD.task_id;
        END IF;
        IF EXISTS (SELECT 1 FROM study_tasks t WHERE t.id = affected_task_id AND {_REQUIRES_MATERIAL}
                   AND NOT EXISTS (SELECT 1 FROM study_task_materials s WHERE s.task_id = t.id)) THEN
            RAISE EXCEPTION 'Task requires a material' USING ERRCODE = '23514';
        END IF;
        RETURN NULL;
    END $$;
    CREATE CONSTRAINT TRIGGER trg_required_task_material AFTER INSERT OR UPDATE OF kind ON study_tasks
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_required_task_material();
    CREATE CONSTRAINT TRIGGER trg_keep_required_task_material AFTER DELETE OR UPDATE OF task_id ON study_task_materials
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_required_task_material();
    """)


def downgrade():
    op.execute("LOCK TABLE chat_attachments, growth_intervals, study_tasks, study_task_materials IN ACCESS EXCLUSIVE MODE")
    op.execute("""
    DROP TRIGGER trg_keep_required_task_material ON study_task_materials;
    DROP TRIGGER trg_required_task_material ON study_tasks;
    DROP FUNCTION check_required_task_material();
    DROP TRIGGER trg_task_material_scope ON study_task_materials;
    DROP TRIGGER trg_task_scope ON study_tasks;
    DROP FUNCTION check_task_material_scope();
    """)
    op.add_column('study_tasks', sa.Column('material_id', sa.Integer()))
    op.create_foreign_key('study_tasks_material_id_fkey', 'study_tasks', 'materials',
                          ['material_id'], ['id'], ondelete='RESTRICT')
    op.execute("""UPDATE study_tasks t SET material_id = s.material_id
                  FROM study_task_materials s WHERE s.task_id = t.id""")
    op.drop_table('study_task_materials')
    op.drop_constraint('study_tasks_kind_check', 'study_tasks', type_='check')
    op.create_check_constraint('study_tasks_kind_check', 'study_tasks',
                               f'{_TASK_KINDS} AND (NOT ({_REQUIRES_MATERIAL}) OR material_id IS NOT NULL)')
    op.execute("""CREATE TRIGGER trg_task_scope BEFORE INSERT OR UPDATE ON study_tasks
                  FOR EACH ROW EXECUTE FUNCTION check_study_scope()""")

    op.drop_constraint('ck_growth_interval_owner', 'growth_intervals', type_='check')
    op.drop_index('ix_growth_interval_legacy_user_end', table_name='growth_intervals')
    op.drop_index('ix_growth_interval_course_end', table_name='growth_intervals')
    op.execute("""UPDATE growth_intervals i SET legacy_user_id = c.user_id
                  FROM courses c WHERE c.id = i.course_id""")
    op.alter_column('growth_intervals', 'legacy_user_id', new_column_name='user_id', nullable=False)
    op.create_index('ix_growth_intervals_course', 'growth_intervals', ['user_id', 'course_id'])
    op.create_index('ix_growth_interval_end', 'growth_intervals', ['user_id', 'ended_at'])

    op.drop_constraint('ck_chat_attachment_owner', 'chat_attachments', type_='check')
    op.drop_index('ix_chat_attachments_staged_conversation_id', table_name='chat_attachments')
    op.execute("""UPDATE chat_attachments a SET staged_conversation_id = m.conversation_id
                  FROM messages m WHERE m.id = a.message_id""")
    op.alter_column('chat_attachments', 'staged_conversation_id', new_column_name='conversation_id', nullable=False)
    op.create_index('ix_chat_attachments_conversation_id', 'chat_attachments', ['conversation_id'])
