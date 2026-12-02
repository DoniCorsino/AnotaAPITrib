"""Exemplos numéricos publicados pelas próprias SEFAZ, reproduzidos pela tabela de métodos."""

from datetime import date
from decimal import Decimal as D

import pytest

from app.models.dominio import Item, Nota, Participante
from app.services.tributos.calculo import calcular

HOJE = date(2026, 10, 23)


def difal(uf_origem, uf_destino, valor, data=HOJE, **item):
    nota = Nota(
        Participante(uf_origem),
        Participante(uf_destino, contribuinte_icms=False),
        [Item("84713012", valor, **item)],
        data=data,
    )
    return calcular(nota).itens[0].tributos


@pytest.mark.parametrize(
    "caso,origem,destino,valor,data,base,esperado",
    [
        # NE SEFAZ-CE 01/2024: 1.000 sem imposto / 0,80 = 1.250 × 13%
        ("CE", "SP", "CE", "1075.27", HOJE, D(1250), D("162.50")),
        # Parecer GEOT-GO 77/2024: 10.000 sem ICMS / 0,81 = 12.345,68 × 12%
        ("GO", "SP", "GO", "10752.69", HOJE, D("12345.68"), D("1481.48")),
        # NT 058/2026 MT, quadro 2: valor da nota × (17% − 7%)
        ("MT", "SP", "MT", "1000", HOJE, D(1000), D(100)),
        # NT 001/2024 MT, revogada em 12/08/2026: 930 / 0,83 × 10%
        ("MT antes", "SP", "MT", "1000", date(2026, 8, 11), D("1120.48"), D("112.05")),
        # PR: única até 06/01/2025; desde o Dec. 8.527/2025, base 1000 / 0,805 = 1242,24; × (19,5% − 12%) (Conv. 236/21, cl. 2ª, §1º)
        ("PR antes", "SP", "PR", "1000", date(2025, 1, 6), D(1000), D(75)),
        ("PR", "SP", "PR", "1000", date(2025, 1, 7), D("1242.24"), D("93.17")),
    ],
)
def test_exemplos_oficiais(caso, origem, destino, valor, data, base, esperado):
    t = difal(origem, destino, valor, data)["DIFAL"]
    assert (t.base, t.valor) == (base, esperado), caso
    assert "conferir" not in t.extras


def test_alagoas_comunicado_sre_21_2015():
    # BC 1.000; 20,5% + 1% de FECOEP; interestadual 7%: 135,00 + 10,00
    t = difal("SP", "AL", "1000")
    assert (t["DIFAL"].valor, t["FCP_DIFAL"].valor) == (D(135), D(10))


def test_tocantins_consulta_65_2021():
    # 1.000 de GO (12%) para TO, interna de 18% na época: (1.000 − 120) / 0,82 = 1.073,17 × 18% − 120
    t = difal("GO", "TO", "1000", aliquota_icms=D(18))["DIFAL"]
    assert (t.base, t.valor) == (D("1073.17"), D("73.17"))


@pytest.mark.parametrize("uf", ["AP", "BA", "MA", "MS", "SP"])
def test_ufs_sem_confirmacao_avisam(uf):
    origem = "RJ" if uf == "SP" else "SP"
    assert "conferir" in difal(origem, uf, "1000")["DIFAL"].extras


# nota SP→PR (12% e 19,5%): valor do item, vBCUFDest e vICMSUFDest esperados
NOTA_SP_PR = [
    ("1778.10", D("2208.82"), D("165.66")),
    ("1422.48", D("1767.06"), D("132.53")),
    ("2667.15", D("3313.23"), D("248.49")),
    ("2951.50", D("3666.46"), D("274.98")),
    ("1693.20", D("2103.35"), D("157.75")),
]


@pytest.mark.parametrize("valor,base,esperado", NOTA_SP_PR)
def test_pr_base_por_dentro_nota_sp_pr(valor, base, esperado):
    t = difal("SP", "PR", valor)["DIFAL"]
    assert abs(t.base - base) <= D("0.01")
    assert abs(t.valor - esperado) <= D("0.01")


def test_pr_conta_montada_do_calculo():
    t = difal("SP", "PR", "1778.10")["DIFAL"]
    assert t.extras["conta"] == "2208.82 × (19.5% − 12%) = 165.66"


@pytest.mark.parametrize("inter", [D(4), D(7), D(12)])
@pytest.mark.parametrize("interna", [D(17), D(18), D("19.5"), D("20.5")])
@pytest.mark.parametrize("valor", [D(1), D("99.99"), D("1778.10"), D("123456.78")])
def test_formulas_a_e_b_coincidem(valor, interna, inter):
    a = valor / (1 - interna / 100) * (interna - inter) / 100
    origem = valor * inter / 100
    b = (valor - origem) / (1 - interna / 100) * interna / 100 - origem
    assert abs(a - b) < D("0.005")


def test_unica_por_dentro_com_fcp_no_divisor():
    # RJ (20% + 2% de FECP) forçado ao método de PR: 1000 / 0,78 = 1282,05; DIFAL × (20% − 12%); FCP × 2%
    nota = Nota(
        Participante("SP"),
        Participante("RJ", contribuinte_icms=False),
        [Item("84713012", "1000")],
        data=HOJE,
        metodo_difal="unica_por_dentro",
    )
    t = calcular(nota).itens[0].tributos
    assert (t["DIFAL"].base, t["DIFAL"].valor, t["FCP_DIFAL"].valor) == (D("1282.05"), D("102.56"), D("25.64"))
