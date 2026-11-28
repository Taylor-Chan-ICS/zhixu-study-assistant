"""Store textbook outline jobs in the study task queue."""
from alembic import op


revision = '021_textbook_outline_tasks'
down_revision = '020_material_categories'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint('study_tasks_kind_check', 'study_tasks', type_='check')
    op.create_check_constraint(
        'study_tasks_kind_check', 'study_tasks',
        "kind IN ('material','memory','quiz','classify','book_outline') "
        "AND (kind NOT IN ('classify','book_outline') OR material_id IS NOT NULL)",
    )


def downgrade():
    op.execute("DELETE FROM study_tasks WHERE kind = 'book_outline'")
    op.drop_constraint('study_tasks_kind_check', 'study_tasks', type_='check')
    op.create_check_constraint(
        'study_tasks_kind_check', 'study_tasks',
        "kind IN ('material','memory','quiz','classify') AND (kind <> 'classify' OR material_id IS NOT NULL)",
    )
