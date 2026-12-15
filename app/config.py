import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+psycopg2:///study_assistant')
BASE_URL = 'https://api.openai.com/v1'
API_KEY = os.getenv('OPENAI_API_KEY', '').strip()
DEEPSEEK_BASE_URL = 'https://api.deepseek.com'
DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', '').strip()
AI_MODE = os.getenv('AI_MODE', 'auto')
if AI_MODE not in ('auto', 'mock', 'openai', 'deepseek'):
    raise RuntimeError('AI_MODE must be auto, mock, openai, or deepseek')
# The mode chooses the default. Both configured providers remain selectable online.
MODE = AI_MODE
if MODE == 'auto':
    MODE = 'openai' if API_KEY else 'deepseek' if DEEPSEEK_API_KEY else 'mock'
elif MODE == 'deepseek' and not DEEPSEEK_API_KEY and API_KEY:
    MODE = 'openai'  # Compatibility with older OpenAI-only installations.
MODEL = 'deepseek-flash' if MODE == 'deepseek' else 'gpt-6.2-astra'


def bounded_int(name, default, maximum):
    value = int(os.getenv(name, str(default)))
    if not 1 <= value <= maximum:
        raise RuntimeError(f'{name} must be between 1 and {maximum}')
    return value


# One Uvicorn process hosts HTTP requests and the study worker.
AI_GLOBAL_CONCURRENCY = bounded_int('AI_GLOBAL_CONCURRENCY', 10, 25)
AI_CONCURRENCY = {
    'openai': bounded_int('OPENAI_CONCURRENCY', 8, 25),
    'deepseek': bounded_int('DEEPSEEK_CONCURRENCY', 3, 25),
}
AI_QUEUE_LIMIT = bounded_int('AI_QUEUE_LIMIT', 12, 24)
AI_QUEUE_TIMEOUT = bounded_int('AI_QUEUE_TIMEOUT', 30, 120)
AI_TIMEOUT = float(os.getenv('AI_TIMEOUT', '35'))
AI_MAX_TOKENS = int(os.getenv('AI_MAX_TOKENS', '4096'))
DEEPSEEK_PRO_READ_TIMEOUT = bounded_int('DEEPSEEK_PRO_READ_TIMEOUT', 100, 180)


def ai_read_timeout(model):
    if model == 'deepseek-v4-pro':
        return max(AI_TIMEOUT, DEEPSEEK_PRO_READ_TIMEOUT)
    return AI_TIMEOUT


# A request still waiting on the slower model must not be reclaimed as abandoned.
_lease_timeout = ai_read_timeout('deepseek-v4-pro') if DEEPSEEK_API_KEY and MODE != 'mock' else AI_TIMEOUT
GENERATION_LEASE = max(300, int(_lease_timeout * 8 + AI_QUEUE_TIMEOUT * 4 + 30))
if not 256 <= AI_MAX_TOKENS <= 16384:
    raise RuntimeError('AI_MAX_TOKENS must be between 256 and 16384')
MAX_UPLOAD_BYTES = int(os.getenv('MAX_UPLOAD_BYTES', str(5 * 1024 * 1024)))
MAX_QUESTIONS = int(os.getenv('MAX_QUESTIONS', '500'))
if MAX_UPLOAD_BYTES < 1 or MAX_QUESTIONS < 1:
    raise RuntimeError('Upload limits must be positive')
COOKIE_SECURE = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
RUNTIME = ROOT / '.runtime'
RUNTIME.mkdir(exist_ok=True)
secret_file = RUNTIME / 'secret'
SECRET = os.getenv('APP_SECRET')
if not SECRET:
    try:
        fd = os.open(str(secret_file), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    SECRET = secret_file.read_text().strip()
