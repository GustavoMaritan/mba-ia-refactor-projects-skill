from itsdangerous import BadSignature, URLSafeTimedSerializer


class TokenService:
    """Token de sessão assinado com a SECRET_KEY e com validade. Carrega só o id do usuário."""

    SALT = "sessao-usuario"

    def __init__(self, secret_key, max_age):
        self.serializer = URLSafeTimedSerializer(secret_key, salt=self.SALT)
        self.max_age = max_age

    def emitir(self, usuario_id):
        return self.serializer.dumps(usuario_id)

    def ler(self, token):
        """Id do usuário, ou None se o token for inválido ou estiver vencido."""
        try:
            return self.serializer.loads(token, max_age=self.max_age)
        except BadSignature:   # inclui SignatureExpired
            return None
