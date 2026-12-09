"""Factual, course-private practice memory from saved objective answers.

Statistics use each question's latest attempt in the rolling window. No model
judgement, chat inference or ungraded answer is treated as a correctness score.
"""
import hashlib
import re
import unicodedata
from datetime import timedelta

from sqlalchemy import func, select

from .courses import own_course
from .history import TZ
from .models import AssessmentAttempt, AssessmentQuestion, KnowledgePoint, StudyTask, now


WINDOW_DAYS = 14
MIN_QUESTIONS = 3
WEAK_ACCURACY = 0.70
SCORING_RULE = ('近14天每道题只统计最近一次作答，按作答时间和记录编号确定；'
                '仅在线成功考察中的已判定单选题、判断题计入正确率。'
                '简答、离线示例、未评分作答不计入；导入题库不纳入本统计。')


def normalized_topic(value):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', value)).casefold()


def is_er_topic(value):
    """Recognise explicit ER terminology, never the letters 'er' inside words."""
    normalized = normalized_topic(value)
    return bool(re.search(r'陈[氏式]|er图|e-r图|实体[与和的]?联系|实体[与和的]?关系|entity[-_]?relationship', normalized)
                or re.search(r'(?<![a-z])chen(?![a-z])', value.casefold())
                or re.search(r'(?<![a-z])e\s*[-－—]?\s*r(?![a-z])', value.casefold()))


def topic_resolver(points):
    """Return stable exact-alias topic identities for this course's catalogue."""
    # Keep loose spelling matches for old recommendations without choosing
    # an arbitrary knowledge point when several labels normalize to one key.
    aliases = {}
    for point in points:
        for label in [point.name] + (point.aliases or []):
            if isinstance(label, str) and label.strip():
                key = normalized_topic(label)
                if key in aliases and aliases[key] is not point:
                    aliases[key] = None
                else:
                    aliases[key] = point
    exact = {point.name: point for point in points}

    def resolve(label, point=None):
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            return None
        label = label.strip()
        if point is None:
            point = exact.get(label) or aliases.get(normalized_topic(label))
        # A catalogue alias can make an otherwise opaque label recognisably ER.
        er_labels = [label] + ([point.name] + (point.aliases or []) if point else [])
        if any(isinstance(name, str) and is_er_topic(name) for name in er_labels):
            return 'family:chen_er', '陈氏 ER 图', [point.id] if point else []
        if point:
            return f'kp:{point.id}', point.name, [point.id]
        normalized = normalized_topic(label)
        return 'label:' + hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:20], label, []

    return resolve


def _counts(rows):
    count = len(rows)
    correct = sum(attempt.is_correct is True for _, attempt, _ in rows)
    return {'question_count': count, 'correct_count': correct,
            'incorrect_count': count-correct, 'accuracy': correct/count if count else None}


