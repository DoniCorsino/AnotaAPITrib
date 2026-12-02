"""ICMS próprio, FCP, DIFAL, ST e benefícios fiscais de um item."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.comum import ufs
from app.comum.dominio import ZERO, Beneficio, Item, Nota, Regime, Tratamento, Tributo, centavos, pct
from app.tributos.icms import tabelas as tabelas_icms
from app.tributos.st import tabelas as tabelas_st

# Res. SF 22/1989: 7% saindo daqui para N/NE/CO/ES
_SUL_SUDESTE_SEM_ES = frozenset(["MG", "PR", "RJ", "RS", "SC", "SP"])
# Res. SF 13/2012: importado ou conteúdo de importação > 40%
_ORIGENS_4_PORCENTO = frozenset({1, 2, 3, 8})
# venda interestadual para a ZFM (Conv. ICM 65/88); confirme o texto do convênio com o contador
_FUNDAMENTO_ZFM = "venda para a Zona Franca de Manaus: isenção do Conv. ICM 65/88 (destinatário com SUFRAMA)"


def aliquota_interestadual(uf_origem: str, uf_destino: str, origem: int) -> tuple[Decimal, str]:
    if origem in _ORIGENS_4_PORCENTO:
        return Decimal(4), f"Res. Senado 13/2012 (mercadoria importada, origem {origem})"
    if uf_origem in _SUL_SUDESTE_SEM_ES and uf_destino not in _SUL_SUDESTE_SEM_ES:
        return Decimal(7), "Res. Senado 22/1989 (S/SE para N/NE/CO/ES)"
    return Decimal(12), "Res. Senado 22/1989"


@dataclass(frozen=True)
class _Aplicado:
    tratamento: Tratamento
    percentual: Decimal
    cbenef: str | None
    fundamento: str
    # redução que o destino aplica no DIFAL/ST (ex.: Conv. 52/91, cl. 5ª)
    reducao_destino: Decimal


def _interna(item: Item, uf: str, nota: Nota, st: bool = False) -> tuple[Decimal, Decimal, str, str]:
    """(alíquota interna, FCP, fundamento, conferir): a do item, a do produto na UF ou a modal."""
    dados = ufs.dados_uf(uf, nota.data)
    if item.aliquota_icms is not None:
        return item.aliquota_icms, dados.fcp, "alíquota interna informada para o produto", ""
    if produto := tabelas_icms.aliquota_produto(uf, item.ncm, nota.data, final=nota.consumidor_final or st):
        fcp = dados.fcp if produto.fcp is None else produto.fcp
        return produto.aliquota, fcp, f"alíquota de {uf} para o produto ({produto.fundamento})", produto.condicao
    return dados.aliquota_interna, dados.fcp, f"alíquota modal de {uf} ({dados.fonte})", ""


def _avisar(extras: dict, texto: str):
    if texto:
        extras["conferir"] = "; ".join(filter(None, (extras.get("conferir"), texto)))


def _beneficio(item: Item, nota: Nota, aliquota: Decimal) -> _Aplicado | None:
    b = item.beneficio
    if b is None and item.ncm.startswith("4901"):
        # livros (NCM 4901): imunidade, CF/88, art. 150, VI, "d"; sem benefício informado vale a imunidade
        return _Aplicado(Tratamento.NAO_TRIBUTADA, ZERO, None, "imunidade de livros (CF/88, art. 150, VI, d)", ZERO)
    if b is None and nota.destinatario.zfm and nota.interestadual:
        return _Aplicado(Tratamento.ISENCAO, ZERO, None, _FUNDAMENTO_ZFM, ZERO)
    if b is None:
        return None
    if isinstance(b, Beneficio):
        if b.tratamento == Tratamento.REDUCAO_BASE and not b.percentual:
            return None
        return _Aplicado(b.tratamento, b.percentual, b.cbenef, b.fundamento, b.reducao_destino or ZERO)
    emit, dest = nota.emitente.uf, nota.destinatario.uf
    regra = tabelas_icms.regra(b, item.ncm, emit, dest, aliquota, nota.data)
    destino = ZERO
    if emit != dest:
        try:
            aliquota_dest = _interna(item, dest, nota)[0]
            interna = tabelas_icms.regra(b, item.ncm, dest, dest, aliquota_dest, nota.data)
            if interna.tratamento == Tratamento.REDUCAO_BASE:
                destino = interna.percentual
        except ValueError:
            pass  # regra sem versão interna: destino na base cheia
    if regra.tratamento == Tratamento.REDUCAO_BASE and not regra.percentual:
        return None
    return _Aplicado(regra.tratamento, regra.percentual, regra.cbenef, regra.fundamento, destino)


def calcular(nota: Nota, item: Item, valor_ipi: Decimal) -> dict[str, Tributo]:
    emit, dest = nota.emitente, nota.destinatario
    if item.cest:
        tabelas_st.conferir_cest(item.cest, item.ncm)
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
    elif item.icms_retido:
        # CST 60: ICMS próprio e ST já recolhidos antes; a nota não destaca ICMS da operação
        tributos["ICMS"] = Tributo(
            ZERO, ZERO, ZERO, "60", "ICMS próprio e ST já recolhidos anteriormente (CST 60): sem ICMS destacado na operação"
        )
        st = None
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


def _pct_txt(valor: Decimal) -> str:
    return format(valor.normalize(), "f")


def _cruzar_difal(
    v: Decimal,
    base_cheia: Decimal,
    reducao: Decimal,
    aliquota_dest: Decimal,
    aliquota_inter: Decimal,
    icms_origem: Decimal,
    valor_cheio: Decimal,
):
    """Opção B: (v − ICMS origem) ÷ (1 − interna) × interna − ICMS origem; deve coincidir com a opção A."""
    if reducao or not icms_origem or abs(icms_origem - base_cheia * pct(aliquota_inter)) > Decimal("0.01"):
        return  # sem ICMS de origem destacado, ou origem que não é base × interestadual: não há o que cruzar
    outro = (v - icms_origem) / (1 - pct(aliquota_dest)) * pct(aliquota_dest) - icms_origem
    if abs(outro - valor_cheio) > Decimal("0.01"):
        raise ValueError(f"DIFAL não fecha: base única {valor_cheio:.4f} contra pelo ICMS de origem {outro:.4f}")


def _difal(
    nota: Nota,
    item: Item,
    base_cheia: Decimal,
    aliquota_inter: Decimal,
    icms_origem: Decimal,
    beneficio: _Aplicado | None,
) -> dict[str, Tributo]:
    """Venda a não contribuinte de outra UF (EC 87/2015)."""
    if nota.emitente.regime == Regime.SIMPLES:
        # STF, ADI 5.464
        return {}
    dest = nota.destinatario.uf
    aliquota_dest, fcp, fundamento, conferir = _interna(item, dest, nota)
    dados = ufs.dados_uf(dest, nota.data)
    metodo = nota.metodo_difal or dados.difal_base
    reducao = beneficio.reducao_destino if beneficio else ZERO
    v = base_cheia * (1 - pct(reducao))
    # V=1000, 7% → 20%: única 130,00; dupla 162,50; por dentro 151,13
    if metodo == "unica_por_dentro":
        # Conv. 236/21, cl. 2ª, §1º: base única por dentro; precisão cheia, arredonda uma vez por campo
        # o FCP do destino entra no divisor (cl. 2ª, §4º): base = v ÷ (1 − (interna + FCP))
        interna_total = aliquota_dest + fcp
        base_cheia_dest = v / (1 - pct(interna_total))
        valor_cheio = base_cheia_dest * pct(aliquota_dest - aliquota_inter)
        total_cheio = valor_cheio + base_cheia_dest * pct(fcp)
        _cruzar_difal(v, base_cheia, reducao, interna_total, aliquota_inter, icms_origem, total_cheio)
        base_dest, valor = centavos(base_cheia_dest), centavos(valor_cheio)
    elif metodo == "unica":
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
    if metodo in ("unica_por_dentro", "por_dentro"):
        conta = f"{base_dest} × ({_pct_txt(aliquota_dest)}% − {_pct_txt(aliquota_inter)}%) = {valor}"
    else:
        conta = f"{base_dest} × {_pct_txt(aliquota_dest)}% − ICMS origem {icms_origem} = {valor}"
    extras: dict = {"aliquota_interestadual": aliquota_inter, "valor_icms_origem": icms_origem, "metodo": metodo}
    extras["conta"] = conta
    if reducao:
        extras["reducao_base_destino"] = reducao
    if not nota.metodo_difal and not dados.difal_conferido:
        extras["conferir"] = f"método do DIFAL de {dest} sem confirmação em fonte oficial da UF"
    _avisar(extras, conferir)
    modo = {
        "unica": "base única",
        "dupla": "base dupla",
        "por_dentro": "base por dentro",
        "unica_por_dentro": "base única por dentro",
    }[metodo]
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


def _substituicao(
    nota: Nota,
    item: Item,
    valor_ipi: Decimal,
    aliquota_propria: Decimal,
    icms_proprio: Decimal,
    fcp_proprio: Decimal,
    beneficio: _Aplicado | None,
) -> dict[str, Tributo] | None:
    dest = nota.destinatario
    revenda = dest.contribuinte_icms and not nota.consumidor_final
    acordo = None
    if nota.interestadual and item.cest:
        # Conv. 142/18, cl. 2ª: na interestadual, ST só entre signatárias do acordo do segmento
        acordo = tabelas_st.acordo_st(item.cest, nota.emitente.uf, dest.uf, nota.data)
    extras: dict = {}
    if item.mva is not None:
        if not revenda:
            raise ValueError("MVA informada, mas a ST só cabe em venda para contribuinte que vai revender")
        mva, origem_mva = item.mva, "MVA informada (já ajustada)" if item.mva_ajustada else "MVA informada"
        if nota.interestadual and item.cest and acordo is None:
            extras["conferir"] = f"sem acordo de ST entre {nota.emitente.uf} e {dest.uf} para o CEST {item.cest}"
    elif revenda and item.cest and (acordo or not nota.interestadual):
        if acordo and acordo.base != "mva":
            raise ValueError(f"ST pelo {acordo.ato} tem base por preço (PMPF ou preço sugerido): não calculada aqui")
        achado = tabelas_st.mva(dest.uf, item.ncm, item.cest, nota.data)
        if achado is None and acordo and acordo.mva is not None:
            achado = acordo.mva, f"MVA do {acordo.ato}"
        if achado is None:
            if acordo:
                raise ValueError(f"ST devida pelo {acordo.ato} entre {nota.emitente.uf} e {dest.uf}: informe a MVA")
            return None
        mva, origem_mva = achado
    else:
        return None
    if acordo:
        origem_mva += f"; {acordo.fundamento}"

    aliquota_dest, fcp, _, conferir = _interna(item, dest.uf, nota, st=True)
    _avisar(extras, conferir)
    mva_aplicada = mva
    # sem ajuste para o Simples (Conv. 142/18, cl. 11ª, §1º) nem com interna ≤ inter (Prot. 41/08, §7º)
    # ALQ intra da fórmula inclui o FECP (RJ: 20% + 2% = 22%, Consulta SEFAZ-RJ 58/2024)
    aliquota_intra = aliquota_dest + fcp
    ajusta = not item.mva_ajustada and nota.emitente.regime != Regime.SIMPLES
    if nota.interestadual and aliquota_intra > aliquota_propria and ajusta:
        mva_aplicada = ((1 + pct(mva)) * (1 - pct(aliquota_propria)) / (1 - pct(aliquota_intra)) - 1) * 100
        mva_aplicada = mva_aplicada.quantize(Decimal("0.0001"))
    reducao = ZERO
    if beneficio and beneficio.tratamento == Tratamento.REDUCAO_BASE:
        reducao = beneficio.reducao_destino if nota.interestadual else beneficio.percentual
    # Conv. 142/18, cl. 11ª, III: IPI entra
    base_st = centavos((item.valor_operacao + valor_ipi) * (1 - pct(reducao)) * (1 + pct(mva_aplicada)))
    valor_st = max(centavos(base_st * pct(aliquota_dest)) - icms_proprio, ZERO)
    extras |= {
        "mva_original": mva,
        "mva_aplicada": mva_aplicada,
        "icms_proprio_deduzido": icms_proprio,
        "modalidade_base": "4",
    }
    if reducao:
        extras["reducao_base"] = reducao
    resultado = {
        "ICMS_ST": Tributo(
            base_st,
            aliquota_dest,
            valor_st,
            fundamento=f"{origem_mva}; LC 87/1996, art. 8º, II; Conv. ICMS 142/2018",
            extras=extras,
        )
    }
    if fcp:
        # NT 2016.002, N23d-10: desconta o FCP próprio
        resultado["FCP_ST"] = Tributo(
            base_st, fcp, max(centavos(base_st * pct(fcp)) - fcp_proprio, ZERO), fundamento=f"FCP-ST de {dest.uf}"
        )
    return resultado
