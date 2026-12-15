"""Explicit, small live-provider acceptance run against an isolated local test DB.

This is not part of pytest. It can consume API credits and saves actual outputs.
Set DATABASE_URL to the running local server's dedicated *_test database first.
"""
import argparse
import json
import time
import uuid
from pathlib import Path

import httpx
from sqlalchemy.engine import make_url
from app import ai, config, study
from app.model_catalog import NAMES, PROVIDERS, validate_model_selection
from app.db import Session

SOURCE = '''# 自编范式验收材料（非教材原文）
第三范式（3NF）的正式判据：对关系模式中每个非平凡函数依赖 X→A，X 是超键，或 A 是主属性。
BCNF 的正式判据：对每个非平凡函数依赖 X→A，X 必须是超键。主属性是属于至少一个候选键的属性。
例：关系 R(A,B,C)，函数依赖 A→B、B→C，唯一候选键为 A。
B→C 的左部 B 不是超键，右部 C 不是主属性，所以 R 不满足 3NF，也不满足 BCNF。
分解为 R1(A,B)、R2(B,C)。交集 B 能决定 R2 的全部属性，所以二元分解无损；原依赖分别保存在两张表中。
本材料只讨论以上模式和依赖，不包含学生、课程数据，也不提供数据库实际执行权限。
'''


def process(tid):
    with Session() as db:
        task = study.claim(db, tid)
        if not task:
            raise RuntimeError('Selected acceptance task cannot be claimed')
        study.process_task(db, task)
        db.refresh(task)
        if task.status != 'success':
            raise RuntimeError('Acceptance task failed: ' + str(task.error))


