"""Account-scoped answer styles and model defaults shared by API and workers."""
from . import config


ANSWER_STYLES = {
    'basic': {
        'label': '基础讲解',
        'prompt': '基础讲解：先用直观语言解释，再说明关键条件与步骤；用户需要时给出简短例子。',
    },
    'concise': {
        'label': '简洁回答',
        'prompt': '简洁回答：直接给出结论和必要条件，省略重复背景；保证关键定义与限制完整。',
    },
    'detailed': {
        'label': '详细讲解',
        'prompt': '详细讲解：分层解释概念、成立条件、推导步骤与常见误区；围绕用户问题展开，避免无关扩展。',
    },
    'guided': {
        'label': '逐步引导',
        'prompt': '逐步引导：把问题拆成小步骤，先给当前步骤的提示，并提出一个有针对性的问题；用户明确要求完整答案时直接给出。',
    },
    'review': {
        'label': '考前复习',
        'prompt': '考前复习：按核心结论、适用条件、易混点整理；需要时使用紧凑对比表，不预测教师未提供的考点或考试范围。',
    },
}


def effective_model(user=None):
    settings = getattr(user, 'model_settings', None)
    return settings['model'] if settings else getattr(user, 'ai_model', None) or config.MODEL


def answer_prompt(user):
    return ANSWER_STYLES.get(getattr(user, 'answer_style', 'basic'), ANSWER_STYLES['basic'])['prompt']
