"""Share textbook topics with the conversation and memory catalogue."""

import re
import unicodedata
from pathlib import Path

from sqlalchemy import and_, delete, exists, func, or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from .models import (Conversation, KnowledgeEvidence, KnowledgeEvidenceSource, KnowledgePoint,
                     Message, MessageKnowledgePoint, StudyTask)


IGNORED_PUNCTUATION = '\u002d\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uff0d·・ \t\r\n\u3000'
TRANSLATION = str.maketrans('', '', IGNORED_PUNCTUATION)
TOPIC_VARIANT = re.compile(
    r'(.{3,}?)(?:的(?:基本假设|基本框架|政策效应|均衡条件|定义|概念|分类|应用|图形)(?:与分类)?|基本模型图|模型示意图)$'
)
MODEL_VARIANT = re.compile(r'(.{5,}?)(?:基本|标准|一般)?模型$')
MODEL_TOPIC = re.compile(r'([\u3400-\u9fff]{5,24}?)(?:基本|标准|一般)?模型')
MAX_MESSAGE_POINTS = 5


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


def model_topics(point):
    for match in MODEL_TOPIC.finditer(normalized(point.name)):
        subject = re.split('[的与和]', match[1])[-1]
        if len(subject) >= 5:
            yield subject


def mentions_model(term, text):
    return re.search(re.escape(term) + r'(?:基本|标准|一般)?模型', text) is not None


def subject_score(point, text):
    title = normalized(point.name)
    best = 0
    for term in model_topics(point):
        if not mentions_model(term, text):
            continue
        prefix = title.partition(term)[0]
        if prefix:
            qualifier = re.sub(r'^(?:纳入|考虑|引入|加入)|(?:下的|中的|下|的)$', '', prefix)
            if qualifier and qualifier not in text:
                continue
        best = max(best, len(term) + 2)
    return best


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
    compact = normalized(question)
    fragments = term_fragments(compact)

    def score(point):
        terms = set().union(*(term_fragments(term) for term in labels(point)))
        details = term_fragments(normalized(point.chapter + ' ' + point.description[:300]))
        return (-max(exact_score(point, question), subject_score(point, compact)), -len(terms & fragments), -len(details & fragments),
                -exact_score(point, previous), point.id)

    return sorted(points, key=score)


def selected_ids(points, question, answer, selected):
    """Keep the model's relevance decision, including an empty selection."""
    available = {point.id: point for point in points}
    compact = normalized(question + '\n' + answer)
    ids = []
    for point_id in dict.fromkeys(selected):
        point = available.get(point_id)
        if point is None:
            continue
        if not subject_score(point, compact) and any(mentions_model(topic, compact) for topic in model_topics(point)):
            continue
        ids.append(point_id)
        if len(ids) == MAX_MESSAGE_POINTS:
            break
    return ids


def automatic_ids(points, question, answer=''):
    """Match explicit terms for local diagrams and legacy messages without AI."""
    explicit = {point.id: exact_score(point, question) for point in points}
    ids = sorted((point_id for point_id, score in explicit.items() if score >= 3),
                 key=lambda point_id: -explicit[point_id])
    available = {point.id: point for point in points}
    compact = normalized(question + '\n' + answer)
    fragments = term_fragments(compact)
    candidates = []
    for point in points:
        subject = subject_score(point, compact)
        if not subject or point.id in ids:
            continue
        title = term_fragments(normalized(point.name))
        supporting = term_fragments(normalized(point.description[:400]))
        candidates.append((subject, len(fragments & title), len(fragments & supporting), point.id))
    if candidates and not any(subject_score(available[point_id], compact) for point_id in ids):
        ids.insert(0, max(candidates)[-1])
    if any(subject_score(available[point_id], compact) for point_id in ids):
        ids = [point_id for point_id in ids if len(normalized(available[point_id].name)) > 3
               or explicit[point_id] >= 3]
    return list(dict.fromkeys(ids))[:MAX_MESSAGE_POINTS]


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
        courseware_ids = set(db.scalars(select(KnowledgeEvidence.knowledge_point_id).join(KnowledgeEvidenceSource).join(StudyTask)
                            .where(StudyTask.course_id == course_id, StudyTask.kind == 'material')))
        return [point for point in points if not point.textbook_generated or point.manually_edited
                or point.id in courseware_ids]
    kind = 'book_notes' if Path(book[1]).suffix.lower() == '.pdf' else 'material'
    supported_ids = set(db.scalars(select(KnowledgeEvidence.knowledge_point_id).join(KnowledgeEvidenceSource).join(StudyTask)
                        .where(StudyTask.material_id == book[0].id, StudyTask.kind == kind)))
    return [point for point in points if point.manually_edited or point.id in supported_ids]


