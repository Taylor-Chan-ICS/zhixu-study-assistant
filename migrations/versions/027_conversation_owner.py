"""Derive conversation ownership from the private course."""
from alembic import op

revision = '027_conversation_owner'
down_revision = '026_course_plan_key'
branch_labels = None
depends_on = None


# The shared trigger also protects replies, knowledge point links and attempts.
# Only the message_reference predicate changes between these revisions.
def install_integrity_check(reference_scope):
    op.execute(f"""
CREATE OR REPLACE FUNCTION public.check_study_integrity() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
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
      WHERE q.id=NEW.question_id AND b.user_id=NEW.user_id) INTO valid;
 ELSIF TG_TABLE_NAME = 'message_references' THEN
   SELECT EXISTS(SELECT 1 FROM messages a JOIN conversations ac ON ac.id=a.conversation_id
      JOIN messages s ON s.id=NEW.source_message_id JOIN conversations sc ON sc.id=s.conversation_id
      WHERE a.id=NEW.answer_message_id AND a.role='assistant' AND s.status='success'
      AND {reference_scope}) INTO valid;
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
    op.execute("LOCK TABLE conversations IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM conversations v LEFT JOIN courses c ON c.id = v.course_id
                WHERE c.id IS NULL OR c.user_id IS DISTINCT FROM v.user_id
            ) THEN
                RAISE EXCEPTION 'Conversation owner differs from course owner; reconcile before migrating';
            END IF;
        END;
        $$;
    """)
    install_integrity_check("ac.course_id=sc.course_id")
    op.execute("DROP TRIGGER trg_conversation_course ON conversations")
    op.execute("ALTER TABLE conversations DROP COLUMN user_id")
    op.create_index("ix_conversation_course_time", "conversations", ["course_id", "created_at", "id"])
    op.execute("""
CREATE FUNCTION public.check_conversation_move() RETURNS trigger
    LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM courses old_course JOIN courses new_course
          ON new_course.id = NEW.course_id
        WHERE old_course.id = OLD.course_id AND old_course.user_id <> new_course.user_id
    ) THEN
        RAISE EXCEPTION 'Cannot move a conversation to another user' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;
""")
    op.execute("""
CREATE TRIGGER trg_conversation_move BEFORE UPDATE OF course_id ON public.conversations
FOR EACH ROW WHEN (OLD.course_id IS DISTINCT FROM NEW.course_id)
EXECUTE FUNCTION public.check_conversation_move();
""")


def downgrade():
    op.execute("LOCK TABLE conversations IN ACCESS EXCLUSIVE MODE")
    op.execute("DROP TRIGGER trg_conversation_move ON conversations")
    op.execute("DROP FUNCTION public.check_conversation_move()")
    op.execute("ALTER TABLE conversations ADD COLUMN user_id integer REFERENCES users(id) ON DELETE RESTRICT")
    op.execute("""
        UPDATE conversations v SET user_id = c.user_id FROM courses c WHERE c.id = v.course_id
    """)
    op.execute("ALTER TABLE conversations ALTER COLUMN user_id SET NOT NULL")
    op.drop_index("ix_conversation_course_time", table_name="conversations")
    op.create_index("ix_conversation_owner", "conversations", ["user_id", "course_id"])
    install_integrity_check("ac.user_id=sc.user_id AND ac.course_id=sc.course_id")
    op.execute("""
CREATE TRIGGER trg_conversation_course BEFORE INSERT OR UPDATE ON public.conversations FOR EACH ROW EXECUTE FUNCTION public.check_course_owner();
""")
