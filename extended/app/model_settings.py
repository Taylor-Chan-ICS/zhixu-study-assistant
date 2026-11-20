import os
from urllib.parse import urlsplit
from contextlib import contextmanager
from contextvars import ContextVar

from . import config

_current = ContextVar('model_settings', default=None)


def for_user(user):
    return getattr(user, 'model_settings', None)


def resolve(settings):
    return settings or {
        'mode': config.MODE, 'base_url': config.BASE_URL, 'model': config.MODEL,
        'api_key': config.API_KEY, 'tools': True,
    }


def active():
    return resolve(_current.get())


@contextmanager
def using(settings):
    token = _current.set(settings)
    try:
        yield
    finally:
        _current.reset(token)

def allowed_url(url):
    try:
        parts = urlsplit(url)
        hosts = {'api.openai.com', 'api.deepseek.com', 'dashscope.aliyuncs.com'}
        hosts.update(host.strip().lower() for host in os.getenv('STUDY_ALLOWED_AI_HOSTS', '').split(',') if host.strip())
        return (parts.scheme == 'https' and parts.hostname in hosts and parts.port in (None, 443)
                and not any((parts.username, parts.password, parts.query, parts.fragment))
                and not any(c.isspace() or c == chr(92) for c in url))
    except ValueError:
        return False


def check_endpoint():
    settings = active()
    if _current.get() is not None and not allowed_url(settings['base_url']):
        raise ValueError('当前模型服务地址未获本机授权，请更新模型设置。')
    return settings
