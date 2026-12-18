"""ST (substituição tributária): base com MVA, ICMS-ST e FCP-ST de um item.

O ICMS próprio calculado em icms/calculo.py entra aqui como dedução. Acordos, MVA e CEST: tabelas.py e dados/ desta pasta.

Camada: Tributo ST. Responde: qual é a conta da ST.
"""

from __future__ import annotations

from decimal import Decimal

from app.comum.dominio import ZERO, Item, Nota, Tratamento, Tributo, centavos, pct
from app.comum.icms_comum import Aplicado, aliquota_interna, avisar
from app.tributos.st import tabelas as tabelas_st


def calcular(
    nota: Nota,
    item: Item,
    valor_ipi: Decimal,
    aliquota_propria: Decimal,
    icms_proprio: Decimal,
    fcp_proprio: Decimal,
    beneficio: Aplicado | None,
    acrescimo: Decimal = ZERO,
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

    aliquota_dest, fcp, _, conferir = aliquota_interna(item, dest.uf, nota, st=True)
    avisar(extras, conferir)
    mva_aplicada = mva
    # sem ajuste para o Simples (Conv. 142/18, cl. 11ª, §1º) nem com interna ≤ inter (Prot. 41/08, §7º)
    # ALQ intra da fórmula inclui o FECP (RJ: 20% + 2% = 22%, Consulta SEFAZ-RJ 58/2024)
    aliquota_intra = aliquota_dest + fcp
    ajusta = not item.mva_ajustada and not nota.emitente.regime.no_das
    if nota.interestadual and aliquota_intra > aliquota_propria and ajusta:
        mva_aplicada = ((1 + pct(mva)) * (1 - pct(aliquota_propria)) / (1 - pct(aliquota_intra)) - 1) * 100
        mva_aplicada = mva_aplicada.quantize(Decimal("0.0001"))
    reducao = ZERO
    if beneficio and beneficio.tratamento == Tratamento.REDUCAO_BASE:
        reducao = beneficio.reducao_destino if nota.interestadual else beneficio.percentual
    # Conv. 142/18, cl. 11ª, III: IPI entra
    base_st = centavos((item.valor_operacao + valor_ipi + acrescimo) * (1 - pct(reducao)) * (1 + pct(mva_aplicada)))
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
