"""MEI recolhe no DAS como o Simples; finalidade da nota (finNFe); quantidade informativa no item."""

import pytest

from app.comum.entrada import nota_de_dict
from app.comum.erros import EntradaInvalida
from app.tributos.calculo import calcular


def _dados(regime="mei", **extra):
    return {
        "emitente": {"uf": "SP", "regime": regime, "industria": True},
        "destinatario": {"uf": "RJ", "contribuinte_icms": False},
        "data": "2026-10-23",
        "itens": [{"ncm": "84713012", "valor": "1000"}],
        **extra,
    }


def _calcular(**kw):
    return calcular(nota_de_dict(_dados(**kw))).como_dict()


def test_mei_sem_destaque_como_o_simples():
    t = calcular(nota_de_dict(_dados())).itens[0].tributos
    assert t["ICMS"].cst == "102" and t["ICMS"].valor == 0
    assert t["IPI"].cst == "99" and t["PIS"].cst == "49" and t["COFINS"].cst == "49"
    assert "DIFAL" not in t  # STF, ADI 5.464


def test_mei_igual_ao_simples():
    assert _calcular()["itens"][0]["tributos"] == _calcular(regime="simples")["itens"][0]["tributos"]


def test_finalidade_padrao_normal_sem_aviso():
    r = _calcular()
    assert r["finalidade"] == "normal"
    assert r["itens"][0]["avisos"] == []


def test_devolucao_calcula_e_avisa():
    item = _calcular(finalidade="devolucao")["itens"][0]
    assert item["tributos"]
    assert item["avisos"][0]["tributo"] == "NOTA" and "finNFe=4" in item["avisos"][0]["aviso"]


@pytest.mark.parametrize("finalidade", ["credito", "debito"])
def test_credito_e_debito_sem_tributos_locais(finalidade):
    r = _calcular(finalidade=finalidade)
    assert r["itens"][0]["tributos"] == {} and r["totais"] == {}
    assert r["itens"][0]["avisos"][0]["tributo"] == "NOTA"


def test_finalidade_invalida():
    with pytest.raises(EntradaInvalida) as erro:
        nota_de_dict(_dados(finalidade="venda"))
    assert erro.value.codigo == "ENT-012"


def test_quantidade_volta_e_nao_multiplica_valor():
    dados = _dados(regime="real")
    dados["itens"][0]["quantidade"] = "2"
    item = calcular(nota_de_dict(dados)).como_dict()["itens"][0]
    assert item["quantidade"] == "2" and item["valor_operacao"] == "1000.00"


@pytest.mark.parametrize("ruim", ["0", "-1"])
def test_quantidade_zero_ou_negativa(ruim):
    dados = _dados(regime="real")
    dados["itens"][0]["quantidade"] = ruim
    with pytest.raises(EntradaInvalida) as erro:
        nota_de_dict(dados)
    assert erro.value.codigo == "ENT-006"
