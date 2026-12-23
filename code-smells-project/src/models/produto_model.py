def _escapa_like(termo):
    """% e _ digitados na busca valem como texto, não como curinga."""
    return termo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ProdutoModel:
    def __init__(self, get_db):
        self._db = get_db

    def listar(self):
        rows = self._db().execute("SELECT * FROM produtos ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    def buscar_por_id(self, produto_id):
        row = self._db().execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
        return dict(row) if row else None

    def buscar_por_ids(self, produto_ids):
        """Produtos indexados por id, numa consulta só."""
        ids = list(set(produto_ids))
        if not ids:
            return {}
        marcadores = ", ".join("?" for _ in ids)
        rows = self._db().execute(f"SELECT * FROM produtos WHERE id IN ({marcadores})", ids).fetchall()
        return {r["id"]: dict(r) for r in rows}

    def buscar(self, termo=None, categoria=None, preco_min=None, preco_max=None):
        clauses, params = [], []
        if termo:
            clauses.append("(nome LIKE ? ESCAPE '\\' OR descricao LIKE ? ESCAPE '\\')")
            padrao = f"%{_escapa_like(termo)}%"
            params += [padrao, padrao]
        if categoria:
            clauses.append("categoria = ?")
            params.append(categoria)
        if preco_min is not None:
            clauses.append("preco >= ?")
            params.append(preco_min)
        if preco_max is not None:
            clauses.append("preco <= ?")
            params.append(preco_max)
        where = " AND ".join(clauses) if clauses else "1=1"
        rows = self._db().execute(f"SELECT * FROM produtos WHERE {where} ORDER BY id", params).fetchall()
        return [dict(r) for r in rows]

    def criar(self, nome, descricao, preco, estoque, categoria):
        db = self._db()
        with db:
            cur = db.execute(
                "INSERT INTO produtos (nome, descricao, preco, estoque, categoria) VALUES (?, ?, ?, ?, ?)",
                (nome, descricao, preco, estoque, categoria),
            )
        return cur.lastrowid

    def atualizar(self, produto_id, nome, descricao, preco, estoque, categoria, estoque_lido=None):
        """Devolve False se o produto sumiu ou se o estoque já não é o `estoque_lido`."""
        db = self._db()
        with db:
            cur = db.execute(
                """UPDATE produtos SET nome = ?, descricao = ?, preco = ?, estoque = ?, categoria = ?
                   WHERE id = ? AND estoque = COALESCE(?, estoque)""",
                (nome, descricao, preco, estoque, categoria, produto_id, estoque_lido),
            )
        return cur.rowcount > 0

    def deletar(self, produto_id):
        """Só apaga produto sem itens de pedido; devolve False quando nada foi apagado."""
        db = self._db()
        with db:
            # checagem e exclusão na mesma instrução: nenhum pedido entra entre as duas
            cur = db.execute(
                """DELETE FROM produtos
                   WHERE id = ? AND NOT EXISTS (SELECT 1 FROM itens_pedido WHERE produto_id = ?)""",
                (produto_id, produto_id),
            )
        return cur.rowcount > 0
