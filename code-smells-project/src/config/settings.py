import logging
import os
import secrets

logger = logging.getLogger(__name__)


def _env_bool(name, default="false"):
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes")


def _env_list(name):
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


class Settings:
    """Configuração lida do ambiente. Nada de segredo fixo no código."""

    APP_VERSION = "1.0.0"

    def __init__(self):
        # sem SECRET_KEY no ambiente, gera uma aleatória por processo
        self.SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
        if not os.environ.get("SECRET_KEY"):
            logger.warning("SECRET_KEY não definida: chave aleatória, tokens valem só neste processo")
        # validade do token devolvido pelo login
        self.TOKEN_MAX_AGE = int(os.environ.get("TOKEN_MAX_AGE", "28800"))
        # tamanho máximo do corpo da requisição, em bytes
        self.MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", "1048576"))
        # cadastros e logins aceitos por minuto, por IP e por rota
        self.TENTATIVAS_POR_MINUTO = int(os.environ.get("TENTATIVAS_POR_MINUTO", "30"))
        self.DEBUG = _env_bool("FLASK_DEBUG")
        self.HOST = os.environ.get("HOST", "127.0.0.1")
        self.PORT = int(os.environ.get("PORT", "5000"))
        self.DATABASE_PATH = os.environ.get("DATABASE_PATH", "loja.db")
        self.APP_ENV = os.environ.get("APP_ENV", "producao")
        # sem CORS_ORIGINS o CORS fica desligado (só mesma origem)
        self.CORS_ORIGINS = _env_list("CORS_ORIGINS")
        # rotas administrativas ficam bloqueadas enquanto ADMIN_TOKEN não for definido
        self.ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
        # senhas das contas de exemplo; sem elas as contas são criadas sem acesso
        self.SEED_ADMIN_PASSWORD = os.environ.get("SEED_ADMIN_PASSWORD", "")
        self.SEED_USER_PASSWORD = os.environ.get("SEED_USER_PASSWORD", "")
        self.LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
