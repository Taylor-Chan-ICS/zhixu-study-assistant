"""Add chat_attachments for files uploaded alongside learning questions."""
from alembic import op
import sqlalchemy as sa


revision = '010'
down_revision = '009'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'chat_attachments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('conversation_id', sa.Integer(),
                  sa.ForeignKey('conversations.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('message_id', sa.Integer(),
                  sa.ForeignKey('messages.id', ondelete='CASCADE'),
                  nullable=True),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('storage_key', sa.String(length=80), nullable=False),
        sa.Column('checksum', sa.String(length=64), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('size > 0', name='ck_chat_attachment_size'),
        sa.UniqueConstraint('storage_key', name='uq_chat_attachment_storage_key'),
    )
    op.create_index('ix_chat_attachments_conversation_id', 'chat_attachments', ['conversation_id'])
    op.create_index('ix_chat_attachments_message_id', 'chat_attachments', ['message_id'])


def downgrade():
    op.drop_index('ix_chat_attachments_message_id', table_name='chat_attachments')
    op.drop_index('ix_chat_attachments_conversation_id', table_name='chat_attachments')
    op.drop_table('chat_attachments')
