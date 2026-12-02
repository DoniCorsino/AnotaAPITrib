"""Gera a chave de API e calcula o hash que vai para o armazenamento.

Camada: Acesso. Responde: como a chave é criada e o que fica guardado no lugar dela.
"""

from __future__ import annotations

import hashlib
import re
import secrets

AMBIENTES = ("prod", "hml")
_TAMANHO_PREFIXO = 16


def gerar(ambiente: str = "prod") -> str:
    if ambiente not in AMBIENTES:
        raise ValueError(f"ambiente inválido: {ambiente!r} (use {', '.join(AMBIENTES)})")
    return f"anota_{ambiente}_{secrets.token_urlsafe(32)}"


def hash_de(valor: str) -> str:
    return hashlib.sha256(valor.encode("utf-8")).hexdigest()


def prefixo_de(valor: str) -> str:
    return valor[:_TAMANHO_PREFIXO]


def nome_valido(nome: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}", nome))
