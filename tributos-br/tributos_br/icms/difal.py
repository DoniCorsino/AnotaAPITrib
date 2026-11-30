"""DIFAL: venda a não contribuinte de outra UF (EC 87/2015)."""

from __future__ import annotations

from decimal import Decimal

from .. import tabelas
from ..modelos import ZERO, Item, Nota, Regime, Tributo, centavos, pct
from .aliquotas import _avisar, _interna, com_transicao
from .beneficio import _Aplicado


def _difal(
    nota: Nota,
    item: Item,
    base_cheia: Decimal,
    aliquota_inter: Decimal,
    icms_origem: Decimal,
    beneficio: _Aplicado | None,
) -> dict[str, Tributo]:
    """Venda a não contribuinte de outra UF (EC 87/2015)."""
    if nota.emitente.regime.no_das:
        # STF, ADI 5.464
        return {}
    dest = nota.destinatario.uf
    aliquota_dest, fcp, fundamento, conferir = _interna(item, dest, nota)
    aliquota_dest = com_transicao(aliquota_dest, nota.data)
    dados = tabelas.dados_uf(dest, nota.data)
    metodo = nota.metodo_difal or dados.difal_base
    reducao = beneficio.reducao_destino if beneficio else ZERO
    v = base_cheia * (1 - pct(reducao))
    # V=1000, 7% → 20%: única 130,00; dupla 162,50; por dentro 151,13
    if metodo == "unica":
        # Conv. 236/21, cl. 2ª, §1º
        base_dest = centavos(v)
        valor = centavos(base_dest * pct(aliquota_dest)) - icms_origem
    else:
        # LC 87, art. 13, §7º
        base_dest = centavos((v - icms_origem) / (1 - pct(aliquota_dest)))
        if metodo == "dupla":
            valor = centavos(base_dest * pct(aliquota_dest)) - icms_origem
        else:
            valor = centavos(base_dest * pct(aliquota_dest - aliquota_inter))
    valor = max(valor, ZERO)
    extras: dict = {
        "aliquota_interestadual": aliquota_inter,
        # `aliquota` do tributo é a interna do destino; o DIFAL deduz o ICMS de origem, então o que se paga é a diferença
        "aliquota_diferenca": aliquota_dest - aliquota_inter,
        "valor_icms_origem": icms_origem,
        "metodo": metodo,
    }
    if reducao:
        extras["reducao_base_destino"] = reducao
    if not nota.metodo_difal and not dados.difal_conferido:
        extras["conferir"] = f"método do DIFAL de {dest} sem confirmação em fonte oficial da UF"
    _avisar(extras, conferir)
    modo = {"unica": "base única", "dupla": "base dupla", "por_dentro": "base por dentro"}[metodo]
    origem_metodo = "informado na nota" if nota.metodo_difal else dados.difal_fonte
    resultado = {
        "DIFAL": Tributo(
            base_dest,
            aliquota_dest,
            valor,
            fundamento=f"EC 87/2015, LC 190/2022; {modo} em {dest} ({origem_metodo}); {fundamento}",
            extras=extras,
        )
    }
    if fcp:
        resultado["FCP_DIFAL"] = Tributo(base_dest, fcp, centavos(base_dest * pct(fcp)), fundamento=f"FCP de {dest}")
    return resultado
