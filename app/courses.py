import json

from fastapi import HTTPException
from sqlalchemy import select, text
from .models import Course, KnowledgePoint, User
from .course_defaults import (
    DEFAULT_COURSE_NAME, DEFAULT_COURSE_DESCRIPTION, DEFAULT_KNOWLEDGE_POINTS,
)


def uses_preset_catalog(db, course_id):
    # Numbered rows identify the built-in course even after the user renames it.
    numbered = select(KnowledgePoint.id).where(
        KnowledgePoint.course_id == course_id, KnowledgePoint.catalog_number.is_not(None))
    return db.scalar(select(numbered.exists()))


def share_preset_contents(db, details):
    data = [dict(fields, position=position) for position, fields in enumerate(details)]
    return db.scalars(text('''
        WITH incoming AS (
            SELECT position, chapter, aliases, description,
                   encode(sha256(convert_to(jsonb_build_array(chapter, aliases, description)::text, 'UTF8')), 'hex') AS id
            FROM jsonb_to_recordset(CAST(:data AS jsonb))
                 AS fields(position integer, chapter text, aliases jsonb, description text)
        ), stored AS (
            INSERT INTO preset_knowledge_contents (id, chapter, aliases, description)
            SELECT DISTINCT id, chapter, aliases, description FROM incoming ORDER BY id
            ON CONFLICT (id) DO NOTHING
        )
        SELECT id FROM incoming ORDER BY position
    '''), {'data': json.dumps(data, ensure_ascii=False)}).all()


def add_preset_points(db, course):
    contents = share_preset_contents(db, [entry.fields() for entry in DEFAULT_KNOWLEDGE_POINTS])
    points = [KnowledgePoint(course_id=course.id, catalog_number=entry.number, name=entry.name, preset_content_id=content)
              for entry, content in zip(DEFAULT_KNOWLEDGE_POINTS, contents, strict=True)]
    db.add_all(points)
    db.flush()
    return points


def ensure_default_course(db, user):
    """Initialize a course-less account in the caller's transaction.

    Existing courses, including renamed/custom courses, are left untouched.
    The user lock serializes two simultaneous logins before their second check.
    No conversations, messages, questions or attempts are generated here.
    """
    query = select(Course).where(Course.user_id == user.id).order_by(Course.id).limit(1)
    course = db.scalar(query)
    if course is not None:
        return course
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    course = db.scalar(query)
    if course is not None:
        return course
    course = Course(user_id=user.id, name=DEFAULT_COURSE_NAME,
                    description=DEFAULT_COURSE_DESCRIPTION)
    db.add(course)
    db.flush()
    add_preset_points(db, course)
    return course


def own_course(db, user, course_id=None):
    query = select(Course).where(Course.user_id == user.id)
    if course_id is not None:
        query = query.where(Course.id == course_id)
    course = db.scalar(query.order_by(Course.id).limit(1))
    if not course:
        raise HTTPException(404, '课程不存在，请先创建课程')
    return course
