import logging

from flask import json, jsonify
from werkzeug.exceptions import HTTPException

from src.errors import AppError

logger = logging.getLogger(__name__)

MENSAGENS_HTTP = {404: "Rota não encontrada", 405: "Método não permitido", 413: "Requisição muito grande"}


def register_error_handlers(app):
    @app.errorhandler(AppError)
    def handle_app_error(err):
        return jsonify(err.corpo()), err.status

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        response = err.get_response()
        if response.status_code >= 400:
            # mantém status e headers (ex.: Allow no 405), troca só o HTML por JSON
            response.data = json.dumps({"erro": MENSAGENS_HTTP.get(err.code, err.name)})
            response.content_type = "application/json"
        return response

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        logger.exception("erro inesperado")
        # detalhe fica só no log; o cliente recebe mensagem genérica
        return jsonify({"erro": "Erro interno do servidor"}), 500
