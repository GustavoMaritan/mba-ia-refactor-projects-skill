from flask import jsonify

from src.controllers.corpo_json import ler_corpo
from src.models.admin_model import BancoIndisponivel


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
        try:
            return jsonify(self.service.health()), 200
        except BancoIndisponivel:
            return jsonify({"status": "erro", "detalhes": "banco indisponível"}), 500

    def reset_db(self):
        self.service.reset_db()
        return jsonify({"mensagem": "Banco de dados resetado", "sucesso": True}), 200

    def executar_query(self):
        return jsonify({"dados": self.service.executar_query(ler_corpo().get("sql", "")), "sucesso": True}), 200
