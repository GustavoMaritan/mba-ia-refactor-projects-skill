import logging
import sqlite3

from src import database
from src.errors import ValidationError

logger = logging.getLogger(__name__)

# o console aceita só leitura; a conexão read-only é a garantia, o prefixo só melhora a mensagem
CONSULTA_PREFIXOS = ("SELECT", "WITH")


class AdminService:
    def __init__(self, get_db, produtos, usuarios, pedidos, settings):
        self._db = get_db
        self.produtos = produtos
        self.usuarios = usuarios
        self.pedidos = pedidos
        self.settings = settings

    def health(self):
        self._db().execute("SELECT 1")
        return {
            "status": "ok",
            "database": "connected",
            "counts": {
                "produtos": self.produtos.contar(),
                "usuarios": self.usuarios.contar(),
                "pedidos": self.pedidos.contar(),
            },
            "versao": self.settings.APP_VERSION,
            "ambiente": self.settings.APP_ENV,
        }

    def reset_db(self):
        db = self._db()
        with db:
            for tabela in ("itens_pedido", "pedidos", "produtos", "usuarios"):
                db.execute(f"DELETE FROM {tabela}")
        logger.warning("banco de dados resetado via /admin/reset-db")

    def executar_query(self, sql):
        """Console SQL de administração, somente leitura: uma instrução SELECT por chamada."""
        if not isinstance(sql, str):
            raise ValidationError("Query inválida")
        sql = sql.strip().rstrip(";").strip()
        if not sql.upper().startswith(CONSULTA_PREFIXOS) or ";" in sql:
            raise ValidationError("Somente uma consulta SELECT é permitida")

        conn = database.connect_readonly(self.settings.DATABASE_PATH)
        try:
            linhas = [dict(r) for r in conn.execute(sql).fetchall()]
        except sqlite3.Error:
            logger.exception("query administrativa rejeitada")
            raise ValidationError("Query inválida")
        finally:
            conn.close()
        logger.warning("query administrativa executada")
        return linhas
