import hmac
from functools import wraps

from flask import current_app, jsonify, request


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
