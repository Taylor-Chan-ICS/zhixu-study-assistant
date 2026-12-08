"""Regression tests for ranked, course-scoped search of saved messages."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app import ai
from app.models import Conversation, Course, User, KnowledgePoint, Message, MessageKnowledgePoint


API = '/api/v1'
BASE_TIME = datetime(2026, 11, 20, 8, tzinfo=timezone.utc)


def conversation(client, name):
    course = client.post(f'{API}/courses', json={'name': name}).raise_for_status().json()
    chat = client.post(f'{API}/conversations', json={
        'title': '历史检索测试', 'course_id': course['id'],
    }).raise_for_status().json()
    return course['id'], chat['id']


def keyword_point(db, course_id, name, aliases):
    point = KnowledgePoint(course_id=course_id, name=name, aliases=aliases, chapter='课程术语')
    db.add(point)
    db.flush()
    return point


def saved_message(db, conversation_id, content, minute=0, reply_to=None):
    message = Message(conversation_id=conversation_id, content=content, status='success',
                      role='assistant' if reply_to is not None else 'user', reply_to_id=reply_to,
                      created_at=BASE_TIME + timedelta(minutes=minute))
    db.add(message)
    db.flush()
    return message


def search(client, course_id, **params):
    return client.get(f'{API}/history', params={
        'course_id': course_id, **params,
    }).raise_for_status().json()


def message_ids(result):
    return [item['id'] for item in result['items']]


def test_ranked_history_prefers_exact_phrase_then_direct_terms_and_keeps_ties_stable(client, db):
    course_id, chat_id = conversation(client, '相关性排序')
    keyword_point(db, course_id, '巴斯范式', ['BCNF'])
    phrase = saved_message(db, chat_id, '示例主题：BCNF 分解。')
    earlier_id = saved_message(db, chat_id, '如何分解才能满足 BCNF？', minute=1)
    later_id = saved_message(db, chat_id, '分解成 bcnf 的过程。', minute=1)
    alias_only = saved_message(db, chat_id, '巴斯范式和无损分解。', minute=2)
    saved_message(db, chat_id, '只讨论无损分解。', minute=3)
    saved_message(db, chat_id, '只讨论 BCNF。', minute=4)
    db.commit()

    first = search(client, course_id, keyword='bcnf 分解', page_size=2)
    second = search(client, course_id, keyword='bcnf 分解', page_size=2, page=2)
    assert first['sort'] == second['sort'] == 'relevance'
    assert first['total'] == second['total'] == 4
    assert message_ids(first) + message_ids(second) == [phrase.id, later_id.id, earlier_id.id, alias_only.id]

    recent = search(client, course_id, keyword='bcnf 分解', sort='recent')
    assert recent['sort'] == 'recent'
    assert message_ids(recent) == [alias_only.id, later_id.id, earlier_id.id, phrase.id]

    oldest_first = search(client, course_id, keyword='bcnf 分解', sort='oldest', page_size=2)
    oldest_second = search(client, course_id, keyword='bcnf 分解', sort='oldest', page_size=2, page=2)
    assert oldest_first['sort'] == oldest_second['sort'] == 'oldest'
    assert message_ids(oldest_first) == [phrase.id, earlier_id.id]
    assert message_ids(oldest_second) == [later_id.id, alias_only.id]


def test_aliases_expand_both_directions_only_in_the_current_course(client, db):
    course_id, chat_id = conversation(client, '关系数据库')
    other_course, other_chat = conversation(client, '另一门课')
    keyword_point(db, course_id, '第三范式', ['3NF'])
    long_name = saved_message(db, chat_id, '第三范式的拆分步骤。')
    abbreviation = saved_message(db, chat_id, '如何判断 3NF？')
    saved_message(db, other_chat, '第三范式在另一门课里的记录。')
    db.commit()

    short_query = search(client, course_id, keyword='3nf')
    assert message_ids(short_query) == [abbreviation.id, long_name.id]
    assert any(part['match'] and part['text'] == '第三范式'
               for part in short_query['items'][1]['search_excerpt'])
    assert message_ids(search(client, course_id, keyword='第三范式')) == [long_name.id, abbreviation.id]
    assert search(client, other_course, keyword='3nf')['total'] == 0

    client.post(f'{API}/auth/login', json={'login_name': 'demo_b', 'password': 'StudyDemo123!'}).raise_for_status()
    assert client.get(f'{API}/history', params={'course_id': course_id, 'keyword': '3NF'}).status_code == 404


def test_broad_chinese_keyword_finds_subtopic_abbreviations_in_current_course(client, db):
    course_id, chat_id = conversation(client, '范式检索')
    other_course, other_chat = conversation(client, '另一个范式目录')
    keyword_point(db, course_id, '2NF 定义以及潜在异常', ['第二范式', '2NF'])
    keyword_point(db, course_id, '3NF 定义以及潜在异常', ['第三范式', '3NF'])
    keyword_point(db, course_id, 'BCNF 定义以及性质', ['巴斯范式', 'BCNF'])
    keyword_point(db, other_course, '第五范式', ['5NF'])
    direct = saved_message(db, chat_id, '为什么需要范式分解？')
    second = saved_message(db, chat_id, '2NF 要消除部分依赖。', minute=1)
    third = saved_message(db, chat_id, '如何分解才能满足 3nf？', minute=2)
    boyce_codd = saved_message(db, chat_id, 'BCNF 的判定规则。', minute=3)
    saved_message(db, chat_id, '5NF 分解时要判断连接依赖。', minute=4)
    other = saved_message(db, other_chat, '再看看 5NF。', minute=5)
    db.commit()

    result = search(client, course_id, keyword='范式')
    assert message_ids(result) == [direct.id, boyce_codd.id, third.id, second.id]
    assert [part['text'] for part in result['items'][2]['search_excerpt'] if part['match']] == ['3nf']
    assert message_ids(search(client, course_id, keyword='范式 分解')) == [direct.id, third.id]
    assert message_ids(search(client, other_course, keyword='范式')) == [other.id]


@pytest.mark.parametrize(('keyword', 'spelling'), [
    ('范式', '3NF'),
    ('依赖', 'FD'),
    ('连接', 'JOIN'),
    ('索引', 'B-tree'),
    ('分组', 'GROUP BY'),
    ('group by', '分组查询'),
])
def test_course_catalog_recovers_related_spellings_across_topics(client, db, keyword, spelling):
    courses = client.get(f'{API}/courses').raise_for_status().json()
    course_id = next(course['id'] for course in courses if course['name'] == '数据库系统概论')
    chat_id = client.post(f'{API}/conversations', json={
        'title': '课程术语检索验证', 'course_id': course_id,
    }).raise_for_status().json()['id']
    hit = saved_message(db, chat_id, f'{spelling} 使用示例。检索验证样例。')
    saved_message(db, chat_id, f'{spelling} 其他讨论。')
    saved_message(db, chat_id, '集合运算。检索验证样例。')
    db.commit()

    result = search(client, course_id, keyword=f'{keyword} 检索验证样例')
    assert message_ids(result) == [hit.id]
    assert spelling in [part['text'] for part in result['items'][0]['search_excerpt'] if part['match']]


def test_english_alias_expansion_does_not_match_inside_unrelated_words(client, db):
    course_id, chat_id = conversation(client, '英文术语边界')
    keyword_point(db, course_id, '聚合函数', ['COUNT', 'SUM'])
    hit = saved_message(db, chat_id, 'account 的汇总用 SUM(value)，再用 COUNT(*) 算行数。')
    near_miss = saved_message(db, chat_id, 'account summary 里可以看行数。', minute=1)
    db.commit()

    result = search(client, course_id, keyword='聚合')
    assert message_ids(result) == [hit.id]
    assert [part['text'] for part in result['items'][0]['search_excerpt'] if part['match']] == ['SUM', 'COUNT']
    assert near_miss.id in message_ids(search(client, course_id, keyword='count'))


def test_ai_history_uses_the_page_match_rules_without_reading_future_messages(client, db):
    course_id, chat_id = conversation(client, '历史工具检索')
    keyword_point(db, course_id, '第三范式', ['3NF'])
    direct = saved_message(db, chat_id, '第三范式涉及函数依赖。')
    alias = saved_message(db, chat_id, '3NF 也讨论了函数依赖。', minute=1)
    current = saved_message(db, chat_id, '查询今天的范式讨论。', minute=2)
    later = saved_message(db, chat_id, '范式在问答之后又有新的记录。', minute=3)
    db.commit()

    conv = db.get(Conversation, chat_id)
    trace, allowed = [], set()
    user = db.scalar(select(User).join(Course).where(Course.id == course_id))
    hits = ai.run_search(db, user, conv, current,
                         {'keyword':'范式'}, trace, allowed)
    assert message_ids(search(client, course_id, keyword='范式')) == [later.id, current.id, direct.id, alias.id]
    assert [hit['id'] for hit in hits] == [direct.id, alias.id]
    assert allowed == {direct.id, alias.id}


def test_excerpt_and_role_filters_work_with_literal_symbols_time_and_tags(client, db):
    course_id, chat_id = conversation(client, '组合筛选')
    point = keyword_point(db, course_id, 'SQL 特殊字符', [])
    question = saved_message(db, chat_id, '说明 100%_test 的匹配。')
    content = '甲' * 450 + '<b>100%_TEST</b> 按字面量查找。' + '乙' * 450
    answer = saved_message(db, chat_id, content, minute=1, reply_to=question.id)
    other_question = saved_message(db, chat_id, '说明 100ABtest 的匹配。', minute=2)
    near_miss = saved_message(db, chat_id, '不应返回 100ABtest。', minute=3, reply_to=other_question.id)
    for message in (question, answer, near_miss):
        db.add(MessageKnowledgePoint(message_id=message.id, knowledge_point_id=point.id, source='manual'))
    db.commit()

    params = {'keyword': '100%_test', 'role': 'assistant',
              'knowledge_point_ids': point.id, 'start_time': BASE_TIME.isoformat()}
    result = search(client, course_id, **params)
    assert result['filters']['role'] == 'assistant'
    assert result['total'] == 1 and message_ids(result) == [answer.id]
    item = result['items'][0]
    excerpt = item['search_excerpt']
    assert item['content'] == content
    assert len(''.join(part['text'] for part in excerpt)) <= 260
    assert [part['text'] for part in excerpt if part['match']] == ['100%_TEST']
    assert '<b>' in ''.join(part['text'] for part in excerpt if not part['match'])
    assert search(client, course_id, **{
        **params, 'start_time': (BASE_TIME + timedelta(minutes=2)).isoformat(),
    })['total'] == 0

    without_keyword = search(client, course_id, role='user')
    assert without_keyword['sort'] == 'recent'
    assert message_ids(without_keyword) == [other_question.id, question.id]
    assert all('search_excerpt' not in item for item in without_keyword['items'])
    oldest = search(client, course_id, role='user', sort='oldest')
    assert oldest['sort'] == 'oldest'
    assert message_ids(oldest) == [question.id, other_question.id]


def test_empty_sentence_search_suggests_a_course_term_without_expanding_the_query(client, db):
    course_id, chat_id = conversation(client, '自然输入')
    other_course, other_chat = conversation(client, '不同术语')
    keyword_point(db, course_id, '第三范式', ['3NF'])
    keyword_point(db, course_id, '范式的分解', [])
    hit = saved_message(db, chat_id, '用函数依赖判断 3NF。')
    saved_message(db, other_chat, '那次我们讨论过第三范式。')
    db.commit()

    sentence = '我们之前聊过第三范式吗'
    empty = search(client, course_id, keyword=sentence)
    assert empty['total'] == 0
    assert empty['suggested_keyword'] == '第三范式'
    assert search(client, other_course, keyword=sentence)['suggested_keyword'] is None
    accepted = search(client, course_id, keyword=empty['suggested_keyword'])
    assert message_ids(accepted) == [hit.id]
    assert accepted['suggested_keyword'] is None
