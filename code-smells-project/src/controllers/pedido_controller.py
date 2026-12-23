from flask import g, jsonify, request

from src.errors import ValidationError


class PedidoController:
    def __init__(self, service):
        self.service = service

    def criar(self):
        dados = request.get_json(silent=True)
        if not dados:
            raise ValidationError("Dados inválidos")
        resultado = self.service.criar(g.usuario_id, dados.get("itens", []), dados.get("usuario_id"))
        return jsonify({"dados": resultado, "sucesso": True, "mensagem": "Pedido criado com sucesso"}), 201

    def listar_todos(self):
        return jsonify({"dados": self.service.listar(), "sucesso": True}), 200

    def listar_por_usuario(self, usuario_id):
        return jsonify({"dados": self.service.listar(usuario_id), "sucesso": True}), 200

    def atualizar_status(self, pedido_id):
        dados = request.get_json(silent=True) or {}
        self.service.atualizar_status(pedido_id, dados.get("status", ""))
        return jsonify({"sucesso": True, "mensagem": "Status atualizado"}), 200

    def relatorio_vendas(self):
        return jsonify({"dados": self.service.relatorio_vendas(), "sucesso": True}), 200
