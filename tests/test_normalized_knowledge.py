from sqlalchemy import select

from app import study
from app.models import (Course, KnowledgeEvidence, KnowledgePoint, Material, MaterialChunk,
                        StudyTask, User)


def test_preset_points_share_content_across_private_courses(db):
    points = db.scalars(select(KnowledgePoint).join(Course).join(User).where(
        User.login_name.in_(['demo_a', 'demo_b']), KnowledgePoint.catalog_number == 110)).all()

    assert len(points) == 2
    first, second = points
    assert first.id != second.id
    assert first.course_id != second.course_id
    assert first.preset_content_id == second.preset_content_id
    assert first.chapter == second.chapter
    assert first.description == second.description
    assert '3NF' in first.aliases
    assert first.local_description is None


def test_study_evidence_reuses_a_snapshot_without_merging_topic_links(db):
    owner = db.scalar(select(User).where(User.login_name == 'demo_a'))
    course = Course(user_id=owner.id, name='资料归一化测试')
    db.add(course)
    db.flush()
    material = Material(course_id=course.id, filename='unit.txt', storage_key='nf-knowledge-test',
                        checksum='0' * 64, size=12)
    db.add(material)
    db.flush()
    chunk = MaterialChunk(material_id=material.id, position=0, location='第 1 节', content='片段正文')
    task = StudyTask(course_id=course.id, kind='material', mode='mock', request_id='nf-knowledge-test',
                     material_id=material.id)
    db.add_all([chunk, task])
    db.flush()

    source_id = f'c{chunk.id}'
    points = [dict(name=name, chapter='单元一', description='知识点说明', keywords=[name], source_ids=[source_id])
              for name in ('概念甲', '概念乙')]
    study.save_evidence(db, task, [{'points': points}], {source_id: {'chunk_id': chunk.id, 'content': chunk.content}})
    db.flush()

    links = db.scalars(select(KnowledgeEvidence).where(KnowledgeEvidence.task_id == task.id)).all()
    assert len(links) == 2
    assert len({link.knowledge_point_id for link in links}) == 2
    assert len({link.source_id for link in links}) == 1
    assert [link.source_snapshot for link in links] == ['片段正文', '片段正文']
