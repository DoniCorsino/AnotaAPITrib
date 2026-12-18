"""ICMS próprio e benefícios fiscais de um item. Chama st/calculo.py (ST) e difal/calculo.py (DIFAL) e junta os tributos.

Camada: Tributo ICMS. Responde: qual é a conta do ICMS próprio.
"""

from __future__ import annotations

from decimal import Decimal

from app.comum.dominio import ZERO, Beneficio, Item, Nota, Tratamento, Tributo, centavos, pct
from app.comum.icms_comum import Aplicado, aliquota_interna, avisar
from app.tributos.difal.calculo import calcular as calcular_difal
from app.tributos.icms import tabelas as tabelas_icms
from app.tributos.st import tabelas as tabelas_st
from app.tributos.st.calculo import calcular as calcular_st

# Res. SF 22/1989: 7% saindo daqui para N/NE/CO/ES
_SUL_SUDESTE_SEM_ES = frozenset(["MG", "PR", "RJ", "RS", "SC", "SP"])
# Res. SF 13/2012: importado ou conteúdo de importação > 40%
_ORIGENS_4_PORCENTO = frozenset({1, 2, 3, 8})
# venda interestadual para a ZFM (Conv. ICM 65/88); confirme o texto do convênio com o contador
# CST com benefício fiscal: algumas UFs (SP, por exemplo) rejeitam a nota sem o cBenef
_CST_COM_CBENEF = frozenset(["20", "30", "40", "51", "70", "90"])
_AVISO_CBENEF = (
    "CST {cst} com benefício e sem cBenef conhecido: informe o código de benefício fiscal de {uf} "
    "(itens[].beneficio.cbenef); sem ele a SEFAZ pode rejeitar a nota. Consulte GET /v1/cbenef?uf={uf}&cst={cst}"
)
_AVISO_SEM_ST = (
    " Sem ST calculada. CST 30 (isenta com cobrança de ST) exige ST: informe itens[].mva (ou o cest, quando a tabela "
    "tem a MVA) em venda a contribuinte que revende."
)
# a SEFAZ rejeita a isenção da ZFM sem a inscrição SUFRAMA no XML; a API não recebe esse dado
_AVISO_SUFRAMA = "venda para a ZFM: informe a inscrição SUFRAMA do destinatário na tag ISUF do XML; sem ela a SEFAZ rejeita a isenção"
# o cálculo não conhece o que foi retido na etapa anterior: o emitente informa na nota
_AVISO_ST_ANTERIOR = "informe na nota os valores retidos anteriormente: vBCSTRet, pST, vICMSSubstituto e vICMSSTRet"
_FUNDAMENTO_ZFM = "venda para a Zona Franca de Manaus: isenção do Conv. ICM 65/88 (destinatário com SUFRAMA)"


def _beneficio(item: Item, nota: Nota, aliquota: Decimal) -> Aplicado | None:
    b = item.beneficio
    if b is None and item.ncm.startswith("4901"):
        # livros (NCM 4901): imunidade, CF/88, art. 150, VI, "d"; sem benefício informado vale a imunidade
        return Aplicado(Tratamento.NAO_TRIBUTADA, ZERO, None, "imunidade de livros (CF/88, art. 150, VI, d)", ZERO)
    if b is None and nota.destinatario.zfm and nota.interestadual:
        cbenef = tabelas_icms.CBENEF_ZFM.get(nota.emitente.uf)
        return Aplicado(Tratamento.ISENCAO, ZERO, cbenef, _FUNDAMENTO_ZFM, ZERO)
    if b is None:
        return None
    if isinstance(b, Beneficio):
        if b.tratamento == Tratamento.REDUCAO_BASE and not b.percentual:
            return None
        return Aplicado(b.tratamento, b.percentual, b.cbenef, b.fundamento, b.reducao_destino or ZERO)
    emit, dest = nota.emitente.uf, nota.destinatario.uf
    regra = tabelas_icms.regra(b, item.ncm, emit, dest, aliquota, nota.data)
    destino = ZERO
    if emit != dest:
        try:
            aliquota_dest = aliquota_interna(item, dest, nota)[0]
            interna = tabelas_icms.regra(b, item.ncm, dest, dest, aliquota_dest, nota.data)
            if interna.tratamento == Tratamento.REDUCAO_BASE:
                destino = interna.percentual
        except ValueError:
            pass  # regra sem versão interna: destino na base cheia
    if regra.tratamento == Tratamento.REDUCAO_BASE and not regra.percentual:
        return None
    return Aplicado(regra.tratamento, regra.percentual, regra.cbenef, regra.fundamento, destino)


