import logging

from src.errors import HealthCheckError, ValidationError
from src.models.admin_model import BancoIndisponivel, ConsultaInvalida

logger = logging.getLogger(__name__)

# o console aceita só leitura; a conexão read-only é a garantia, o prefixo só melhora a mensagem
CONSULTA_PREFIXOS = ("SELECT", "WITH")
CONSULTA_TEMPO_MAX = 5
CONSULTA_LINHAS_MAX = 1000


class AdminService:
    def __init__(self, admin, settings):
        self.admin = admin
        self.settings = settings

    def health(self, detalhado=False):
        """Contagens e ambiente só entram na resposta para o admin."""
        try:
            contagens = self.admin.contar_registros()
        except BancoIndisponivel:
            logger.exception("health check falhou")
            raise HealthCheckError("banco indisponível")
        resposta = {"status": "ok", "database": "connected", "versao": self.settings.APP_VERSION}
        if detalhado:
            resposta |= {"counts": contagens, "ambiente": self.settings.APP_ENV}
        return resposta

    def reset_db(self):
        self.admin.limpar()
        logger.warning("banco de dados resetado via /admin/reset-db")

    def executar_query(self, sql):
        """Console SQL de administração, somente leitura: uma instrução SELECT por chamada."""
        if not sql:
            raise ValidationError("Query não informada")
        if not isinstance(sql, str):
            raise ValidationError("Query inválida")
        sql = sql.strip().rstrip(";").strip()
        if not sql.upper().startswith(CONSULTA_PREFIXOS) or ";" in sql:
            raise ValidationError("Somente uma consulta SELECT é permitida")
        try:
            linhas = self.admin.consultar(sql, CONSULTA_TEMPO_MAX, CONSULTA_LINHAS_MAX + 1)
        except ConsultaInvalida:
            raise ValidationError("Query inválida")
        if len(linhas) > CONSULTA_LINHAS_MAX:
            raise ValidationError(f"Consulta devolve mais de {CONSULTA_LINHAS_MAX} linhas; use LIMIT")
        logger.warning("query administrativa executada")
        return linhas
