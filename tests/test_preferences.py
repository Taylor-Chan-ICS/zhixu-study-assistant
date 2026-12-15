"""Account preference persistence and verified online model choices."""
import httpx
import pytest
from sqlalchemy import select

from app import config, model_catalog
from app.models import User
from app.preferences import ANSWER_STYLES, answer_prompt


A = '/api/v1'


def provider(monkeypatch, handler):
    real_client = httpx.Client
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(config, 'API_KEY', 'preference-test-secret')
    monkeypatch.setattr(model_catalog.httpx, 'Client',
                        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))


def catalogue(*models):
    return httpx.Response(200, json={'data': [{'id': model} for model in models]})


@pytest.mark.parametrize('style', list(ANSWER_STYLES))
def test_answer_styles_persist_without_contacting_provider(client, db, monkeypatch, style):
    monkeypatch.setattr(model_catalog.httpx, 'Client', lambda **kwargs: pytest.fail('Style updates are local'))
    response = client.patch(A + '/me/preferences', json={'answer_style': style})
    assert response.status_code == 200, response.text
    assert response.json() == {'answer_style': style, 'ai_model': config.MODEL}
    assert client.get(A + '/me').json()['answer_style'] == style
    stored = db.scalar(select(User).where(User.login_name == 'demo_a'))
    assert stored.answer_style == style
    assert answer_prompt(stored) == ANSWER_STYLES[style]['prompt']


@pytest.mark.parametrize('payload', [{}, {'answer_style': None}, {'ai_model': None},
                                     {'answer_style': 'invented'}, {'ai_model': ' '},
                                     {'answer_style': 'review', 'unknown': 'value'}])
def test_empty_or_invalid_preference_updates_are_rejected(client, payload):
    before = client.get(A + '/me').json()
    assert client.patch(A + '/me/preferences', json=payload).status_code == 422
    assert client.get(A + '/me').json() == before


def test_online_choices_are_provider_verified_filtered_and_deduplicated(client, monkeypatch):
    expected = ['gpt-6.2-sol', 'gpt-6.2-astra', 'gpt-6.1-terra', 'gpt-6.1-sol', 'gpt-6-astra',
                'gpt-6-sol', 'gpt-6-luna', 'gpt-5.6-sol', 'gpt-5.6-terra', 'gpt-5.6-luna']
    calls = []
    def handler(request):
        calls.append(request)
        assert request.method == 'GET' and request.url.path.endswith('/models')
        assert request.headers['authorization'] == 'Bearer preference-test-secret'
        return catalogue(*reversed(expected), 'gpt-4.1', 'deepseek-v4-pro', config.MODEL)
    provider(monkeypatch, handler)
    response = client.get(A + '/ai/models')
    assert response.status_code == 200
    assert [model['id'] for model in response.json()['models']] == expected
    assert response.json()['selected_model'] == config.MODEL
    assert response.json()['default_model'] == config.MODEL
    assert len(calls) == 1
    assert 'preference-test-secret' not in response.text


def test_model_and_style_selection_persist_only_for_current_account(client, db, monkeypatch):
    picked = 'gpt-6.1-sol'
    provider(monkeypatch, lambda request: catalogue(config.MODEL, picked))
    response = client.patch(A + '/me/preferences', json={'answer_style': 'review', 'ai_model': picked})
    assert response.status_code == 200, response.text
    assert response.json() == {'answer_style': 'review', 'ai_model': picked}
    assert client.get(A + '/ai/status').json()['model'] == picked
    assert client.get(A + '/ai/models').json()['selected_model'] == picked
    assert client.post(A + '/ai/check').json()['model'] == picked
    stored = db.scalar(select(User).where(User.login_name == 'demo_a'))
    assert stored.ai_model == picked
    client.post(A + '/auth/logout')
    assert client.post(A + '/auth/login', json={'login_name': 'demo_b', 'password': 'StudyDemo123!'}).status_code == 200
    other = client.get(A + '/me').json()
    assert other['answer_style'] == 'concise' and other['ai_model'] == config.MODEL
    assert client.get(A + '/ai/status').json()['model'] == config.MODEL


def test_unavailable_model_does_not_partially_save_style(client, monkeypatch):
    provider(monkeypatch, lambda request: catalogue('other-model'))
    response = client.patch(A + '/me/preferences', json={'answer_style': 'detailed', 'ai_model': config.MODEL})
    assert response.status_code == 503
    current = client.get(A + '/me').json()
    assert current['answer_style'] == 'basic' and current['ai_model'] == config.MODEL


@pytest.mark.parametrize('model_id', ['gpt-4.1', 'deepseek-reasoner', 'invented-model'])
def test_unknown_model_is_rejected_before_any_provider_call(client, monkeypatch, model_id):
    monkeypatch.setattr(model_catalog.httpx, 'Client', lambda **kwargs: pytest.fail('Unsupported model must be rejected locally'))
    assert client.patch(A + '/me/preferences', json={'ai_model': model_id}).status_code == 422


def test_model_selection_rechecks_current_provider_availability(client, monkeypatch):
    responses = [catalogue(config.MODEL), catalogue('other-model')]
    provider(monkeypatch, lambda request: responses.pop(0))
    assert len(client.get(A + '/ai/models').json()['models']) == 1
    assert client.patch(A + '/me/preferences', json={'ai_model': config.MODEL}).status_code == 503
    assert client.get(A + '/me').json()['ai_model'] == config.MODEL


def test_offline_mode_lists_no_online_models_or_provider_calls(client, monkeypatch):
    monkeypatch.setattr(model_catalog.httpx, 'Client', lambda **kwargs: pytest.fail('Offline mode must stay offline'))
    response = client.get(A + '/ai/models')
    assert response.status_code == 200 and response.json()['models'] == []
    assert '离线' in response.json()['notice']
    assert client.patch(A + '/me/preferences', json={'ai_model': config.MODEL}).status_code == 503


@pytest.mark.parametrize('body', [{'data': None}, {'data': 'invalid'}, [], {'models': []}])
def test_malformed_provider_catalogue_is_not_presented_as_success(client, monkeypatch, body):
    provider(monkeypatch, lambda request: httpx.Response(200, json=body))
    response = client.get(A + '/ai/models')
    assert response.status_code == 502 and '格式异常' in response.text


def test_failed_provider_catalogue_is_sanitized_and_selection_is_atomic(client, monkeypatch):
    provider(monkeypatch, lambda request: httpx.Response(401, text='preference-test-secret private response'))
    for response in [client.get(A + '/ai/models'),
                     client.patch(A + '/me/preferences', json={'answer_style': 'guided', 'ai_model': config.MODEL})]:
        assert response.status_code == 502
        assert 'preference-test-secret' not in response.text and 'private response' not in response.text
    assert client.get(A + '/me').json()['answer_style'] == 'basic'


def test_preferences_retain_same_origin_guard(client):
    response = client.patch(A + '/me/preferences', json={'answer_style': 'detailed'},
                            headers={'Origin': 'https://other-site.invalid'})
    assert response.status_code == 403
    assert client.get(A + '/me').json()['answer_style'] == 'basic'
