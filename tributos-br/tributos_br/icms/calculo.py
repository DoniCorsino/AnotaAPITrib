"""ICMS do item: monta base, alíquota e benefício e chama próprio, ST e DIFAL."""

from __future__ import annotations

from decimal import Decimal

from .. import tabelas
from ..modelos import ZERO, Item, Nota, Tratamento, Tributo, centavos, pct
from .aliquotas import (
    ANO_FIM_ICMS,
    _avisar,
    _interna,
    aliquota_interestadual,
    aviso_transicao,
    com_transicao,
    fator_transicao,
)
from .beneficio import _beneficio
from .difal import _difal
from .proprio import _proprio, _simples
from .st import _substituicao


def _aviso_st_nao_calculada(nota: Nota, item: Item) -> str:
    """ST que não foi calculada numa venda para revenda: o ICMS e o vNF saem sem ela.

    Com `cest` informado, avisa sempre: sem MVA na tabela da UF de destino e sem `mva` na nota (ou sem acordo de ST
    entre as UFs), a ST some em silêncio. Sem `cest`, avisa se o NCM consta no Conv. 142/18.
    """
    revenda = nota.destinatario.contribuinte_icms and not nota.consumidor_final
    if not revenda or item.mva is not None:
        return ""
    if item.cest:
        return (
            f"CEST {item.cest} informado, mas a ST não foi calculada: não há MVA na tabela de {nota.destinatario.uf} "
            "para este NCM e CEST (ou não há acordo de ST entre as UFs) e nenhuma mva foi informada; "
            "se a operação for sujeita a ST, informe a mva"
        )
    cests = tabelas.cests_do_ncm(item.ncm)
    if not cests:
        return ""
    lista = ", ".join(cests[:4]) + ("..." if len(cests) > 4 else "")
    aviso = (
        f"NCM {item.ncm} consta no Conv. ICMS 142/2018 (CEST {lista}): se a operação for sujeita a ST, informe o cest; "
        "sem ele o ICMS e o valor da nota saem sem a ST"
    )
    if nota.destinatario.uf == "MG" and any(c.startswith("03") for c in cests):
        aviso += "; em MG a ST de bebidas leva 2 p.p. de FEM (Dec. 46.927/2015), que não é calculado aqui"
    return aviso


def _exportacao(nota: Nota) -> dict[str, Tributo]:
    """Exportação: não incidência (CF, art. 155, §2º, X, a; LC 87/1996, art. 3º, II). Sem DIFAL, FCP nem ST."""
    cst = "400" if nota.emitente.regime.no_das else "41"
    return {"ICMS": Tributo(ZERO, ZERO, ZERO, cst, "exportação: não incidência do ICMS (CF, art. 155, §2º, X, a)")}


def _extinto(nota: Nota) -> dict[str, Tributo]:
    """A partir de 2033 não há mais ICMS (EC 132/2023, ADCT art. 129)."""
    cst = "400" if nota.emitente.regime.no_das else "41"
    return {"ICMS": Tributo(ZERO, ZERO, ZERO, cst, "ICMS extinto a partir de 2033 (EC 132/2023, ADCT art. 129)")}


def _monofasico(nota: Nota, item: Item) -> dict[str, Tributo]:
    """ICMS monofásico sobre combustíveis: quantidade × alíquota ad rem. Sem ST, DIFAL nem ad valorem."""
    m = item.icms_monofasico
    cst = "400" if nota.emitente.regime.no_das else m.cst
    base = {
        "ICMS": Tributo(
            ZERO,
            ZERO,
            ZERO,
            cst,
            "ICMS monofásico sobre combustíveis (LC 192/2022; Conv. ICMS 199/2022): sem ICMS ad valorem",
            {"conferir": "alíquota ad rem informada na nota, sem consulta à tabela do Confaz (Conv. ICMS 199/2022)"},
        )
    }
    valor = centavos(m.quantidade * m.ad_rem)
    if m.cst == "02":
        base["ICMS_MONO"] = Tributo(
            m.quantidade, m.ad_rem, valor, "02", "ICMS monofásico próprio: quantidade × alíquota ad rem (R$ por unidade)"
        )
    else:  # 61: cobrado anteriormente, nada a recolher
        base["ICMS"].extras["valor_retido_anteriormente"] = valor
    return base


