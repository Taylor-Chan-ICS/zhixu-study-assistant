import hashlib
import hmac
import secrets
from fastapi import Depends, HTTPException, Request
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from sqlalchemy.orm import Session
from .config import SECRET
from .db import get_db
from .models import User

signer = URLSafeTimedSerializer(SECRET, salt='study-login-v1')

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 600000).hex()
    return 'pbkdf2_sha256$600000$' + salt + '$' + digest

def verify_password(password, stored):
    try:
        method, rounds, salt, expected = stored.split('$')
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), int(rounds)).hex()
        return method == 'pbkdf2_sha256' and hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False

def current_user(request: Request, db: Session = Depends(get_db)):
    try:
        data = signer.loads(request.cookies.get('study_session', ''), max_age=86400)
        user = db.get(User, data['user_id'])
    except (BadSignature, SignatureExpired, KeyError, TypeError):
        user = None
    if not user:
        raise HTTPException(401, '请先登录')
    return user
