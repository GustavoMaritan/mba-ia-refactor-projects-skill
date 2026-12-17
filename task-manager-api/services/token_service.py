from itsdangerous import BadSignature, URLSafeTimedSerializer


class TokenService:
    """Token de sessão devolvido no login, assinado com a SECRET_KEY e com validade."""

    SALT = 'login'

    def __init__(self, secret_key, max_age):
        self.serializer = URLSafeTimedSerializer(secret_key, salt=self.SALT)
        self.max_age = max_age

    def issue(self, user_id):
        return self.serializer.dumps({'user_id': user_id})

    def verify(self, token):
        """Devolve o id do usuário do token, ou None se for inválido/expirado."""
        try:
            data = self.serializer.loads(token, max_age=self.max_age)
        except BadSignature:  # inclui SignatureExpired
            return None
        user_id = data.get('user_id') if isinstance(data, dict) else None
        return user_id if isinstance(user_id, int) else None
