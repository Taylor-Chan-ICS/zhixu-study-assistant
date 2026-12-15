"""Provider-verified model choices. Model discovery never generates an answer."""
import httpx
from fastapi import HTTPException

from . import config


# Explicit provider allowlists prevent cross-provider routing.
OPENAI_MODELS = {
    'gpt-6.2-sol': 'GPT-6.2 Sol',
    'gpt-6.2-astra': 'GPT-6.2 Astra',
    'gpt-6.1-terra': 'GPT-6.1 Terra',
    'gpt-6.1-sol': 'GPT-6.1 Sol',
    'gpt-6-astra': 'GPT-6 Astra',
    'gpt-6-sol': 'GPT-6 Sol',
    'gpt-6-luna': 'GPT-6 Luna',
    'gpt-5.6-sol': 'GPT-5.6 Sol',
    'gpt-5.6-terra': 'GPT-5.6 Terra',
    'gpt-5.6-luna': 'GPT-5.6 Luna',
}


DEEPSEEK_MODELS = {
    'deepseek-flash': 'DeepSeek V4.1 Flash',
    'deepseek-v4-pro': 'DeepSeek V4 Pro',
}
MODELS = {'openai': OPENAI_MODELS, 'deepseek': DEEPSEEK_MODELS}
NAMES = {'openai': 'OpenAI', 'deepseek': 'DeepSeek'}
PROVIDERS = {model: name for name, models in MODELS.items() for model in models}


def connection(provider):
    if provider == 'deepseek':
        return config.DEEPSEEK_BASE_URL, config.DEEPSEEK_API_KEY
    if provider == 'openai':
        return config.BASE_URL, config.API_KEY
    raise ValueError('Unknown AI provider')


def effective_model(model_id):
    # Keep recognized choices even if their key is later removed. Never send a
    # saved question or background job to another provider on credential failure.
    return model_id if model_id in PROVIDERS else config.MODEL


def model_mode(model_id):
    return 'mock' if config.MODE == 'mock' else PROVIDERS[effective_model(model_id)]


def available_model_ids(provider):
    """Verify a fresh catalogue with only the targeted provider's credential."""
    if config.MODE == 'mock':
        return set()
    base, key = connection(provider)
    name = NAMES[provider]
    if not key:
        raise HTTPException(503, f'尚未配置 {name} API 密钥，请联系管理员。')
    try:
        with httpx.Client(timeout=min(5.0, max(1.0, config.AI_TIMEOUT))) as client:
            response = client.get(base + '/models', headers={'Authorization': 'Bearer ' + key})
        if response.status_code != 200:
            reason = {401: '密钥无效或已过期', 402: '账户余额或额度不足', 403: '账户没有访问权限',
                      404: '模型列表接口不存在', 429: '服务限流，请稍后重试'}.get(response.status_code, '服务暂时不可用')
            raise HTTPException(502, f'{name} 模型目录检查未通过：{reason}（HTTP {response.status_code}）。')
        body = response.json()
        if not isinstance(body, dict) or not isinstance(body.get('data'), list):
            raise ValueError('Invalid model catalogue')
        return {row['id'] for row in body['data'] if isinstance(row, dict)
                and isinstance(row.get('id'), str) and row['id'] in MODELS[provider]}
    except httpx.HTTPError:
        raise HTTPException(502, f'{name} 连接检查超时或网络不可用，请稍后重试。') from None
    except (ValueError, TypeError, KeyError):
        raise HTTPException(502, f'{name} 模型列表格式异常，暂时无法确认连接。') from None


def model_options():
    if config.MODE == 'mock':
        return [], '离线示例不提供在线模型选择。'
    options, errors = [], []
    for provider, models in MODELS.items():
        if not connection(provider)[1]:
            continue
        try:
            available = available_model_ids(provider)
        except HTTPException as exc:
            errors.append(exc)
            continue
        for model, label in models.items():
            if model in available:
                options.append({'id': model, 'label': label, 'provider': NAMES[provider],
                                'mode': provider, 'supports_images': model != 'deepseek-v4-pro'})
    if errors and not options:
        raise errors[0]
    notice = ' '.join(error.detail for error in errors)
    return options, notice if options else '没有可用的在线模型，请检查服务器配置。'


def validate_model_selection(model_id):
    if model_id not in PROVIDERS:
        raise HTTPException(422, '请选择本系统支持的模型。')
    if config.MODE == 'mock':
        raise HTTPException(503, '当前为离线示例模式，请配置在线模型服务后再选择模型。')
    if model_id not in available_model_ids(PROVIDERS[model_id]):
        raise HTTPException(503, '所选模型不在当前服务的可用列表中，请刷新模型列表后重试。')
    return model_id