def _explicar_cst(icms: Tributo, beneficio: Aplicado, cst_do_beneficio: str, com_st: bool) -> None:
    """Diz por que o CST não é o 00 e se o CST final exige cBenef (SP rejeita com cStat 930 quando falta)."""
    origem = f"benefício de {beneficio.tratamento.value} ({beneficio.fundamento})"
    if com_st and icms.cst != cst_do_beneficio:
        motivo = f"CST {icms.cst}: o {origem} daria CST {cst_do_beneficio}, e a ST calculada muda para {icms.cst}."
    elif com_st:
        motivo = f"CST {icms.cst}: {origem} com ST calculada."
    else:
        motivo = f"CST {icms.cst}: {origem}."
        if beneficio.tratamento in (Tratamento.ISENCAO, Tratamento.NAO_TRIBUTADA):
            motivo += _AVISO_SEM_ST
    icms.extras["cst_motivo"] = motivo
    if icms.cst in _CST_COM_CBENEF:
        icms.extras["exige_cbenef"] = True


def _proprio(base, base_cheia, aliquota, icms_cheio, beneficio: Aplicado | None, fundamento: str) -> Tributo:
    if beneficio is None:
        return Tributo(base, aliquota, icms_cheio, "00", fundamento)
    extras: dict = {"cbenef": beneficio.cbenef} if beneficio.cbenef else {}
    # motDesICMS: 7 (SUFRAMA) na venda para a ZFM; nos demais casos o benefício não diz o motivo, vale 9 (outros)
    motivo = "7" if beneficio.fundamento == _FUNDAMENTO_ZFM else "9"
    detalhe = f"{fundamento}; {beneficio.fundamento}"
    # fórmula simples; RJ (Res. 720/14) e outras querem por dentro
    sem_beneficio = centavos(base_cheia * pct(aliquota))
    match beneficio.tratamento:
        case Tratamento.REDUCAO_BASE:
            extras |= {
                "reducao_base": beneficio.percentual,
                "valor_desonerado": sem_beneficio - icms_cheio,
                "motivo_desoneracao": motivo,
            }
            return Tributo(base, aliquota, icms_cheio, "20", detalhe, extras)
        case Tratamento.ISENCAO:
            return Tributo(ZERO, ZERO, ZERO, "40", detalhe, extras | {"valor_desonerado": sem_beneficio, "motivo_desoneracao": motivo})
        case Tratamento.NAO_TRIBUTADA:
            return Tributo(
                ZERO, ZERO, ZERO, "41", detalhe, extras | {"valor_desonerado": sem_beneficio, "motivo_desoneracao": motivo}
            )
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


def _simples(item: Item, nota: Nota, beneficio: Aplicado | None, com_st: bool) -> Tributo:
    """LC 123, art. 13: ICMS no DAS, sem destaque."""
    if beneficio and beneficio.tratamento in (Tratamento.ISENCAO, Tratamento.NAO_TRIBUTADA):
        extras = {"cbenef": beneficio.cbenef} if beneficio.cbenef else {}
        extras["cst_motivo"] = (
            f"CSOSN 400: benefício de {beneficio.tratamento.value} ({beneficio.fundamento}); "
            f"sem benefício seria {'202' if com_st else '102'}."
        )
        return Tributo(ZERO, ZERO, ZERO, "400", "não tributada pelo Simples Nacional; " + beneficio.fundamento, extras)
    emit, dest = nota.emitente, nota.destinatario
    # LC 123, art. 23, §1º
    if emit.aliquota_credito_sn and not dest.regime.no_das and not nota.consumidor_final:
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


def aliquota_interestadual(uf_origem: str, uf_destino: str, origem: int) -> tuple[Decimal, str]:
    if origem in _ORIGENS_4_PORCENTO:
        return Decimal(4), f"Res. Senado 13/2012 (mercadoria importada, origem {origem})"
    if uf_origem in _SUL_SUDESTE_SEM_ES and uf_destino not in _SUL_SUDESTE_SEM_ES:
        return Decimal(7), "Res. Senado 22/1989 (S/SE para N/NE/CO/ES)"
    return Decimal(12), "Res. Senado 22/1989"


def _acrescimo_ibs_cbs(nota: Nota, item: Item, tributo: str, uf: str) -> Decimal:
    """IBS/CBS que entra na base deste tributo; o Simples recolhe o ICMS no DAS e não muda."""
    if not item.ibs_cbs_na_base or nota.emitente.regime.no_das:
        return ZERO
    return item.ibs_cbs_na_base if tabelas_icms.inclui_ibs_cbs(uf, tributo, nota.data) else ZERO


def _anotar_acrescimo(tributos: dict[str, Tributo], acrescimos: dict[str, Decimal]) -> None:
    for nome, tributo in tributos.items():
        valor = acrescimos.get(nome)
        if valor and tributo.base:
            tributo.extras["ibs_cbs_na_base"] = valor


