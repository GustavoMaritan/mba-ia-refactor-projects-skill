import threading
import time
from collections import deque
from functools import wraps

from flask import request

from src.errors import TooManyRequestsError

JANELA_SEGUNDOS = 60


class LimitePorOrigem:
    """Conta chamadas por IP no último minuto. A contagem é por processo e fica em memória."""

    def __init__(self, maximo):
        self.maximo = maximo
        self._chamadas = {}
        self._lock = threading.Lock()

    def registrar(self, origem):
        """False quando a origem já usou o limite da janela."""
        agora = time.monotonic()
        with self._lock:
            for ip in [ip for ip, usadas in self._chamadas.items() if usadas[-1] <= agora - JANELA_SEGUNDOS]:
                del self._chamadas[ip]
            usadas = self._chamadas.setdefault(origem, deque())
            while usadas and usadas[0] <= agora - JANELA_SEGUNDOS:
                usadas.popleft()
            if len(usadas) >= self.maximo:
                return False
            usadas.append(agora)
            return True


def limitar(maximo):
    """Responde 429 quando o mesmo IP passa de `maximo` chamadas por minuto na rota."""
    limite = LimitePorOrigem(maximo)

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not limite.registrar(request.remote_addr):
                raise TooManyRequestsError("Muitas tentativas; aguarde um minuto")
            return fn(*args, **kwargs)

        return wrapper

    return decorator
