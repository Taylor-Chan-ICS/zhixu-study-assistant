"""Chen generation is structured, validated, bounded and honest about mock mode."""
import json
from types import SimpleNamespace as NS

import pytest

from app import ai, config
from app.chen import ChenDiagram
from app.schemas import AIAnswer
from test_ai_quality import CatalogDB


def arguments(text='你能帮我画一个陈氏er图的示例吗'):
    return NS(id=1, answer_style='basic'), NS(id=2, course_id=3), NS(id=4, content=text)


def online(monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(ai, 'course_materials', lambda *args: [])


def test_large_image_reaches_model_without_consuming_text_budget(monkeypatch):
    online(monkeypatch)
    image = {'type': 'input_image', 'image_url': 'data:image/png;base64,' + 'A' * 480_000}
    monkeypatch.setattr(ai, 'chat_image_parts', lambda *args: [image])
    question = '请解释图片里的陈氏 E-R 图'

    def completion(messages, tools):
        assert messages[-1]['content'] == [{'type': 'input_text', 'text': question}, image]
        return {'content': '{"content":"图中包含实体与联系。"}'}

    monkeypatch.setattr(ai, 'completion', completion)
    answer, _, _ = ai.generate(CatalogDB(), *arguments(question), [])
    assert answer.content == '图中包含实体与联系。'

    with pytest.raises(ai.AIError, match='上下文超过处理上限'):
        ai.generate(CatalogDB(), *arguments('题' * ai.PROMPT_MAX_CHARS), [])


def test_real_request_gets_chen_structure_instruction_and_validated_output(monkeypatch):
    online(monkeypatch)
    calls = []
    def completion(messages, tools):
        calls.append(messages)
        assert '单线矩形' in messages[0]['content'] and '陈氏' in messages[0]['content']
        return {'content': json.dumps({'content': '学生选课 M:N，成绩归属选修联系。', 'diagram': ai.CHEN_EXAMPLE})}
    monkeypatch.setattr(ai, 'completion', completion)
    answer, trace, allowed = ai.generate(CatalogDB(), *arguments(), [])
    assert isinstance(answer.diagram, ChenDiagram)
    assert answer.diagram.relationships[0].attributes[0].name == '成绩'
    assert len(calls) == 1 and trace == [] and allowed == set()


def test_ordinary_explanation_stays_compatible_and_does_not_force_diagram(monkeypatch):
    online(monkeypatch)
    calls = []
    def completion(messages, tools):
        calls.append(messages)
        assert '结构示例：' not in messages[0]['content']
        return {'content': '{"content":"矩形表示实体，菱形表示联系。"}'}
    monkeypatch.setattr(ai, 'completion', completion)
    answer, _, _ = ai.generate(CatalogDB(), *arguments('陈氏ER图的菱形表示什么？'), [])
    assert answer.diagram is None and len(calls) == 1
    assert AIAnswer(content='旧回答').diagram is None


def test_text_only_drawing_response_is_retried_once_and_recovers_real_structure(monkeypatch):
    online(monkeypatch)
    calls = []
    def completion(messages, tools):
        calls.append((messages, tools))
        return {'content': json.dumps({'content': '图如下： [学生] -- <选修> -- [课程]',
                                     **({'diagram': ai.CHEN_EXAMPLE} if len(calls) == 2 else {})})}
    monkeypatch.setattr(ai, 'completion', completion)
    answer, trace, _ = ai.generate(CatalogDB(), *arguments(), [])
    assert answer.diagram is not None and len(calls) == 2
    assert calls[1][1] is False and trace == [{'tool': 'response_format_recovery', 'attempts': 1}]


@pytest.mark.parametrize('diagram', [None, {'kind': 'chen_er', 'svg': '<script>bad()</script>'}])
def test_missing_or_invalid_diagram_never_saves_a_fake_image(monkeypatch, diagram):
    online(monkeypatch)
    calls = []
    def completion(messages, tools):
        calls.append(1)
        return {'content': json.dumps({'content': '已经画好了', 'diagram': diagram})}
    monkeypatch.setattr(ai, 'completion', completion)
    with pytest.raises(ai.AIError, match='两次.*陈氏'):
        ai.generate(CatalogDB(), *arguments(), [])
    assert len(calls) == 2


def test_diagram_edit_followup_receives_previous_structure(monkeypatch):
    online(monkeypatch)
    previous = NS(id=3, role='assistant', content='学生选课图',
                  tool_trace=[{'tool': 'chen_diagram', 'diagram': ai.CHEN_EXAMPLE}])
    def completion(messages, tools):
        old = json.loads(next(m['content'] for m in messages if m['role'] == 'assistant'))
        assert old['diagram']['entities'][0]['name'] == '学生'
        assert '单线矩形' in messages[0]['content']
        return {'content': json.dumps({'content': '按新要求绘制。', 'diagram': ai.CHEN_EXAMPLE})}
    monkeypatch.setattr(ai, 'completion', completion)
    answer, _, _ = ai.generate(CatalogDB(), *arguments('请把姓名属性改为姓名全称'), [previous])
    assert answer.diagram is not None


def test_mock_image_is_clearly_a_preset_not_claimed_as_new_generation(monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'mock')
    monkeypatch.setattr(ai, 'match_tags', lambda *args: [])
    answer, _, _ = ai.generate(None, *arguments('帮我画教师授课的陈氏ER图示例'), [])
    assert answer.diagram.entities[0].name == '学生'
    assert '离线预设' in answer.content and '并非在线模型根据本次要求新生成' in answer.content


@pytest.mark.parametrize('text,expected', [
    ('画一个陈氏er图示例', True), ('生成一张 E-R 图', True),
    ('请给出Chen图的例子', True), ('ER图的菱形是什么', False),
    ('不要画图，讲一下陈氏ER图的含义', False), ('不要字符画，请生成陈氏ER图', True),
    ('普通SQL查询怎么写', False),
])
def test_explicit_drawing_detection(text, expected):
    assert ai.wants_chen_diagram(text) is expected
