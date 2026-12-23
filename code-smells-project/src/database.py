import sqlite3

from flask import current_app, g

from src import migracao, schema, seed


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    # no SQLite a checagem de chave estrangeira é ligada por conexão
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path, admin_password="", user_password=""):
    """Cria ou migra o schema e popula tabelas vazias. Roda uma vez no boot."""
    conn = connect(path)
    try:
        if migracao.precisa_migrar(conn):
            migracao.migrar(conn)
        with conn:
            schema.criar(conn)
            migracao.garantir_email_unico(conn)
            seed.popular(conn, admin_password, user_password)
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
