import math

from src.errors import ConflictError, NotFoundError, ValidationError
from src.models import domain
from src.services.conversao import inteiro


def _preco(valor):
    """Preço como float finito; None se não for número, NaN ou infinito."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    try:
        preco = float(valor)
    except OverflowError:
        return None
    return preco if math.isfinite(preco) else None


class ProdutoService:
    def __init__(self, produtos):
        self.produtos = produtos

    def listar(self):
        return self.produtos.listar()

    def buscar_por_id(self, produto_id):
        produto = self.produtos.buscar_por_id(produto_id)
        if not produto:
            raise NotFoundError("Produto não encontrado", sucesso=False)
        return produto

    def buscar(self, termo, categoria, preco_min, preco_max):
        if termo and len(termo) > domain.TERMO_BUSCA_MAX:
            raise ValidationError("Termo de busca muito longo")
        return self.produtos.buscar(termo, categoria, preco_min, preco_max)

    def criar(self, dados):
        campos = self._validar(dados)
        return self.produtos.criar(**campos)

    def atualizar(self, produto_id, dados):
        if not self.produtos.buscar_por_id(produto_id):
            raise NotFoundError("Produto não encontrado")
        campos = self._validar(dados)
        estoque_lido = inteiro(dados.get("estoque_lido"))
        if dados.get("estoque_lido") is not None and estoque_lido is None:
            raise ValidationError("estoque_lido inválido")
        if not self.produtos.atualizar(produto_id, **campos, estoque_lido=estoque_lido):
            if self.produtos.buscar_por_id(produto_id):
                raise ConflictError("O estoque mudou desde a leitura; consulte o produto e tente de novo")
            raise NotFoundError("Produto não encontrado")

    def deletar(self, produto_id):
        if not self.produtos.buscar_por_id(produto_id):
            raise NotFoundError("Produto não encontrado")
        # item de pedido é histórico de venda: produto já vendido não pode sumir
        if not self.produtos.deletar(produto_id):
            raise ConflictError("Produto possui pedidos e não pode ser excluído")

    def _validar(self, dados):
        # mesma ordem e mensagens da API original; vale para criar e atualizar
        if not dados:
            raise ValidationError("Dados inválidos")
        if "nome" not in dados:
            raise ValidationError("Nome é obrigatório")
        if "preco" not in dados:
            raise ValidationError("Preço é obrigatório")
        if "estoque" not in dados:
            raise ValidationError("Estoque é obrigatório")

        nome, preco, estoque = dados["nome"], _preco(dados["preco"]), inteiro(dados["estoque"])
        descricao = dados.get("descricao", "")
        categoria = dados.get("categoria", domain.CATEGORIA_PADRAO)

        if not isinstance(nome, str):
            raise ValidationError("Nome inválido")
        nome = nome.strip()
        if descricao is not None and not isinstance(descricao, str):
            raise ValidationError("Descrição inválida")
        if preco is None:
            raise ValidationError("Preço inválido")
        if estoque is None:
            raise ValidationError("Estoque inválido")
        if preco < 0:
            raise ValidationError("Preço não pode ser negativo")
        if estoque < 0:
            raise ValidationError("Estoque não pode ser negativo")
        if preco > domain.PRECO_MAX:
            raise ValidationError(f"Preço máximo: {domain.PRECO_MAX}")
        if estoque > domain.ESTOQUE_MAX:
            raise ValidationError(f"Estoque máximo: {domain.ESTOQUE_MAX}")
        if descricao and len(descricao) > domain.DESCRICAO_MAX:
            raise ValidationError("Descrição muito longa")
        if len(nome) < domain.NOME_PRODUTO_MIN:
            raise ValidationError("Nome muito curto")
        if len(nome) > domain.NOME_PRODUTO_MAX:
            raise ValidationError("Nome muito longo")
        if categoria not in domain.CATEGORIAS_VALIDAS:
            raise ValidationError("Categoria inválida. Válidas: " + str(domain.CATEGORIAS_VALIDAS))

        return {"nome": nome, "descricao": descricao, "preco": preco, "estoque": estoque, "categoria": categoria}
