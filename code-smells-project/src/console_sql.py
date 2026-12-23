"""Conexão usada pelo console SQL do admin."""
import sqlite3
import time
from pathlib import Path

# maior resultado (texto/blob) que o console aceita montar, em bytes
VALOR_MAX = 1_000_000

# de quantas em quantas instruções da VM do SQLite o limite de tempo é conferido
INTERVALO_CHECAGEM = 10_000

# colunas que nem o admin pode ler
COLUNAS_SENSIVEIS = {("usuarios", "senha")}


def _nega_colunas_sensiveis(acao, tabela, coluna, _banco, _origem):
    if acao == sqlite3.SQLITE_READ and (tabela.lower(), coluna.lower()) in COLUNAS_SENSIVEIS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def connect_readonly(path, tempo_max):
    """Conexão do console: só leitura, sem acesso ao hash de senha e com limite de tempo (segundos)."""
    conn = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, VALOR_MAX)
    conn.set_authorizer(_nega_colunas_sensiveis)
    limite = time.monotonic() + tempo_max
    # retorno verdadeiro interrompe a consulta
    conn.set_progress_handler(lambda: time.monotonic() > limite, INTERVALO_CHECAGEM)
    return conn
