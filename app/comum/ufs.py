"""Tabela de UF: alíquota interna, FCP e método do DIFAL de cada estado, por data de vigência.

Fica em `comum/` porque ICMS, DIFAL e auditoria leem a mesma tabela. Para mudar uma alíquota: edite `comum/dados/ufs.csv`.

Camada: Comum. Responde: de onde vêm a alíquota interna, o FCP e o método do DIFAL de cada UF.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from app.comum import leitor
from app.comum.dominio import D


@dataclass(frozen=True)
class DadosUF:
    uf: str
    aliquota_interna: Decimal
    fcp: Decimal
    difal_base: str  # unica | dupla | por_dentro | unica_por_dentro
    difal_conferido: bool  # método confirmado em fonte oficial da UF
    difal_fonte: str
    fonte: str


@lru_cache(maxsize=1)
def _ufs() -> list[dict[str, str]]:
    return leitor.ler("app.comum", "ufs.csv")


def dados_uf(uf: str, data: date) -> DadosUF:
    vigentes = [linha for linha in _ufs() if linha["uf"] == uf and leitor.vigente(linha, data)]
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
