"""Autorização: token de admin (X-Admin-Token) e token de sessão do login (Authorization: Bearer)."""
import hmac
from functools import wraps

from flask import current_app, request

from errors import ForbiddenError

ADMIN_HEADER = 'X-Admin-Token'
BEARER_PREFIX = 'Bearer '


def is_admin_request():
    # sem ADMIN_TOKEN configurado ninguém é admin
    expected = current_app.config.get('ADMIN_TOKEN', '')
    sent = request.headers.get(ADMIN_HEADER, '')
    return bool(expected) and hmac.compare_digest(sent.encode(), expected.encode())


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_admin_request():
            raise ForbiddenError('Acesso negado')
        return fn(*args, **kwargs)
    return wrapper


def current_user_id():
    """Id do usuário dono do token do login, ou None sem token válido."""
    header = request.headers.get('Authorization', '')
    if not header.startswith(BEARER_PREFIX):
        return None
    return current_app.extensions['token_service'].verify(header[len(BEARER_PREFIX):].strip())
