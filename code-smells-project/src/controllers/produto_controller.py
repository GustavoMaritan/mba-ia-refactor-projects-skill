import math

from flask import jsonify, request

from src.controllers.corpo_json import ler_corpo
from src.errors import ValidationError


def _float_ou_none(valor, campo):
    if not valor:
        return None
    try:
        numero = float(valor)
    except ValueError:
        raise ValidationError(f"{campo} inválido")
    if not math.isfinite(numero):
        raise ValidationError(f"{campo} inválido")
    return numero


class ProdutoController:
    def __init__(self, service):
        self.service = service

    def listar(self):
        return jsonify({"dados": self.service.listar(), "sucesso": True}), 200

    def buscar_por_id(self, produto_id):
        return jsonify({"dados": self.service.buscar_por_id(produto_id), "sucesso": True}), 200

    def buscar(self):
        args = request.args
        resultados = self.service.buscar(
            args.get("q", ""),
            args.get("categoria"),
            _float_ou_none(args.get("preco_min"), "preco_min"),
            _float_ou_none(args.get("preco_max"), "preco_max"),
        )
        return jsonify({"dados": resultados, "total": len(resultados), "sucesso": True}), 200

    def criar(self):
        produto_id = self.service.criar(ler_corpo())
        return jsonify({"dados": {"id": produto_id}, "sucesso": True, "mensagem": "Produto criado"}), 201

    def atualizar(self, produto_id):
        self.service.atualizar(produto_id, ler_corpo())
        return jsonify({"sucesso": True, "mensagem": "Produto atualizado"}), 200

    def deletar(self, produto_id):
        self.service.deletar(produto_id)
        return jsonify({"sucesso": True, "mensagem": "Produto deletado"}), 200
