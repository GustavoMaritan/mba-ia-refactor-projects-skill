import logging
import re
import secrets

from werkzeug.security import check_password_hash, generate_password_hash

from src.errors import NotFoundError, UnauthorizedError, ValidationError
from src.models import domain
from src.models.usuario_model import EmailDuplicado

logger = logging.getLogger(__name__)

# comparado quando a conta não existe, para o tempo de resposta não revelar isso
HASH_FICTICIO = generate_password_hash(secrets.token_hex(16))

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _texto(*valores):
    return all(isinstance(v, str) for v in valores)


class UsuarioService:
    def __init__(self, usuarios):
        self.usuarios = usuarios

    def listar(self):
        return self.usuarios.listar()

    def buscar_por_id(self, usuario_id):
        usuario = self.usuarios.buscar_por_id(usuario_id)
        if not usuario:
            raise NotFoundError("Usuário não encontrado")
        return usuario

    def criar(self, nome, email, senha):
        if not nome or not email or not senha:
            raise ValidationError("Nome, email e senha são obrigatórios")
        if not _texto(nome, email, senha):
            raise ValidationError("Nome, email e senha devem ser texto")
        nome, email = nome.strip(), email.strip()
        if not nome or not email:
            raise ValidationError("Nome, email e senha são obrigatórios")
        if len(email) > domain.EMAIL_MAX or not EMAIL_RE.match(email):
            raise ValidationError("Email inválido")
        if len(nome) > domain.NOME_USUARIO_MAX:
            raise ValidationError("Nome muito longo")
        if len(senha) < domain.SENHA_MIN:
            raise ValidationError(f"Senha deve ter pelo menos {domain.SENHA_MIN} caracteres")
        if self.usuarios.email_em_uso(email):
            raise ValidationError("Email já cadastrado")
        try:
            usuario_id = self.usuarios.criar(nome, email, generate_password_hash(senha), domain.TIPO_USUARIO_PADRAO)
        except EmailDuplicado:
            raise ValidationError("Email já cadastrado")
        logger.info("usuário criado: id=%s", usuario_id)
        return usuario_id

    def autenticar(self, email, senha):
        if not email or not senha or not _texto(email, senha):
            raise ValidationError("Email e senha são obrigatórios")
        usuario = self.usuarios.buscar_credenciais(email.strip())
        senha_hash = (usuario and usuario["senha"]) or HASH_FICTICIO
        if check_password_hash(senha_hash, senha) and senha_hash is not HASH_FICTICIO:
            logger.info("login ok: id=%s", usuario["id"])
            return {k: usuario[k] for k in ("id", "nome", "email", "tipo")}
        logger.info("login falhou")
        raise UnauthorizedError("Email ou senha inválidos", sucesso=False)
