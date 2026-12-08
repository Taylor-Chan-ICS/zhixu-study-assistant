"""Store each daily plan once per privately owned course."""
from alembic import op

revision = '026_course_plan_key'
down_revision = '025_textbook_knowledge_links'
branch_labels = None
depends_on = None


def upgrade():
    # Keep the preflight and key replacement in the same PostgreSQL transaction.
    op.execute("LOCK TABLE growth_course_plans IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM growth_course_plans
                GROUP BY course_id, day HAVING count(*) > 1
            ) THEN
                RAISE EXCEPTION 'Duplicate daily plans for a course and day; reconcile them before migrating';
            END IF;
            IF EXISTS (
                SELECT 1 FROM growth_course_plans p
                JOIN courses c ON c.id = p.course_id
                WHERE p.user_id <> c.user_id
            ) THEN
                RAISE EXCEPTION 'Daily plan owner differs from course owner; reconcile before migrating';
            END IF;
        END
        $$;
    """)
    op.execute("""
        ALTER TABLE growth_course_plans
            DROP CONSTRAINT growth_course_plans_pkey,
            DROP COLUMN user_id,
            ADD PRIMARY KEY (course_id, day)
    """)


def downgrade():
    op.execute("ALTER TABLE growth_course_plans ADD COLUMN user_id integer REFERENCES users(id) ON DELETE CASCADE")
    op.execute("""
        UPDATE growth_course_plans p SET user_id = c.user_id
        FROM courses c WHERE c.id = p.course_id
    """)
    op.execute("""
        ALTER TABLE growth_course_plans
            DROP CONSTRAINT growth_course_plans_pkey,
            ALTER COLUMN user_id SET NOT NULL,
            ADD PRIMARY KEY (course_id, user_id, day)
    """)
