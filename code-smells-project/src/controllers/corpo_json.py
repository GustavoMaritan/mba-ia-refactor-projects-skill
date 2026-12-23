import json

from flask import request

from src.errors import ValidationError


def ler_corpo():
    """Corpo JSON da requisição como dict; {} quando não há JSON. Outro tipo de JSON é erro 400."""
    try:
        dados = request.get_json(silent=True)
        # surrogate solto ("\ud800") passa no parser, mas o SQLite não grava
        json.dumps(dados, ensure_ascii=False).encode("utf-8")
    except (UnicodeEncodeError, RecursionError):
        raise ValidationError("Dados inválidos")
    if dados is None:
        return {}
    if not isinstance(dados, dict):
        raise ValidationError("Dados inválidos")
    return dados
