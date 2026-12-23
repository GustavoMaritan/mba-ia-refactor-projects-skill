"""Leva um banco criado antes das chaves estrangeiras para o schema atual, sem perder histórico."""
import logging

from src import schema
from src.models import domain

logger = logging.getLogger(__name__)

TABELAS = ("usuarios", "produtos", "pedidos", "itens_pedido")

ITEM_INVALIDO = """pedido_id IS NULL OR pedido_id NOT IN (SELECT id FROM pedidos)
    OR produto_id IS NULL OR quantidade IS NULL OR quantidade <= 0 OR preco_unitario IS NULL"""

COPIAS = (
    f"""INSERT INTO usuarios (id, nome, email, senha, tipo, criado_em)
       SELECT id, COALESCE(nome, ''), COALESCE(email, 'sem-email-' || id), senha,
              COALESCE(tipo, '{domain.TIPO_USUARIO_PADRAO}'), criado_em FROM usuarios_antigo""",
    # pedido de conta que não existe mais: conta marcada, sem senha, só para manter o vínculo
    f"""INSERT INTO usuarios (id, nome, email, tipo)
       SELECT DISTINCT COALESCE(usuario_id, 0), 'Usuário removido', 'removido-' || COALESCE(usuario_id, 0), '{domain.TIPO_USUARIO_PADRAO}'
       FROM pedidos_antigo WHERE COALESCE(usuario_id, 0) NOT IN (SELECT id FROM usuarios)""",
    f"""INSERT INTO produtos (id, nome, descricao, preco, estoque, categoria, ativo, criado_em)
       SELECT id, COALESCE(nome, ''), descricao, MAX(COALESCE(preco, 0), 0), MAX(COALESCE(estoque, 0), 0),
              COALESCE(categoria, '{domain.CATEGORIA_PADRAO}'), COALESCE(ativo, 1), criado_em FROM produtos_antigo""",
    f"""INSERT INTO pedidos (id, usuario_id, status, total, criado_em)
       SELECT id, COALESCE(usuario_id, 0), COALESCE(status, '{domain.STATUS_INICIAL}'), COALESCE(total, 0), criado_em
       FROM pedidos_antigo""",
    # item de produto já apagado: produto marcado, sem estoque, para o histórico continuar legível
    f"""INSERT INTO produtos (id, nome, preco, estoque, categoria, ativo)
        SELECT produto_id, 'Produto removido', MAX(preco_unitario, 0), 0, '{domain.CATEGORIA_PADRAO}', 0 FROM itens_pedido_antigo
        WHERE produto_id NOT IN (SELECT id FROM produtos) AND NOT ({ITEM_INVALIDO}) GROUP BY produto_id""",
    f"""INSERT INTO itens_pedido (id, pedido_id, produto_id, quantidade, preco_unitario)
        SELECT id, pedido_id, produto_id, quantidade, preco_unitario FROM itens_pedido_antigo
        WHERE NOT ({ITEM_INVALIDO})""",
)


def precisa_migrar(conn):
    existe = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'itens_pedido'").fetchone()
    return bool(existe) and not conn.execute("PRAGMA foreign_key_list(itens_pedido)").fetchall()


def migrar(conn):
    """Recria as tabelas numa transação só; se algo falhar, o banco antigo fica como estava."""
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("BEGIN IMMEDIATE")
    try:
        sequencias = dict(conn.execute("SELECT name, seq FROM sqlite_sequence").fetchall())
        conn.execute("DROP INDEX IF EXISTS ux_usuarios_email")
        for tabela in TABELAS:
            conn.execute(f"ALTER TABLE {tabela} RENAME TO {tabela}_antigo")
        schema.criar(conn)
        for copia in COPIAS:
            conn.execute(copia)
        invalidos = conn.execute(f"SELECT COUNT(*) FROM itens_pedido_antigo WHERE {ITEM_INVALIDO}").fetchone()[0]
        if invalidos:
            conn.execute(f"CREATE TABLE itens_pedido_invalidos AS SELECT * FROM itens_pedido_antigo WHERE {ITEM_INVALIDO}")
            logger.warning("%s item(ns) inválido(s) guardado(s) em itens_pedido_invalidos", invalidos)
        for tabela in reversed(TABELAS):
            conn.execute(f"DROP TABLE {tabela}_antigo")
            _preserva_sequencia(conn, tabela, sequencias.get(tabela, 0))
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise RuntimeError("migração deixaria referências quebradas; banco antigo mantido")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")
    logger.warning("banco migrado para o schema com chaves estrangeiras")


def _preserva_sequencia(conn, tabela, anterior):
    # id de registro apagado não pode ser reaproveitado (o token do login guarda o id)
    maior = conn.execute(f"SELECT COALESCE(MAX(id), 0) FROM {tabela}").fetchone()[0]
    conn.execute("DELETE FROM sqlite_sequence WHERE name = ?", (tabela,))
    conn.execute("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", (tabela, max(maior, anterior)))


def garantir_email_unico(conn):
    """Cria o índice único. Em banco antigo com e-mail repetido, a conta mais antiga fica com ele.

    As outras não são apagadas: o e-mail recebe um prefixo com o id e elas deixam de fazer login.
    """
    cur = conn.execute(
        """UPDATE usuarios SET email = 'duplicado-' || id || '-' || email
           WHERE EXISTS (SELECT 1 FROM usuarios u WHERE lower(u.email) = lower(usuarios.email) AND u.id < usuarios.id)"""
    )
    if cur.rowcount:
        logger.warning("%s conta(s) com e-mail repetido renomeada(s)", cur.rowcount)
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_usuarios_email ON usuarios (lower(email))")