def smoke(model):
    """Run the production adapter on synthetic data without opening any DB session."""
    from app.chat_stream import preview_sink
    from fastapi import HTTPException
    preview = []
    try:
        validate_model_selection(model)
        token = preview_sink.set(preview.append)
        try:
            with ai.model_scope(model):
                result = ai.completion([
                    {'role': 'developer', 'content': 'Return JSON only, e.g. {"content":"4"}. Do not use tools.'},
                    {'role': 'user', 'content': 'What is 3+4? Give only the digit in content.'},
                ], True)
        finally:
            preview_sink.reset(token)
        if ai.parse_answer(result, None).content.strip() != '7':
            raise ValueError
    except HTTPException as exc:
        raise SystemExit(f'{model}: catalogue check failed ({exc.status_code})') from None
    except ai.AIError as exc:
        raise SystemExit(f'{model}: {exc}') from None
    except (ValueError, KeyError, TypeError):
        raise SystemExit(f'{model}: invalid answer') from None
    print(json.dumps({'model': model, 'catalogue': True, 'stream_completed': True,
                      'preview': any(preview), 'json_answer': True}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-live', action='store_true', help='acknowledge this run uses real model credits')
    parser.add_argument('--model', choices=sorted(PROVIDERS), default=config.MODEL)
    parser.add_argument('--smoke', action='store_true', help='one synthetic streaming answer, no database access')
    parser.add_argument('--base-url', default='http://127.0.0.1:8001')
    parser.add_argument('--resume', action='store_true', help='reuse the saved course and successful steps, retrying failed questions')
    args = parser.parse_args()
    if not args.confirm_live:
        parser.error('--confirm-live is required; this check can consume API credits')
    model = args.model
    if config.MODE == 'mock':
        parser.error('Live verification requires online mode')
    if args.smoke:
        return smoke(model)
    if not (make_url(config.DATABASE_URL).database or '').endswith('_test'):
        raise RuntimeError('Use only an isolated database ending in _test, also used by the local server')
    if not args.base_url.startswith('http://127.0.0.1:'):
        raise RuntimeError('Only the explicit local acceptance server is supported')
    folder = config.RUNTIME / ('live-ai-' + model)
    folder.mkdir(exist_ok=True, parents=True)
    report = {'executed_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
              'provider': NAMES[PROVIDERS[model]], 'model': model, 'database_kind': 'isolated_test',
              'source': 'self-authored acceptance material, not a textbook quotation', 'steps': [],
              'quality_claim': 'small integration acceptance only; not the 24-case human quality evaluation'}
    if args.resume:
        report = json.loads((folder/'live-ai-acceptance.json').read_text(encoding='utf-8'))
        if report.get('status') == 'passed':
            raise RuntimeError('This acceptance already passed; no paid calls were repeated')
        report.setdefault('resumed_at', []).append(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    def save():
        (folder/'live-ai-acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with httpx.Client(base_url=args.base_url+'/api/v1', timeout=180,
                      headers={'X-Requested-With': 'StudyAssistant'}) as client:
        assert client.post('/auth/login',json={'login_name':'demo_a','password':'StudyDemo123!'}).status_code==200
        def call(method,path,**kwargs):
            started=time.monotonic();r=client.request(method,path,**kwargs);r.raise_for_status();data=r.json()
            report['steps'].append({'method':method,'path':path,'seconds':round(time.monotonic()-started,3),'response':data});save()
            return data
        call('PATCH', '/me/preferences', json={'ai_model': model})
        checked = call('POST', '/ai/check')
        assert checked['status'] == 'verified' and checked['provider'] == NAMES[PROVIDERS[model]]
        assert checked['model'] == model
        if args.resume:
            cid=report['course_id']
            material=next(s['response'] for s in report['steps'] if s['path']==f'/courses/{cid}/materials')
        else:
            course=call('POST','/courses',json={'name':model + ' 真实接入验收','description':'独立测试库的自编验收材料；非真实学习记录'})
            report['course_id']=cid=course['id'];save()
            material=call('POST',f'/courses/{cid}/materials',files={'file':('范式验收材料.md',SOURCE.encode(),'text/markdown')})
            process(material['task']['id'])
        note=call('GET',f'/courses/{cid}/notebook');assert note['points']
        conv=next((s['response'] for s in report['steps'] if s['path']=='/conversations'),None) if args.resume else None
        if conv is None:conv=call('POST','/conversations',json={'course_id':cid,'title':'范式依据、连续追问与历史引用验收'})
        def send(content):
            old=next((s['response'] for s in reversed(report['steps']) if s['response'].get('question',{}).get('content')==content),None)
            if old and old['question']['status']=='success':return old
            if old:
                result=call('POST',f"/messages/{old['question']['id']}/retry")
            else:result=call('POST',f"/conversations/{conv['id']}/messages",json={'content':content,'request_id':uuid.uuid4().hex})
            if result['question']['status']!='success' or not result.get('answer'):
                raise RuntimeError('Real answer failed: '+str(result['question'].get('error')))
            return result
        first=send('请严格依据上传的“范式验收材料”，说明第三范式和 BCNF 的正式判据，再判断 R(A,B,C) 是否满足它们。请附实际课件来源。')
        assert first['answer']['material_references'], 'Expected a verified material citation'
        follow=send('沿用刚才的依赖和候选键，把它分解成两张表，用一个 Markdown 表格说明，并解释为什么无损。不要换例子。')
        history=send('请查找本课程今天关于第三范式的历史消息，简要回顾，并附实际历史引用。')
        assert history['answer']['reference_ids'], 'Expected verified history citations from the real tool call'
        diagram = send('请画一张陈氏 ER 图，表示学生和课程的多对多选修联系，学生和课程分别以学号和课程号为主键。')
        assert diagram['answer']['diagram']
        svg = client.get(f"/messages/{diagram['answer']['id']}/diagram.svg")
        assert svg.status_code == 200 and 'image/svg+xml' in svg.headers['content-type']
        quiz=call('POST',f'/courses/{cid}/assessments',json={'request_id':uuid.uuid4().hex,'basis':'history','count':2,'difficulty':'基础','question_type':'short_answer'})
        process(quiz['id'])
        questions=call('GET',f"/assessments/{quiz['id']}/questions")
        assert questions['items'] and all('answer' not in q for q in questions['items'])
        q=questions['items'][0]
        answer='A' if q['question_type']=='single_choice' else '正确' if q['question_type']=='true_false' else '按超键与主属性的正式判据判断，并通过交集决定子模式验证无损。'
        attempt = call('POST',f"/assessment-questions/{q['id']}/attempts",json={'submitted_answer':answer,'request_id':uuid.uuid4().hex})
        assert isinstance(attempt['grading'].get('score'), int)
        plan = call('POST', f'/growth/plan?course_id={cid}&regenerate=true')
        assert plan['mode'] == 'ai' and plan['items']
        final=call('GET',f"/assessments/{quiz['id']}/questions")
        assert final['items'][0].get('answer') and final['items'][0].get('sources')
        report.update(status='passed',verified=['provider_auth_and_model','material_extraction_and_grounded_answer','same_conversation_followup','real_history_tool_and_citations','chen_diagram_svg','history_quiz_and_answer_visibility','attempt_persistence','grading','growth_plan'])
        save()
        print(json.dumps({'status':report['status'],'model':report['model'],'course_id':cid,'steps':len(report['steps']),'evidence':str(folder/'live-ai-acceptance.json')},ensure_ascii=False))


if __name__=='__main__':
    main()