def _st_anterior(nota: Nota) -> dict[str, Tributo]:
    """ICMS cobrado anteriormente por ST: o substituído não destaca ICMS nem calcula ST (CST 60; CSOSN 500)."""
    cst = "500" if nota.emitente.regime.no_das else "60"
    return {
        "ICMS": Tributo(
            ZERO,
            ZERO,
            ZERO,
            cst,
            "ICMS cobrado anteriormente por substituição tributária: sem ICMS próprio nem ST nesta venda",
            {
                "conferir": "informe na nota os valores retidos anteriormente (vBCSTRet, pST, vICMSSubstituto e "
                "vICMSSTRet): este cálculo não os deduz"
            },
        )
    }


def calcular(nota: Nota, item: Item, valor_ipi: Decimal) -> dict[str, Tributo]:
    if nota.exportacao:
        return _exportacao(nota)
    if item.st_anterior:
        return _st_anterior(nota)
    if item.icms_monofasico:
        return _monofasico(nota, item)
    if nota.data.year >= ANO_FIM_ICMS:
        return _extinto(nota)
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
    aliquota_cheia = aliquota
    if not nota.interestadual:  # a interestadual é do Senado e o art. 128 só trata das alíquotas das legislações estaduais
        aliquota = com_transicao(aliquota, nota.data)  # 2029 a 2032: ICMS reduzido

    beneficio = _beneficio(item, nota, aliquota)
    reducao = beneficio.percentual if beneficio and beneficio.tratamento == Tratamento.REDUCAO_BASE else ZERO
    base = centavos(base_cheia * (1 - pct(reducao)))
    icms_cheio = centavos(base * pct(aliquota))
    sem_icms = beneficio is not None and beneficio.tratamento in (Tratamento.ISENCAO, Tratamento.NAO_TRIBUTADA)

    tributos: dict[str, Tributo] = {}
    if emit.regime.no_das:
        # Conv. 142/18, cl. 13ª, §1º: deduz o ICMS próprio como se fosse regime normal
        st = _substituicao(nota, item, valor_ipi, aliquota, ZERO if sem_icms else icms_cheio, ZERO, beneficio)
        tributos["ICMS"] = _simples(item, nota, beneficio, st is not None)
    else:
        tributos["ICMS"] = _proprio(base, base_cheia, aliquota, icms_cheio, beneficio, fundamento)
        _avisar(tributos["ICMS"].extras, conferir)
        if aliquota != aliquota_cheia:
            tributos["ICMS"].extras |= {
                "aliquota_cheia": aliquota_cheia,
                "fator_transicao": fator_transicao(nota.data),
            }
            _avisar(tributos["ICMS"].extras, aviso_transicao(nota.data))
        valor_fcp = ZERO
        if fcp and tributos["ICMS"].valor:
            valor_fcp = centavos(base * pct(fcp))
            tributos["FCP"] = Tributo(base, fcp, valor_fcp, fundamento=f"FCP de {emit.uf}")
        st = _substituicao(nota, item, valor_ipi, aliquota, tributos["ICMS"].valor, valor_fcp, beneficio)
        if st:
            tributos["ICMS"].cst = {"00": "10", "20": "70", "40": "30", "41": "30"}.get(tributos["ICMS"].cst, "90")
    if st:
        tributos.update(st)
    elif aviso := _aviso_st_nao_calculada(nota, item):
        _avisar(tributos["ICMS"].extras, aviso)

    if nota.interestadual and nota.consumidor_final and not dest.contribuinte_icms:
        tributos.update(_difal(nota, item, base_cheia, aliquota, ZERO if sem_icms else icms_cheio, beneficio))
    return tributos
