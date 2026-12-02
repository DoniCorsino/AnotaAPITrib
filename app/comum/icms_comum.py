"""O que ICMS, DIFAL e ST repartem: benefício já aplicado ao item, alíquota interna do item numa UF e o aviso "conferir"."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.comum import aliquotas_produto, ufs
from app.comum.dominio import Item, Nota, Tratamento


@dataclass(frozen=True)
class Aplicado:
    tratamento: Tratamento
    percentual: Decimal
    cbenef: str | None
    fundamento: str
    # redução que o destino aplica no DIFAL/ST (ex.: Conv. 52/91, cl. 5ª)
    reducao_destino: Decimal


def aliquota_interna(item: Item, uf: str, nota: Nota, st: bool = False) -> tuple[Decimal, Decimal, str, str]:
    """(alíquota interna, FCP, fundamento, conferir): a do item, a do produto na UF ou a modal."""
    dados = ufs.dados_uf(uf, nota.data)
    if item.aliquota_icms is not None:
        return item.aliquota_icms, dados.fcp, "alíquota interna informada para o produto", ""
    if produto := aliquotas_produto.aliquota_produto(uf, item.ncm, nota.data, final=nota.consumidor_final or st):
        fcp = dados.fcp if produto.fcp is None else produto.fcp
        return produto.aliquota, fcp, f"alíquota de {uf} para o produto ({produto.fundamento})", produto.condicao
    return dados.aliquota_interna, dados.fcp, f"alíquota modal de {uf} ({dados.fonte})", ""


def avisar(extras: dict, texto: str):
    if texto:
        extras["conferir"] = "; ".join(filter(None, (extras.get("conferir"), texto)))
