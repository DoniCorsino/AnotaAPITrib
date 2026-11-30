"""Alíquota de IPI por NCM (TIPI)."""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from ..modelos import D
from ._base import _ler


@lru_cache(maxsize=1)
def _tipi() -> dict[tuple[str, str], str]:
    return {(linha["ncm"], linha["ex"]): linha["aliquota"] for linha in _ler("tipi.csv")}


def aliquota_tipi(ncm: str, ex: str = "") -> Decimal | None:
    """None se NT. KeyError se o NCM não está na TIPI."""
    aliquota = _tipi()[(ncm, ex)]
    return None if aliquota == "NT" else D(aliquota)
