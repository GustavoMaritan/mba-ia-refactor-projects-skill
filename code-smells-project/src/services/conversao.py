from src.models import domain

DIGITOS_MAX = len(str(domain.INTEIRO_MAX))


def inteiro(valor, aceita_texto=False):
    """Inteiro vindo do JSON (2, 2.0 e, se `aceita_texto`, "2"); None se não for ou não couber no SQLite."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    elif aceita_texto and isinstance(valor, str) and valor.strip().isdecimal() and len(valor.strip()) <= DIGITOS_MAX:
        valor = int(valor.strip())
    if isinstance(valor, bool) or not isinstance(valor, int) or abs(valor) > domain.INTEIRO_MAX:
        return None
    return valor
