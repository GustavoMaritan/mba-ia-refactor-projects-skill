import sqlite3

from src.models import domain


class EstoqueInsuficiente(Exception):
    def __init__(self, produto_id):
        super().__init__(produto_id)
        self.produto_id = produto_id


class ReferenciaInvalida(Exception):
    """Usuário ou produto do pedido foi removido durante a gravação."""


class PedidoCancelado(Exception):
    """Cancelado é estado final: o estoque já voltou."""


class PedidoModel:
    def __init__(self, get_db):
        self._db = get_db

    def criar(self, usuario_id, itens, total):
        try:
            return self._gravar(usuario_id, itens, total)
        except sqlite3.IntegrityError as erro:
            raise ReferenciaInvalida from erro

    def _gravar(self, usuario_id, itens, total):
        """Grava pedido, itens e baixa de estoque numa transação só.

        itens: lista de dicts com produto_id, quantidade e preco_unitario.
        """
        db = self._db()
        with db:
            cur = db.execute(
                "INSERT INTO pedidos (usuario_id, status, total) VALUES (?, ?, ?)",
                (usuario_id, domain.STATUS_INICIAL, total),
            )
            pedido_id = cur.lastrowid
            for item in itens:
                # baixa condicional, antes dos itens: se o estoque ou o produto sumiu, desfaz tudo
                cur = db.execute(
                    "UPDATE produtos SET estoque = estoque - ? WHERE id = ? AND estoque >= ?",
                    (item["quantidade"], item["produto_id"], item["quantidade"]),
                )
                if cur.rowcount == 0:
                    raise EstoqueInsuficiente(item["produto_id"])
            db.executemany(
                "INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario) VALUES (?, ?, ?, ?)",
                [(pedido_id, item["produto_id"], item["quantidade"], item["preco_unitario"]) for item in itens],
            )
        return pedido_id

    def listar(self, usuario_id=None):
        # 2 queries no total (pedidos + itens com JOIN), em vez de 1 + N + N*M
        where, params = ("WHERE p.usuario_id = ?", (usuario_id,)) if usuario_id is not None else ("", ())
        db = self._db()
        pedidos = db.execute(
            f"SELECT p.id, p.usuario_id, p.status, p.total, p.criado_em FROM pedidos p {where} ORDER BY p.id",
            params,
        ).fetchall()
        itens = db.execute(
            f"""SELECT i.pedido_id, i.produto_id, i.quantidade, i.preco_unitario,
                       pr.id AS produto_existe, pr.nome AS produto_nome
                FROM itens_pedido i
                JOIN pedidos p ON p.id = i.pedido_id
                LEFT JOIN produtos pr ON pr.id = i.produto_id
                {where}
                ORDER BY i.id""",
            params,
        ).fetchall()

        por_pedido = {}
        for item in itens:
            por_pedido.setdefault(item["pedido_id"], []).append({
                "produto_id": item["produto_id"],
                "produto_nome": item["produto_nome"] if item["produto_existe"] is not None else "Desconhecido",
                "quantidade": item["quantidade"],
                "preco_unitario": item["preco_unitario"],
            })
        return [dict(p) | {"itens": por_pedido.get(p["id"], [])} for p in pedidos]

    def atualizar_status(self, pedido_id, status):
        """Troca o status; ao cancelar, devolve o estoque na mesma transação.

        Devolve False quando o pedido não existe. Pedido cancelado não volta para outro
        status, e cancelar de novo é recusado, para o estoque não ser devolvido duas vezes.
        """
        db = self._db()
        with db:
            cur = db.execute(
                "UPDATE pedidos SET status = ? WHERE id = ? AND status <> ?",
                (status, pedido_id, domain.STATUS_CANCELADO),
            )
            if cur.rowcount == 0:
                if db.execute("SELECT 1 FROM pedidos WHERE id = ?", (pedido_id,)).fetchone():
                    raise PedidoCancelado
                return False
            if status == domain.STATUS_CANCELADO:
                db.execute(
                    """UPDATE produtos SET estoque = estoque + (
                           SELECT SUM(i.quantidade) FROM itens_pedido i
                           WHERE i.pedido_id = ? AND i.produto_id = produtos.id)
                       WHERE id IN (SELECT produto_id FROM itens_pedido WHERE pedido_id = ?)""",
                    (pedido_id, pedido_id),
                )
        return True

    def resumo_vendas(self):
        row = self._db().execute(
            """SELECT COUNT(*) AS total_pedidos,
                      COALESCE(SUM(total), 0) AS faturamento,
                      COALESCE(SUM(status = ?), 0) AS pendentes,
                      COALESCE(SUM(status = ?), 0) AS aprovados,
                      COALESCE(SUM(status = ?), 0) AS cancelados
               FROM pedidos""",
            (domain.STATUS_PENDENTE, domain.STATUS_APROVADO, domain.STATUS_CANCELADO),
        ).fetchone()
        return dict(row)
