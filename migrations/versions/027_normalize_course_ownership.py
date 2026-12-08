"""Derive conversation and bank owners from their private courses."""
from alembic import op
import sqlalchemy as sa

revision = '027_normalize_course_ownership'
down_revision = '026_course_plan_key'
branch_labels = None
depends_on = None

_OWNER_TABLES = (
    ('conversations', 'trg_conversation_course', 'ix_conversation_owner'),
    ('question_banks', 'trg_bank_course', 'ix_bank_owner'),
)


def _replace_scope_checks(*, normalized):
    attempt_join = 'JOIN courses c ON c.id=b.course_id' if normalized else ''
    attempt_owner = 'c.user_id' if normalized else 'b.user_id'
    reference_owner = '' if normalized else 'AND ac.user_id=sc.user_id'
    op.execute(f"""
        CREATE OR REPLACE FUNCTION check_study_integrity() RETURNS trigger
        LANGUAGE plpgsql SET search_path TO public,pg_temp AS $$
        DECLARE valid boolean;
        BEGIN
          IF TG_TABLE_NAME = 'message_knowledge_points' THEN
            SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id
               JOIN knowledge_points k ON k.course_id=c.course_id
               WHERE m.id=NEW.message_id AND k.id=NEW.knowledge_point_id) INTO valid;
          ELSIF TG_TABLE_NAME = 'question_knowledge_points' THEN
            SELECT EXISTS(SELECT 1 FROM questions q JOIN question_banks b ON b.id=q.bank_id
               JOIN knowledge_points k ON k.course_id=b.course_id
               WHERE q.id=NEW.question_id AND k.id=NEW.knowledge_point_id) INTO valid;
          ELSIF TG_TABLE_NAME = 'answer_attempts' THEN
            SELECT EXISTS(SELECT 1 FROM questions q JOIN question_banks b ON b.id=q.bank_id
               {attempt_join} WHERE q.id=NEW.question_id AND {attempt_owner}=NEW.user_id) INTO valid;
          ELSIF TG_TABLE_NAME = 'message_references' THEN
            SELECT EXISTS(SELECT 1 FROM messages a JOIN conversations ac ON ac.id=a.conversation_id
               JOIN messages s ON s.id=NEW.source_message_id JOIN conversations sc ON sc.id=s.conversation_id
               WHERE a.id=NEW.answer_message_id AND a.role='assistant' AND s.status='success'
               AND ac.course_id=sc.course_id {reference_owner}) INTO valid;
          ELSIF TG_TABLE_NAME = 'messages' THEN
            IF NEW.reply_to_id IS NULL THEN RETURN NEW; END IF;
            SELECT EXISTS(SELECT 1 FROM messages m WHERE m.id=NEW.reply_to_id AND m.role='user'
               AND m.conversation_id=NEW.conversation_id) INTO valid;
          END IF;
          IF NOT valid THEN
            RAISE EXCEPTION 'Cross-table ownership or course constraint violated on %', TG_TABLE_NAME USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$;
    """)


