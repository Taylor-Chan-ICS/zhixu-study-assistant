"""Share textbook topics with the conversation and memory catalogue."""

import re
import unicodedata
from pathlib import Path

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from .models import Conversation, KnowledgeEvidence, KnowledgePoint, Message, MessageKnowledgePoint, StudyTask


IGNORED_PUNCTUATION = '\u002d\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uff0d·・ \t\r\n\u3000'
TRANSLATION = str.maketrans('', '', IGNORED_PUNCTUATION)
TOPIC_VARIANT = re.compile(r'(.{5,}?)(?:的(?:基本假设|基本框架|政策效应|均衡条件|定义|应用|图形)|基本模型图|模型示意图)$')
MODEL_VARIANT = re.compile(r'(.{5,}?)(?:基本|标准|一般)?模型$')


def normalized(text):
    return unicodedata.normalize('NFKC', text).casefold().translate(TRANSLATION)


def labels(point):
    for name in (point.name, *(point.aliases or [])):
        term = normalized(name)
        if len(term) < 2:
            continue
        yield term
        if variant := TOPIC_VARIANT.fullmatch(term):
            yield variant[1]


def exact_score(point, text):
    plain = unicodedata.normalize('NFKC', text).casefold()
    compact = plain.translate(TRANSLATION)
    scores = []
    for term in labels(point):
        if term.isascii():
            continue
        if term in compact:
            scores.append(len(term))
        elif (model := MODEL_VARIANT.fullmatch(term)) and re.search(
            re.escape(model[1]) + r'(?:基本|标准|一般)?模型', compact
        ):
            scores.append(len(term))
    for label in (point.name, *(point.aliases or [])):
        if not label.isascii():
            continue
        words = re.findall(r'[a-z0-9]+', label.casefold())
        phrase = r'[\s\-‐‑‒–—―−]*'.join(words)
        if len(phrase) >= 2 and re.search(rf'(?<![a-z0-9]){phrase}(?![a-z0-9])', plain):
            scores.append(sum(map(len, words)))
    return max(scores, default=0)


def term_fragments(text):
    fragments = set(re.findall(r'[a-z0-9]{2,}', text))
    for group in re.findall(r'[\u3400-\u9fff]+', text):
        fragments.update(group[index:index+2] for index in range(len(group) - 1))
    return fragments


def rank_points(points, question, previous=''):
    fragments = term_fragments(normalized(question))

    def score(point):
        terms = set().union(*(term_fragments(term) for term in labels(point)))
        details = term_fragments(normalized(point.chapter + ' ' + point.description[:300]))
        return (-exact_score(point, question), -len(terms & fragments), -len(details & fragments),
                -exact_score(point, previous), point.id)

    return sorted(points, key=score)


def automatic_ids(points, question, answer='', selected=()):
    explicit = sorted(((exact_score(point, question), point.id) for point in points), reverse=True)
    ids = [point_id for score, point_id in explicit if score]
    available = {point.id for point in points}
    ids.extend(point_id for point_id in selected if point_id in available)
    if not ids and answer:
        matches = sorted(((exact_score(point, answer), point.id) for point in points), reverse=True)
        ids.extend(point_id for score, point_id in matches if score >= 3)
    return list(dict.fromkeys(ids))[:6]


def active_points(db, course_id, points=None):
    """Use the same selected book as knowledge organization for custom courses."""
    from .study_api import course_textbook

    if points is None:
        points = db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)
                            .order_by(KnowledgePoint.id)).all()
    if any(point.catalog_number is not None for point in points):
        return points
    book = course_textbook(db, course_id)
    if book is None:
        courseware_ids = set(db.scalars(select(KnowledgeEvidence.knowledge_point_id).join(StudyTask)
                            .where(StudyTask.course_id == course_id, StudyTask.kind == 'material')))
        return [point for point in points if not point.textbook_generated or point.manually_edited
                or point.id in courseware_ids]
    kind = 'book_notes' if Path(book[1]).suffix.lower() == '.pdf' else 'material'
    supported_ids = set(db.scalars(select(KnowledgeEvidence.knowledge_point_id).join(StudyTask)
                        .where(StudyTask.material_id == book[0].id, StudyTask.kind == kind)))
    return [point for point in points if point.manually_edited or point.id in supported_ids]


def index_textbook_points(db, task, result):
    """Link saved cards once per task and reuse existing IDs for the same topic."""
    units = list(result.get('units', []))
    if current := result.get('current_unit'):
        units.append(current)
    if not any(unit.get('points') for unit in units):
        return []
    catalog = db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id == task.course_id)
                         .order_by(KnowledgePoint.id)).all()
    by_name = {}
    for point in catalog:
        for alias in point.aliases or []:
            by_name.setdefault(normalized(alias), point)
    by_name.update({normalized(point.name): point for point in catalog})
    linked = set(db.scalars(select(KnowledgeEvidence.knowledge_point_id)
                            .where(KnowledgeEvidence.task_id == task.id)))
    chapter = result.get('chapter_title') or units[0].get('title', '教材知识点')
    added = []
    for unit in units:
        for note in unit.get('points', []):
            key = normalized(note['name'])
            point = by_name.get(key)
            if point is None:
                point = KnowledgePoint(course_id=task.course_id, name=note['name'], chapter=chapter[:100],
                                       description=note['description'], aliases=[], textbook_generated=True)
                db.add(point)
                db.flush()
                by_name[key] = point
            if point.id not in linked:
                db.add(KnowledgeEvidence(knowledge_point_id=point.id, task_id=task.id,
                                         source_snapshot=note['description'], keywords=[]))
                linked.add(point.id)
                added.append(point)
    return added


def backfill_message_points(db, course_id, points):
    """Recover explicit topic matches in saved Q&A without rerunning the model."""
    terms = set()
    for point in points:
        for term in labels(point):
            if len(term) >= 3:
                terms.add(term)
            if model := MODEL_VARIANT.fullmatch(term):
                terms.add(model[1])
    if not terms:
        return
    question, answer = aliased(Message), aliased(Message)

    def matches(message):
        content = func.translate(func.lower(message.content), IGNORED_PUNCTUATION, '')
        return or_(*(content.contains(term, autoescape=True) for term in sorted(terms)))

    def missing_tags(message):
        tags = exists().where(MessageKnowledgePoint.message_id == message.id)
        manual = func.coalesce(message.tool_trace.contains([{'tool': 'manual_tags'}]), False)
        return and_(~tags, ~manual)

    question_missing, answer_missing = missing_tags(question), missing_tags(answer)
    pairs = db.execute(select(question, answer, question_missing, answer_missing)
                       .join(Conversation, question.conversation_id == Conversation.id)
                       .join(answer, and_(answer.reply_to_id == question.id,
                                          answer.conversation_id == question.conversation_id))
                       .where(Conversation.course_id == course_id, question.role == 'user',
                              answer.role == 'assistant', question.status == 'success', answer.status == 'success',
                              or_(question_missing, answer_missing), or_(matches(question), matches(answer))))
    rows = []
    for q, a, add_question, add_answer in pairs:
        if any(entry.get('tool') in {'assessment', 'search_history', 'learning_recommendation'}
               for entry in a.tool_trace or []):
            continue
        ids = automatic_ids(points, q.content, a.content)
        for message, missing in ((q, add_question), (a, add_answer)):
            if missing:
                rows.extend({'message_id': message.id, 'knowledge_point_id': point_id, 'source': 'ai'} for point_id in ids)
    for index in range(0, len(rows), 500):
        db.execute(insert(MessageKnowledgePoint).values(rows[index:index+500]).on_conflict_do_nothing())
