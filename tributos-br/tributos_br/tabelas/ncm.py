"""NCM vigentes (Portal Único Siscomex), com a data de início de cada um. Atualizar: scripts/atualizar_ncm.py."""

from __future__ import annotations

from datetime import date
from functools import lru_cache

from ._base import _ler


@lru_cache(maxsize=1)
def _ncms() -> dict[str, tuple[str, date]]:
    return {linha["ncm"]: (linha["descricao"], date.fromisoformat(linha["inicio"])) for linha in _ler("ncm.csv")}


def ncm_existe(ncm: str, data: date) -> bool:
    """O NCM consta na tabela vigente e já existia na data da nota."""
    achado = _ncms().get(ncm)
    return achado is not None and achado[1] <= data


def descricao_ncm(ncm: str) -> str | None:
    achado = _ncms().get(ncm)
    return achado[0] if achado else None
