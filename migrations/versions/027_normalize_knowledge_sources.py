"""Share built-in descriptions and preserve one copy of each evidence source."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '027_normalize_knowledge_sources'
down_revision = '026_course_plan_key'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('LOCK TABLE knowledge_points, knowledge_evidence IN ACCESS EXCLUSIVE MODE')
    op.create_table('preset_knowledge_contents',
        sa.Column('id', sa.String(64), primary_key=True),
        sa.Column('chapter', sa.String(100), nullable=False),
        sa.Column('aliases', JSONB, nullable=False),
        sa.Column('description', sa.Text(), nullable=False))
    op.add_column('knowledge_points', sa.Column('preset_content_id', sa.String(64)))
    op.create_foreign_key('fk_knowledge_point_preset_content', 'knowledge_points', 'preset_knowledge_contents',
                          ['preset_content_id'], ['id'], ondelete='RESTRICT')
    for field in ('chapter', 'aliases', 'description'):
        op.alter_column('knowledge_points', field, new_column_name=f'local_{field}', nullable=True)
    op.execute("""
        INSERT INTO preset_knowledge_contents (id, chapter, aliases, description)
        SELECT DISTINCT encode(sha256(convert_to(jsonb_build_array(local_chapter, local_aliases,
                    local_description)::text, 'UTF8')), 'hex'), local_chapter, local_aliases, local_description
        FROM knowledge_points WHERE catalog_number IS NOT NULL;

        UPDATE knowledge_points
        SET preset_content_id = encode(sha256(convert_to(jsonb_build_array(local_chapter,
                local_aliases, local_description)::text, 'UTF8')), 'hex'),
            local_chapter = NULL, local_aliases = NULL, local_description = NULL
        WHERE catalog_number IS NOT NULL;
    """)
    op.create_check_constraint('ck_knowledge_point_content', 'knowledge_points',
        '(catalog_number IS NULL AND preset_content_id IS NULL AND local_chapter IS NOT NULL '
        'AND local_aliases IS NOT NULL AND local_description IS NOT NULL) OR '
        '(catalog_number IS NOT NULL AND preset_content_id IS NOT NULL AND local_chapter IS NULL '
        'AND local_aliases IS NULL AND local_description IS NULL)')

    op.create_table('knowledge_evidence_sources',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('task_id', sa.Integer(), sa.ForeignKey('study_tasks.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('message_id', sa.Integer(), sa.ForeignKey('messages.id', ondelete='SET NULL')),
        sa.Column('chunk_id', sa.Integer(), sa.ForeignKey('material_chunks.id', ondelete='RESTRICT')),
        sa.Column('source_snapshot', sa.Text(), nullable=False))
    op.create_index('ix_knowledge_evidence_sources_task_id', 'knowledge_evidence_sources', ['task_id'])
    op.create_index('ix_knowledge_evidence_sources_chunk_id', 'knowledge_evidence_sources', ['chunk_id'])
    op.add_column('knowledge_evidence', sa.Column('source_id', sa.Integer()))
    op.execute('DROP TRIGGER trg_evidence_scope ON knowledge_evidence')
    op.execute("""
        WITH snapshot_keys AS (
            SELECT id AS evidence_id, min(id) OVER (PARTITION BY task_id, message_id, chunk_id, source_snapshot)
                AS source_id, task_id, message_id, chunk_id, source_snapshot
            FROM knowledge_evidence
        ), stored AS (
            INSERT INTO knowledge_evidence_sources (id, task_id, message_id, chunk_id, source_snapshot)
            SELECT source_id, task_id, message_id, chunk_id, source_snapshot FROM snapshot_keys
            WHERE evidence_id = source_id
        )
        UPDATE knowledge_evidence e SET source_id = k.source_id
        FROM snapshot_keys k WHERE k.evidence_id = e.id;

        SELECT setval(pg_get_serial_sequence('knowledge_evidence_sources', 'id'),
                      coalesce(max(id), 1), max(id) IS NOT NULL)
        FROM knowledge_evidence_sources;
    """)
    op.alter_column('knowledge_evidence', 'source_id', nullable=False)
    op.create_foreign_key('fk_knowledge_evidence_source', 'knowledge_evidence', 'knowledge_evidence_sources',
                          ['source_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_knowledge_evidence_source_id', 'knowledge_evidence', ['source_id'])
    for field in ('task_id', 'message_id', 'chunk_id', 'source_snapshot'):
        op.drop_column('knowledge_evidence', field)
    op.execute("""
        CREATE FUNCTION check_knowledge_evidence_scope() RETURNS trigger
        LANGUAGE plpgsql SET search_path TO public, pg_temp AS $$
        DECLARE cid integer;
        BEGIN
          IF TG_TABLE_NAME = 'knowledge_evidence_sources' THEN
            SELECT course_id INTO cid FROM study_tasks WHERE id=NEW.task_id;
            IF (NEW.chunk_id IS NOT NULL AND NOT EXISTS(
                    SELECT 1 FROM material_chunks c JOIN materials m ON m.id=c.material_id
                    WHERE c.id=NEW.chunk_id AND m.course_id=cid))
                OR (NEW.message_id IS NOT NULL AND NOT EXISTS(
                    SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id
                    WHERE m.id=NEW.message_id AND c.course_id=cid))
                OR (TG_OP='UPDATE' AND EXISTS(
                    SELECT 1 FROM knowledge_evidence e JOIN knowledge_points p ON p.id=e.knowledge_point_id
                    WHERE e.source_id=NEW.id AND p.course_id<>cid)) THEN
                RAISE EXCEPTION 'Evidence source course mismatch' USING ERRCODE='23514';
            END IF;
          ELSIF NOT EXISTS (
            SELECT 1 FROM knowledge_evidence_sources s JOIN study_tasks t ON t.id=s.task_id
            JOIN knowledge_points p ON p.course_id=t.course_id
            WHERE s.id=NEW.source_id AND p.id=NEW.knowledge_point_id
          ) THEN
            RAISE EXCEPTION 'Evidence source course mismatch' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END $$;

        CREATE TRIGGER trg_knowledge_evidence_scope BEFORE INSERT OR UPDATE ON knowledge_evidence
        FOR EACH ROW EXECUTE FUNCTION check_knowledge_evidence_scope();
        CREATE TRIGGER trg_knowledge_evidence_source_scope BEFORE INSERT OR UPDATE ON knowledge_evidence_sources
        FOR EACH ROW EXECUTE FUNCTION check_knowledge_evidence_scope();
    """)


def downgrade():
    op.execute('LOCK TABLE knowledge_points, knowledge_evidence, knowledge_evidence_sources IN ACCESS EXCLUSIVE MODE')
    op.execute("""
        DROP TRIGGER trg_knowledge_evidence_scope ON knowledge_evidence;
        DROP TRIGGER trg_knowledge_evidence_source_scope ON knowledge_evidence_sources;
        DROP FUNCTION check_knowledge_evidence_scope();
    """)
    for field in ('task_id', 'message_id', 'chunk_id'):
        op.add_column('knowledge_evidence', sa.Column(field, sa.Integer()))
    op.add_column('knowledge_evidence', sa.Column('source_snapshot', sa.Text()))
    op.execute("""
        UPDATE knowledge_evidence e SET task_id=s.task_id, message_id=s.message_id, chunk_id=s.chunk_id,
                                         source_snapshot=s.source_snapshot
        FROM knowledge_evidence_sources s WHERE s.id=e.source_id;
    """)
    op.alter_column('knowledge_evidence', 'task_id', nullable=False)
    op.alter_column('knowledge_evidence', 'source_snapshot', nullable=False)
    for field, table, ondelete in (('task_id', 'study_tasks', 'RESTRICT'),
                                    ('message_id', 'messages', 'SET NULL'),
                                    ('chunk_id', 'material_chunks', 'RESTRICT')):
        op.create_foreign_key(f'knowledge_evidence_{field}_fkey', 'knowledge_evidence', table,
                              [field], ['id'], ondelete=ondelete)
    op.create_index('ix_knowledge_evidence_task_id', 'knowledge_evidence', ['task_id'])
    op.drop_column('knowledge_evidence', 'source_id')
    op.drop_table('knowledge_evidence_sources')
    op.execute("""
        CREATE TRIGGER trg_evidence_scope BEFORE INSERT OR UPDATE ON knowledge_evidence
        FOR EACH ROW EXECUTE FUNCTION check_study_scope();
    """)

    op.drop_constraint('ck_knowledge_point_content', 'knowledge_points', type_='check')
    op.execute("""
        UPDATE knowledge_points p SET local_chapter=t.chapter, local_aliases=t.aliases,
                                      local_description=t.description
        FROM preset_knowledge_contents t WHERE p.preset_content_id=t.id;
    """)
    op.drop_column('knowledge_points', 'preset_content_id')
    op.drop_table('preset_knowledge_contents')
    for field in ('chapter', 'aliases', 'description'):
        op.alter_column('knowledge_points', f'local_{field}', new_column_name=field, nullable=False)
