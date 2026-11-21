"""Provider-verified model choices. Model discovery never generates an answer."""
import httpx
from fastapi import HTTPException

from . import config


# Display order follows the model picker. Only IDs also returned by OpenAI can be selected.
COMPATIBLE_MODELS = {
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


def effective_model(model_id):
    """Resolve old or unset account preferences and worker snapshots locally."""
    return model_id if model_id in COMPATIBLE_MODELS else config.MODEL


def available_model_ids():
    """Read a fresh catalogue so a failed check cannot reuse an old success."""
    if config.MODE == 'mock':
        return set()
    if not config.API_KEY:
        raise HTTPException(503, '尚未配置 API 密钥，请在本机配置并重启服务。')
    try:
        with httpx.Client(timeout=min(10.0, max(1.0, config.AI_TIMEOUT))) as client:
            response = client.get(config.BASE_URL + '/models', headers={'Authorization': 'Bearer ' + config.API_KEY})
        if response.status_code != 200:
            reason = {401: '密钥无效或已过期', 402: '账户额度不足', 403: '账户没有访问权限',
                      404: '模型列表接口不存在', 429: '服务限流，请稍后重试'}.get(response.status_code, '服务商暂时不可用')
            raise HTTPException(502, f'模型目录检查未通过：{reason}（HTTP {response.status_code}）。')
        body = response.json()
        if not isinstance(body, dict) or not isinstance(body.get('data'), list):
            raise ValueError('Invalid model catalogue')
        return {row['id'] for row in body['data'] if isinstance(row, dict)
                and isinstance(row.get('id'), str) and row['id'].strip()}
    except httpx.HTTPError:
        raise HTTPException(502, '连接检查超时或网络不可用，请检查网络与本机接口配置。') from None
    except (ValueError, TypeError, KeyError):
        raise HTTPException(502, '服务商模型列表格式异常，暂时无法确认连接。') from None


def model_options():
    available = available_model_ids()
    return [{'id': model_id, 'label': label, 'description': '用于课程问答、资料整理和出题。'}
            for model_id, label in COMPATIBLE_MODELS.items() if model_id in available]


def validate_model_selection(model_id):
    if model_id not in COMPATIBLE_MODELS:
        raise HTTPException(422, '请选择本系统支持的模型。')
    if config.MODE == 'mock':
        raise HTTPException(503, '当前为离线示例模式，请配置在线模型服务后再选择模型。')
    if model_id not in available_model_ids():
        raise HTTPException(503, '所选模型不在当前服务的可用列表中，请刷新模型列表后重试。')
    return model_id
