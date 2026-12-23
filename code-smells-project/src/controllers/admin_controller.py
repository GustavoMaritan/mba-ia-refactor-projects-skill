from flask import jsonify

from src.controllers.corpo_json import ler_corpo
from src.middlewares.auth import is_admin_request


class AdminController:
    def __init__(self, service):
        self.service = service

    def index(self):
        return jsonify({
            "mensagem": "Bem-vindo à API da Loja",
            "versao": self.service.settings.APP_VERSION,
            "endpoints": {
                "produtos": "/produtos",
                "usuarios": "/usuarios",
                "pedidos": "/pedidos",
                "login": "/login",
                "relatorios": "/relatorios/vendas",
                "health": "/health",
            },
        })

    def health(self):
        return jsonify(self.service.health(detalhado=is_admin_request())), 200

    def reset_db(self):
        self.service.reset_db()
        return jsonify({"mensagem": "Banco de dados resetado", "sucesso": True}), 200

    def executar_query(self):
        return jsonify({"dados": self.service.executar_query(ler_corpo().get("sql", "")), "sucesso": True}), 200
