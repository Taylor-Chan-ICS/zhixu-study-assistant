"""Store ordered AI assessment annotations, retaining original labels and source snapshots."""
from alembic import op

revision = '029_assessment_topics'
down_revision = '028_normalize_study_schema'
branch_labels = None
depends_on = None


TABLE = """
CREATE TABLE public.assessment_question_topics (
    question_id integer NOT NULL REFERENCES public.assessment_questions(id) ON DELETE CASCADE,
    position integer NOT NULL CONSTRAINT ck_assessment_topic_position CHECK (position > 0),
    label_snapshot text NOT NULL,
    knowledge_point_id integer REFERENCES public.knowledge_points(id) ON DELETE SET NULL,
    PRIMARY KEY (question_id, position)
);
CREATE INDEX ix_assessment_topic_point ON public.assessment_question_topics (knowledge_point_id, question_id);
"""

RESOLVER = """
CREATE FUNCTION public.assessment_topic_id(cid integer, label text) RETURNS integer
LANGUAGE sql STABLE SET search_path TO public, pg_temp AS $$
    SELECT coalesce(
        (SELECT id FROM knowledge_points WHERE course_id = cid AND name = label),
        (SELECT min(k.id) FROM knowledge_points k
         LEFT JOIN preset_knowledge_contents p ON p.id = k.preset_content_id
         WHERE k.course_id = cid AND jsonb_typeof(coalesce(k.local_aliases, p.aliases)) = 'array'
           AND coalesce(k.local_aliases, p.aliases) ? label
         HAVING count(*) = 1)
    );
$$;
"""

GUARDS = """
CREATE FUNCTION public.check_assessment_topic() RETURNS trigger
LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
DECLARE cid integer;
BEGIN
    SELECT t.course_id INTO cid FROM assessment_questions q JOIN study_tasks t ON t.id=q.task_id
    WHERE q.id=NEW.question_id FOR SHARE OF q,t;
    IF NEW.knowledge_point_id IS NULL THEN
        IF TG_OP = 'INSERT' OR NEW.label_snapshot IS DISTINCT FROM OLD.label_snapshot THEN
            NEW.knowledge_point_id := assessment_topic_id(cid, NEW.label_snapshot);
        END IF;
    END IF;
    IF NEW.knowledge_point_id IS NOT NULL THEN
        PERFORM 1 FROM knowledge_points WHERE id=NEW.knowledge_point_id AND course_id=cid FOR SHARE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Assessment topic belongs to another course' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_assessment_topic BEFORE INSERT OR UPDATE ON public.assessment_question_topics
FOR EACH ROW EXECUTE FUNCTION public.check_assessment_topic();

CREATE FUNCTION public.check_assessment_topic_parent() RETURNS trigger
LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM assessment_question_topics a JOIN knowledge_points p ON p.id=a.knowledge_point_id
        JOIN assessment_questions q ON q.id=a.question_id JOIN study_tasks t ON t.id=q.task_id
        WHERE p.course_id <> t.course_id AND
          ((TG_TABLE_NAME='study_tasks' AND t.id=NEW.id) OR
           (TG_TABLE_NAME='assessment_questions' AND q.id=NEW.id) OR
           (TG_TABLE_NAME='knowledge_points' AND p.id=NEW.id))
    ) THEN
        RAISE EXCEPTION 'Moving parent would cross assessment topic course boundaries' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_assessment_topic_task AFTER UPDATE OF course_id ON public.study_tasks
FOR EACH ROW WHEN (OLD.course_id IS DISTINCT FROM NEW.course_id) EXECUTE FUNCTION public.check_assessment_topic_parent();
CREATE TRIGGER trg_assessment_topic_question AFTER UPDATE OF task_id ON public.assessment_questions
FOR EACH ROW WHEN (OLD.task_id IS DISTINCT FROM NEW.task_id) EXECUTE FUNCTION public.check_assessment_topic_parent();
CREATE TRIGGER trg_assessment_topic_point AFTER UPDATE OF course_id ON public.knowledge_points
FOR EACH ROW WHEN (OLD.course_id IS DISTINCT FROM NEW.course_id) EXECUTE FUNCTION public.check_assessment_topic_parent();
"""


def upgrade():
    op.execute("LOCK TABLE assessment_questions IN ACCESS EXCLUSIVE MODE")
    op.execute("LOCK TABLE study_tasks, knowledge_points, preset_knowledge_contents IN SHARE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM assessment_questions WHERE jsonb_typeof(knowledge_points) <> 'array') THEN
                RAISE EXCEPTION 'Assessment knowledge_points must be an array; check historical annotations';
            END IF;
            IF EXISTS (SELECT 1 FROM assessment_questions q, jsonb_array_elements(q.knowledge_points) e
                       WHERE jsonb_typeof(e) <> 'string') THEN
                RAISE EXCEPTION 'Assessment annotation contains a non-string label; check historical annotations';
            END IF;
        END;
        $$;
    """)
    op.execute(TABLE)
    op.execute(RESOLVER)
    op.execute("""
        INSERT INTO assessment_question_topics (question_id, position, label_snapshot, knowledge_point_id)
        SELECT q.id, e.ord, e.label, assessment_topic_id(t.course_id, e.label)
        FROM assessment_questions q JOIN study_tasks t ON t.id=q.task_id
        CROSS JOIN LATERAL jsonb_array_elements_text(q.knowledge_points) WITH ORDINALITY e(label, ord)
    """)
    # Check the whole ordered projection, including duplicates and empty lists,
    # while the old column is still available in the migration transaction.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (
                SELECT 1 FROM assessment_questions q
                WHERE q.knowledge_points IS DISTINCT FROM coalesce((
                    SELECT jsonb_agg(a.label_snapshot ORDER BY a.position)
                    FROM assessment_question_topics a WHERE a.question_id=q.id
                ), '[]'::jsonb)
            ) THEN
                RAISE EXCEPTION 'Assessment label round-trip failed';
            END IF;
        END $$;
    """)
    op.execute(GUARDS)
    op.drop_column('assessment_questions', 'knowledge_points')


def downgrade():
    op.execute("LOCK TABLE assessment_questions, assessment_question_topics IN ACCESS EXCLUSIVE MODE")
    op.execute("ALTER TABLE assessment_questions ADD COLUMN knowledge_points jsonb")
    op.execute("""
        UPDATE assessment_questions q SET knowledge_points = coalesce(
            (SELECT jsonb_agg(label_snapshot ORDER BY position) FROM assessment_question_topics
             WHERE question_id=q.id), '[]'::jsonb)
    """)
    op.alter_column('assessment_questions', 'knowledge_points', nullable=False)
    op.execute("DROP TRIGGER trg_assessment_topic_task ON study_tasks")
    op.execute("DROP TRIGGER trg_assessment_topic_question ON assessment_questions")
    op.execute("DROP TRIGGER trg_assessment_topic_point ON knowledge_points")
    op.execute("DROP FUNCTION public.check_assessment_topic_parent()")
    op.drop_table('assessment_question_topics')
    op.execute("DROP FUNCTION public.check_assessment_topic()")
    op.execute("DROP FUNCTION public.assessment_topic_id(integer, text)")
