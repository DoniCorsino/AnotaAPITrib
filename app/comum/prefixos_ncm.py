"""Prefixos de NCM: as tabelas de ICMS e ST listam NCMs por prefixo (6907 cobre 69071000 e 69079000)."""

from __future__ import annotations


def cobre(prefixos: tuple[str, ...], ncm: str) -> bool:
    """Sem prefixos, a regra vale para qualquer NCM; com prefixos, o NCM precisa começar por um deles."""
    return not prefixos or any(ncm.startswith(p) for p in prefixos)