def performance_summary(db, user, cid, clock=None):
    """Compute an owned course's current recommendation; never writes or calls AI."""
    own_course(db, user, cid)
    clock = clock or now()
    if clock.tzinfo is None or clock.utcoffset() is None:
        raise ValueError('推荐统计时间必须包含时区')
    start = clock - timedelta(days=WINDOW_DAYS)
    local = clock.astimezone(TZ)
    today = local.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday = today-timedelta(days=1)
    # Rank in SQL so repeated attempts cannot enlarge the course sample count.
    ranked = select(
        AssessmentAttempt.id.label('attempt_id'),
        func.row_number().over(partition_by=AssessmentAttempt.question_id,
            order_by=(AssessmentAttempt.answered_at.desc(), AssessmentAttempt.id.desc())).label('rank')
    ).join(AssessmentQuestion, AssessmentQuestion.id == AssessmentAttempt.question_id).join(
        StudyTask, StudyTask.id == AssessmentQuestion.task_id).where(
        StudyTask.course_id == cid, StudyTask.kind == 'quiz', StudyTask.status == 'success',
        AssessmentAttempt.answered_at >= start, AssessmentAttempt.answered_at <= clock).subquery()
    query = select(AssessmentQuestion, AssessmentAttempt, StudyTask).join(
        AssessmentAttempt, AssessmentAttempt.question_id == AssessmentQuestion.id).join(
        StudyTask, StudyTask.id == AssessmentQuestion.task_id).where(
        AssessmentAttempt.id.in_(select(ranked.c.attempt_id).where(ranked.c.rank == 1))).order_by(
        AssessmentAttempt.answered_at.desc(), AssessmentAttempt.id.desc())
    rows = list(db.execute(query))
    scored = [row for row in rows if row[2].mode in ('openai', 'deepseek')
              and row[0].question_type in ('single_choice', 'true_false')
              and isinstance(row[1].is_correct, bool)]
    points = db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id == cid)).all()
    resolve = topic_resolver(points)
    points_by_id = {point.id: point for point in points}
    topics = {}
    for question, attempt, task in scored:
        per_question = {}
        for annotation in question.topic_entries:
            identity = resolve(annotation.label_snapshot, points_by_id.get(annotation.knowledge_point_id))
            if identity is None:
                continue
            key, title, ids = identity
            entry = per_question.setdefault(key, {'topic': title, 'knowledge_point_ids': set()})
            entry['knowledge_point_ids'].update(ids)
        for key, identity in per_question.items():
            topic = topics.setdefault(key, {'topic': identity['topic'], 'knowledge_point_ids': set(), 'rows': []})
            topic['knowledge_point_ids'].update(identity['knowledge_point_ids'])
            topic['rows'].append((question, attempt, task))
    recommendations = []
    for key, topic in topics.items():
        stats = _counts(topic['rows'])
        if not stats['incorrect_count']:
            continue
        sufficient = stats['question_count'] >= MIN_QUESTIONS
        weak = sufficient and stats['accuracy'] < WEAK_ACCURACY
        recent_yesterday = [row for row in topic['rows'] if yesterday <= row[1].answered_at < today]
        yesterday_stats = _counts(recent_yesterday)
        count, correct, wrong = stats['question_count'], stats['correct_count'], stats['incorrect_count']
        reason = f'近14天「{topic["topic"]}」共{count}道已评分题，答对{correct}道、答错{wrong}道，正确率{stats["accuracy"]:.0%}。'
        if yesterday_stats['question_count']:
            reason += (f'其中昨天{yesterday_stats["question_count"]}道，'
                       f'答对{yesterday_stats["correct_count"]}道、答错{yesterday_stats["incorrect_count"]}道。')
        reason += ('达到3道题的参考门槛，建议优先巩固这个知识点。' if weak else
                   '样本较少，先复习错题，暂不判定为薄弱知识点。' if not sufficient else
                   '仍有错题，建议复习相关内容；当前未达到薄弱点判定条件。')
        mistakes = [row for row in topic['rows'] if row[1].is_correct is False]
        recommendations.append({
            'topic_key': key, 'topic': topic['topic'], 'knowledge_point_ids': sorted(topic['knowledge_point_ids']),
            **stats, 'confidence': 'sufficient' if sufficient else 'limited',
            'category': 'weakness' if weak else 'review',
            'latest_answer_at': max(row[1].answered_at for row in topic['rows']).isoformat(),
            'yesterday': yesterday_stats, 'reason': reason,
            'evidence': [{'question_id': q.id, 'task_id': task.id, 'answered_at': attempt.answered_at.isoformat(),
                          'is_correct': attempt.is_correct, 'stem': q.stem[:600]}
                         for q, attempt, task in mistakes[:5]],
            '_latest_mistake': max(row[1].answered_at for row in mistakes).timestamp(),
        })
    recommendations.sort(key=lambda r: (r['category'] != 'weakness', r['accuracy'], -r['_latest_mistake'], r['topic_key']))
    recommendations = recommendations[:3]
    for row in recommendations:
        row.pop('_latest_mistake')
    if not scored:
        status = 'no_scored'
        notice = '近14天还没有可统计的已评分客观题；请先完成在线考察中的单选题或判断题。未评分记录不会算作答错。'
    elif not recommendations:
        status = 'no_weakness'
        notice = ('近14天可归属知识点的已评分题目前没有需要优先复习的错题，可继续正常练习。'
                  if topics else '已保存客观题评分，但题目尚无可用知识点标签，暂不能生成知识点推荐。')
    elif any(row['confidence'] == 'sufficient' for row in recommendations):
        status = 'ready'
        notice = '推荐根据本课程真实作答更新，优先巩固近期薄弱知识点，也可复习其他错题。'
    else:
        status = 'limited'
        notice = '目前样本较少，以下是错题复习建议，不是固定的能力评价。'
    return {'window_days': WINDOW_DAYS, 'start_time': start.isoformat(), 'end_time': clock.isoformat(),
            'generated_at': clock.isoformat(), 'status': status, 'scored_question_count': len(scored),
            'ungraded_question_count': len(rows)-len(scored), 'notice': notice,
            'scoring_rule': SCORING_RULE, 'recommendations': recommendations}
