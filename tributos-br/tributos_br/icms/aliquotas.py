"""Alíquota interestadual e interna (do item, do produto ou modal da UF)."""

from __future__ import annotations

from decimal import Decimal

from .. import tabelas
from ..modelos import Item, Nota

# Res. SF 22/1989: 7% saindo daqui para N/NE/CO/ES
_SUL_SUDESTE_SEM_ES = frozenset(["MG", "PR", "RJ", "RS", "SC", "SP"])
# Res. SF 13/2012: importado ou conteúdo de importação > 40%
_ORIGENS_4_PORCENTO = frozenset({1, 2, 3, 8})


def aliquota_interestadual(uf_origem: str, uf_destino: str, origem: int) -> tuple[Decimal, str]:
    if origem in _ORIGENS_4_PORCENTO:
        return Decimal(4), f"Res. Senado 13/2012 (mercadoria importada, origem {origem})"
    if uf_origem in _SUL_SUDESTE_SEM_ES and uf_destino not in _SUL_SUDESTE_SEM_ES:
        return Decimal(7), "Res. Senado 22/1989 (S/SE para N/NE/CO/ES)"
    return Decimal(12), "Res. Senado 22/1989"


def _interna(item: Item, uf: str, nota: Nota, st: bool = False) -> tuple[Decimal, Decimal, str, str]:
    """(alíquota interna, FCP, fundamento, conferir): a do item, a do produto na UF ou a modal."""
    dados = tabelas.dados_uf(uf, nota.data)
    if item.aliquota_icms is not None:
        return item.aliquota_icms, dados.fcp, "alíquota interna informada para o produto", ""
    if produto := tabelas.aliquota_produto(uf, item.ncm, nota.data, final=nota.consumidor_final or st):
        fcp = dados.fcp if produto.fcp is None else produto.fcp
        return produto.aliquota, fcp, f"alíquota de {uf} para o produto ({produto.fundamento})", produto.condicao
    conferir = ""
    if tabelas.no_anexo_lc214(1, item.ncm):
        conferir = (
            f"NCM {item.ncm} é da cesta básica nacional (LC 214/2025, Anexo I): {uf} pode ter alíquota reduzida ou "
            "isenção de ICMS para este produto, e o motor usou a alíquota modal"
        )
    return dados.aliquota_interna, dados.fcp, f"alíquota modal de {uf} ({dados.fonte})", conferir


def _avisar(extras: dict, texto: str):
    if texto:
        extras["conferir"] = "; ".join(filter(None, (extras.get("conferir"), texto)))
