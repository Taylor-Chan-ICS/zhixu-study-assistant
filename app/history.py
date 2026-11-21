from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from sqlalchemy import select, or_, and_
from .models import Message, Conversation, KnowledgePoint, MessageKnowledgePoint

TZ = ZoneInfo('Asia/Shanghai')

def last_week(clock=None):
    clock = (clock or datetime.now(TZ)).astimezone(TZ)
    end = clock.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=clock.weekday())
    return end - timedelta(days=7), end - timedelta(microseconds=1)

def valid_tags(db, course_id, ids):
    ids = set(ids)
    actual = set(db.scalars(select(KnowledgePoint.id).where(KnowledgePoint.course_id == course_id, KnowledgePoint.id.in_(ids))).all())
    if ids != actual:
        raise HTTPException(422, '含有无效或其他课程的知识点')
    return sorted(ids)

def match_tags(db, course_id, text):
    text = text.casefold()
    return [p.id for p in db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)).all()
            if any(s.casefold() in text for s in [p.name] + p.aliases)]

def history_query(db, user_id, course_id, args, cutoff=None):
    if args.start_time and args.end_time and args.start_time > args.end_time:
        raise HTTPException(422, '开始时间不能晚于结束时间')
    ids = valid_tags(db, course_id, args.knowledge_point_ids)
    q = select(Message).join(Conversation).where(
        Conversation.user_id == user_id, Conversation.course_id == course_id, Message.status == 'success')
    if args.start_time:
        q = q.where(Message.created_at >= args.start_time)
    if args.end_time:
        q = q.where(Message.created_at <= args.end_time)
    if args.keyword:
        q = q.where(Message.content.contains(args.keyword, autoescape=True))
    if ids:
        q = q.where(Message.id.in_(select(MessageKnowledgePoint.message_id).where(MessageKnowledgePoint.knowledge_point_id.in_(ids))))
    if cutoff:
        q = q.where(or_(Message.created_at < cutoff.created_at, and_(Message.created_at == cutoff.created_at, Message.id < cutoff.id)))
    return q.order_by(Message.created_at.desc(), Message.id.desc())
