"""Authenticated provider diagnostics. No completion calls or secret disclosure."""
import time
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException

from . import config, model_settings
from .models import User
from .security import current_user
from .preferences import effective_model
from .model_catalog import available_model_ids, model_options

router = APIRouter(prefix='/api/v1/ai', tags=['AI 接入'])


def configuration(user=None):
    settings = model_settings.resolve(model_settings.for_user(user))
    return {
        'provider': 'DeepSeek' if urlparse(settings['base_url']).hostname == 'api.deepseek.com' else '兼容模型服务', 'mode': settings['mode'], 'model': effective_model(user),
        'default_model': config.MODEL,
        'endpoint_host': urlparse(settings['base_url']).hostname or '',
        'key_configured': bool(settings['api_key']), 'timeout_seconds': config.AI_TIMEOUT,
        'status': 'demo' if settings['mode'] == 'mock' else 'not_checked' if settings['api_key'] else 'not_configured',
        'notice': '离线示例不会调用在线模型。' if settings['mode'] == 'mock' else '连接状态尚未检查；配置密钥不代表服务已连通。',
    }


@router.get('/status')
def status(user: User = Depends(current_user)):
    return configuration(user)


@router.get('/models')
def models(user: User = Depends(current_user)):
    settings = model_settings.resolve(user.model_settings)
    with model_settings.using(user.model_settings):
        options = model_options()
    return {
        'models': options, 'selected_model': effective_model(user), 'default_model': config.MODEL,
        'notice': ('离线示例不提供在线模型选择。' if settings['mode'] == 'mock' else
                   '仅列出当前服务可用且已适配的模型；选择仅影响你的账号。' if options else
                   '当前服务未返回本系统支持的在线模型，请检查服务端配置。'),
    }


@router.post('/check')
def check(user: User = Depends(current_user)):
    info = configuration(user)
    settings = model_settings.resolve(user.model_settings)
    if settings['mode'] == 'mock':
        return info
    if not settings['api_key']:
        raise HTTPException(503, '尚未配置 API 密钥，请在本机配置并重启服务。')
    started = time.monotonic()
    with model_settings.using(user.model_settings):
        available = available_model_ids()
    if effective_model(user) not in available:
        raise HTTPException(503, '鉴权成功，但所选模型不在可用列表中，请刷新模型选项或核对服务端配置。')
    info.update(status='verified', checked_at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                latency_ms=round((time.monotonic()-started)*1000),
                notice='已验证真实鉴权和模型可用性。此检查不生成回答，不代表回答质量评测通过。')
    return info
