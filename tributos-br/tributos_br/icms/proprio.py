"""ICMS próprio: regime normal (com benefícios) e Simples Nacional."""

from __future__ import annotations

from ..modelos import ZERO, Item, Nota, Regime, Tratamento, Tributo, centavos, pct
from .beneficio import _Aplicado


def _proprio(base, base_cheia, aliquota, icms_cheio, beneficio: _Aplicado | None, fundamento: str) -> Tributo:
    if beneficio is None:
        return Tributo(base, aliquota, icms_cheio, "00", fundamento)
    extras: dict = {"cbenef": beneficio.cbenef} if beneficio.cbenef else {}
    detalhe = f"{fundamento}; {beneficio.fundamento}"
    # fórmula simples; RJ (Res. 720/14) e outras querem por dentro
    sem_beneficio = centavos(base_cheia * pct(aliquota))
    match beneficio.tratamento:
        case Tratamento.REDUCAO_BASE:
            extras |= {"reducao_base": beneficio.percentual, "valor_desonerado": sem_beneficio - icms_cheio}
            return Tributo(base, aliquota, icms_cheio, "20", detalhe, extras)
        case Tratamento.ISENCAO:
            return Tributo(ZERO, ZERO, ZERO, "40", detalhe, extras | {"valor_desonerado": sem_beneficio})
        case Tratamento.NAO_TRIBUTADA:
            return Tributo(ZERO, ZERO, ZERO, "41", detalhe, extras | {"valor_desonerado": sem_beneficio})
        case Tratamento.DIFERIMENTO:
            # NT 2016.002
            diferido = centavos(icms_cheio * pct(beneficio.percentual))
            extras |= {
                "valor_operacao": icms_cheio,
                "percentual_diferimento": beneficio.percentual,
                "valor_diferido": diferido,
            }
            return Tributo(base, aliquota, icms_cheio - diferido, "51", detalhe, extras)
    raise AssertionError(beneficio.tratamento)


def _simples(item: Item, nota: Nota, beneficio: _Aplicado | None, com_st: bool) -> Tributo:
    """LC 123, art. 13: ICMS no DAS, sem destaque."""
    if beneficio and beneficio.tratamento in (Tratamento.ISENCAO, Tratamento.NAO_TRIBUTADA):
        return Tributo(ZERO, ZERO, ZERO, "400", "não tributada pelo Simples Nacional; " + beneficio.fundamento)
    emit, dest = nota.emitente, nota.destinatario
    # LC 123, art. 23, §1º
    if emit.aliquota_credito_sn and dest.regime != Regime.SIMPLES and not nota.consumidor_final:
        credito = centavos(item.valor_operacao * pct(emit.aliquota_credito_sn))
        return Tributo(
            ZERO,
            ZERO,
            ZERO,
            "201" if com_st else "101",
            "Simples Nacional com permissão de crédito (LC 123/2006, art. 23)",
            {"aliquota_credito": emit.aliquota_credito_sn, "valor_credito": credito},
        )
    return Tributo(ZERO, ZERO, ZERO, "202" if com_st else "102", "Simples Nacional sem permissão de crédito")
