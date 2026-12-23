"""Dados de exemplo gravados quando a tabela está vazia."""
from werkzeug.security import generate_password_hash

from src.models import domain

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
    ("Admin", "admin@loja.com", domain.TIPO_ADMIN),
    ("João Silva", "joao@email.com", domain.TIPO_USUARIO_PADRAO),
    ("Maria Santos", "maria@email.com", domain.TIPO_USUARIO_PADRAO),
]


def _senha_seed(tipo, admin_password, user_password):
    senha = admin_password if tipo == domain.TIPO_ADMIN else user_password
    # sem senha configurada a conta fica sem acesso (login sempre falha)
    return generate_password_hash(senha) if senha else None


def validar_senhas(admin_password, user_password):
    for variavel, senha in (("SEED_ADMIN_PASSWORD", admin_password), ("SEED_USER_PASSWORD", user_password)):
        if senha and len(senha) < domain.SENHA_MIN:
            raise ValueError(f"{variavel} deve ter pelo menos {domain.SENHA_MIN} caracteres")


def _vazia(conn, tabela):
    return conn.execute(f"SELECT 1 FROM {tabela} LIMIT 1").fetchone() is None


def popular(conn, admin_password, user_password):
    validar_senhas(admin_password, user_password)
    if _vazia(conn, "produtos"):
        conn.executemany(
            "INSERT INTO produtos (nome, descricao, preco, estoque, categoria) VALUES (?, ?, ?, ?, ?)",
            PRODUTOS_SEED,
        )
    if _vazia(conn, "usuarios"):
        conn.executemany(
            "INSERT INTO usuarios (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
            [
                (nome, email, _senha_seed(tipo, admin_password, user_password), tipo)
                for nome, email, tipo in USUARIOS_SEED
            ],
        )
