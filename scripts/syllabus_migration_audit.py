"""Read-only, aggregate preview of directory changes when upgrading 006 to 007."""
from collections import Counter
import json
import os

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.course_defaults import DEFAULT_COURSE_NAME, DEFAULT_KNOWLEDGE_POINTS


# Keep the migration's priority: prefer the literal syllabus name, then aliases
# in their published order. Old duplicate folded names resolve by last ID.
SYLLABUS_TERMS = [
    [name.casefold() for name in (entry.name, *entry.fields()['aliases'])]
    for entry in DEFAULT_KNOWLEDGE_POINTS
]
KNOWN_TERMS = {term for point_terms in SYLLABUS_TERMS for term in point_terms}
IMPACTS = ('remapped', 'deleted')

FIND_POINTS = text("""
    SELECT p.id, p.course_id, p.name, p.manually_edited,
           (SELECT count(*) FROM message_knowledge_points WHERE knowledge_point_id=p.id) AS message_tags,
           (SELECT count(*) FROM question_knowledge_points WHERE knowledge_point_id=p.id) AS question_tags,
           (SELECT count(*) FROM knowledge_evidence WHERE knowledge_point_id=p.id) AS evidence
    FROM knowledge_points p
    JOIN courses c ON c.id=p.course_id
    WHERE c.name=:course_name
    ORDER BY p.id
""")


def preview(connection):
    connection.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'))
    revision = connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one_or_none()
    if revision != '006':
        raise SystemExit('此检查需要迁移 006 的数据库。已升级到 007 或更新版本时，请使用迁移前备份。')

    by_course = {}
    for point in connection.execute(FIND_POINTS, {'course_name': DEFAULT_COURSE_NAME}).mappings():
        by_course.setdefault(point['course_id'], []).append(point)

    counts = Counter({
        'target_courses_with_old_points': len(by_course),
        'points_reused': 0,
        'manual_flags_reset': 0,
        **{f'{kind}_{impact}': 0 for impact in IMPACTS
           for kind in ('points', 'manually_edited_points', 'message_tags', 'question_tags', 'evidence')},
    })
    for points in by_course.values():
        by_name = {point['name'].casefold(): point['id'] for point in points}
        reused = {
            next((by_name[term] for term in terms if term in by_name), None)
            for terms in SYLLABUS_TERMS
        }
        for point in points:
            if point['id'] in reused:
                counts['points_reused'] += 1
                counts['manual_flags_reset'] += point['manually_edited']
                continue
            impact = 'remapped' if point['name'].casefold() in KNOWN_TERMS else 'deleted'
            counts[f'points_{impact}'] += 1
            counts[f'manually_edited_points_{impact}'] += point['manually_edited']
            for kind in ('message_tags', 'question_tags', 'evidence'):
                counts[f'{kind}_{impact}'] += point[kind]
    return {'revision': revision, **counts}


def main():
    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        raise SystemExit('请设置 DATABASE_URL，指向从迁移前备份恢复的检查库。')
    try:
        engine = create_engine(database_url)
        with engine.connect() as connection:
            report = preview(connection)
    except SQLAlchemyError:
        raise SystemExit('无法读取迁移版本或目录结构。请检查专用检查库的连接和读取权限。') from None
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
