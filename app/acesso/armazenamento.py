"""Tabelas `chaves` e `falhas_ip` em SQLite. Cada chamada abre e fecha a conexão.

Camada: Acesso. Responde: onde as chaves (só hash) e os contadores de falha ficam guardados.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from app import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chaves (
    nome TEXT PRIMARY KEY,
    hash TEXT NOT NULL UNIQUE,
    prefixo TEXT NOT NULL,
    situacao TEXT NOT NULL CHECK (situacao IN ('ativa', 'revogada')),
    criada_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS falhas_ip (
    ip TEXT PRIMARY KEY,
    inicio_janela REAL NOT NULL,
    contagem INTEGER NOT NULL
);
"""


def _conectar() -> sqlite3.Connection:
    con = sqlite3.connect(config.CHAVES_DB_PATH, timeout=5, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(_SCHEMA)
    return con


def criar(nome: str, hash_: str, prefixo: str) -> None:
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    con = _conectar()
    try:
        con.execute(
            "INSERT INTO chaves (nome, hash, prefixo, situacao, criada_em) VALUES (?, ?, ?, 'ativa', ?)",
            (nome, hash_, prefixo, agora),
        )
    except sqlite3.IntegrityError as erro:
        raise ValueError(f"já existe chave com o nome {nome!r}") from erro
    finally:
        con.close()


def listar() -> list[dict]:
    con = _conectar()
    try:
        linhas = con.execute("SELECT nome, prefixo, situacao, criada_em FROM chaves ORDER BY criada_em, nome")
        return [dict(linha) for linha in linhas]
    finally:
        con.close()


def revogar(nome: str) -> bool:
    con = _conectar()
    try:
        cursor = con.execute("UPDATE chaves SET situacao = 'revogada' WHERE nome = ?", (nome,))
        return cursor.rowcount == 1
    finally:
        con.close()


def chave_ativa(hash_: str) -> str | None:
    """Nome da chave, se ela existe e está ativa; senão None."""
    con = _conectar()
    try:
        linha = con.execute("SELECT nome, situacao FROM chaves WHERE hash = ?", (hash_,)).fetchone()
        return linha["nome"] if linha is not None and linha["situacao"] == "ativa" else None
    finally:
        con.close()


def segundos_de_bloqueio(ip: str, agora: float) -> int | None:
    """Segundos até a janela acabar, se o IP já passou do limite de falhas; senão None."""
    con = _conectar()
    try:
        linha = con.execute("SELECT inicio_janela, contagem FROM falhas_ip WHERE ip = ?", (ip,)).fetchone()
    finally:
        con.close()
    if linha is None:
        return None
    fim = linha["inicio_janela"] + config.JANELA_SEGUNDOS
    if agora >= fim or linha["contagem"] < config.LIMITE_FALHAS_POR_IP:
        return None
    return max(1, int(fim - agora + 0.999))


def registrar_falha(ip: str, agora: float) -> None:
    """Soma uma falha ao IP. Janela fixa: depois de JANELA_SEGUNDOS, a contagem recomeça."""
    con = _conectar()
    try:
        con.execute("BEGIN IMMEDIATE")
        linha = con.execute("SELECT inicio_janela, contagem FROM falhas_ip WHERE ip = ?", (ip,)).fetchone()
        if linha is None or agora >= linha["inicio_janela"] + config.JANELA_SEGUNDOS:
            con.execute(
                "INSERT INTO falhas_ip (ip, inicio_janela, contagem) VALUES (?, ?, 1) "
                "ON CONFLICT(ip) DO UPDATE SET inicio_janela = excluded.inicio_janela, contagem = 1",
                (ip, agora),
            )
        else:
            con.execute("UPDATE falhas_ip SET contagem = contagem + 1 WHERE ip = ?", (ip,))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
