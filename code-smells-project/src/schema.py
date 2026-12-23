"""Tabelas e índices do banco."""
from src.models import domain

SCHEMA = (
    f"""CREATE TABLE IF NOT EXISTS produtos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        descricao TEXT,
        preco REAL NOT NULL CHECK (preco >= 0),
        estoque INTEGER NOT NULL CHECK (estoque >= 0),
        categoria TEXT NOT NULL DEFAULT '{domain.CATEGORIA_PADRAO}',
        -- reservado: faz parte da resposta de /produtos, mas nenhuma regra usa o valor ainda
        ativo INTEGER NOT NULL DEFAULT 1,
        criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
    f"""CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        email TEXT NOT NULL,
        senha TEXT,
        tipo TEXT NOT NULL DEFAULT '{domain.TIPO_USUARIO_PADRAO}',
        criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
    f"""CREATE TABLE IF NOT EXISTS pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL REFERENCES usuarios (id) ON DELETE RESTRICT,
        status TEXT NOT NULL DEFAULT '{domain.STATUS_INICIAL}',
        total REAL NOT NULL,
        criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS itens_pedido (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pedido_id INTEGER NOT NULL REFERENCES pedidos (id) ON DELETE RESTRICT,
        produto_id INTEGER NOT NULL REFERENCES produtos (id) ON DELETE RESTRICT,
        quantidade INTEGER NOT NULL CHECK (quantidade > 0),
        preco_unitario REAL NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS ix_itens_pedido_produto ON itens_pedido (produto_id)",
    "CREATE INDEX IF NOT EXISTS ix_itens_pedido_pedido ON itens_pedido (pedido_id)",
)


def criar(conn):
    for instrucao in SCHEMA:
        conn.execute(instrucao)
