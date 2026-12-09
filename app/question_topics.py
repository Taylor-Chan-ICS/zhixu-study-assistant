from .models import KnowledgePoint
from sqlalchemy import select


def catalog(db, course_id, *, refresh=False):
    query = select(KnowledgePoint).where(KnowledgePoint.course_id == course_id).order_by(KnowledgePoint.id)
    return list(db.scalars(query.execution_options(populate_existing=refresh)))


def aliases(points):
    result = {}
    conflicts = set()
    for point in points:
        for name in [point.name, *(point.aliases or [])]:
            if name in result and result[name].id != point.id:
                conflicts.add(name)
            result[name] = point
    for name in conflicts:
        result.pop(name, None)
    # An exact official name always wins over a matching alias.
    result.update({point.name: point for point in points})
    return result


def prompt_catalog(points):
    return [{'name': point.name, 'chapter': point.chapter, 'aliases': point.aliases or []}
            for point in points]


def canonical_names(names, lookup):
    return list(dict.fromkeys(lookup[name].name for name in names if isinstance(name, str) and name in lookup))
from pydantic import Field, StrictInt
from .schemas import Input


class TopicSelection(Input):
    knowledge_point_ids: list[StrictInt] = Field(max_length=8)


def classify(points, user, question):
    from . import ai, study
    from .model_catalog import effective_model
    if not points:
        return []
    choices = [{'id': p.id, 'name': p.name, 'chapter': p.chapter,
                'aliases': p.aliases or [], 'description': (p.description or '')[:180]} for p in points]
    with ai.model_scope(effective_model(user.ai_model)):
        match = study.json_model(
            '为题目标注当前课程已有知识点。只选题目实际要求掌握的条目。仅从 catalog 选 id，'
            '无可靠匹配返回空数组。不得创造条目。输出 {"knowledge_point_ids":[整数]}。',
            {'catalog': choices, 'question': {'stem': question.stem[:12000], 'options': question.options,
                                             'answer': (question.answer or '')[:4000]}}, TopicSelection)
    allowed = {p.id for p in points}
    return [point_id for point_id in dict.fromkeys(match.knowledge_point_ids) if point_id in allowed]
