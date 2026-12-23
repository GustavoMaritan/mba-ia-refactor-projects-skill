import sqlite3

from src.models import domain


class EstoqueInsuficiente(Exception):
    def __init__(self, produto_id):
        super().__init__(produto_id)
        self.produto_id = produto_id


class ReferenciaInvalida(Exception):
    """Usuário ou produto do pedido foi removido durante a gravação."""


class TransicaoInvalida(Exception):
    def __init__(self, status_atual):
        super().__init__(status_atual)
        self.status_atual = status_atual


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
                       pr.nome AS produto_nome
                FROM itens_pedido i
                JOIN pedidos p ON p.id = i.pedido_id
                JOIN produtos pr ON pr.id = i.produto_id
                {where}
                ORDER BY i.id""",
            params,
        ).fetchall()

        por_pedido = {}
        for item in itens:
            por_pedido.setdefault(item["pedido_id"], []).append({
                "produto_id": item["produto_id"],
                "produto_nome": item["produto_nome"],
                "quantidade": item["quantidade"],
                "preco_unitario": item["preco_unitario"],
            })
        return [dict(p) | {"itens": por_pedido.get(p["id"], [])} for p in pedidos]

    def atualizar_status(self, pedido_id, status):
        """Troca o status; ao cancelar, devolve o estoque na mesma transação.

        Devolve False quando o pedido não existe. A transição é conferida no próprio UPDATE,
        então duas trocas simultâneas não passam juntas nem devolvem o estoque duas vezes.
        """
        db = self._db()
        with db:
            origens = domain.ORIGENS_STATUS[status]
            marcadores = ", ".join("?" for _ in origens)
            cur = db.execute(
                f"UPDATE pedidos SET status = ? WHERE id = ? AND status IN ({marcadores})",
                (status, pedido_id, *origens),
            )
            if cur.rowcount == 0:
                atual = db.execute("SELECT status FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
                if atual:
                    raise TransicaoInvalida(atual["status"])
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
