"""Provider checks use controlled transport and must never issue a completion."""
import httpx
import pytest
from fastapi.testclient import TestClient
from app import model_catalog, config
from app.main import app


def transport(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(config, 'API_KEY', 'status-test-secret')
    monkeypatch.setattr(model_catalog.httpx, 'Client', lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


def test_ai_diagnostics_require_login():
    with TestClient(app, headers={'X-Requested-With': 'StudyAssistant'}) as c:
        assert c.get('/api/v1/ai/status').status_code == 401
        assert c.get('/api/v1/ai/models').status_code == 401
        assert c.post('/api/v1/ai/check').status_code == 401


def test_ai_configuration_is_not_claimed_connected(client, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(config, 'API_KEY', 'status-test-secret')
    r = client.get('/api/v1/ai/status')
    assert r.json()['status'] == 'not_checked'
    assert r.json()['key_configured'] is True
    assert 'status-test-secret' not in r.text


def test_mock_connection_check_never_calls_provider(client, monkeypatch):
    monkeypatch.setattr(model_catalog.httpx, 'Client', lambda **kw: pytest.fail('Mock must not contact a provider'))
    assert client.post('/api/v1/ai/check').json()['status'] == 'demo'


def test_connection_check_verifies_auth_and_configured_model(client, monkeypatch):
    requests = []
    def handler(request):
        requests.append(request)
        assert request.method == 'GET' and request.url.path.endswith('/models')
        assert request.headers['Authorization'] == 'Bearer status-test-secret'
        return httpx.Response(200, json={'data': [{'id': config.MODEL}]})
    transport(monkeypatch, handler)
    r = client.post('/api/v1/ai/check')
    assert r.status_code == 200 and r.json()['status'] == 'verified'
    assert r.json()['latency_ms'] >= 0 and len(requests) == 1
    assert 'status-test-secret' not in r.text


@pytest.mark.parametrize('provider_status', [401, 402, 403, 429, 500])
def test_provider_check_failure_is_not_a_success_or_secret_leak(client, monkeypatch, provider_status):
    transport(monkeypatch, lambda request: httpx.Response(provider_status, text='private provider details'))
    r = client.post('/api/v1/ai/check')
    assert r.status_code == 502
    assert 'status-test-secret' not in r.text and 'private provider details' not in r.text


def test_provider_model_must_be_available(client, monkeypatch):
    transport(monkeypatch, lambda request: httpx.Response(200, json={'data': [{'id': 'other-model'}]}))
    assert client.post('/api/v1/ai/check').status_code == 503


def test_provider_network_failure_is_actionable(client, monkeypatch):
    def fail(request):
        raise httpx.ReadTimeout('private-network-address', request=request)
    transport(monkeypatch, fail)
    r = client.post('/api/v1/ai/check')
    assert r.status_code == 502 and '网络' in r.text and 'private-network-address' not in r.text