def index_textbook_points(db, task, result, *, refresh_existing=False):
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
    linked = set(db.scalars(select(KnowledgeEvidence.knowledge_point_id).join(KnowledgeEvidenceSource)
                            .where(KnowledgeEvidenceSource.task_id == task.id)))
    chapter = result.get('chapter_title') or units[0].get('title', '教材知识点')
    indexed = {}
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
                indexed[point.id] = point
            elif refresh_existing:
                indexed[point.id] = point
    return list(indexed.values())


def backfill_message_points(db, course_id, changed_points):
    """Recover explicit topic matches in saved Q&A without rerunning the model."""
    terms = set()
    for point in changed_points:
        terms.update(model_topics(point))
        for term in labels(point):
            if len(term) >= 3:
                terms.add(term)
            if model := MODEL_VARIANT.fullmatch(term):
                terms.add(model[1])
    if not terms:
        return
    points = active_points(db, course_id)
    broad_ids = {point.id for point in points if len(normalized(point.name)) <= 3}
    question, answer = aliased(Message), aliased(Message)

    def matches(message):
        content = func.translate(func.lower(message.content), IGNORED_PUNCTUATION, '')
        return or_(*(content.contains(term, autoescape=True) for term in sorted(terms)))

    def can_autofill(message):
        human = exists().where(MessageKnowledgePoint.message_id == message.id, MessageKnowledgePoint.source == 'manual')
        manual = func.coalesce(message.tool_trace.contains([{'tool': 'manual_tags'}]), False)
        return and_(~human, ~manual)

    question_auto, answer_auto = can_autofill(question), can_autofill(answer)
    pairs = db.execute(select(question, answer, question_auto, answer_auto)
                       .join(Conversation, question.conversation_id == Conversation.id)
                       .join(answer, and_(answer.reply_to_id == question.id,
                                          answer.conversation_id == question.conversation_id))
                       .where(Conversation.course_id == course_id, question.role == 'user',
                              answer.role == 'assistant', question.status == 'success', answer.status == 'success',
                              or_(question_auto, answer_auto), or_(matches(question), matches(answer)))).all()
    message_ids = {message.id for q, a, _, _ in pairs for message in (q, a)}
    previous = {}
    for message_id, point_id in db.execute(select(MessageKnowledgePoint.message_id, MessageKnowledgePoint.knowledge_point_id)
            .where(MessageKnowledgePoint.message_id.in_(message_ids), MessageKnowledgePoint.source == 'ai')
            .order_by(MessageKnowledgePoint.knowledge_point_id)):
        previous.setdefault(message_id, []).append(point_id)
    rows = []
    obsolete = []
    for q, a, add_question, add_answer in pairs:
        if any(entry.get('tool') in {'assessment', 'search_history', 'learning_recommendation', 'knowledge_point_selection'}
               for entry in a.tool_trace or []):
            continue
        ids = automatic_ids(points, q.content, a.content)
        for message, allowed in ((q, add_question), (a, add_answer)):
            if allowed:
                old_ids = previous.get(message.id, [])
                retained = selected_ids(points, q.content, a.content, old_ids)
                if ids:
                    retained = [point_id for point_id in retained if point_id not in broad_ids or point_id in ids]
                desired = list(dict.fromkeys(retained + ids))[:MAX_MESSAGE_POINTS]
                obsolete.extend((message.id, point_id) for point_id in old_ids if point_id not in desired)
                rows.extend({'message_id': message.id, 'knowledge_point_id': point_id, 'source': 'ai'} for point_id in desired)
    if obsolete:
        key = tuple_(MessageKnowledgePoint.message_id, MessageKnowledgePoint.knowledge_point_id)
        for index in range(0, len(obsolete), 500):
            db.execute(delete(MessageKnowledgePoint).where(key.in_(obsolete[index:index+500]),
                                                          MessageKnowledgePoint.source == 'ai'))
    for index in range(0, len(rows), 500):
        db.execute(insert(MessageKnowledgePoint).values(rows[index:index+500]).on_conflict_do_nothing())
