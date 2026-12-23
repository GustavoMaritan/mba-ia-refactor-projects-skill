import logging
import sqlite3
import time
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

logger = logging.getLogger(__name__)

# maior resultado (texto/blob) que o console aceita montar, em bytes
CONSOLE_VALOR_MAX = 1_000_000

# colunas que nem o console SQL do admin pode ler
COLUNAS_SENSIVEIS = {("usuarios", "senha")}

SCHEMA = """
CREATE TABLE IF NOT EXISTS produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT,
    descricao TEXT,
    preco REAL,
    estoque INTEGER,
    categoria TEXT,
    ativo INTEGER DEFAULT 1,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT,
    email TEXT,
    senha TEXT,
    tipo TEXT DEFAULT 'cliente',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER,
    status TEXT DEFAULT 'pendente',
    total REAL,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS itens_pedido (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER,
    produto_id INTEGER,
    quantidade INTEGER,
    preco_unitario REAL
);
"""

PRODUTOS_SEED = [
    ("Notebook Gamer", "Notebook potente para jogos", 5999.99, 10, "informatica"),
    ("Mouse Wireless", "Mouse sem fio ergonômico", 89.90, 50, "informatica"),
    ("Teclado Mecânico", "Teclado mecânico RGB", 299.90, 30, "informatica"),
    ("Monitor 27''", "Monitor 27 polegadas 144hz", 1899.90, 15, "informatica"),
    ("Headset Gamer", "Headset com microfone", 199.90, 25, "informatica"),
    ("Cadeira Gamer", "Cadeira ergonômica", 1299.90, 8, "moveis"),
    ("Webcam HD", "Webcam 1080p", 249.90, 20, "informatica"),
    ("Hub USB", "Hub USB 3.0 7 portas", 79.90, 40, "informatica"),
    ("SSD 1TB", "SSD NVMe 1TB", 449.90, 35, "informatica"),
    ("Camiseta Dev", "Camiseta estampa código", 59.90, 100, "vestuario"),
]

# a senha de cada conta vem do ambiente (SEED_ADMIN_PASSWORD / SEED_USER_PASSWORD)
USUARIOS_SEED = [
    ("Admin", "admin@loja.com", "admin"),
    ("João Silva", "joao@email.com", "cliente"),
    ("Maria Santos", "maria@email.com", "cliente"),
]


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _nega_colunas_sensiveis(acao, tabela, coluna, _banco, _origem):
    if acao == sqlite3.SQLITE_READ and (tabela.lower(), coluna.lower()) in COLUNAS_SENSIVEIS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def connect_readonly(path, tempo_max):
    """Conexão do console: só leitura, sem acesso ao hash de senha e com limite de tempo (segundos)."""
    conn = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, CONSOLE_VALOR_MAX)
    conn.set_authorizer(_nega_colunas_sensiveis)
    limite = time.monotonic() + tempo_max
    # retorno verdadeiro interrompe a consulta
    conn.set_progress_handler(lambda: time.monotonic() > limite, 10_000)
    return conn


def _senha_seed(tipo, admin_password, user_password):
    senha = admin_password if tipo == "admin" else user_password
    # sem senha configurada a conta fica sem acesso (login sempre falha)
    return generate_password_hash(senha) if senha else None


def _tabela_vazia(conn, tabela):
    return conn.execute(f"SELECT 1 FROM {tabela} LIMIT 1").fetchone() is None


def _garante_email_unico(conn):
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


def init_db(path, admin_password="", user_password=""):
    """Cria o schema e popula o banco vazio. Roda uma vez no boot."""
    conn = connect(path)
    try:
        with conn:
            conn.executescript(SCHEMA)
            _garante_email_unico(conn)
            if _tabela_vazia(conn, "produtos"):
                conn.executemany(
                    "INSERT INTO produtos (nome, descricao, preco, estoque, categoria) VALUES (?, ?, ?, ?, ?)",
                    PRODUTOS_SEED,
                )
            if _tabela_vazia(conn, "usuarios"):
                conn.executemany(
                    "INSERT INTO usuarios (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
                    [
                        (nome, email, _senha_seed(tipo, admin_password, user_password), tipo)
                        for nome, email, tipo in USUARIOS_SEED
                    ],
                )
    finally:
        conn.close()


def get_db():
    """Conexão da requisição atual (uma por request, fechada no teardown)."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app, settings):
    init_db(settings.DATABASE_PATH, settings.SEED_ADMIN_PASSWORD, settings.SEED_USER_PASSWORD)
    app.teardown_appcontext(close_db)
