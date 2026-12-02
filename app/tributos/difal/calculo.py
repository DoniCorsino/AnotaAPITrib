"""DIFAL de um item: base única, dupla, por dentro ou única por dentro, conforme a UF de destino.

A alíquota interna e o método de cada UF vêm de comum/ufs.py (comum/dados/ufs.csv, coluna difal_base). O ICMS de origem é calculado em icms/calculo.py e chega aqui como parâmetro.

Camada: Tributo DIFAL. Responde: qual é a conta do DIFAL.
"""

from __future__ import annotations

from decimal import Decimal

from app.comum import ufs
from app.comum.dominio import ZERO, Item, Nota, Regime, Tributo, centavos, pct
from app.comum.icms_comum import Aplicado, aliquota_interna, avisar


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


def calcular(
    nota: Nota,
    item: Item,
    base_cheia: Decimal,
    aliquota_inter: Decimal,
    icms_origem: Decimal,
    beneficio: Aplicado | None,
) -> dict[str, Tributo]:
    """Venda a não contribuinte de outra UF (EC 87/2015)."""
    if nota.emitente.regime == Regime.SIMPLES:
        # STF, ADI 5.464
        return {}
    dest = nota.destinatario.uf
    aliquota_dest, fcp, fundamento, conferir = aliquota_interna(item, dest, nota)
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
    avisar(extras, conferir)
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
