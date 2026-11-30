"""Alíquota interna, FCP e método do DIFAL por UF."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from ..modelos import D
from ._base import _ler, _vigente


@dataclass(frozen=True)
class DadosUF:
    uf: str
    aliquota_interna: Decimal
    fcp: Decimal
    difal_base: str  # unica | dupla | por_dentro
    difal_conferido: bool  # método confirmado em fonte oficial da UF
    difal_fonte: str
    fonte: str


@lru_cache(maxsize=1)
def _ufs() -> list[dict[str, str]]:
    return _ler("ufs.csv")


def dados_uf(uf: str, data: date) -> DadosUF:
    vigentes = [linha for linha in _ufs() if linha["uf"] == uf and _vigente(linha, data)]
    if not vigentes:
        raise LookupError(f"sem alíquota de ICMS de {uf} vigente em {data:%d/%m/%Y}")
    linha = max(vigentes, key=lambda x: x["vigencia_inicio"])
    return DadosUF(
        uf,
        D(linha["aliquota_interna"]),
        D(linha["fcp"]),
        linha["difal_base"],
        linha["difal_conferido"] == "sim",
        linha["difal_fonte"],
        linha["fonte"],
    )
