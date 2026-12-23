"""Exceções de domínio. O error handler traduz cada uma para HTTP."""


class AppError(Exception):
    """Erro de domínio. `extra` entra no corpo da resposta junto com "erro"."""

    status = 400

    def __init__(self, message, **extra):
        super().__init__(message)
        self.message = message
        self.extra = extra

    def corpo(self):
        return {"erro": self.message, **self.extra}


class ValidationError(AppError):
    status = 400


class BusinessRuleError(AppError):
    status = 400


class NotFoundError(AppError):
    status = 404


class ForbiddenError(AppError):
    status = 403


class ConflictError(AppError):
    status = 409


class UnauthorizedError(AppError):
    status = 401


class TooManyRequestsError(AppError):
    status = 429


class HealthCheckError(AppError):
    """Banco fora do ar; o corpo segue o formato do /health."""

    status = 500

    def corpo(self):
        return {"status": "erro", "detalhes": self.message}
