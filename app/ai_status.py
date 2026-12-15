"""Authenticated provider diagnostics. No completion calls or secret disclosure."""
import time
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException

from . import config
from .models import User
from .security import current_user
from .model_catalog import NAMES, PROVIDERS, available_model_ids, connection, effective_model, model_options

router = APIRouter(prefix='/api/v1/ai', tags=['AI 接入'])


def configuration(user):
    model = effective_model(user.ai_model)
    provider = PROVIDERS[model]
    base, key = connection(provider)
    return {
        'provider': NAMES[provider], 'mode': 'mock' if config.MODE == 'mock' else provider, 'model': model,
        'any_configured': bool(config.API_KEY or config.DEEPSEEK_API_KEY),
        'default_model': config.MODEL,
        'endpoint_host': urlparse(base).hostname or '',
        'key_configured': bool(key), 'timeout_seconds': config.ai_read_timeout(model),
        'status': 'demo' if config.MODE == 'mock' else 'not_checked' if key else 'not_configured',
        'notice': '离线示例不会调用在线模型。' if config.MODE == 'mock' else '连接状态尚未检查；配置密钥不代表服务已连通。',
    }


@router.get('/status')
def status(user: User = Depends(current_user)):
    return configuration(user)


@router.get('/models')
def models(user: User = Depends(current_user)):
    options, notice = model_options()
    return {
        'models': options, 'selected_model': effective_model(user.ai_model), 'default_model': config.MODEL,
        'notice': notice,
    }


@router.post('/check')
def check(user: User = Depends(current_user)):
    info = configuration(user)
    if config.MODE == 'mock':
        return info
    started = time.monotonic()
    if info['model'] not in available_model_ids(PROVIDERS[info['model']]):
        raise HTTPException(503, '鉴权成功，但所选模型不在可用列表中，请刷新模型选项或核对服务端配置。')
    info.update(status='verified', checked_at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                latency_ms=round((time.monotonic()-started)*1000),
                notice='已验证真实鉴权和模型可用性。此检查不生成回答，不代表回答质量评测通过。')
    return info
