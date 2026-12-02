from fastapi import HTTPException
from sqlalchemy import select
from .models import Course, KnowledgePoint, User
from .course_defaults import (
    DEFAULT_COURSE_NAME, DEFAULT_COURSE_DESCRIPTION, DEFAULT_KNOWLEDGE_POINTS,
)


def uses_preset_catalog(db, course_id):
    # Numbered rows identify the built-in course even after the user renames it.
    numbered = select(KnowledgePoint.id).where(
        KnowledgePoint.course_id == course_id, KnowledgePoint.catalog_number.is_not(None))
    return db.scalar(select(numbered.exists()))


def add_preset_points(db, course):
    points = [KnowledgePoint(course_id=course.id, **entry.fields()) for entry in DEFAULT_KNOWLEDGE_POINTS]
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
