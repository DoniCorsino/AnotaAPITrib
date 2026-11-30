"""Transição do ICMS (EC 132, ADCT art. 128) e vICMSPrevisto (NT 2026.008)."""

from decimal import Decimal

import pytest

from tributos_br.__main__ import nota_de_dict
from tributos_br.calculo import calcular


def _nota(data, uf_dest="SP", **extra):
    return nota_de_dict(
        {
            "emitente": {"uf": "SP", "regime": "real"},
            "destinatario": {"uf": uf_dest, "contribuinte_icms": False},
            "data": data,
            "itens": [{"ncm": "84713012", "valor": "1000"}],
            **extra,
        }
    )


def _icms(data, **kw):
    return calcular(_nota(data, **kw)).itens[0].tributos["ICMS"]


@pytest.mark.parametrize(
    "data,valor",
    [("2028-06-01", "180.00"), ("2029-06-01", "162.00"), ("2030-06-01", "144.00"), ("2031-06-01", "126.00"), ("2032-06-01", "108.00")],
)
def test_icms_interno_cai_de_2029_a_2032(data, valor):
    icms = _icms(data)
    assert icms.valor == Decimal(valor)
    assert (icms.aliquota == 18) == (data < "2029")


def test_aviso_e_alquota_cheia_na_transicao():
    icms = _icms("2030-06-01")
    assert icms.extras["aliquota_cheia"] == 18 and icms.extras["fator_transicao"] == Decimal("0.8")
    assert "ADCT art. 128" in icms.extras["conferir"]
    assert "conferir" not in _icms("2028-06-01").extras


def test_interestadual_fica_cheia_e_a_interna_do_destino_reduz():
    icms = _icms("2030-06-01", uf_dest="MG")
    assert icms.aliquota == 12 and "aliquota_cheia" not in icms.extras
    antes = calcular(_nota("2028-06-01", uf_dest="RJ")).itens[0].tributos["DIFAL"]
    depois = calcular(_nota("2030-06-01", uf_dest="RJ")).itens[0].tributos["DIFAL"]
    assert depois.aliquota == antes.aliquota * Decimal("0.8")  # interna do destino reduzida
    assert depois.extras["aliquota_interestadual"] == antes.extras["aliquota_interestadual"]  # interestadual cheia


def test_icms_extinto_em_2033():
    icms = _icms("2033-01-01")
    assert icms.valor == 0 and icms.cst == "41" and "2033" in icms.fundamento


def test_icms_previsto_na_nota_de_debito():
    r = calcular(_nota("2026-10-23", finalidade="debito", icms_previsto=True)).como_dict()
    assert r["itens"][0]["tributos"] == {}
    assert r["itens"][0]["icms_previsto"] == "180.00"


def test_icms_previsto_zero_sem_icms_no_fornecimento():
    r = calcular(_nota("2026-10-23", uf_dest="EX", finalidade="debito", icms_previsto=True)).como_dict()
    assert r["itens"][0]["icms_previsto"] == "0.00"


def test_sem_pedir_nao_traz_icms_previsto():
    assert "icms_previsto" not in calcular(_nota("2026-10-23")).como_dict()["itens"][0]
