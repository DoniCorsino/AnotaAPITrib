"""TIPI: alíquota de IPI por NCM e EX. Para atualizar: `python scripts/atualizar_tipi.py` regrava dados/tipi.csv.

Camada: Tributo IPI. Responde: de onde vem a alíquota de IPI (TIPI).
"""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from app.comum import leitor
from app.comum.dominio import D


@lru_cache(maxsize=1)
def _tipi() -> dict[tuple[str, str], str]:
    return {(linha["ncm"], linha["ex"]): linha["aliquota"] for linha in leitor.ler("app.tributos.ipi", "tipi.csv")}


def aliquota_tipi(ncm: str, ex: str = "") -> Decimal | None:
    """None se NT. KeyError se o NCM não está na TIPI."""
    aliquota = _tipi()[(ncm, ex)]
    return None if aliquota == "NT" else D(aliquota)
