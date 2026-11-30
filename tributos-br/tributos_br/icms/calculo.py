"""ICMS do item: monta base, alíquota e benefício e chama próprio, ST e DIFAL."""

from __future__ import annotations

from decimal import Decimal

from .. import tabelas
from ..modelos import ZERO, Item, Nota, Regime, Tratamento, Tributo, centavos, pct
from .aliquotas import _avisar, _interna, aliquota_interestadual
from .beneficio import _beneficio
from .difal import _difal
from .proprio import _proprio, _simples
from .st import _substituicao


def calcular(nota: Nota, item: Item, valor_ipi: Decimal) -> dict[str, Tributo]:
    emit, dest = nota.emitente, nota.destinatario
    if item.cest:
        tabelas.conferir_cest(item.cest, item.ncm)
    # CF 155, §2º, XI: IPI fora da base só entre contribuintes, para revenda ou industrialização
    base_cheia = item.valor_operacao + (valor_ipi if nota.consumidor_final else ZERO)
    if nota.interestadual:
        aliquota, fundamento = aliquota_interestadual(emit.uf, dest.uf, item.origem)
        fcp, conferir = ZERO, ""  # FCP de origem não vai na interestadual
    else:
        aliquota, fcp, fundamento, conferir = _interna(item, emit.uf, nota)

    beneficio = _beneficio(item, nota, aliquota)
    reducao = beneficio.percentual if beneficio and beneficio.tratamento == Tratamento.REDUCAO_BASE else ZERO
    base = centavos(base_cheia * (1 - pct(reducao)))
    icms_cheio = centavos(base * pct(aliquota))
    sem_icms = beneficio is not None and beneficio.tratamento in (Tratamento.ISENCAO, Tratamento.NAO_TRIBUTADA)

    tributos: dict[str, Tributo] = {}
    if emit.regime == Regime.SIMPLES:
        # Conv. 142/18, cl. 13ª, §1º: deduz o ICMS próprio como se fosse regime normal
        st = _substituicao(nota, item, valor_ipi, aliquota, ZERO if sem_icms else icms_cheio, ZERO, beneficio)
        tributos["ICMS"] = _simples(item, nota, beneficio, st is not None)
    else:
        tributos["ICMS"] = _proprio(base, base_cheia, aliquota, icms_cheio, beneficio, fundamento)
        _avisar(tributos["ICMS"].extras, conferir)
        valor_fcp = ZERO
        if fcp and tributos["ICMS"].valor:
            valor_fcp = centavos(base * pct(fcp))
            tributos["FCP"] = Tributo(base, fcp, valor_fcp, fundamento=f"FCP de {emit.uf}")
        st = _substituicao(nota, item, valor_ipi, aliquota, tributos["ICMS"].valor, valor_fcp, beneficio)
        if st:
            tributos["ICMS"].cst = {"00": "10", "20": "70", "40": "30", "41": "30"}.get(tributos["ICMS"].cst, "90")
    if st:
        tributos.update(st)

    if nota.interestadual and nota.consumidor_final and not dest.contribuinte_icms:
        tributos.update(_difal(nota, item, base_cheia, aliquota, ZERO if sem_icms else icms_cheio, beneficio))
    return tributos
