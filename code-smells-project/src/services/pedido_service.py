from src.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError, UnauthorizedError, ValidationError
from src.models import domain
from src.models.pedido_model import EstoqueInsuficiente, PedidoCancelado


ID_DIGITOS_MAX = len(str(domain.INTEIRO_MAX))


def _id_inteiro(valor):
    """Converte o id vindo do JSON (1, 1.0 ou "1") para int; None se não for um id."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    elif isinstance(valor, str) and valor.strip().isdecimal() and len(valor.strip()) <= ID_DIGITOS_MAX:
        valor = int(valor.strip())
    if isinstance(valor, bool) or not isinstance(valor, int) or abs(valor) > domain.INTEIRO_MAX:
        return None
    return valor


class PedidoService:
    def __init__(self, pedidos, produtos, usuarios, notifier):
        self.pedidos = pedidos
        self.produtos = produtos
        self.usuarios = usuarios
        self.notifier = notifier

    def criar(self, usuario, itens, usuario_informado=None):
        """`usuario` vem do token; `usuario_informado` é o usuario_id do body, aceito só se for o mesmo."""
        if usuario_informado is not None and _id_inteiro(usuario_informado) != usuario:
            raise ForbiddenError("Não é permitido criar pedido para outro usuário")
        if not itens:
            raise ValidationError("Pedido deve ter pelo menos 1 item")
        if not isinstance(itens, list):
            raise ValidationError("Item inválido")
        if not self.usuarios.existe(usuario):
            # conta removida depois do login
            raise UnauthorizedError("Faça login para continuar")

        # todos os produtos do pedido numa consulta só
        produtos = self.produtos.buscar_por_ids(
            pid for pid in (_id_inteiro(item.get("produto_id")) for item in itens if isinstance(item, dict))
            if pid is not None
        )

        total = 0
        linhas = []
        for item in itens:
            if not isinstance(item, dict) or "produto_id" not in item or "quantidade" not in item:
                raise ValidationError("Item inválido")
            if isinstance(item["produto_id"], (list, dict)):
                raise ValidationError("Item inválido")
            quantidade = item["quantidade"]
            if isinstance(quantidade, bool) or not isinstance(quantidade, int) or quantidade <= 0:
                # quantidade negativa aumentava o estoque
                raise ValidationError("Quantidade inválida")
            produto = produtos.get(_id_inteiro(item["produto_id"]))
            if produto is None:
                raise BusinessRuleError(f"Produto {item['produto_id']} não encontrado", sucesso=False)
            if produto["estoque"] < quantidade:
                raise BusinessRuleError(f"Estoque insuficiente para {produto['nome']}", sucesso=False)
            total = total + (produto["preco"] * quantidade)
            linhas.append({
                "produto_id": produto["id"],
                "quantidade": quantidade,
                "preco_unitario": produto["preco"],
            })

        try:
            pedido_id = self.pedidos.criar(usuario, linhas, total)
        except EstoqueInsuficiente as erro:
            raise BusinessRuleError(f"Estoque insuficiente para {produtos[erro.produto_id]['nome']}", sucesso=False)
        self.notifier.pedido_criado(pedido_id, usuario)
        return {"pedido_id": pedido_id, "total": total}

    def listar(self, usuario_id=None):
        return self.pedidos.listar(usuario_id)

    def atualizar_status(self, pedido_id, status):
        if status not in domain.STATUS_PEDIDO:
            raise ValidationError("Status inválido")
        try:
            encontrado = self.pedidos.atualizar_status(pedido_id, status)
        except PedidoCancelado:
            raise ConflictError("Pedido cancelado não pode mudar de status")
        if not encontrado:
            raise NotFoundError("Pedido não encontrado")
        self.notifier.status_alterado(pedido_id, status)

    def relatorio_vendas(self):
        resumo = self.pedidos.resumo_vendas()
        faturamento = resumo["faturamento"]
        total_pedidos = resumo["total_pedidos"]
        desconto = next((faturamento * pct for limite, pct in domain.FAIXAS_DESCONTO if faturamento > limite), 0)
        return {
            "total_pedidos": total_pedidos,
            "faturamento_bruto": round(faturamento, 2),
            "desconto_aplicavel": round(desconto, 2),
            "faturamento_liquido": round(faturamento - desconto, 2),
            "pedidos_pendentes": resumo["pendentes"],
            "pedidos_aprovados": resumo["aprovados"],
            "pedidos_cancelados": resumo["cancelados"],
            "ticket_medio": round(faturamento / total_pedidos, 2) if total_pedidos > 0 else 0,
        }
