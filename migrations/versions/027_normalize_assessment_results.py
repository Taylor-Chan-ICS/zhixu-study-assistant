"""Store fixed assessment types and objective grade scores once."""
from alembic import op

revision = '027_normalize_assessment_results'
down_revision = '026_course_plan_key'
branch_labels = None
depends_on = None

ATTEMPT_TABLES = ('answer_attempts', 'assessment_attempts')


def upgrade():
    op.alter_column('assessment_questions', 'question_type', nullable=True)
    op.execute("""
        UPDATE assessment_questions q SET question_type = NULL
        FROM study_tasks t
        WHERE t.id = q.task_id AND q.question_type = t.parameters->>'question_type'
    """)
    op.execute("""
        CREATE FUNCTION normalize_assessment_question_type() RETURNS trigger
        LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
        DECLARE fixed_type text;
        BEGIN
            SELECT parameters->>'question_type' INTO fixed_type
            FROM study_tasks WHERE id = NEW.task_id FOR NO KEY UPDATE;
            IF NEW.question_type = fixed_type THEN
                NEW.question_type := NULL;
            END IF;
            IF NEW.question_type IS NULL AND (
                fixed_type IS NULL OR fixed_type NOT IN (
                    'single_choice', 'multiple_choice', 'true_false',
                    'short_answer', 'extended_answer', 'code'
                )
            ) THEN
                RAISE check_violation USING MESSAGE = 'Assessment question requires a question type';
            END IF;
            RETURN NEW;
        END; $$;

        CREATE TRIGGER trg_normalize_assessment_question_type
        BEFORE INSERT OR UPDATE OF task_id, question_type ON assessment_questions
        FOR EACH ROW EXECUTE FUNCTION normalize_assessment_question_type();

        CREATE FUNCTION preserve_assessment_task_question_type() RETURNS trigger
        LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
        BEGIN
            IF (OLD.parameters->>'question_type') IS DISTINCT FROM (NEW.parameters->>'question_type')
                AND EXISTS (SELECT 1 FROM assessment_questions
                            WHERE task_id = OLD.id AND question_type IS NULL)
            THEN
                RAISE check_violation USING MESSAGE = 'Assessment task type is used by saved questions';
            END IF;
            RETURN NEW;
        END; $$;

        CREATE TRIGGER trg_preserve_assessment_task_question_type
        BEFORE UPDATE OF parameters ON study_tasks
        FOR EACH ROW EXECUTE FUNCTION preserve_assessment_task_question_type();
    """)
    for table in ATTEMPT_TABLES:
        op.execute(f"""
            UPDATE {table}
            SET grading = (grading - 'score') || jsonb_build_object('score_from_verdict', true)
            WHERE is_correct IS NOT NULL
                AND jsonb_typeof(grading->'score') = 'number'
                AND grading->>'score' = CASE WHEN is_correct THEN '100' ELSE '0' END
        """)
        op.create_check_constraint(
            f'ck_{table}_score_from_verdict', table,
            """NOT (grading @> jsonb_build_object('score_from_verdict', true))
            OR (is_correct IS NOT NULL AND NOT (grading ? 'score'))""",
        )


def downgrade():
    for table in ATTEMPT_TABLES:
        op.drop_constraint(f'ck_{table}_score_from_verdict', table, type_='check')
        op.execute(f"""
            UPDATE {table}
            SET grading = (grading - 'score_from_verdict') ||
                jsonb_build_object('score', CASE WHEN is_correct THEN 100 ELSE 0 END)
            WHERE grading @> jsonb_build_object('score_from_verdict', true)
        """)
    op.execute("""
        DROP TRIGGER trg_preserve_assessment_task_question_type ON study_tasks;
        DROP FUNCTION preserve_assessment_task_question_type();
        DROP TRIGGER trg_normalize_assessment_question_type ON assessment_questions;
        DROP FUNCTION normalize_assessment_question_type();

        UPDATE assessment_questions q SET question_type = t.parameters->>'question_type'
        FROM study_tasks t WHERE t.id = q.task_id AND q.question_type IS NULL;
    """)
    op.alter_column('assessment_questions', 'question_type', nullable=False)
