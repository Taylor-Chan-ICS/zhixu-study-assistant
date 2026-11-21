import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+psycopg2:///study_assistant')
MODEL = 'gpt-6.2-astra'
BASE_URL = 'https://api.openai.com/v1'
API_KEY = os.getenv('OPENAI_API_KEY', '').strip()
AI_MODE = os.getenv('AI_MODE', 'auto')
# Existing installs used this value to explicitly request online generation.
if AI_MODE == 'deepseek':
    AI_MODE = 'openai'
if AI_MODE not in ('auto', 'mock', 'openai'):
    raise RuntimeError('AI_MODE must be auto, mock, or openai')
MODE = 'openai' if AI_MODE == 'openai' or (AI_MODE == 'auto' and API_KEY) else 'mock'
AI_TIMEOUT = float(os.getenv('AI_TIMEOUT', '35'))
AI_MAX_TOKENS = int(os.getenv('AI_MAX_TOKENS', '4096'))
GENERATION_LEASE = max(300, int(AI_TIMEOUT * 6 + 30))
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
