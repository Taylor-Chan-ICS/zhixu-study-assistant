import json

import httpx
import pytest

from app.ai import response_message
from app.chat_stream import provider_response


def sse(*events):
    body = ''.join('data: ' + json.dumps(event) + '\r\n\r\n' for event in events)
    return httpx.Response(200, text=body, headers={'Content-Type': 'text/event-stream; charset=utf-8'})


def added(item_id, phase):
    return {'type': 'response.output_item.added',
            'item': {'type': 'message', 'id': item_id, 'phase': phase}}


def delta(item_id, text):
    return {'type': 'response.output_text.delta', 'item_id': item_id, 'content_index': 0, 'delta': text}


def test_provider_preview_decodes_answer_without_commentary_or_json_fields():
    answer = r'{"content":"第一行\n第二行","reference_ids":[]}'
    completed = {'status': 'completed', 'output': [
        {'type': 'message', 'phase': 'final_answer', 'content': [{'type': 'output_text', 'text': answer}]},
    ]}
    received = []
    response = sse(
        added('notes', 'commentary'), delta('notes', '{"content":"内部说明"}'),
        added('answer', 'final_answer'), delta('answer', '{"content":'),
        delta('notes', '{"content":"其他消息"}'),
        delta('answer', r'"第一行\n第'), delta('answer', '二行","reference_ids":[]}'),
        {'type': 'response.completed', 'response': completed},
    )
    final = provider_response(response, received.append)
    assert received[:2] == ['', '第一行\n第']
    assert all('内部说明' not in text and 'reference_ids' not in text for text in received)
    assert response_message(final, True)['content'] == answer


def test_truncated_provider_stream_cannot_be_treated_as_final():
    response = sse(added('answer', 'final_answer'), delta('answer', '{"content":"不完整'))
    received = []
    with pytest.raises(httpx.ReadError):
        provider_response(response, received.append)
    assert received[-1] == '不完整'
