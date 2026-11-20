"""Private, evidence-backed practice creation without a model deciding the stats."""
import re

from fastapi import HTTPException
from sqlalchemy import select

from .courses import own_course
from .models import (AssessmentQuestion, Conversation, Course, KnowledgePoint, Material,
                     MaterialChunk, Message, MessageKnowledgePoint, StudyTask)


MAX_SOURCES = 12
MAX_SOURCE_CHARS = 20000
MAX_SOURCE_TEXT = 4500
PRIVATE_TASK_PARAMETERS = {'recommendation_sources', 'recommendation_prior_stems'}


def is_recommendation_request(text):
    compact = re.sub(r'\s+', '', text).casefold()
    if re.search(r'(?:不要|不用|不想|不需要|无需|不必).{0,8}(?:推荐|出题|练习|做题)', compact):
        return False
    if re.search(r'是什么意思|如何实现|怎么实现|推荐(?:做题|练习|题目)?(?:功能|算法|机制|系统)|'
                 r'(?:你|之前|刚才|已经)推荐的|推荐的(?:题目|题|练习)|'
                 r'(?:答案|解析|解答).{0,8}(?:为什么|怎么)|解释.{0,8}第[一二三四五六七八九十0-9]+题', compact):
        return False
    return bool(re.search(
        r'推荐.{0,8}(?:做题|练习|题目|题)|(?:今天|现在|接下来).{0,6}(?:练什么|做什么题)|'
        r'(?:根据|针对|基于).{0,16}(?:错题|薄弱|弱点|学习表现).{0,16}(?:出题|练习|做题)', compact))


def _positive_int(value):
    return type(value) is int and value > 0


def _source_from_reference(db, cid, raw, *, preserve_snapshot=False):
    """Resolve a real owned source; never trust embedded paths or another course's text."""
    if not isinstance(raw, dict):
        return None
    chunk_id, message_id = raw.get('chunk_id'), raw.get('message_id')
    if _positive_int(chunk_id) and message_id is None:
        row = db.execute(select(MaterialChunk, Material).join(Material).where(
            MaterialChunk.id == chunk_id, Material.course_id == cid)).first()
        if row is None:
            return None
        chunk, material = row
        from .builtin_library import retrieval_exclusions
        if (material.filename, chunk.location) in retrieval_exclusions():
            return None
        source = {'id': f'c{chunk.id}', 'chunk_id': chunk.id, 'material_id': material.id,
                  'filename': material.filename, 'location': chunk.location, 'content': chunk.content}
    elif _positive_int(message_id) and chunk_id is None:
        message = db.scalar(select(Message).join(Conversation).where(
            Message.id == message_id, Conversation.course_id == cid, Message.status == 'success'))
        if message is None:
            return None
        # Practice commands and their deterministic acknowledgement are not source knowledge.
        if any(entry.get('tool') in {'assessment', 'learning_recommendation'} for entry in (message.tool_trace or []) if isinstance(entry, dict)):
            return None
        source = {'id': f'm{message.id}', 'message_id': message.id, 'conversation_id': message.conversation_id,
                  'location': message.created_at.isoformat(), 'role': message.role, 'content': message.content}
    else:
        return None
    if preserve_snapshot:
        if raw.get('id') != source['id'] or not isinstance(raw.get('content'), str) or not raw['content'].strip():
            return None
        source['content'] = raw['content']
        # Location/filename are server-owned snapshots; keep bounded text only.
        for key, limit in (('location', 120), ('filename', 255)):
            if key in source and isinstance(raw.get(key), str):
                source[key] = raw[key][:limit]
    source['content'] = source['content'][:MAX_SOURCE_TEXT]
    return source if source['content'].strip() else None


def _bounded_sources(candidates):
    selected, seen, size = [], set(), 0
    for source in candidates:
        if source is None or source['id'] in seen:
            continue
        if len(selected) >= MAX_SOURCES:
            break
        text = source['content'][:min(MAX_SOURCE_TEXT, MAX_SOURCE_CHARS-size)]
        if not text.strip():
            break
        selected.append({**source, 'content': text})
        seen.add(source['id'])
        size += len(text)
        if size >= MAX_SOURCE_CHARS:
            break
    return selected


def _topic_source(source, recommendation, aliases):
    """Lexical retrieval candidates need topic checks (ER must not match WHERE)."""
    if source is None:
        return False
    text=source['content']
    from .recommendations import is_er_topic, normalized_topic
    if recommendation['topic_key']=='family:chen_er':
        return is_er_topic(text) or sum(word in text for word in ('实体','联系','属性','基数'))>=2
    for label in aliases:
        if re.fullmatch(r'[A-Za-z0-9_ -]+',label):
            if re.search(r'(?<![A-Za-z0-9_])'+re.escape(label)+r'(?![A-Za-z0-9_])',text,re.I):
                return True
        elif len(normalized_topic(label))>=2 and normalized_topic(label) in normalized_topic(text):
            return True
    return False


