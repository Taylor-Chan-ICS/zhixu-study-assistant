"""Join textbook and growth migration branches."""

revision = "024_merge_growth_textbook"
down_revision = ("022_textbook_notes", "023_growth_shared_todos")
branch_labels = None
depends_on = None

def upgrade():
    pass

def downgrade():
    pass
