"""Combine the ownership, workflow, knowledge, and assessment changes."""

revision = '028_normalize_study_schema'
down_revision = (
    '027_normalize_assessment_results',
    '027_normalize_course_ownership',
    '027_normalize_knowledge_sources',
    '027_normalize_workflow_scope',
)
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
