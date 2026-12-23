from flask import jsonify

from src.controllers.corpo_json import ler_corpo
from src.errors import ValidationError


class UsuarioController:
    def __init__(self, service, tokens):
        self.service = service
        self.tokens = tokens

    def listar(self):
        return jsonify({"dados": self.service.listar(), "sucesso": True}), 200

    def buscar_por_id(self, usuario_id):
        return jsonify({"dados": self.service.buscar_por_id(usuario_id), "sucesso": True}), 200

    def criar(self):
        dados = ler_corpo()
        if not dados:
            raise ValidationError("Dados inválidos")
        usuario_id = self.service.criar(dados.get("nome", ""), dados.get("email", ""), dados.get("senha", ""))
        return jsonify({"dados": {"id": usuario_id}, "sucesso": True}), 201

    def login(self):
        dados = ler_corpo()
        usuario = self.service.autenticar(dados.get("email", ""), dados.get("senha", ""))
        return jsonify({
            "dados": usuario,
            "token": self.tokens.emitir(usuario["id"]),
            "sucesso": True,
            "mensagem": "Login OK",
        }), 200
