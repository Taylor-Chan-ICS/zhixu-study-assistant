"""Replace the database course's old topic directory with its numbered syllabus."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, registry

from app.course_defaults import DEFAULT_COURSE_NAME, DEFAULT_KNOWLEDGE_POINTS

revision = '007'
down_revision = '006'
branch_labels = None
depends_on = None


def replace_directory(db, course_id, models):
    KnowledgePoint, KnowledgeEvidence, MessageKnowledgePoint, QuestionKnowledgePoint, Question = models
    old = db.scalars(sa.select(KnowledgePoint).where(
        KnowledgePoint.course_id == course_id).order_by(KnowledgePoint.id)).all()
    by_name = {point.name.casefold(): point for point in old}
    targets = {}
    kept = set()
    for entry in DEFAULT_KNOWLEDGE_POINTS:
        fields = entry.fields()
        terms = [entry.name] + fields['aliases']
        # Prefer an existing canonical name, then reuse the ID of an old topic.
        matches = [by_name[t.casefold()] for t in terms if t.casefold() in by_name]
        if matches:
            point = matches[0]
            kept.add(point.id)
            for key, value in fields.items():
                setattr(point, key, value)
            point.manually_edited = False
        else:
            point = KnowledgePoint(course_id=course_id, **fields)
            db.add(point)
        for term in terms:
            targets[term.casefold()] = point
    db.flush()
    for point in old:
        if point.id in kept:
            continue
        target = targets.get(point.name.casefold())
        for model, owner in ((MessageKnowledgePoint, 'message_id'), (QuestionKnowledgePoint, 'question_id')):
            table = model.__table__
            condition = table.c.knowledge_point_id == point.id
            if target:
                copy = insert(table).from_select(
                    [owner, 'knowledge_point_id', 'source'],
                    sa.select(table.c[owner], sa.literal(target.id), table.c.source).where(condition))
                db.execute(copy.on_conflict_do_update(index_elements=[owner, 'knowledge_point_id'],
                           set_={'source': 'manual'}, where=copy.excluded.source == 'manual'))
            db.execute(table.delete().where(condition))
        evidence = KnowledgeEvidence.__table__
        condition = evidence.c.knowledge_point_id == point.id
        if target:
            db.execute(evidence.update().where(condition).values(knowledge_point_id=target.id))
        else:
            db.execute(evidence.delete().where(condition))
        db.delete(point)
    # The old data-update tag covered INSERT, UPDATE and DELETE together.
    dml = targets['sql 数据更新']
    links = db.scalars(sa.select(QuestionKnowledgePoint).where(
        QuestionKnowledgePoint.knowledge_point_id == dml.id)).all()
    for link in links:
        stem = db.get(Question, link.question_id).stem
        operations = [name for word, name in [('插入', '插入数据'), ('改为', '修改数据'), ('删除', '删除数据')] if word in stem]
        if len(operations) == 1:
            target_id = targets[operations[0]].id
            if not db.get(QuestionKnowledgePoint, (link.question_id, target_id)):
                link.knowledge_point_id = target_id
            else:
                db.delete(link)
    db.flush()


def upgrade():
    op.add_column('knowledge_points', sa.Column('catalog_number', sa.Integer()))
    op.create_unique_constraint('uq_course_catalog_number', 'knowledge_points', ['course_id', 'catalog_number'])
    with Session(op.get_bind()) as db, db.begin():
        # This revision must use the columns visible at 007, before later models add or move fields.
        mapper = registry()
        def version_table(name):
            return sa.Table(name, mapper.metadata, autoload_with=db.connection(), resolve_fks=False)

        models = []
        for table in ('knowledge_points', 'knowledge_evidence', 'message_knowledge_points',
                      'question_knowledge_points', 'questions'):
            model = type(table.title().replace('_', ''), (), {})
            mapper.map_imperatively(model, version_table(table))
            models.append(model)
        course = version_table('courses')
        courses = db.scalars(sa.select(course.c.id).where(course.c.name == DEFAULT_COURSE_NAME)
                             .order_by(course.c.id).with_for_update()).all()
        for course_id in courses:
            replace_directory(db, course_id, models)


def downgrade():
    # A data replacement cannot reconstruct user-specific old labels from the new directory.
    raise RuntimeError('精确还原旧知识目录和旧标签关联需要恢复迁移前备份。')