def _focused_sources(db, cid, recommendation):
    evidence_ids = [e['question_id'] for e in recommendation.get('evidence', [])
                    if e.get('is_correct') is False and _positive_int(e.get('question_id'))]
    questions = list(db.scalars(select(AssessmentQuestion).join(StudyTask).where(
        AssessmentQuestion.id.in_(evidence_ids), StudyTask.course_id == cid,
        StudyTask.kind == 'quiz', StudyTask.status == 'success')))
    candidates = [_source_from_reference(db, cid, source) for question in questions
                  for source in (question.sources or []) if isinstance(source, dict)]
    topic = recommendation['topic']
    points=db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id==cid,
        KnowledgePoint.id.in_(recommendation.get('knowledge_point_ids') or []))).all()
    aliases=[topic]+[label for point in points for label in [point.name]+(point.aliases or []) if isinstance(label,str) and label.strip()]
    from . import ai
    query = topic + (' 实体 联系 属性 基数 陈氏 ER图' if recommendation['topic_key'] == 'family:chen_er' else '')
    supplemental=[_source_from_reference(db, cid, {**source, 'chunk_id': source['id']})
                  for source in ai.course_materials(db, cid, query)]
    candidates.extend(source for source in supplemental if _topic_source(source,recommendation,aliases))
    # A topic with no usable material can still use its own tagged conversation.
    ids = recommendation.get('knowledge_point_ids') or []
    query = select(Message).join(Conversation).where(Conversation.course_id == cid, Message.status == 'success')
    if ids:
        query = query.where(Message.id.in_(select(MessageKnowledgePoint.message_id).where(
            MessageKnowledgePoint.knowledge_point_id.in_(ids))))
    else:
        query = query.where(Message.content.contains(topic, autoescape=True))
    for message in db.scalars(query.order_by(Message.id.desc()).limit(12)):
        candidates.append(_source_from_reference(db, cid, {'message_id': message.id}))
    return _bounded_sources(candidates), [q.stem for q in questions]


def revalidate_recommendation_sources(db, task):
    """Worker entry point: frozen source text survives, ownership must still hold."""
    values = (task.parameters or {}).get('recommendation_sources', [])
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_SOURCES:
        from .ai import AIError
        raise AIError('推荐练习缺少有效的来源快照，请重新获取推荐')
    clean = [_source_from_reference(db, task.course_id, raw, preserve_snapshot=True) for raw in values]
    if any(value is None for value in clean) or sum(len(value['content']) for value in clean) > MAX_SOURCE_CHARS:
        from .ai import AIError
        raise AIError('推荐练习的来源已失效或不属于本课程，请重新获取推荐')
    return _bounded_sources(clean)


def create_recommended_task(db, user, cid, body):
    """Return a StudyTask, committed by caller; repeated requests retain snapshots."""
    own_course(db, user, cid)
    db.scalar(select(Course.id).where(Course.id == cid).with_for_update())
    request = body.model_dump(mode='json', exclude={'request_id'})
    old = db.scalar(select(StudyTask).where(StudyTask.course_id == cid, StudyTask.request_id == body.request_id))
    if old is not None:
        if old.kind != 'quiz' or (old.parameters or {}).get('recommendation_request') != request:
            raise HTTPException(409, '相同请求标识不能用于不同的推荐练习')
        return old
    from .recommendations import performance_summary
    summary = performance_summary(db, user, cid)
    candidates = summary['recommendations']
    if not candidates:
        raise HTTPException(409, summary['notice'])
    selected = next((r for r in candidates if r['topic_key'] == body.topic_key), None) if body.topic_key else candidates[0]
    if selected is None:
        raise HTTPException(409, '该主题已不在当前推荐中，请刷新推荐后重试')
    sources, stems = _focused_sources(db, cid, selected)
    if not sources:
        raise HTTPException(409, '已找到需要复习的题目，但暂缺可用于新出题的课程来源。请先查看原题解析或上传相关资料。')
    recommendation = {**selected, 'window_days': summary['window_days'],
                      'start_time': summary['start_time'], 'end_time': summary['end_time'],
                      'generated_at': summary['generated_at'], 'scoring_rule': summary['scoring_rule']}
    from .study import create_task
    return create_task(db, cid, 'quiz', body.request_id, {
        'basis': 'recommendation', 'count': body.count, 'difficulty': body.difficulty,
        'recommendation': recommendation, 'recommendation_request': request,
        'recommendation_sources': sources, 'recommendation_prior_stems': stems})