def calcular(nota: Nota, item: Item, valor_ipi: Decimal) -> dict[str, Tributo]:
    emit, dest = nota.emitente, nota.destinatario
    if item.cest:
        tabelas_st.conferir_cest(item.cest, item.ncm)
    # CF 155, §2º, XI: IPI fora da base só entre contribuintes, para revenda ou industrialização
    sem_ibs_cbs = item.valor_operacao + (valor_ipi if nota.consumidor_final else ZERO)
    acrescimo = _acrescimo_ibs_cbs(nota, item, "icms_proprio", emit.uf)
    acrescimo_st = _acrescimo_ibs_cbs(nota, item, "icms_st", dest.uf)
    acrescimo_difal = _acrescimo_ibs_cbs(nota, item, "difal", dest.uf)
    base_cheia = sem_ibs_cbs + acrescimo
    if nota.interestadual:
        aliquota, fundamento = aliquota_interestadual(emit.uf, dest.uf, item.origem)
        fcp, conferir = ZERO, ""  # FCP de origem não vai na interestadual
    else:
        aliquota, fcp, fundamento, conferir = aliquota_interna(item, emit.uf, nota)

    beneficio = _beneficio(item, nota, aliquota)
    reducao = beneficio.percentual if beneficio and beneficio.tratamento == Tratamento.REDUCAO_BASE else ZERO
    base = centavos(base_cheia * (1 - pct(reducao)))
    icms_cheio = centavos(base * pct(aliquota))
    sem_icms = beneficio is not None and beneficio.tratamento in (Tratamento.ISENCAO, Tratamento.NAO_TRIBUTADA)

    tributos: dict[str, Tributo] = {}
    if emit.regime.no_das and item.st_anterior:
        # CSOSN 500: ST cobrada anteriormente; sem ICMS próprio nem ST na operação
        tributos["ICMS"] = Tributo(
            ZERO, ZERO, ZERO, "500", "ST cobrada anteriormente (CSOSN 500): sem ICMS destacado na operação", {"conferir": _AVISO_ST_ANTERIOR}
        )
        st = None
    elif emit.regime.no_das:
        # Conv. 142/18, cl. 13ª, §1º: deduz o ICMS próprio como se fosse regime normal
        st = calcular_st(nota, item, valor_ipi, aliquota, ZERO if sem_icms else icms_cheio, ZERO, beneficio)
        tributos["ICMS"] = _simples(item, nota, beneficio, st is not None)
    elif item.st_anterior:
        # CST 60: ICMS próprio e ST já recolhidos antes; a nota não destaca ICMS da operação
        tributos["ICMS"] = Tributo(
            ZERO,
            ZERO,
            ZERO,
            "60",
            "ICMS próprio e ST já recolhidos anteriormente (CST 60): sem ICMS destacado na operação",
            {"conferir": _AVISO_ST_ANTERIOR},
        )
        st = None
    else:
        tributos["ICMS"] = _proprio(base, base_cheia, aliquota, icms_cheio, beneficio, fundamento)
        avisar(tributos["ICMS"].extras, conferir)
        valor_fcp = ZERO
        if fcp and tributos["ICMS"].valor:
            valor_fcp = centavos(base * pct(fcp))
            tributos["FCP"] = Tributo(base, fcp, valor_fcp, fundamento=f"FCP de {emit.uf}")
        st = calcular_st(nota, item, valor_ipi, aliquota, tributos["ICMS"].valor, valor_fcp, beneficio, acrescimo_st)
        cst_do_beneficio = tributos["ICMS"].cst
        if st:
            tributos["ICMS"].cst = {"00": "10", "20": "70", "40": "30", "41": "30"}.get(cst_do_beneficio, "90")
        if beneficio:
            _explicar_cst(tributos["ICMS"], beneficio, cst_do_beneficio, st is not None)
        if beneficio and not beneficio.cbenef and tributos["ICMS"].cst in _CST_COM_CBENEF:
            avisar(tributos["ICMS"].extras, _AVISO_CBENEF.format(cst=tributos["ICMS"].cst, uf=emit.uf))
    if st:
        tributos.update(st)
    if dest.zfm and nota.interestadual:
        avisar(tributos["ICMS"].extras, _AVISO_SUFRAMA)

    if nota.interestadual and nota.consumidor_final and not dest.contribuinte_icms:
        tributos.update(calcular_difal(nota, item, sem_ibs_cbs + acrescimo_difal, aliquota, ZERO if sem_icms else icms_cheio, beneficio))
    proprio = dict.fromkeys(("ICMS", "FCP"), acrescimo)
    da_st = dict.fromkeys(("ICMS_ST", "FCP_ST"), acrescimo_st)
    _anotar_acrescimo(tributos, proprio | da_st | dict.fromkeys(("DIFAL", "FCP_DIFAL"), acrescimo_difal))
    return tributos
