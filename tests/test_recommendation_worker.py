"""Recommendation tasks must actually focus their sources and generate new items."""
import uuid
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import select, func

from app import ai, config, study
from app.models import AssessmentQuestion, Course, Material, MaterialChunk, StudyTask, User


def fixture_task(db, *, source_course=None):
    user=db.scalar(select(User).where(User.login_name=='demo_a'))
    course=Course(user_id=user.id,name='专项练习测试',description='受控回归')
    db.add(course);db.flush()
    material=Material(course_id=source_course or course.id,filename='陈氏图讲义.txt',storage_key=uuid.uuid4().hex,
                      checksum=uuid.uuid4().hex*2,size=30)
    db.add(material);db.flush()
    chunk=MaterialChunk(material_id=material.id,position=1,location='第1节',content='陈氏ER图用矩形表示实体、菱形表示联系、椭圆表示属性。标识属性加下划线。')
    db.add(chunk);db.flush()
    source={'id':f'c{chunk.id}','chunk_id':chunk.id,'material_id':material.id,'filename':material.filename,'location':chunk.location,'content':chunk.content}
    params={'basis':'recommendation','count':2,'difficulty':'适中','recommendation':{'topic':'陈氏 ER 图','topic_key':'er','reason':'近14天3题错2题'},
            'recommendation_sources':[source],'recommendation_prior_stems':['矩形表示什么？']}
    task=study.create_task(db,course.id,'quiz',uuid.uuid4().hex,params)
    return task,source


def generated(stem='陈氏ER图中的菱形表示哪一类概念？', *, topic='陈氏 ER 图', source_id='c1'):
    return study.QuizOutput(title='陈氏 ER 图专项复习',questions=[study.GeneratedQuestion(
        question_type='single_choice',stem=stem,options={'A':'实体','B':'联系'},answer='B',explanation='菱形表示实体之间的联系。',
        knowledge_points=[topic],source_ids=[source_id])])


@pytest.mark.parametrize('catalog_name,output_label', [('陈氏 ER 图','陈氏 ER 图'), ('实体联系模型','实体联系模型'), (None,'陈氏 ER 图')])
def test_focus_and_prior_stems_reach_quiz_model_with_only_selected_sources(monkeypatch,catalog_name,output_label):
    monkeypatch.setattr(config,'MODE','openai')
    recommendation={'topic':'陈氏 ER 图','reason':'3题错2题','question_count':3,'incorrect_count':2}
    monkeypatch.setattr(study.question_topics, 'catalog', lambda db, course_id: [
        NS(id=1, name=catalog_name, catalog_number=None, chapter='概念设计', aliases=[]),
    ] if catalog_name else [])
    task=NS(id=1,course_id=1,parameters={'basis':'recommendation','count':2,'recommendation':recommendation,'recommendation_prior_stems':['矩形表示什么？']})
    sources=[{'id':'c1','content':'矩形实体、菱形联系、椭圆属性。'}]
    class DB:
        saved=[]
        def add(self,row):self.saved.append(row)
    db=DB()
    def controlled(instruction,payload,schema):
        assert payload['recommendation']==recommendation
        assert payload['prior_question_stems']==['矩形表示什么？']
        assert payload['sources']==sources and '只围绕' in instruction
        return generated(topic=output_label)
    monkeypatch.setattr(study,'json_model',controlled)
    result=study.generate_quiz(db,task,sources,[])
    assert result['recommendation']==recommendation
    assert db.saved[0].knowledge_points==[output_label]


@pytest.mark.parametrize('stem,topic,reason', [
    ('矩形表示什么？','陈氏 ER 图','重复'),
    ('SQL GROUP BY 的作用是什么？','SQL','主题'),
    ('菱形表示什么？','陈氏 ER 图','主题'),
])
def test_repeated_or_unfocused_generated_questions_are_not_saved(monkeypatch,stem,topic,reason):
    monkeypatch.setattr(config,'MODE','openai')
    monkeypatch.setattr(study.question_topics, 'catalog', lambda db, course_id: [
        NS(id=1, name='E-R 图', catalog_number=138, chapter='概念设计', aliases=[]),
    ])
    task=NS(id=1,course_id=1,parameters={'basis':'recommendation','count':2,'recommendation':{'topic':'陈氏 ER 图'},'recommendation_prior_stems':['矩形表示什么？']})
    monkeypatch.setattr(study,'json_model',lambda *args:generated(stem,topic=topic))
    class DB:
        def add(self,row):pytest.fail('Invalid focused quiz must not be persisted')
    with pytest.raises(ai.AIError,match=reason):
        study.generate_quiz(DB(),task,[{'id':'c1','content':'陈氏ER图符号。'}],[])


def test_worker_uses_frozen_recommendation_sources_instead_of_recent_history(db,monkeypatch):
    task,source=fixture_task(db)
    monkeypatch.setattr(study,'history_sources',lambda *args:pytest.fail('Recommendations must not revert to unrelated history'))
    monkeypatch.setattr(study,'chunk_sources',lambda *args:pytest.fail('Recommendations must not revert to whole-course ordering'))
    task=study.claim(db,task.id)
    study.process_task(db,task)
    db.expire_all();saved=db.get(StudyTask,task.id)
    assert saved.status=='success',saved.error
    assert saved.result['selected_sources']==[source['id']]
    assert saved.result['sources'][0]['content']==source['content']
    assert saved.result['recommendation']['topic']=='陈氏 ER 图'


def test_worker_rejects_frozen_source_reference_from_another_course(db):
    user=db.scalar(select(User).where(User.login_name=='demo_b'))
    other=Course(user_id=user.id,name='他人资料',description='受控回归');db.add(other);db.flush()
    task,_=fixture_task(db,source_course=other.id)
    task=study.claim(db,task.id);study.process_task(db,task);db.expire_all()
    saved=db.get(StudyTask,task.id)
    assert saved.status=='failed'
    assert db.scalar(select(func.count()).select_from(AssessmentQuestion).where(AssessmentQuestion.task_id==task.id))==0
