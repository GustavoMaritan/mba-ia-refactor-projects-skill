import hmac
from functools import wraps

from flask import current_app, g, jsonify, request

from src.errors import UnauthorizedError


def is_admin_request():
    """True quando o header X-Admin-Token bate com o ADMIN_TOKEN da config.

    Sem ADMIN_TOKEN configurado ninguém é admin.
    """
    expected = current_app.config.get("ADMIN_TOKEN", "")
    sent = request.headers.get("X-Admin-Token", "")
    # comparação em bytes: str com caractere não-ASCII faria compare_digest levantar TypeError
    return bool(expected) and hmac.compare_digest(sent.encode("utf-8"), expected.encode("utf-8"))


def admin_required(fn):
    """Bloqueia a rota com 403 para quem não manda o token de admin."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_admin_request():
            return jsonify({"erro": "Acesso negado"}), 403
        return fn(*args, **kwargs)

    return wrapper


def login_required(fn):
    """Exige `Authorization: Bearer <token>` do login e guarda o dono em g.usuario_id."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        esquema, _, token = request.headers.get("Authorization", "").partition(" ")
        usuario_id = current_app.extensions["tokens"].ler(token.strip()) if esquema.lower() == "bearer" else None
        if usuario_id is None:
            raise UnauthorizedError("Faça login para continuar")
        g.usuario_id = usuario_id
        return fn(*args, **kwargs)

    return wrapper
