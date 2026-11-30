"""MEI recolhe no DAS como o Simples; finalidade da nota (finNFe)."""

import pytest

from tributos_br.__main__ import nota_de_dict
from tributos_br.calculo import calcular
from tributos_br.modelos import EntradaInvalida


def _nota(**extra):
    return nota_de_dict(
        {
            "emitente": {"uf": "SP", "regime": "mei", "industria": True},
            "destinatario": {"uf": "RJ", "contribuinte_icms": False},
            "data": "2026-10-23",
            "itens": [{"ncm": "84713012", "valor": "1000"}],
            **extra,
        }
    )


def test_mei_sem_destaque_como_o_simples():
    t = calcular(_nota()).itens[0].tributos
    assert t["ICMS"].cst == "102" and t["ICMS"].valor == 0
    assert t["IPI"].cst == "99" and t["PIS"].cst == "49" and t["COFINS"].cst == "49"
    assert "DIFAL" not in t  # STF, ADI 5.464


def test_mei_igual_ao_simples():
    mei = calcular(_nota()).como_dict()
    sn = calcular(nota_de_dict({**_nota_dict("simples")})).como_dict()
    assert mei["itens"][0]["tributos"] == sn["itens"][0]["tributos"]


def _nota_dict(regime):
    return {
        "emitente": {"uf": "SP", "regime": regime, "industria": True},
        "destinatario": {"uf": "RJ", "contribuinte_icms": False},
        "data": "2026-10-23",
        "itens": [{"ncm": "84713012", "valor": "1000"}],
    }


def test_finalidade_padrao_normal_sem_aviso_de_nota():
    r = calcular(_nota()).como_dict()
    assert r["finalidade"] == "normal"
    assert all(a["tributo"] != "NOTA" for a in r["itens"][0]["avisos"])


def test_devolucao_calcula_e_avisa():
    r = calcular(_nota(finalidade="devolucao")).como_dict()
    assert r["itens"][0]["tributos"]  # ainda calcula
    assert any(a["tributo"] == "NOTA" and "finNFe=4" in a["aviso"] for a in r["itens"][0]["avisos"])


@pytest.mark.parametrize("finalidade", ["credito", "debito"])
def test_credito_e_debito_sem_tributos_legados(finalidade):
    r = calcular(_nota(finalidade=finalidade)).como_dict()
    assert r["itens"][0]["tributos"] == {} and r["totais"] == {}
    assert r["itens"][0]["avisos"][0]["tributo"] == "NOTA"


def test_finalidade_invalida():
    with pytest.raises(EntradaInvalida) as erro:
        _nota(finalidade="venda")
    assert erro.value.codigo == "ENT-012"
