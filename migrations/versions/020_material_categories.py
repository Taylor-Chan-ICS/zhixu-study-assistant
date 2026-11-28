"""Persist material categories and add durable classification jobs."""
from alembic import op
import sqlalchemy as sa

revision = '020_material_categories'
down_revision = '019_integrate_practice_growth'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('materials', sa.Column('category', sa.String(16)))
    op.add_column('materials', sa.Column('category_source', sa.String(16), server_default='rule', nullable=False))
    op.add_column('materials', sa.Column('classification_request_id', sa.String(80)))
    op.create_check_constraint('materials_category_check', 'materials',
                               "category IN ('slides','classwork','lab','textbook','other')")
    op.create_check_constraint('materials_category_source_check', 'materials',
                               "category_source IN ('rule','ai','manual') AND (category_source = 'rule' OR category IS NOT NULL)")
    op.drop_constraint('study_tasks_kind_check', 'study_tasks', type_='check')
    op.create_check_constraint('study_tasks_kind_check', 'study_tasks',
                               "kind IN ('material','memory','quiz','classify') AND (kind <> 'classify' OR material_id IS NOT NULL)")


def downgrade():
    op.execute("DELETE FROM study_tasks WHERE kind = 'classify'")
    op.drop_constraint('study_tasks_kind_check', 'study_tasks', type_='check')
    op.create_check_constraint('study_tasks_kind_check', 'study_tasks', "kind IN ('material','memory','quiz')")
    op.drop_constraint('materials_category_source_check', 'materials', type_='check')
    op.drop_constraint('materials_category_check', 'materials', type_='check')
    for column in ('classification_request_id', 'category_source', 'category'):
        op.drop_column('materials', column)