def upgrade():
    op.execute('LOCK TABLE conversations, question_banks IN ACCESS EXCLUSIVE MODE')
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM conversations v JOIN courses c ON c.id=v.course_id WHERE v.user_id<>c.user_id)
             OR EXISTS (SELECT 1 FROM question_banks b JOIN courses c ON c.id=b.course_id WHERE b.user_id<>c.user_id)
          THEN
            RAISE EXCEPTION 'Conversation or question bank owner differs from course owner';
          END IF;
        END;
        $$;
    """)
    op.create_table(
        'question_bank_imports',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='RESTRICT'), primary_key=True),
        sa.Column('request_id', sa.String(80), primary_key=True),
        sa.Column('bank_id', sa.Integer(), sa.ForeignKey('question_banks.id', ondelete='CASCADE'), nullable=False),
        sa.UniqueConstraint('bank_id'),
    )
    op.execute("""
        INSERT INTO question_bank_imports (user_id, request_id, bank_id)
        SELECT user_id, import_request_id, id
        FROM question_banks
        WHERE import_request_id IS NOT NULL
    """)
    for table, trigger, index in _OWNER_TABLES:
        op.execute(f'DROP TRIGGER {trigger} ON {table}')
        op.drop_index(index, table_name=table)
        op.drop_column(table, 'user_id')
        op.create_index(f'ix_{table}_course_id', table, ['course_id'])
    op.drop_column('question_banks', 'import_request_id')
    op.execute('DROP FUNCTION check_course_owner()')
    _replace_scope_checks(normalized=True)
    op.execute("""
        CREATE FUNCTION retain_course_owner() RETURNS trigger
        LANGUAGE plpgsql SET search_path TO public,pg_temp AS $$
        BEGIN
          IF NEW.course_id <> OLD.course_id AND NOT EXISTS (
              SELECT 1 FROM courses original JOIN courses target ON target.user_id=original.user_id
              WHERE original.id=OLD.course_id AND target.id=NEW.course_id
          ) THEN
            RAISE EXCEPTION 'Course owner mismatch' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$;
        CREATE FUNCTION check_question_bank_import_owner() RETURNS trigger
        LANGUAGE plpgsql SET search_path TO public,pg_temp AS $$
        BEGIN
          IF NOT EXISTS (
              SELECT 1 FROM question_banks b JOIN courses c ON c.id=b.course_id
              WHERE b.id=NEW.bank_id AND c.user_id=NEW.user_id
          ) THEN
            RAISE EXCEPTION 'Question bank import owner mismatch' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_question_bank_import_owner
        BEFORE INSERT OR UPDATE ON question_bank_imports
        FOR EACH ROW EXECUTE FUNCTION check_question_bank_import_owner();
    """)
    for table, trigger, _ in _OWNER_TABLES:
        op.execute(f'CREATE TRIGGER {trigger} BEFORE UPDATE OF course_id ON {table} '
                   'FOR EACH ROW EXECUTE FUNCTION retain_course_owner()')


def downgrade():
    op.execute('LOCK TABLE conversations, question_banks, question_bank_imports IN ACCESS EXCLUSIVE MODE')
    op.add_column('question_banks', sa.Column('import_request_id', sa.String(80)))
    op.execute("""
        UPDATE question_banks b SET import_request_id=i.request_id
        FROM question_bank_imports i WHERE i.bank_id=b.id
    """)
    op.drop_table('question_bank_imports')
    op.execute('DROP FUNCTION check_question_bank_import_owner()')
    for table, trigger, index in _OWNER_TABLES:
        op.execute(f'DROP TRIGGER {trigger} ON {table}')
        op.add_column(table, sa.Column('user_id', sa.Integer()))
        op.execute(f'UPDATE {table} t SET user_id=c.user_id FROM courses c WHERE c.id=t.course_id')
        op.alter_column(table, 'user_id', nullable=False)
        op.create_foreign_key(f'{table}_user_id_fkey', table, 'users', ['user_id'], ['id'], ondelete='RESTRICT')
        op.drop_index(f'ix_{table}_course_id', table_name=table)
        op.create_index(index, table, ['user_id', 'course_id'])
    op.create_unique_constraint('question_banks_user_id_import_request_id_key', 'question_banks',
                                ['user_id', 'import_request_id'])
    op.execute('DROP FUNCTION retain_course_owner()')
    _replace_scope_checks(normalized=False)
    op.execute("""
        CREATE FUNCTION check_course_owner() RETURNS trigger
        LANGUAGE plpgsql SET search_path TO public,pg_temp AS $$
        BEGIN
          IF NOT EXISTS(SELECT 1 FROM courses WHERE id=NEW.course_id AND user_id=NEW.user_id) THEN
            RAISE EXCEPTION 'Course owner mismatch' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$;
    """)
    for table, trigger, _ in _OWNER_TABLES:
        op.execute(f'CREATE TRIGGER {trigger} BEFORE INSERT OR UPDATE ON {table} '
                   'FOR EACH ROW EXECUTE FUNCTION check_course_owner()')
