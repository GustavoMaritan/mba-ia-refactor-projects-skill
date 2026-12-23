import logging
import sqlite3

from src import database

logger = logging.getLogger(__name__)

TABELAS = ("itens_pedido", "pedidos", "produtos", "usuarios")


class BancoIndisponivel(Exception):
    """O banco não respondeu ao health check."""


class ConsultaInvalida(Exception):
    """O SQLite recusou ou interrompeu a consulta do console."""


class AdminModel:
    def __init__(self, get_db, database_path):
        self._db = get_db
        self.database_path = database_path

    def contar_registros(self):
        try:
            row = self._db().execute(
                """SELECT (SELECT COUNT(*) FROM produtos) AS produtos,
                          (SELECT COUNT(*) FROM usuarios) AS usuarios,
                          (SELECT COUNT(*) FROM pedidos) AS pedidos"""
            ).fetchone()
        except sqlite3.Error as erro:
            raise BancoIndisponivel from erro
        return dict(row)

    def limpar(self):
        db = self._db()
        with db:
            for tabela in TABELAS:
                db.execute(f"DELETE FROM {tabela}")

    def consultar(self, sql, tempo_max, linhas_max):
        """Executa a consulta numa conexão só de leitura e devolve no máximo `linhas_max` linhas."""
        conn = database.connect_readonly(self.database_path, tempo_max)
        try:
            linhas = conn.execute(sql).fetchmany(linhas_max)
        except (sqlite3.Error, ValueError) as erro:   # ValueError: caractere nulo no SQL
            logger.exception("query administrativa rejeitada")
            raise ConsultaInvalida from erro
        finally:
            conn.close()
        return [{coluna: _serializavel(linha[coluna]) for coluna in linha.keys()} for linha in linhas]


def _serializavel(valor):
    return valor.hex() if isinstance(valor, bytes) else valor
