"""Keep bank metadata and account-scoped import receipts in separate relations."""
from alembic import op

revision = '028_question_bank_imports'
down_revision = '027_conversation_owner'
branch_labels = None
depends_on = None


CREATE_RECEIPTS = """
CREATE TABLE public.question_bank_imports (
    bank_id integer PRIMARY KEY REFERENCES public.question_banks(id) ON DELETE CASCADE,
    user_id integer NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
    import_request_id varchar(80) NOT NULL,
    CONSTRAINT uq_bank_import_request UNIQUE (user_id, import_request_id)
);
"""

INSTALL_RECEIPT_GUARD = """
CREATE FUNCTION public.check_bank_import_owner() RETURNS trigger
LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM question_banks b JOIN courses c ON c.id = b.course_id
        WHERE b.id = NEW.bank_id AND c.user_id = NEW.user_id
    ) THEN
        RAISE EXCEPTION 'Import owner differs from course owner' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_bank_import_owner BEFORE INSERT OR UPDATE ON public.question_bank_imports
FOR EACH ROW EXECUTE FUNCTION public.check_bank_import_owner();
"""

INSTALL_MOVE_GUARD = """
CREATE FUNCTION public.check_bank_move() RETURNS trigger
LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM courses src JOIN courses dst ON dst.id = NEW.course_id
        WHERE src.id = OLD.course_id AND src.user_id <> dst.user_id
    ) THEN
        RAISE EXCEPTION 'Cannot move a question bank to another user' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_bank_move BEFORE UPDATE OF course_id ON public.question_banks
FOR EACH ROW WHEN (OLD.course_id IS DISTINCT FROM NEW.course_id)
EXECUTE FUNCTION public.check_bank_move();
"""

# Freeze the shared trigger at revision 027. Only the attempt ownership join changes.
def install_integrity_check(attempt_scope):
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
      {attempt_scope}) INTO valid;
 ELSIF TG_TABLE_NAME = 'message_references' THEN
   SELECT EXISTS(SELECT 1 FROM messages a JOIN conversations ac ON ac.id=a.conversation_id
      JOIN messages s ON s.id=NEW.source_message_id JOIN conversations sc ON sc.id=s.conversation_id
      WHERE a.id=NEW.answer_message_id AND a.role='assistant' AND s.status='success'
      AND ac.course_id=sc.course_id) INTO valid;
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
    op.execute("LOCK TABLE question_banks IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM question_banks b LEFT JOIN courses c ON c.id = b.course_id
                WHERE c.id IS NULL OR b.user_id IS DISTINCT FROM c.user_id
            ) THEN
                RAISE EXCEPTION 'Question bank owner differs from course owner; reconcile before migrating';
            END IF;
        END;
        $$;
    """)
    op.execute(CREATE_RECEIPTS)
    op.execute("""
        INSERT INTO question_bank_imports (bank_id, user_id, import_request_id)
        SELECT id, user_id, import_request_id FROM question_banks
        WHERE import_request_id IS NOT NULL
    """)
    install_integrity_check("JOIN courses c ON c.id=b.course_id WHERE q.id=NEW.question_id AND c.user_id=NEW.user_id")
    op.execute("DROP TRIGGER trg_bank_course ON question_banks")
    op.execute("DROP FUNCTION public.check_course_owner()")
    op.execute("ALTER TABLE question_banks DROP COLUMN user_id, DROP COLUMN import_request_id")
    op.create_index("ix_bank_course_time", "question_banks", ["course_id", "created_at", "id"])
    op.execute(INSTALL_RECEIPT_GUARD)
    op.execute(INSTALL_MOVE_GUARD)


def downgrade():
    op.execute("LOCK TABLE question_banks, question_bank_imports IN ACCESS EXCLUSIVE MODE")
    op.execute("DROP TRIGGER trg_bank_move ON question_banks")
    op.execute("DROP FUNCTION public.check_bank_move()")
    op.execute("""
        ALTER TABLE question_banks
            ADD COLUMN user_id integer REFERENCES users(id) ON DELETE RESTRICT,
            ADD COLUMN import_request_id varchar(80)
    """)
    op.execute("UPDATE question_banks b SET user_id = c.user_id FROM courses c WHERE c.id = b.course_id")
    op.execute("""
        UPDATE question_banks b SET import_request_id = r.import_request_id
        FROM question_bank_imports r WHERE r.bank_id = b.id
    """)
    op.execute("""
        ALTER TABLE question_banks ALTER COLUMN user_id SET NOT NULL,
            ADD CONSTRAINT question_banks_user_id_import_request_id_key UNIQUE(user_id, import_request_id)
    """)
    op.drop_index("ix_bank_course_time", table_name="question_banks")
    op.create_index("ix_bank_owner", "question_banks", ["user_id", "course_id"])
    install_integrity_check("WHERE q.id=NEW.question_id AND b.user_id=NEW.user_id")
    op.execute("""
CREATE FUNCTION public.check_course_owner() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'public', 'pg_temp'
    AS $$
    BEGIN
      IF NOT EXISTS(SELECT 1 FROM courses WHERE id=NEW.course_id AND user_id=NEW.user_id) THEN
        RAISE EXCEPTION 'Course owner mismatch' USING ERRCODE='23514';
      END IF;
      RETURN NEW;
    END; $$;
CREATE TRIGGER trg_bank_course BEFORE INSERT OR UPDATE ON public.question_banks FOR EACH ROW EXECUTE FUNCTION public.check_course_owner();
""")
    op.drop_table("question_bank_imports")
    op.execute("DROP FUNCTION public.check_bank_import_owner()")
