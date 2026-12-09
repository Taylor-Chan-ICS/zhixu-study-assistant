"""Read the migrated database and export its table definitions without row data."""
from pathlib import Path
from sqlalchemy import inspect
from app.db import engine
from app import models

DESCRIPTIONS={
    'users':'用户、回答偏好及模型选择','courses':'用户私有课程','conversations':'课程内会话',
    'messages':'原始问答、生成状态与工具记录','knowledge_points':'课程知识目录及人工修订标记',
    'message_knowledge_points':'消息与知识点多对多联系','message_references':'回答引用历史消息的自联系',
    'question_banks':'用户导入题库','questions':'导入题目与原始参考答案',
    'question_knowledge_points':'导入题目与知识点多对多联系','answer_attempts':'导入题目的历次作答',
    'materials':'课程原始资料元数据','material_chunks':'按来源位置保存的资料文本',
    'study_tasks':'持久化整理或考察任务、状态与覆盖范围','knowledge_evidence':'知识点的原始证据和快照',
    'assessment_question_topics':'生成题的有序知识点标注及名称快照',
    'assessment_questions':'AI 生成考察题、答案及来源快照','assessment_attempts':'AI 考察题的历次作答',
    'question_bank_imports':'用户级题库导入请求与题库的对应关系',
    'chat_attachments':'暂存或已绑定消息的聊天附件','removed_builtin_materials':'已移除的预置资料',
    'growth_intervals':'课程学习时段与未归入课程的历史时段','growth_todos':'用户待办',
    'growth_course_plans':'课程每日计划','growth_plans':'旧版用户每日计划',
    'study_task_materials':'学习任务关联的资料','preset_knowledge_contents':'共享的预置知识点内容',
    'knowledge_evidence_sources':'课件、教材与历史消息的证据快照'}

def main():
    db=inspect(engine)
    names=sorted(set(db.get_table_names())-{'alembic_version'})
    expected=set(models.Base.metadata.tables) | {'growth_plans'}
    if set(names)!=expected:raise RuntimeError('Database tables differ from the application model; migrate/check the target first.')
    lines=['# 当前数据库数据字典','',
        f'从执行迁移后的 PostgreSQL 结构读取表定义。共 {len(names)} 张业务表，其中 growth_plans 保存旧版计划。字段类型、默认值、外键删除行为、唯一约束及 CHECK 如下。',
        '', '模型中的 Python 默认值可能不等于数据库 DEFAULT；以下默认值只报告数据库实际定义。可空 UNIQUE 只保证非空组合唯一，不能直接当作全表候选键。',
        '', '重建方式：在正确的 DATABASE_URL 下运行 `python -m scripts.export_data_dictionary`。触发器与归属规则见 [DATABASE.md](DATABASE.md) 和 现行 Alembic 迁移。','']
    def fmt(v):return str(v).replace('|','\\|').replace('\n',' ')
    for name in names:
        lines.extend([f'## {name}：{DESCRIPTIONS[name]}','', '| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |','|---|---|---|---|---|'])
        pk=db.get_pk_constraint(name)['constrained_columns'];fks={col:f for f in db.get_foreign_keys(name) for col in f['constrained_columns']}
        for c in db.get_columns(name):
            key='PK' if c['name'] in pk else ''
            if c['name'] in fks:
                f=fks[c['name']];key+=('；' if key else '')+'FK → '+f['referred_table']+'.'+','.join(f['referred_columns'])+'；删除 '+f['options'].get('ondelete','NO ACTION')
            lines.append('| '+' | '.join(fmt(v) for v in [c['name'],c['type'].compile(dialect=engine.dialect),'是' if c['nullable'] else '否',key,c['default'] or '—'])+' |')
        lines.append('')
        for u in db.get_unique_constraints(name):lines.append('- UNIQUE：`'+','.join(u['column_names'])+'`。')
        for c in db.get_check_constraints(name):lines.append('- CHECK：`'+fmt(c['sqltext'])+'`。')
        for i in db.get_indexes(name):
            if not i.get('duplicates_constraint'):lines.append('- 索引：`'+i['name']+'`，字段 `'+','.join(i['column_names'])+'`。')
        lines.append('')
    (Path(__file__).resolve().parents[1]/'docs/DATA_DICTIONARY.md').write_text('\n'.join(lines),encoding='utf-8')
    print(f'Exported {len(names)} business table definitions.')

if __name__=='__main__':main()
